"""Herzstück: hört auf den Fingerabdruck-ESP, führt das Protokoll und speichert alles."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import logging
from pathlib import Path
import re
from typing import Any

from homeassistant.components.camera import async_get_image
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    EVENT_HOMEASSISTANT_STOP,
    STATE_HOME,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Context,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    TrackStates,
    async_call_later,
    async_track_state_change_event,
    async_track_state_change_filtered,
    async_track_state_report_event,
    async_track_time_interval,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util, slugify

from . import geraet as g
from .alarmanlage import Alarmanlage
from .auto_unlock import AutoUnlock
from .const import (
    ANLERN_SCANS,
    AUFRAEUMEN_INTERVALL,
    BILD_URL,
    DOMAIN,
    ISSUE_KEIN_EMPFAENGER,
    KAPAZITAET_STANDARD,
    PANEL_URL,
    SCHLOSS_BEWEGUNG_VORHER,
    SCHLOSS_SERIE,
    SCHLOSS_WARTEN,
    SIGNAL_AKTUALISIERT,
    SPEICHERN_VERZOEGERUNG,
    STORE_VERSION,
)
from .esp import EspGeraet
from .geraet import anlage as a
from .nuki import EspNuki
from .schloss import am_esphome, zubehoer
from .vorlauf import Vorlauf

_LOGGER = logging.getLogger(__name__)

type PortierConfigEntry = ConfigEntry[PortierCoordinator]

SCAN_OK = re.compile(r"Anlernen ID (\d+): Scan (\d+)")
ANGELERNT = re.compile(r"Finger (\d+) angelernt")
FEHLGESCHLAGEN = re.compile(r"Anlernen von ID (\d+) fehlgeschlagen")
ANLERN_ZEITLIMIT = 90  # Sekunden ohne Rückmeldung
KLINGEL_SERIE = (0, 2, 5)  # Sekunden nach dem Klingeln, zu denen ein Foto entsteht
KLINGEL_FOTO_WARTEN = 2.0  # Sekunden: länger hält ein langsames Foto die Nachricht nicht auf
SUMMER_PRUEFEN = 3  # Sekunden: so lange auf ein Finger-Ereignis warten, bevor „über HA“ zählt
ERSATZ_NUMMER = 9  # Dateinummer für das Foto der Sprechkamera, steht nicht im Protokoll
AKTION_OEFFNEN = "PORTIER_OEFFNEN_"
AUF_ZU = ("on", "off")
POST_SERIE = (0, 2)  # Sekunden: Fotos, wenn Post kommt (Bote noch am Briefkasten)
FINGER_WARTEN = 2.0  # Sekunden: so lange auf die Nummer des Fingers warten
FINGER_FRISCH = timedelta(seconds=1)  # so alt darf die Meldung vor dem Event höchstens sein
OEFFNEN_GUELTIG = timedelta(minutes=10)  # so lange öffnet der Knopf in der Benachrichtigung
LOESCHEN_WARTEN = 5.0  # Sekunden: so lange darf der Sensor die neue Anzahl melden
LOCK_OPEN = 1  # LockEntityFeature.OPEN: das Schloss kann die Falle ziehen

# Befehle an das Schloss: Name im Panel -> (Aktion von `lock`, Aktion im Protokoll)
SCHLOSS_BEFEHLE: dict[str, tuple[str, str]] = {
    "verriegeln": ("lock", g.VERRIEGELT),
    "entriegeln": ("unlock", g.ENTRIEGELT),
    "oeffnen": ("open", g.GEOEFFNET),
}
# Zustand der nachgebauten Tür in der Demo je Befehl
DEMO_ZUSTAND = {"verriegeln": "locked", "entriegeln": "unlocked", "oeffnen": "open"}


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
        *,
        sprechkamera: str | None = None,
        schloss: str | None = None,
        bewegung: str | None = None,
        tuerkontakt: str | None = None,
        briefkasten: str | None = None,
    ) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN)
        self.esp = esp
        self.kamera = kamera
        self.sprechkamera = sprechkamera
        self.schloss = schloss
        self.bewegung = bewegung
        self.tuerkontakt = tuerkontakt
        self.briefkasten = briefkasten
        self.schloss_zubehoer: dict[str, str] = zubehoer(hass, schloss) if schloss else {}
        self.schloss_verfolger = g.SchlossVerfolger(
            ohne_open=schloss is not None and am_esphome(hass, schloss)
        )
        self.nuki = EspNuki(hass, self)
        self.auto = AutoUnlock(hass, self)
        self._kontakt_zuletzt: str | None = None  # letzter bekannter Zustand, on oder off
        self._kontakt_weg: datetime | None = None  # seitdem nicht erreichbar
        self.demo_schloss: str | None = "locked" if esp is None and schloss is None else None
        self._regung_zuletzt: datetime | None = None
        self._regung_warten: list[asyncio.Event] = []
        self.verzeichnis = g.Verzeichnis()
        self.anlernen: Anlernen | None = None
        self.letztes: g.Ereignis | None = None
        kamera_vorher = sprechkamera or kamera
        self.vorlauf = Vorlauf(hass, entry, kamera_vorher) if kamera_vorher else None
        self.anlage = Alarmanlage(hass, self)
        self.klingelmeldung: dict[str, Any] | None = None  # für die Diagnose
        self._store: Store[dict[str, Any]] = Store(
            hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._speichern_geplant = False
        self._abmelden: list[CALLBACK_TYPE] = []
        self._ereignis_hoerer: list[Callable[[g.Ereignis], None]] = []
        self._anlern_frist: CALLBACK_TYPE | None = None
        self._summer_pruefung: CALLBACK_TYPE | None = None
        self._summer_von: str | None = None  # HA-Benutzer, der ihn zuletzt gedrückt hat
        self._finger_wartet: tuple[str, str | None] | None = None  # Art und Aktion
        self._loeschen_offen: dict[int, int] = {}  # Finger-ID -> Anzahl im Sensor davor
        self._nuki_finger: int | None = None  # wer das Nuki zuletzt bediente
        self._finger_frist: CALLBACK_TYPE | None = None

    @property
    def demo(self) -> bool:
        return self.esp is None

    @property
    def bildordner(self) -> Path:
        return Path(self.hass.config.path(DOMAIN, self.config_entry.entry_id))

    def bildpfad(self, ereignis_id: str, nummer: int = 0) -> Path:
        name = ereignis_id if nummer == 0 else f"{ereignis_id}_{nummer}"
        return self.bildordner / f"{name}.jpg"

    def bildpfade(self, eintrag: g.Ereignis) -> list[Path]:
        nummern = [*range(max(eintrag.bilder, 1))]
        if eintrag.art == g.KLINGEL:
            nummern.append(ERSATZ_NUMMER)
        return [self.bildpfad(eintrag.id, n) for n in nummern]

    # --- Start und Ende -------------------------------------------------------------

    async def _async_update_data(self) -> g.Verzeichnis:
        return self.verzeichnis

    async def async_laden(self) -> None:
        daten = await self._store.async_load()
        if daten is not None:
            self.verzeichnis = g.Verzeichnis.aus_dict(daten)
            if self.verzeichnis.alle_nachtragen():
                self._speichern()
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
            self._abmelden.append(
                async_track_state_change_event(
                    self.hass, self._finger_sensor, self._bei_finger_sensor
                )
            )
            self._abmelden.append(
                async_track_state_report_event(
                    self.hass, self._finger_sensor, self._bei_finger_sensor
                )
            )
            if "klingel" in ents:
                self._abmelden.append(
                    async_track_state_change_event(self.hass, ents["klingel"], self._bei_klingel)
                )
            if "zustand" in ents:
                self._abmelden.append(
                    async_track_state_change_event(self.hass, ents["zustand"], self._bei_zustand)
                )
            if "tueroeffner" in ents:
                self._abmelden.append(
                    async_track_state_change_event(self.hass, ents["tueroeffner"], self._bei_summer)
                )
            self._abmelden += self.nuki.starten() + self.auto.starten()
        if self.schloss:
            zustand = self.hass.states.get(self.schloss)
            self.schloss_verfolger.start(zustand.state if zustand else None)
            self._abmelden.append(
                async_track_state_change_event(self.hass, self.schloss, self._bei_schloss)
            )
        elif self.demo_schloss:
            self.schloss_verfolger.start(self.demo_schloss)
        if self.briefkasten:
            self._abmelden.append(
                async_track_state_change_event(self.hass, self.briefkasten, self._bei_briefkasten)
            )
        if self.kontakt:
            kontakt = self.hass.states.get(self.kontakt)
            self._kontakt_zuletzt = kontakt.state if kontakt and kontakt.state in AUF_ZU else None
            self._abmelden.append(
                async_track_state_change_event(self.hass, self.kontakt, self._bei_kontakt)
            )
            self._vorlauf_pruefen()
        self._abmelden.append(
            async_track_state_change_filtered(
                self.hass, TrackStates(False, set(), {"person"}), self._bei_anwesenheit
            ).async_remove
        )
        self.anlage.starten()
        # Beim Herunterfahren mitten im Alarm: Lampen zurückstellen, Sirene aus
        self._abmelden.append(
            self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self.anlage.signale_beenden)
        )
        if self.ausloeser:
            self._abmelden.append(
                async_track_state_change_event(self.hass, self.ausloeser, self._bei_regung)
            )
        self._abmelden.append(
            self.hass.bus.async_listen("mobile_app_notification_action", self._bei_aktion)
        )
        self._abmelden.append(
            async_track_time_interval(self.hass, self._aufraeumen, AUFRAEUMEN_INTERVALL)
        )

        # Die Handys melden sich erst im Lauf des Starts an
        self._abmelden.append(async_at_started(self.hass, self._empfaenger_pruefen))

    async def async_beenden(self) -> None:
        for warten in self._regung_warten:
            warten.set()
        for abmelden in self._abmelden:
            abmelden()
        self._abmelden.clear()
        await self.anlage.beenden()
        if self.vorlauf:
            self.vorlauf.setzen(False)
        if self._anlern_frist:
            self._anlern_frist()
        if self._summer_pruefung:
            self._summer_pruefung()
        if self._finger_frist:
            self._finger_frist()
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
        except (ValueError, OverflowError):  # auch „nan“ und „inf“
            return None

    def esp_da(self) -> bool:
        """Meldet sich der Tür-ESP? Ohne ihn schaltet kein Finger die Anlage unscharf."""
        if self.esp is None:
            return True
        zustand = self.hass.states.get(self.esp.entitaeten["scan"])
        return zustand is not None and zustand.state != STATE_UNAVAILABLE

    @property
    def kapazitaet(self) -> int:
        return self._zahl("kapazitaet") or KAPAZITAET_STANDARD

    @property
    def kontakt(self) -> str | None:
        """Türkontakt: der eigene, sonst der des Schlosses."""
        return self.tuerkontakt or self.schloss_zubehoer.get("tuer")

    @property
    def ausloeser(self) -> list[str]:
        """Entitäten, die zeigen, dass jemand an der Tür ist: Bewegungsmelder, Türkontakt."""
        return [e for e in dict.fromkeys((self.bewegung, self.kontakt)) if e]

    def _speichern(self) -> None:
        """Spätestens SPEICHERN_VERZOEGERUNG nach der ersten Änderung. Jeder weitere Aufruf
        schöbe das Schreiben sonst auf, und nach einem Stromausfall fehlte womöglich „scharf“."""
        if not self._speichern_geplant:
            self._speichern_geplant = True
            self._store.async_delay_save(self._zu_speichern, SPEICHERN_VERZOEGERUNG)

    @callback
    def _zu_speichern(self) -> dict[str, Any]:
        self._speichern_geplant = False
        return self.verzeichnis.als_dict()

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

    async def esp_aktion(self, aktion: str, daten: dict[str, Any] | None = None) -> None:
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
        typ = g.ESPHOME_TYPEN.get(str(neu.attributes.get("event_type")))
        if typ is None:
            return
        art, aktion = typ
        if aktion == g.GESCHEITERT:
            self.schloss_verfolger.befehl = None
            self.ereignis_eintragen(art, self._nuki_finger, quelle=g.QUELLE_FINGER, aktion=aktion)
            return
        if aktion is not None:
            # Was das Schloss gleich meldet, steht schon mit dem Finger im Protokoll
            self.schloss_verfolger.befohlen(aktion, None, dt_util.utcnow(), g.QUELLE_FINGER)
        elif art not in (g.ZUGANG, g.ABGELEHNT):
            self.ereignis_eintragen(art)
            return
        # Das ESP schickt „Last Finger ID“ und „Confidence“ vor dem Event, aber die
        # ESPHome-API sammelt Sensorwerte kurz und sendet Events sofort. Kommt das Event
        # zuerst an, zeigt der Sensor noch den Finger davor. Dann auf die Meldung warten
        # (auch mit gleichem Wert), höchstens FINGER_WARTEN Sekunden.
        if self._finger_wartet is not None:
            self._finger_fertig()
        zustand = self.hass.states.get(self._finger_sensor)
        if zustand is not None and zustand.last_reported >= dt_util.utcnow() - FINGER_FRISCH:
            self._finger_eintragen(art, aktion)
            return
        self._finger_wartet = (art, aktion)
        self._finger_frist = async_call_later(self.hass, FINGER_WARTEN, self._finger_frist_um)

    @property
    def _finger_sensor(self) -> str:
        """Der zuletzt gemeldete der beiden Sensoren: Konfidenz, sonst die Finger-ID."""
        assert self.esp is not None
        ents = self.esp.entitaeten
        return ents.get("konfidenz") or ents["letzte_id"]

    @callback
    def _bei_finger_sensor(self, _event: Event[Any]) -> None:
        if self._finger_wartet is not None:
            self._finger_fertig()

    @callback
    def _finger_frist_um(self, _jetzt: Any) -> None:
        self._finger_frist = None
        if self._finger_wartet is not None:
            _LOGGER.debug("Finger-ID nicht rechtzeitig gemeldet, nehme den letzten Wert")
            self._finger_fertig()

    @callback
    def _finger_fertig(self) -> None:
        wartet, self._finger_wartet = self._finger_wartet, None
        if self._finger_frist:
            self._finger_frist()
            self._finger_frist = None
        if wartet is not None:
            self._finger_eintragen(*wartet)

    @callback
    def _finger_eintragen(self, art: str, aktion: str | None) -> None:
        finger_id = self._zahl("letzte_id")
        if aktion is not None:
            self._nuki_finger = finger_id
        self.ereignis_eintragen(
            art,
            finger_id,
            self._zahl("konfidenz") if art != g.ABGELEHNT else None,
            quelle=g.QUELLE_FINGER if art == g.SCHLOSS else None,
            aktion=aktion,
        )

    @callback
    def _bei_klingel(self, event: Event[EventStateChangedData]) -> None:
        if _echtes_ereignis(event.data["new_state"], event.data["old_state"]):
            self.ereignis_eintragen(g.KLINGEL)

    @callback
    def ereignis_eintragen(
        self,
        art: str,
        finger_id: int | None = None,
        konfidenz: int | None = None,
        *,
        quelle: str | None = None,
        wer: str | None = None,
        aktion: str | None = None,
        ort: str | None = None,
        person_id: str | None = None,
    ) -> g.Ereignis:
        eintrag = self.verzeichnis.ereignis(
            art,
            dt_util.now(),
            finger_id,
            konfidenz,
            quelle=quelle,
            wer=wer,
            aktion=aktion,
            ort=ort,
        )
        eintrag.person_id = person_id or eintrag.person_id
        eintrag.testbetrieb = (art == g.ANLAGE and self.verzeichnis.anlage.testbetrieb) or (
            art == g.AUTO and aktion is None
        )
        self.letztes = eintrag
        self.config_entry.async_create_task(
            self.hass, self._fotos_und_nachricht(eintrag), f"{DOMAIN} {eintrag.id}"
        )
        self._melden(eintrag)
        self.auto.eintrag(eintrag)
        self.anlage.zugang(eintrag)
        return eintrag

    @callback
    def _melden(self, eintrag: g.Ereignis) -> None:
        for hoerer in list(self._ereignis_hoerer):
            hoerer(eintrag)
        self.geaendert()

    # --- Briefkasten ----------------------------------------------------------------

    @callback
    def _bei_briefkasten(self, event: Event[EventStateChangedData]) -> None:
        neu, alt = event.data["new_state"], event.data["old_state"]
        if neu is None or alt is None or alt.state != "off" or neu.state != "on":
            return
        if self.verzeichnis.post_gesperrt(dt_util.now()):
            _LOGGER.debug("Briefkasten geöffnet, aber noch in der Sperrzeit")
            return
        self.ereignis_eintragen(g.POST)

    # --- Türkontakt -----------------------------------------------------------------

    def _schloss_verriegelt(self) -> bool:
        if self.demo_schloss:
            return self.demo_schloss == "locked"
        zustand = self.hass.states.get(self.schloss) if self.schloss else None
        return zustand is not None and zustand.state in ("locked", "locking")

    # --- Anwesenheit ----------------------------------------------------------------

    def anwesenheit(self) -> dict[str, str]:
        """Bewohner → zu_hause, weg, unbekannt oder ohne_ortung (zählt nicht mit)."""
        stand = {}
        for z in self.hass.states.async_all("person"):
            if not z.attributes.get("device_trackers"):
                stand[z.name] = "ohne_ortung"
            elif z.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                stand[z.name] = "unbekannt"
            else:
                stand[z.name] = "zu_hause" if z.state == STATE_HOME else "weg"
        return stand

    def haus_leer(self) -> bool:
        """Sind sicher alle georteten Bewohner weg? Im Zweifel nein, der Alarm ist laut."""
        geortet = {z for z in self.anwesenheit().values() if z != "ohne_ortung"}
        return geortet == {"weg"}

    def _alarm_leer(self) -> bool:
        return self.verzeichnis.einstellungen.alarm_leer and self.haus_leer()

    @callback
    def _bei_anwesenheit(self, _event: Event[EventStateChangedData]) -> None:
        self._vorlauf_pruefen()
        self.anlage.anwesenheit_geaendert()
        self.auto.anwesenheit_geaendert()
        async_dispatcher_send(self.hass, SIGNAL_AKTUALISIERT)

    @callback
    def _vorlauf_pruefen(self) -> None:
        """Bilder nur vorhalten, solange niemand zu Hause und die Tür zu ist."""
        if self.vorlauf is None or self.kontakt is None:
            return
        kontakt = self.hass.states.get(self.kontakt)
        self.vorlauf.setzen(
            self.verzeichnis.einstellungen.vorher_fotos
            and self._alarm_leer()
            and kontakt is not None
            and kontakt.state == "off"
        )

    @callback
    def _bei_kontakt(self, event: Event[EventStateChangedData]) -> None:
        """Der Zustand zählt auch über einen Ausfall des Kontakts hinweg: Ging die Tür in dieser
        Zeit auf, meldet er sich gleich mit „offen“ zurück."""
        neu, jetzt = event.data["new_state"], dt_util.utcnow()
        if neu is None or neu.state not in AUF_ZU:
            self._kontakt_weg = self._kontakt_weg or jetzt
            self._vorlauf_pruefen()
            return
        ausfall = jetzt - self._kontakt_weg if self._kontakt_weg else timedelta(0)
        alt, self._kontakt_zuletzt, self._kontakt_weg = self._kontakt_zuletzt, neu.state, None
        if alt == "off" and neu.state == "on":
            vorher = self.vorlauf.auswahl() if self.vorlauf else []
            eintrag = self.verzeichnis.tuer_geoeffnet(
                dt_util.now(),
                self._schloss_verriegelt(),
                self._alarm_leer(),
                self.anlage.tuer_offen(self.verzeichnis.einstellungen.tuer_nachlauf),
                self.verzeichnis.anlage.testbetrieb,
                ausfall=ausfall,
            )
            self.letztes = eintrag
            self.auto.eintrag(eintrag)
            self.geaendert()
            self.config_entry.async_create_task(
                self.hass, self._tuer_pruefen(eintrag, vorher), f"{DOMAIN} {eintrag.id}"
            )
        elif (
            alt == "on" and neu.state == "off" and self.verzeichnis.tuer_geschlossen(dt_util.now())
        ):
            self.geaendert()
        self._vorlauf_pruefen()

    async def _tuer_pruefen(self, eintrag: g.Ereignis, vorher: list[tuple[int, bytes]]) -> None:
        """Foto sofort (solange die Person noch in der Tür steht), dann kurz warten, ob die
        Meldung von Finger oder Schloss noch nachkommt, erst dann Event und Nachricht. Die
        Bilder von `vorher` werden nur bei einem Alarm gespeichert."""
        start = self.hass.loop.time()
        einst = self.verzeichnis.einstellungen
        if self.kamera and (eintrag.bewertung != g.TUER_OK or g.TUER in einst.fotos_bei):
            await self._foto(eintrag, 0)
        nachlauf = einst.tuer_nachlauf
        # Ein langsames Foto zählt zur Wartezeit, damit der Alarm nicht noch später kommt
        await asyncio.sleep(max(0.0, start + nachlauf - self.hass.loop.time()))
        # Auch wenn der Eintrag inzwischen gelöscht ist: Der Alarm hängt nicht am Protokoll
        zeit = datetime.fromisoformat(eintrag.zeit) + timedelta(seconds=nachlauf)
        self.verzeichnis.tuer_nachpruefen(
            eintrag,
            zeit,
            self._alarm_leer(),
            self.anlage.ist_scharf,
            self.verzeichnis.anlage.testbetrieb,
        )
        self.anlage.tuer_bewertet(eintrag.bewertung == g.TUER_EINBRUCH)
        if eintrag.bewertung == g.TUER_EINBRUCH and vorher:
            await self._vorher_speichern(eintrag, vorher)
        self._melden(eintrag)
        await self._benachrichtigen(eintrag)

    async def _vorher_speichern(self, eintrag: g.Ereignis, vorher: list[tuple[int, bytes]]) -> None:
        """Bilder von vor dem Öffnen hinter das Foto vom Öffnen hängen."""
        zeiten = [0] * eintrag.bilder
        ziele = []
        for sekunden, inhalt in vorher:
            ziele.append((self.bildpfad(eintrag.id, len(zeiten)), inhalt))
            zeiten.append(-sekunden)

        def schreiben() -> None:
            for pfad, inhalt in ziele:
                pfad.parent.mkdir(parents=True, exist_ok=True)
                pfad.write_bytes(inhalt)

        try:
            await self.hass.async_add_executor_job(schreiben)
        except OSError as err:
            _LOGGER.warning("Bilder von vor dem Öffnen nicht gespeichert: %s", err)
            return
        eintrag.bild, eintrag.bilder, eintrag.foto_zeiten = True, len(zeiten), zeiten
        self.geaendert()

    async def _fotos_und_nachricht(self, eintrag: g.Ereignis) -> None:
        """Fotos aufnehmen (beim Klingeln eine Serie), nach dem ersten benachrichtigen."""
        einst = self.verzeichnis.einstellungen
        if eintrag.art == g.SCHLOSS:
            await self._schloss_fotos(eintrag)
            return
        fotografieren = self.kamera and (
            eintrag.art in (g.KLINGEL, g.POST)
            or (eintrag.art in einst.fotos_bei and eintrag.quelle is None)
        )
        if not fotografieren:
            await self._benachrichtigen(eintrag)
            return
        if eintrag.art == g.KLINGEL:
            await self._klingel_fotos(eintrag)
            return
        serie = POST_SERIE if eintrag.art == g.POST else (0,)
        await self._serie(eintrag, serie, melden=True)

    async def _klingel_fotos(self, eintrag: g.Ereignis) -> None:
        """Beim Klingeln zählt jede Sekunde: Braucht die Kamera für das erste Foto zu lange,
        nimmt die Nachricht das der Sprechkamera. Fehlt auch das, geht sie ohne Foto raus und
        wird still ergänzt, sobald eines da ist. Im Protokoll stehen die Fotos trotzdem."""
        start = self.hass.loop.time()
        erstes = asyncio.Event()
        serie = self.hass.async_create_task(self._serie_mit_start(eintrag, erstes))
        ersatz = self.hass.async_create_task(self._ersatzfoto(eintrag))
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(KLINGEL_FOTO_WARTEN):
                await erstes.wait()
                if not eintrag.bild:
                    await asyncio.shield(ersatz)

        def vorschau() -> int | None:
            if eintrag.bild:
                return 0
            return ERSATZ_NUMMER if ersatz.done() and ersatz.result() else None

        nummer = vorschau()
        self.klingelmeldung = {
            "zeit": eintrag.zeit,
            "vorschau": {0: "haustuer", ERSATZ_NUMMER: "sprechkamera", None: "keine"}[nummer],
            "nach_s": round(self.hass.loop.time() - start, 1),
        }
        await self._benachrichtigen(eintrag, nummer)
        # iPhones ersetzen kritische Mitteilungen nicht, dort käme eine zweite dazu
        if nummer is None and not self.verzeichnis.einstellungen.klingel_laut:
            await erstes.wait()
            if not eintrag.bild:
                await ersatz
            if (nummer := vorschau()) is not None and self.verzeichnis.finde(eintrag.id):
                self.klingelmeldung["nachgereicht_s"] = round(self.hass.loop.time() - start, 1)
                await self._benachrichtigen(eintrag, nummer, nachtrag=True)
        await serie
        await ersatz

    async def _ersatzfoto(self, eintrag: g.Ereignis) -> bool:
        """Foto der Sprechkamera, nur für die Vorschau in der Nachricht."""
        if not self.sprechkamera or self.sprechkamera == self.kamera:
            return False
        return await self._foto_speichern(eintrag, ERSATZ_NUMMER, self.sprechkamera)

    async def _serie_mit_start(self, eintrag: g.Ereignis, erstes: asyncio.Event) -> None:
        """Fotoserie beim Klingeln; `erstes` meldet, dass das erste Foto da oder gescheitert ist."""
        vorher = 0
        try:
            for nummer, sekunden in enumerate(KLINGEL_SERIE):
                await asyncio.sleep(sekunden - vorher)
                vorher = sekunden
                ok = await self._foto(eintrag, nummer)
                erstes.set()
                if not ok:
                    break
        finally:
            erstes.set()

    async def _serie(self, eintrag: g.Ereignis, serie: tuple[int, ...], melden: bool) -> None:
        vorher = 0
        for nummer, sekunden in enumerate(serie):
            await asyncio.sleep(sekunden - vorher)
            vorher = sekunden
            ok = await self._foto(eintrag, nummer)
            if nummer == 0 and melden:
                await self._benachrichtigen(eintrag)
            if not ok:
                break

    def _jemand_da(self) -> bool:
        if any(
            (z := self.hass.states.get(e)) is not None and z.state == "on" for e in self.ausloeser
        ):
            return True
        grenze = dt_util.utcnow() - timedelta(seconds=SCHLOSS_BEWEGUNG_VORHER)
        return self._regung_zuletzt is not None and self._regung_zuletzt >= grenze

    async def _schloss_fotos(self, eintrag: g.Ereignis) -> None:
        """Foto, wenn das Schloss öffnet. Mit Auto-Unlock steht die Person oft noch nicht vor
        der Tür; deshalb wartet Portier auf Bewegungsmelder oder Türkontakt."""
        modus = self.verzeichnis.einstellungen.schloss_foto
        if not self.kamera or eintrag.aktion not in g.OEFFNENDE_AKTIONEN or modus == "aus":
            await self._benachrichtigen(eintrag)
            return
        if modus == "sofort" or not self.ausloeser or self._jemand_da():
            await self._serie(eintrag, SCHLOSS_SERIE, melden=True)
            return
        await self._benachrichtigen(eintrag)
        warten = asyncio.Event()
        self._regung_warten.append(warten)
        try:
            async with asyncio.timeout(SCHLOSS_WARTEN):
                await warten.wait()
        except TimeoutError:
            _LOGGER.debug("Schloss offen, aber niemand vor der Tür: kein Foto")
            return
        finally:
            self._regung_warten.remove(warten)
        if self._abmelden:  # nicht beim Entladen
            await self._serie(eintrag, SCHLOSS_SERIE, melden=False)

    @callback
    def _bei_regung(self, event: Event[EventStateChangedData]) -> None:
        neu, alt = event.data["new_state"], event.data["old_state"]
        if neu is None or neu.state != "on" or (alt is not None and alt.state == "on"):
            return
        self._regung_zuletzt = dt_util.utcnow()
        for warten in self._regung_warten:
            warten.set()

    async def _foto(self, eintrag: g.Ereignis, nummer: int) -> bool:
        assert self.kamera is not None
        if not await self._foto_speichern(eintrag, nummer, self.kamera):
            return False
        eintrag.bild = True
        eintrag.bilder = max(eintrag.bilder, nummer + 1)
        self.geaendert()
        return True

    async def _foto_speichern(self, eintrag: g.Ereignis, nummer: int, kamera: str) -> bool:
        """Ob es gelungen ist. Wirft nie: Am Foto hängen Nachricht und Alarm."""
        pfad = self.bildpfad(eintrag.id, nummer)

        def schreiben(inhalt: bytes) -> None:
            pfad.parent.mkdir(parents=True, exist_ok=True)
            pfad.write_bytes(inhalt)

        try:
            bild = await async_get_image(self.hass, kamera, timeout=10)
            await self.hass.async_add_executor_job(schreiben, bild.content)
            if self.verzeichnis.finde(eintrag.id) is None:  # inzwischen gelöscht
                await self.hass.async_add_executor_job(pfad.unlink, True)
                return False
        except Exception as err:  # fremde Kamera-Integration, volle Festplatte …
            _LOGGER.warning("Kein Foto von %s: %s", kamera, err)
            return False
        return True

    # --- Benachrichtigungen ---------------------------------------------------------

    def notify_dienste(self) -> list[str]:
        return sorted(
            d
            for d in self.hass.services.async_services_for_domain("notify")
            if d.startswith("mobile_app_")
        )

    @property
    def alarm_moeglich(self) -> bool:
        """Den Alarm „ohne Zugang geöffnet“ gibt es mit Türkontakt und dazu dem Schloss oder
        georteten Bewohnern, die Alarmanlage meldet immer."""
        if self.verzeichnis.anlage.aktiv:
            return True
        if self.kontakt is None:
            return False
        geortet = any(z != "ohne_ortung" for z in self.anwesenheit().values())
        return self.schloss is not None or (self.verzeichnis.einstellungen.alarm_leer and geortet)

    def alarm_ohne_empfaenger(self) -> bool:
        """Der Alarm käme bei niemandem an: kein Handy gewählt oder keines davon da."""
        gewaehlt = self.verzeichnis.einstellungen.benachrichtigen
        return self.alarm_moeglich and not set(gewaehlt) & set(self.notify_dienste())

    @callback
    def _empfaenger_pruefen(self, _hass: HomeAssistant | None = None) -> None:
        if not self.hass.is_running:
            return
        if self.alarm_ohne_empfaenger():
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                ISSUE_KEIN_EMPFAENGER,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_KEIN_EMPFAENGER,
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_KEIN_EMPFAENGER)

    @callback
    def einstellungen_geaendert(self) -> None:
        self._empfaenger_pruefen()
        self._vorlauf_pruefen()
        self.geaendert()

    def _text(self, eintrag: g.Ereignis) -> tuple[str, str]:
        uhr = datetime.fromisoformat(eintrag.zeit).strftime("%H:%M")
        person = self.verzeichnis.personen.get(eintrag.person_id or "")
        name = person.name if person else eintrag.wer or f"Finger {eintrag.finger_id}"
        wie = "aufgeschlossen" if eintrag.aktion == g.ENTRIEGELT else "geöffnet"
        return {
            g.KLINGEL: ("Es klingelt", f"An der Haustür · {uhr}"),
            g.UNBEKANNT: ("Unbekannter Finger", f"An der Haustür · {uhr}"),
            g.SPERRE: ("Fingerabdruck gesperrt", "Zu viele Fehlversuche an der Haustür"),
            g.ABGELEHNT: (f"{name} wurde nicht eingelassen", "Fingerabdruck ist gesperrt oder aus"),
            g.ZUGANG: (
                f"{name} ist da",
                f"Haustür {wie} · {uhr}",
            ),
            g.SCHLOSS: self._schloss_text(eintrag, uhr, name),
            g.TUER: self._tuer_text(eintrag, uhr),
            g.POST: ("Post ist da", f"Briefkasten · {uhr}"),
            g.ANLAGE: self._anlage_text(eintrag, uhr),
            g.AUTO: (
                (f"Test: Jetzt würde ich für {name} aufmachen", f"Auto-Unlock · {uhr}")
                if eintrag.testbetrieb
                else (
                    "Auto-Unlock hat nicht geöffnet",
                    f"{name} ist da, aber das Schloss hat nicht reagiert · {uhr}",
                )
            ),
        }[eintrag.art]

    @staticmethod
    def _anlage_text(eintrag: g.Ereignis, uhr: str) -> tuple[str, str]:
        if eintrag.testbetrieb:
            return {
                a.AN_ALARM: (
                    "Test: Alarm, Bewegung im Haus",
                    f"{eintrag.ort} · {uhr}. Testbetrieb, Licht und Ton bleiben aus.",
                ),
                a.AN_BEWEGUNG: (
                    "Test: Bewegung im Haus",
                    f"{eintrag.ort} · {uhr}. Bei einer weiteren Bewegung käme der Alarm.",
                ),
                a.AN_SCHARF: (
                    "Test: Alarmanlage scharf, aber nicht vollständig",
                    f"{eintrag.ort} · {uhr}",
                ),
                a.AN_AUSFALL: (
                    "Test: Alarmanlage überwacht nicht alles",
                    f"{eintrag.ort} · {uhr}",
                ),
            }.get(eintrag.aktion or "", ("Test: Alarmanlage", uhr))
        return {
            a.AN_ALARM: ("Alarm: Bewegung im Haus!", f"{eintrag.ort} · {uhr}"),
            a.AN_BEWEGUNG: (
                "Bewegung im Haus",
                f"{eintrag.ort} · {uhr}. Bei einer weiteren Bewegung wird der Alarm laut.",
            ),
            a.AN_SCHARF: ("Alarmanlage scharf, aber nicht vollständig", f"{eintrag.ort} · {uhr}"),
            a.AN_AUSFALL: ("Alarmanlage überwacht nicht alles", f"{eintrag.ort} · {uhr}"),
            a.AN_UNSCHARF: ("Alarmanlage unscharf", uhr),
        }.get(eintrag.aktion or "", ("Alarmanlage", uhr))

    def _tuer_text(self, eintrag: g.Ereignis, uhr: str) -> tuple[str, str]:
        if eintrag.testbetrieb:
            return (
                "Test: Alarm, Haustür ohne Zugang geöffnet",
                f"{uhr}. Testbetrieb, Licht und Ton bleiben aus.",
            )
        if eintrag.bewertung == g.TUER_EINBRUCH:
            warum = {
                g.GRUND_LEER: "Es ist niemand zu Hause",
                g.GRUND_SCHARF: "Die Alarmanlage ist scharf",
            }.get(eintrag.grund or "", "Das Schloss war verriegelt")
            return "Haustür geöffnet – ohne Zugang!", f"{warum} · {uhr}"
        if eintrag.bewertung == g.TUER_OHNE:
            return "Haustür geöffnet", f"Ohne Finger oder Schloss davor · {uhr}"
        bezug = self.verzeichnis.finde(eintrag.bezug or "")
        wer = None
        if bezug is not None:
            person = self.verzeichnis.personen.get(bezug.person_id or "")
            wer = person.name if person else bezug.wer
        return "Haustür geöffnet", f"{wer} ist rein · {uhr}" if wer else f"Nach Zugang · {uhr}"

    @staticmethod
    def _schloss_text(eintrag: g.Ereignis, uhr: str, name: str) -> tuple[str, str]:
        titel = {
            g.ENTRIEGELT: "Haustür entriegelt",
            g.GEOEFFNET: "Haustür geöffnet",
            g.VERRIEGELT: "Haustür verriegelt",
            g.BLOCKIERT: "Schloss blockiert",
            g.GESCHEITERT: "Nuki hat nicht reagiert",
        }.get(eintrag.aktion or "", "Schloss")
        if eintrag.quelle == g.QUELLE_FINGER:
            return titel, f"Finger von {name} · {uhr}" if eintrag.person_id else f"{name} · {uhr}"
        if eintrag.quelle == g.QUELLE_AUTO:
            return titel, f"Auto-Unlock für {eintrag.wer} · {uhr}"
        if eintrag.quelle == g.QUELLE_HA:
            return titel, f"Von {eintrag.wer or 'Home Assistant'} · {uhr}"
        return titel, f"{eintrag.wer or 'Am Schloss'} · {uhr}"

    async def _benachrichtigen(
        self, eintrag: g.Ereignis, foto: int | None = None, *, nachtrag: bool = False
    ) -> None:
        """`foto`: Nummer des Vorschaubilds, sonst das erste Foto des Ereignisses.
        `nachtrag`: ersetzt dieselbe Nachricht ohne Ton, jetzt mit Bild."""
        einst = self.verzeichnis.einstellungen
        alarm = (eintrag.art == g.TUER and eintrag.bewertung == g.TUER_EINBRUCH) or (
            eintrag.art == g.ANLAGE and eintrag.aktion == a.AN_ALARM
        )
        # Anlage: die erste Bewegung, und wenn sie beim Scharfschalten nicht alles überwacht
        hinweis = eintrag.art == g.ANLAGE and (
            eintrag.aktion in (a.AN_BEWEGUNG, a.AN_AUSFALL)
            or (eintrag.aktion == a.AN_SCHARF and eintrag.ort is not None)
        )
        if eintrag.art == g.POST:
            gewaehlt = einst.post_melden
        elif eintrag.art == g.ANLAGE:
            gewaehlt = hinweis
        elif eintrag.art == g.AUTO:
            gewaehlt = True
        else:
            gewaehlt = eintrag.art in einst.benachrichtigen_bei
        if not (gewaehlt or alarm):
            return
        if eintrag.art == g.SCHLOSS and eintrag.aktion == g.VERRIEGELT:
            return  # Verriegeln ist der Normalfall, dazu keine Nachricht
        titel, text = self._text(eintrag)
        # Klingeln öffnet das Live-Bild (ohne Kamera die Klingel-Ansicht), alles andere das
        # Protokoll. Ist das Klingeln schon länger her, zeigt das Panel statt live die Fotos.
        ansicht = "protokoll"
        if eintrag.art == g.KLINGEL:
            ansicht = "live" if self.kamera or self.sprechkamera else "klingel"
        link = f"/{PANEL_URL}?ansicht={ansicht}"
        if eintrag.art != g.ANLAGE:  # dort steht oben, womit man unscharf schaltet
            link += f"&ereignis={eintrag.id}"
        if ansicht == "live":
            # Damit das Panel das Alter kennt, ohne erst das Protokoll laden zu müssen
            link += f"&zeit={int(datetime.fromisoformat(eintrag.zeit).timestamp())}"
        daten: dict[str, Any] = {
            "url": link,
            "clickAction": link,
            "group": DOMAIN,
            "tag": f"{DOMAIN}-{eintrag.id}",
        }
        if foto is None and eintrag.bild:
            foto = 0
        if foto is not None:
            # Endung und Typ nennen: Daran erkennt das iPhone, dass es eine Vorschau zeigen kann
            bild = f"{BILD_URL}/{eintrag.id}{f'_{foto}' if foto else ''}.jpg"
            daten["image"] = bild
            daten["attachment"] = {"url": bild, "content-type": "jpeg"}
        elif eintrag.art == g.KLINGEL and self.kamera:
            daten["entity_id"] = self.kamera  # Foto kam zu spät: Die App holt das Bild selbst
        if eintrag.art in (g.KLINGEL, g.AUTO) or hinweis or eintrag.testbetrieb:
            # iPhone: „zeitkritisch“ kommt auch durch viele Fokus-Einstellungen
            daten["push"] = {"interruption-level": "time-sensitive"}
            daten["ttl"] = 0
            daten["priority"] = "high"
        if (alarm and not eintrag.testbetrieb) or (eintrag.art == g.KLINGEL and einst.klingel_laut):
            # iPhone: kritische Mitteilung (auch im Fokus/stumm), Android: Alarmkanal
            daten["push"] = {"sound": {"name": "default", "critical": 1, "volume": 1.0}}
            daten["ttl"] = 0
            daten["priority"] = "high"
            daten["channel"] = "alarm_stream"
        if nachtrag:
            daten["push"] = {"interruption-level": "time-sensitive", "sound": "none"}
            daten["alert_once"] = True  # Android
        if ansicht == "live":
            # Ein Tipp aufs Bild der gedrückt gehaltenen Mitteilung führt nirgends hin
            daten["actions"] = [
                {"action": "URI", "title": "Live ansehen und sprechen", "uri": link}
            ]
        ohne_knopf = dict(daten)
        if eintrag.art == g.KLINGEL and self.esp and "tueroeffner" in self.esp.entitaeten:
            daten["actions"] = [
                *daten.get("actions", []),
                {
                    "action": f"{AKTION_OEFFNEN}{eintrag.id}",
                    "title": "Tür öffnen",
                    "authenticationRequired": True,
                },
            ]
        verfuegbar = self.notify_dienste()
        if alarm and self.alarm_ohne_empfaenger():
            _LOGGER.warning("%s Aber kein gewähltes Handy ist erreichbar", titel)

        async def senden(dienst: str) -> None:
            try:
                await self.hass.services.async_call(
                    "notify",
                    dienst,
                    {
                        "title": titel,
                        "message": text,
                        "data": daten if await self._handy_darf_oeffnen(dienst) else ohne_knopf,
                    },
                    blocking=True,
                )
            except Exception as err:  # ein Handy darf die anderen nicht mitreißen
                _LOGGER.warning("Benachrichtigung über %s fehlgeschlagen: %s", dienst, err)

        # Gleichzeitig: Antwortet der Push-Dienst für ein Handy nicht, warten die anderen nicht mit
        await asyncio.gather(*(senden(d) for d in einst.benachrichtigen if d in verfuegbar))

    async def _bei_aktion(self, event: Event) -> None:
        """Knopf „Tür öffnen“ in der Benachrichtigung."""
        aktion = str(event.data.get("action", ""))
        if not aktion.startswith(AKTION_OEFFNEN):
            return
        eintrag = self.verzeichnis.finde(aktion.removeprefix(AKTION_OEFFNEN))
        alt = eintrag is None or (
            dt_util.now() - datetime.fromisoformat(eintrag.zeit) > OEFFNEN_GUELTIG
        )
        if alt:
            _LOGGER.info("Öffnen aus alter Benachrichtigung ignoriert")
            return
        try:
            await self.oeffnen(event.context)
        except HomeAssistantError as err:
            _LOGGER.warning("Öffnen aus der Benachrichtigung nicht möglich: %s", err)

    # --- Öffnen über Home Assistant -------------------------------------------------

    async def darf_oeffnen(self, benutzer_id: str | None) -> bool:
        """Darf dieser HA-Benutzer die Tür über Portier öffnen oder entriegeln?"""
        einst = self.verzeichnis.einstellungen
        if einst.oeffnen_nur is None:
            return True
        user = await self.hass.auth.async_get_user(benutzer_id) if benutzer_id else None
        return user is not None and user.is_active and einst.darf_oeffnen(user.id, user.is_admin)

    async def _oeffnen_pruefen(self, context: Context | None) -> None:
        if not await self.darf_oeffnen(context.user_id if context else None):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="nicht_erlaubt")

    async def _handy_darf_oeffnen(self, dienst: str) -> bool:
        """Gehört das Handy jemandem, der öffnen darf? Ein unbekanntes Handy bekommt den Knopf;
        geprüft wird beim Drücken ohnehin."""
        for eintrag in self.hass.config_entries.async_entries("mobile_app"):
            name = eintrag.data.get("device_name")
            if name and dienst == f"mobile_app_{slugify(name)}":
                return await self.darf_oeffnen(eintrag.data.get("user_id"))
        return True

    async def benutzer(self) -> list[dict[str, Any]]:
        """HA-Benutzer für die Auswahl im Panel."""
        return sorted(
            (
                {"id": u.id, "name": u.name or "Ohne Namen", "admin": u.is_admin}
                for u in await self.hass.auth.async_get_users()
                if u.is_active and not u.system_generated
            ),
            key=lambda u: str(u["name"]).casefold(),
        )

    @callback
    def _bei_summer(self, event: Event[EventStateChangedData]) -> None:
        """Summer an: kam kein Finger dazu, wurde über HA geöffnet (App, Panel, Dashboard)."""
        neu, alt = event.data["new_state"], event.data["old_state"]
        if neu is None or alt is None or neu.state != "on" or alt.state != "off":
            return
        self._summer_von = neu.context.user_id or self._summer_von
        if self._summer_pruefung:
            return  # mehrmals gedrückt: Die Prüfung nicht aufschieben, darauf wartet der Alarm
        seit = dt_util.utcnow() - timedelta(seconds=SUMMER_PRUEFEN + 5)

        async def pruefen(_jetzt: Any) -> None:
            self._summer_pruefung = None
            user_id, self._summer_von = self._summer_von, None
            if self.verzeichnis.zugang_per_finger_seit(seit):
                return
            wer = None
            if user_id and (user := await self.hass.auth.async_get_user(user_id)):
                wer = user.name
            self.ereignis_eintragen(g.ZUGANG, quelle="ha", wer=wer)

        self._summer_pruefung = async_call_later(self.hass, SUMMER_PRUEFEN, pruefen)

    # --- Türschloss -----------------------------------------------------------------

    async def _bei_schloss(self, event: Event[EventStateChangedData]) -> None:
        neu = event.data["new_state"]
        if neu is None:
            return
        # Erst den Zustand einordnen (Reihenfolge der Änderungen), dann den Namen suchen
        user_id = neu.context.user_id
        aenderung = self.schloss_verfolger.zustand(
            neu.state, dt_util.utcnow(), user_id, neu.attributes.get("changed_by")
        )
        if aenderung is None or aenderung.quelle == g.QUELLE_FINGER:
            return  # den Finger hat schon der ESP gemeldet
        if aenderung.quelle == g.QUELLE_HA and aenderung.wer == user_id and user_id:
            user = await self.hass.auth.async_get_user(user_id)
            aenderung.wer = user.name if user else None
        self.ereignis_eintragen(
            g.SCHLOSS, quelle=aenderung.quelle, wer=aenderung.wer, aktion=aenderung.aktion
        )

    def schloss_kann_oeffnen(self) -> bool:
        if self.demo_schloss:
            return True
        zustand = self.hass.states.get(self.schloss) if self.schloss else None
        return bool(zustand and int(zustand.attributes.get("supported_features", 0)) & LOCK_OPEN)

    async def schloss_befehl(self, befehl: str, context: Context | None = None) -> None:
        """Verriegeln, entriegeln oder die Falle ziehen; im Protokoll mit dem Benutzer."""
        if befehl != "verriegeln":
            await self._oeffnen_pruefen(context)
        wer = None
        if context and context.user_id:
            user = await self.hass.auth.async_get_user(context.user_id)
            wer = user.name if user else None
        await self.schloss_ausfuehren(befehl, wer, g.QUELLE_HA, context)

    async def schloss_ausfuehren(
        self, befehl: str, wer: str | None, quelle: str, context: Context | None = None
    ) -> None:
        """Ohne Prüfung, wer darf: für `schloss_befehl` und Auto-Unlock."""
        dienst, aktion = SCHLOSS_BEFEHLE[befehl]
        if self.demo_schloss:
            self.schloss_verfolger.befohlen(aktion, wer or "Demo", dt_util.utcnow(), quelle)
            self.demo_schloss = DEMO_ZUSTAND[befehl]
            if aenderung := self.schloss_verfolger.zustand(self.demo_schloss, dt_util.utcnow()):
                self.ereignis_eintragen(
                    g.SCHLOSS, quelle=aenderung.quelle, wer=aenderung.wer, aktion=aenderung.aktion
                )
            if befehl == "oeffnen":
                self.demo_schloss = "unlocked"
                self.schloss_verfolger.zustand(self.demo_schloss, dt_util.utcnow())
            self.geaendert()
            return
        if not self.schloss:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="kein_schloss")
        if befehl == "oeffnen" and not self.schloss_kann_oeffnen():
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="schloss_ohne_oeffnen"
            )
        self.schloss_verfolger.befohlen(aktion, wer, dt_util.utcnow(), quelle)
        try:
            await self.hass.services.async_call(
                "lock", dienst, {"entity_id": self.schloss}, blocking=True, context=context
            )
        except HomeAssistantError:
            self.schloss_verfolger.befehl = None
            raise

    # --- Anlernen -------------------------------------------------------------------

    async def anlernen_starten(self, person_id: str, finger: str) -> Anlernen:
        person = self.verzeichnis.personen.get(person_id)
        if person is None:
            raise g.VerzeichnisFehler("person_unbekannt")
        if finger not in g.FINGER:
            raise g.VerzeichnisFehler("finger_unbekannt")
        if finger in person.finger:
            raise g.VerzeichnisFehler("finger_belegt")
        finger_id = self.verzeichnis.naechste_freie_id(self.kapazitaet)
        await self.esp_aktion("enroll", {"finger_id": finger_id, "num_scans": ANLERN_SCANS})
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
            await self.esp_aktion("cancel_enroll")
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
            # Sonst lernte der Sensor später noch jemanden an, von dem Portier nichts weiß
            self.config_entry.async_create_task(
                self.hass, self._anlernen_stoppen(), f"{DOMAIN} Anlernen stoppen"
            )

    async def _anlernen_stoppen(self) -> None:
        try:
            await self.esp_aktion("cancel_enroll")
        except HomeAssistantError as err:
            _LOGGER.warning("Anlernen am ESP nicht abgebrochen: %s", err)

    @callback
    def _anlernen_fertig(self) -> None:
        assert self.anlernen is not None
        try:
            self.verzeichnis.finger_zuordnen(
                self.anlernen.finger_id, self.anlernen.person_id, self.anlernen.finger
            )
        except g.VerzeichnisFehler:
            # Person inzwischen gelöscht: Der Finger öffnet trotzdem, also als „ohne Namen“ zeigen
            self.verzeichnis.gesehen.add(self.anlernen.finger_id)
            self.anlernen.status = "fehler"
        else:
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

    async def _aus_dem_sensor(self, finger_id: int) -> None:
        """Finger im Sensor löschen und prüfen, dass er weg ist. Der ESP meldet keinen Fehler;
        ohne Prüfung öffnete der Finger weiter, und Portier zeigte ihn nicht mehr."""
        if self.demo:
            return
        vorher = self._loeschen_offen.get(finger_id, self._zahl("anzahl"))
        await self.esp_aktion("delete", {"finger_id": finger_id})
        if not vorher:
            return  # meldet keine Anzahl oder ist schon leer
        # Merken: Kommt die Bestätigung zu spät, zählt sie beim nächsten Versuch
        self._loeschen_offen[finger_id] = vorher
        frist = self.hass.loop.time() + LOESCHEN_WARTEN
        while (anzahl := self._zahl("anzahl")) is None or anzahl >= vorher:
            if self.hass.loop.time() >= frist:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="finger_nicht_geloescht"
                )
            await asyncio.sleep(0.1)
        self._loeschen_offen.clear()  # die Anzahl gilt jetzt für alle neu

    async def finger_loeschen(self, finger_id: int) -> None:
        await self._aus_dem_sensor(finger_id)
        self.verzeichnis.finger_entfernen(finger_id)
        self.geaendert()

    async def person_loeschen(self, person_id: str) -> None:
        person = self.verzeichnis.personen.get(person_id)
        if person is None:
            raise g.VerzeichnisFehler("person_unbekannt")
        for finger_id in sorted(person.finger.values()):
            await self.finger_loeschen(finger_id)
        await self.auto.alle_loeschen(person)
        self.verzeichnis.person_loeschen(person_id)
        self.geaendert()

    async def ereignis_loeschen(self, ereignis_id: str) -> None:
        eintrag = self.verzeichnis.ereignis_loeschen(ereignis_id)
        await self._bilder_loeschen([eintrag])
        self.geaendert()

    async def _bilder_loeschen(self, eintraege: list[g.Ereignis]) -> None:
        pfade = [
            pfad for e in eintraege if e.bild or e.art == g.KLINGEL for pfad in self.bildpfade(e)
        ]
        for e in eintraege:
            e.bild = False
            e.bilder = 0

        def loeschen() -> None:
            for pfad in pfade:
                pfad.unlink(missing_ok=True)

        if pfade:
            await self.hass.async_add_executor_job(loeschen)

    @property
    def leise_moeglich(self) -> bool:
        return self.demo or (self.esp is not None and "oeffnen" in self.esp.aktionen)

    async def oeffnen(self, context: Context | None = None, *, leise: bool = False) -> None:
        """Summer an. Normal mit der Haltedauer am ESP („Summer Dauer“), leise kurz über die
        ESPHome-Aktion „oeffnen“ mit eigener Dauer."""
        await self._oeffnen_pruefen(context)
        if self.demo:
            return
        assert self.esp is not None
        tuer = self.esp.entitaeten.get("tueroeffner")
        if tuer is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="kein_tueroeffner")
        if leise:
            if "oeffnen" not in self.esp.aktionen:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="esp_aktion_fehlt",
                    translation_placeholders={"aktion": "oeffnen"},
                )
            await self.hass.services.async_call(
                "esphome",
                self.esp.aktionen["oeffnen"],
                {"dauer_ms": self.verzeichnis.einstellungen.leise_ms},
                blocking=True,
                context=context,
            )
            return
        await self.hass.services.async_call(
            "switch", "turn_on", {"entity_id": tuer}, blocking=True, context=context
        )

    async def _aufraeumen(self, _jetzt: Any = None) -> None:
        """Alte Fotos löschen und abgelaufene Gäste aus dem Sensor nehmen."""
        jetzt = dt_util.now()
        self._empfaenger_pruefen()
        abgelaufen = self.verzeichnis.abgelaufene(jetzt.date())
        for person in abgelaufen:
            for finger_id in sorted(person.finger.values()):
                try:
                    await self._aus_dem_sensor(finger_id)
                except HomeAssistantError as err:
                    _LOGGER.warning("Finger %s nicht gelöscht: %s", finger_id, err)
                    continue
                self.verzeichnis.finger_entfernen(finger_id)
            try:
                await self.auto.alle_loeschen(person)
            except HomeAssistantError as err:
                _LOGGER.warning("Geräte für Auto-Unlock nicht gelöscht: %s", err)
        alt = self.verzeichnis.aufraeumen(jetzt)
        if alt or abgelaufen:
            self.geaendert()
        await self._bilder_loeschen(alt)

    # --- Für Panel und Diagnose -----------------------------------------------------

    def _schloss_stand(self) -> dict[str, Any] | None:
        if not self.schloss and not self.demo_schloss:
            return None
        return {
            "entitaet": self.schloss,
            "tuer": self.schloss_zubehoer.get("tuer"),
            "batterie": self.schloss_zubehoer.get("batterie"),
            "bewegung": self.bewegung,
            "kann_oeffnen": self.schloss_kann_oeffnen(),
            "demo_zustand": self.demo_schloss,
        }

    def _eintraege(self, ereignisse: list[g.Ereignis]) -> list[dict[str, Any]]:
        namen = {p.id: p.name for p in self.verzeichnis.personen.values()}
        return [{**asdict(e), "person": namen.get(e.person_id or "")} for e in ereignisse]

    def liste(self, filter_: str, tage: int) -> dict[str, Any]:
        """Einträge der neuesten Tage für Protokoll und Klingel."""
        eintraege, bezuege, weitere = self.verzeichnis.auszug(filter_, tage, dt_util.now())
        return {
            "eintraege": self._eintraege(eintraege),
            "bezuege": self._eintraege(bezuege),
            "weitere": weitere,
        }

    def letzte_eintraege(self, anzahl: int) -> list[dict[str, Any]]:
        return self._eintraege(self.verzeichnis.ereignisse[:anzahl])

    def umfeld(self, ereignis_id: str) -> list[dict[str, Any]]:
        return self._eintraege(self.verzeichnis.umfeld(ereignis_id))

    def stand(self) -> dict[str, Any]:
        v = self.verzeichnis
        jetzt = dt_util.now()
        return {
            "demo": self.demo,
            "geraet": self.esp.name if self.esp else None,
            "entitaeten": self.esp.entitaeten if self.esp else {},
            "kamera": self.kamera,
            "sprechkamera": self.sprechkamera,
            "schloss": self._schloss_stand(),
            "tuerkontakt": self.kontakt,
            "briefkasten": self.briefkasten,
            "notify_dienste": self.notify_dienste(),
            "kapazitaet": self.kapazitaet,
            "finger": list(g.FINGER),
            "personen": [
                {**asdict(p), "abgelaufen": p.abgelaufen(jetzt.date())}
                for p in sorted(v.personen.values(), key=lambda p: p.name.casefold())
            ],
            "ohne_namen": v.ohne_namen(),
            "ereignisse": self._eintraege(v.aktuelle(jetzt)),
            "klingel": v.klingel_zahlen(jetzt),
            "fehlversuche": v.fehlversuche(jetzt),
            "einstellungen": asdict(v.einstellungen),
            "anlage": self.anlage.stand(),
            "nuki": self.nuki.stand(),
            "auto": self.auto.stand(),
            "anlernen": asdict(self.anlernen) if self.anlernen else None,
            "leise_moeglich": self.leise_moeglich,
            "alarm_moeglich": self.alarm_moeglich,
            "anwesenheit": self.anwesenheit(),
            "alarm_ohne_empfaenger": self.alarm_ohne_empfaenger(),
        }


def _echtes_ereignis(neu: Any, alt: Any) -> bool:
    """Ein Event-Zustand ändert sich auch beim Start und wenn der ESP neu verbindet; das
    zählt nicht."""
    if neu is None or alt is None or neu.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return False
    return bool(alt.state not in (STATE_UNAVAILABLE, neu.state))
