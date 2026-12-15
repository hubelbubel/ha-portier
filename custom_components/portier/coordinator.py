"""Herzstück: hört auf den Fingerabdruck-ESP, führt das Protokoll und speichert alles."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass
import logging
from pathlib import Path
import re
from typing import Any

from homeassistant.components.camera import async_get_image
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from . import geraet as g
from .const import (
    ANLERN_SCANS,
    AUFRAEUMEN_INTERVALL,
    DOMAIN,
    KAPAZITAET_STANDARD,
    SIGNAL_AKTUALISIERT,
    SPEICHERN_VERZOEGERUNG,
    STORE_VERSION,
)
from .esp import EspGeraet

_LOGGER = logging.getLogger(__name__)

type PortierConfigEntry = ConfigEntry[PortierCoordinator]

SCAN_OK = re.compile(r"Anlernen ID (\d+): Scan (\d+)")
ANGELERNT = re.compile(r"Finger (\d+) angelernt")
FEHLGESCHLAGEN = re.compile(r"Anlernen von ID (\d+) fehlgeschlagen")
ANLERN_ZEITLIMIT = 90  # Sekunden ohne Rückmeldung


@dataclass
class Anlernen:
    """Laufendes Anlernen eines Fingers."""

    person_id: str
    finger: str
    finger_id: int
    scans: int = 0
    gesamt: int = ANLERN_SCANS
    status: str = "laeuft"  # laeuft, fertig, fehler


class PortierCoordinator(DataUpdateCoordinator[g.Verzeichnis]):
    """Hält das Verzeichnis; aktualisiert wird es durch Ereignisse, nicht durch Abfragen."""

    config_entry: PortierConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: PortierConfigEntry,
        esp: EspGeraet | None,
        kamera: str | None,
    ) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN)
        self.esp = esp
        self.kamera = kamera
        self.verzeichnis = g.Verzeichnis()
        self.anlernen: Anlernen | None = None
        self.letztes: g.Ereignis | None = None
        self._store: Store[dict[str, Any]] = Store(
            hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._abmelden: list[CALLBACK_TYPE] = []
        self._ereignis_hoerer: list[Callable[[g.Ereignis], None]] = []
        self._anlern_frist: CALLBACK_TYPE | None = None

    @property
    def demo(self) -> bool:
        return self.esp is None

    @property
    def bildordner(self) -> Path:
        return Path(self.hass.config.path(DOMAIN, self.config_entry.entry_id))

    def bildpfad(self, ereignis_id: str) -> Path:
        return self.bildordner / f"{ereignis_id}.jpg"

    # --- Start und Ende -------------------------------------------------------------

    async def _async_update_data(self) -> g.Verzeichnis:
        return self.verzeichnis

    async def async_laden(self) -> None:
        daten = await self._store.async_load()
        if daten is not None:
            self.verzeichnis = g.Verzeichnis.aus_dict(daten)
        elif self.demo:
            self.verzeichnis = g.demo(dt_util.now())
        else:
            self.verzeichnis = g.Verzeichnis(altbestand=self._zahl("anzahl") or 0)
            self._speichern()
        self.async_set_updated_data(self.verzeichnis)

    @callback
    def async_starten(self) -> None:
        if self.esp is not None:
            ents = self.esp.entitaeten
            self._abmelden.append(
                async_track_state_change_event(self.hass, ents["scan"], self._bei_scan)
            )
            if "klingel" in ents:
                self._abmelden.append(
                    async_track_state_change_event(self.hass, ents["klingel"], self._bei_klingel)
                )
            if "zustand" in ents:
                self._abmelden.append(
                    async_track_state_change_event(self.hass, ents["zustand"], self._bei_zustand)
                )
        self._abmelden.append(
            async_track_time_interval(self.hass, self._aufraeumen, AUFRAEUMEN_INTERVALL)
        )

    async def async_beenden(self) -> None:
        for abmelden in self._abmelden:
            abmelden()
        self._abmelden.clear()
        if self._anlern_frist:
            self._anlern_frist()
        await self._store.async_save(self.verzeichnis.als_dict())

    # --- Hilfen ---------------------------------------------------------------------

    def _zahl(self, rolle: str) -> int | None:
        if self.esp is None or rolle not in self.esp.entitaeten:
            return None
        zustand = self.hass.states.get(self.esp.entitaeten[rolle])
        if zustand is None:
            return None
        try:
            return int(float(zustand.state))
        except ValueError:
            return None

    @property
    def kapazitaet(self) -> int:
        return self._zahl("kapazitaet") or KAPAZITAET_STANDARD

    def _speichern(self) -> None:
        self._store.async_delay_save(self.verzeichnis.als_dict, SPEICHERN_VERZOEGERUNG)

    @callback
    def geaendert(self) -> None:
        """Speichern und alle Beobachter (Entitäten, Panel) benachrichtigen."""
        self._speichern()
        self.async_set_updated_data(self.verzeichnis)
        async_dispatcher_send(self.hass, SIGNAL_AKTUALISIERT)

    @callback
    def ereignis_abonnieren(self, hoerer: Callable[[g.Ereignis], None]) -> CALLBACK_TYPE:
        self._ereignis_hoerer.append(hoerer)
        return lambda: self._ereignis_hoerer.remove(hoerer)

    async def _esp_aktion(self, aktion: str, daten: dict[str, Any] | None = None) -> None:
        if self.esp is None or aktion not in self.esp.aktionen:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="esp_aktion_fehlt",
                translation_placeholders={"aktion": aktion},
            )
        await self.hass.services.async_call(
            "esphome", self.esp.aktionen[aktion], daten or {}, blocking=True
        )

    # --- Ereignisse vom ESP ---------------------------------------------------------

    @callback
    def _bei_scan(self, event: Event[EventStateChangedData]) -> None:
        neu, alt = event.data["new_state"], event.data["old_state"]
        if not _echtes_ereignis(neu, alt):
            return
        assert neu is not None
        art = g.ESPHOME_TYPEN.get(str(neu.attributes.get("event_type")))
        if art is None:
            return
        finger_id = self._zahl("letzte_id") if art in (g.ZUGANG, g.ABGELEHNT) else None
        konfidenz = self._zahl("konfidenz") if art == g.ZUGANG else None
        self.ereignis_eintragen(art, finger_id, konfidenz)

    @callback
    def _bei_klingel(self, event: Event[EventStateChangedData]) -> None:
        if _echtes_ereignis(event.data["new_state"], event.data["old_state"]):
            self.ereignis_eintragen(g.KLINGEL)

    @callback
    def ereignis_eintragen(
        self, art: str, finger_id: int | None = None, konfidenz: int | None = None
    ) -> g.Ereignis:
        eintrag = self.verzeichnis.ereignis(art, dt_util.now(), finger_id, konfidenz)
        self.letztes = eintrag
        if self.kamera and art in self.verzeichnis.einstellungen.fotos_bei:
            self.config_entry.async_create_task(
                self.hass, self._foto(eintrag), f"{DOMAIN} foto {eintrag.id}"
            )
        for hoerer in list(self._ereignis_hoerer):
            hoerer(eintrag)
        self.geaendert()
        return eintrag

    async def _foto(self, eintrag: g.Ereignis) -> None:
        assert self.kamera is not None
        try:
            bild = await async_get_image(self.hass, self.kamera, timeout=10)
        except HomeAssistantError as err:
            _LOGGER.warning("Kein Foto von %s: %s", self.kamera, err)
            return
        pfad = self.bildpfad(eintrag.id)

        def schreiben() -> None:
            pfad.parent.mkdir(parents=True, exist_ok=True)
            pfad.write_bytes(bild.content)

        await self.hass.async_add_executor_job(schreiben)
        if self.verzeichnis.finde(eintrag.id) is not None:
            eintrag.bild = True
            self.geaendert()

    # --- Anlernen -------------------------------------------------------------------

    async def anlernen_starten(self, person_id: str, finger: str) -> Anlernen:
        if self.verzeichnis.personen.get(person_id) is None:
            raise g.VerzeichnisFehler("person_unbekannt")
        if finger not in g.FINGER:
            raise g.VerzeichnisFehler("finger_unbekannt")
        finger_id = self.verzeichnis.naechste_freie_id(self.kapazitaet)
        await self._esp_aktion("enroll", {"finger_id": finger_id, "num_scans": ANLERN_SCANS})
        self.anlernen = Anlernen(person_id=person_id, finger=finger, finger_id=finger_id)
        if self.esp is not None and "zustand" not in self.esp.entitaeten:
            # Ohne Statustext keine Rückmeldung: gleich zuordnen.
            self._anlernen_fertig()
        else:
            self._frist_setzen()
        self.geaendert()
        return self.anlernen

    async def anlernen_abbrechen(self) -> None:
        if self.anlernen is None:
            return
        if self.anlernen.status == "laeuft":
            await self._esp_aktion("cancel_enroll")
        self.anlernen = None
        self.geaendert()

    def _frist_setzen(self) -> None:
        if self._anlern_frist:
            self._anlern_frist()
        self._anlern_frist = self.hass.loop.call_later(
            ANLERN_ZEITLIMIT, self._anlernen_zeitlimit
        ).cancel

    @callback
    def _anlernen_zeitlimit(self) -> None:
        self._anlern_frist = None
        if self.anlernen and self.anlernen.status == "laeuft":
            self.anlernen.status = "fehler"
            self.geaendert()

    @callback
    def _anlernen_fertig(self) -> None:
        assert self.anlernen is not None
        self.verzeichnis.finger_zuordnen(
            self.anlernen.finger_id, self.anlernen.person_id, self.anlernen.finger
        )
        self.anlernen.scans = self.anlernen.gesamt
        self.anlernen.status = "fertig"
        if self._anlern_frist:
            self._anlern_frist()
            self._anlern_frist = None

    @callback
    def _bei_zustand(self, event: Event[EventStateChangedData]) -> None:
        neu = event.data["new_state"]
        lauf = self.anlernen
        if neu is None or lauf is None or lauf.status != "laeuft":
            return
        text = neu.state
        if (m := SCAN_OK.search(text)) and int(m[1]) == lauf.finger_id:
            lauf.scans = min(int(m[2]), lauf.gesamt)
            self._frist_setzen()
        elif (m := ANGELERNT.search(text)) and int(m[1]) == lauf.finger_id:
            self._anlernen_fertig()
        elif (m := FEHLGESCHLAGEN.search(text)) and int(m[1]) == lauf.finger_id:
            lauf.status = "fehler"
        else:
            return
        self.geaendert()

    # --- Verwaltung -----------------------------------------------------------------

    async def finger_loeschen(self, finger_id: int) -> None:
        if not self.demo:
            await self._esp_aktion("delete", {"finger_id": finger_id})
        self.verzeichnis.finger_entfernen(finger_id)
        self.geaendert()

    async def person_loeschen(self, person_id: str) -> None:
        person = self.verzeichnis.personen.get(person_id)
        if person is None:
            raise g.VerzeichnisFehler("person_unbekannt")
        for finger_id in sorted(person.finger.values()):
            if not self.demo:
                await self._esp_aktion("delete", {"finger_id": finger_id})
        self.verzeichnis.person_loeschen(person_id)
        self.geaendert()

    async def ereignis_loeschen(self, ereignis_id: str) -> None:
        eintrag = self.verzeichnis.ereignis_loeschen(ereignis_id)
        if eintrag.bild:
            await self.hass.async_add_executor_job(self.bildpfad(eintrag.id).unlink, True)
        self.geaendert()

    async def oeffnen(self) -> None:
        if self.demo:
            return
        assert self.esp is not None
        tuer = self.esp.entitaeten.get("tueroeffner")
        if tuer is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="kein_tueroeffner")
        await self.hass.services.async_call("switch", "turn_on", {"entity_id": tuer}, blocking=True)

    async def _aufraeumen(self, _jetzt: Any = None) -> None:
        """Alte Fotos löschen und abgelaufene Gäste aus dem Sensor nehmen."""
        jetzt = dt_util.now()
        alt = self.verzeichnis.aufraeumen(jetzt)
        if alt:
            pfade = [self.bildpfad(e.id) for e in alt]

            def loeschen() -> None:
                for pfad in pfade:
                    pfad.unlink(missing_ok=True)

            await self.hass.async_add_executor_job(loeschen)
        abgelaufen = self.verzeichnis.abgelaufene(jetzt.date())
        for person in abgelaufen:
            for finger_id in sorted(person.finger.values()):
                try:
                    if not self.demo:
                        await self._esp_aktion("delete", {"finger_id": finger_id})
                except HomeAssistantError as err:
                    _LOGGER.warning("Finger %s nicht gelöscht: %s", finger_id, err)
                    continue
                self.verzeichnis.finger_entfernen(finger_id)
        if alt or abgelaufen:
            self.geaendert()

    # --- Für Panel und Diagnose -----------------------------------------------------

    def stand(self) -> dict[str, Any]:
        v = self.verzeichnis
        jetzt = dt_util.now()
        namen = {p.id: p.name for p in v.personen.values()}
        return {
            "demo": self.demo,
            "geraet": self.esp.name if self.esp else None,
            "entitaeten": self.esp.entitaeten if self.esp else {},
            "kamera": self.kamera,
            "kapazitaet": self.kapazitaet,
            "finger": list(g.FINGER),
            "personen": [
                {**asdict(p), "abgelaufen": p.abgelaufen(jetzt.date())}
                for p in sorted(v.personen.values(), key=lambda p: p.name.casefold())
            ],
            "ohne_namen": v.ohne_namen(),
            "ereignisse": [
                {**asdict(e), "person": namen.get(e.person_id or "")} for e in v.ereignisse[:300]
            ],
            "fehlversuche": v.fehlversuche(jetzt),
            "einstellungen": asdict(v.einstellungen),
            "anlernen": asdict(self.anlernen) if self.anlernen else None,
        }


def _echtes_ereignis(neu: Any, alt: Any) -> bool:
    """Ein Event-Zustand ändert sich auch beim Start und wenn der ESP neu verbindet; das
    zählt nicht."""
    if neu is None or alt is None or neu.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return False
    return bool(alt.state not in (STATE_UNAVAILABLE, neu.state))
