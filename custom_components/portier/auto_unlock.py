"""Auto-Unlock an Home Assistant: Ortung, Signale vom ESP, Koppeln, Öffnen und Testmodus.

Die Schlüssel der Geräte liegen nur auf dem ESP. Portier kennt je Person die Nummer des Platzes.
"""

from __future__ import annotations

from collections import deque
from dataclasses import asdict
from datetime import datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_HOME, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.util import dt as dt_util

from . import geraet as g
from .const import DOMAIN, SIGNAL_AKTUALISIERT
from .geraet import autounlock as u

if TYPE_CHECKING:
    from .coordinator import PortierCoordinator

_LOGGER = logging.getLogger(__name__)

TAKT = timedelta(seconds=30)  # für Fristen; Ankunft und Signal wirken sofort
MERKEN = 20  # so viele Entscheidungen für Panel und Diagnose
ROLLEN = ("handy_signal", "handy_gekoppelt", "handy_kopplung")
# Meldung des ESP -> Stand der Kopplung im Panel
KOPPLUNG = {
    "gekoppelt": "fertig",
    "abgelaufen": "abgelaufen",
    "doppelt": "doppelt",
    "fehler": "fehler",
}


class AutoUnlock:
    """Hält die Lage aller Personen mit Gerät und öffnet, wenn jemand heimkommt."""

    def __init__(self, hass: HomeAssistant, portier: PortierCoordinator) -> None:
        self.hass = hass
        self.portier = portier
        self.waechter = u.Waechter()
        self.kopplung: dict[str, Any] | None = None  # person_id, geraet, platz, status
        self.letzte: deque[u.Entscheidung] = deque(maxlen=MERKEN)

    @property
    def daten(self) -> u.AutoDaten:
        return self.portier.verzeichnis.auto

    def _zustand(self, rolle: str) -> str | None:
        entitaet = self.portier.esp.entitaeten.get(rolle) if self.portier.esp else None
        zustand = self.hass.states.get(entitaet) if entitaet else None
        return zustand.state if zustand else None

    @property
    def moeglich(self) -> bool:
        """Hat der ESP die Datei mit der Erkennung der Handys?"""
        esp = self.portier.esp
        return self.portier.demo or (
            esp is not None and "handy_koppeln" in esp.aktionen and "handy_signal" in esp.entitaeten
        )

    @callback
    def starten(self) -> list[CALLBACK_TYPE]:
        esp = self.portier.esp
        if esp is None or not self.moeglich:
            return []
        self._orte_lesen()
        self._signale_lesen()
        melder = [async_track_time_interval(self.hass, self._takt, TAKT)]
        for rolle, hoerer in (
            ("handy_signal", self._bei_signal),
            ("handy_kopplung", self._bei_kopplung),
        ):
            if rolle in esp.entitaeten:
                melder.append(
                    async_track_state_change_event(self.hass, esp.entitaeten[rolle], hoerer)
                )
        return melder

    # --- Ortung und Signal ----------------------------------------------------------

    def bewohner(self, person: g.Person) -> State | None:
        """Die Person in Home Assistant: die gewählte, sonst die mit demselben Namen."""
        if person.ha_person:
            return self.hass.states.get(person.ha_person)
        name = person.name.casefold()
        gleich = [z for z in self.hass.states.async_all("person") if z.name.casefold() == name]
        return gleich[0] if len(gleich) == 1 else None

    def _personen(self) -> list[g.Person]:
        heute = dt_util.now().date()
        return [
            p
            for p in self.portier.verzeichnis.personen.values()
            if p.geraete and not p.abgelaufen(heute)
        ]

    @callback
    def _orte_lesen(self) -> None:
        for person in self._personen():
            zustand = self.bewohner(person)
            zu_hause = (
                None
                if zustand is None or zustand.state in (STATE_UNKNOWN, STATE_UNAVAILABLE)
                else zustand.state == STATE_HOME
            )
            self.waechter.ort(person.id, zu_hause, dt_util.utcnow())

    @callback
    def _signale_lesen(self) -> None:
        gelesen = u.signale(self._zustand("handy_signal"))
        for person in self._personen():
            werte = [s for p in person.geraete.values() if (s := (gelesen or {}).get(p))]
            self.waechter.gesehen(
                person.id, max(werte, default=None), gelesen is not None, dt_util.utcnow()
            )

    @callback
    def anwesenheit_geaendert(self) -> None:
        self._orte_lesen()
        self._pruefen()

    @callback
    def _bei_signal(self, _event: Event[EventStateChangedData]) -> None:
        self._signale_lesen()
        self._pruefen()

    @callback
    def _takt(self, _jetzt: datetime) -> None:
        self._pruefen()

    @callback
    def eintrag(self, eintrag: g.Ereignis) -> None:
        """Jedes Öffnen auf anderem Weg erledigt die laufende Heimkehr.

        Ausnahme im Testmodus: Da macht meist noch das Auto-Unlock der Nuki-App auf, und die
        Nachricht „jetzt würde ich aufmachen“ soll trotzdem kommen.
        """
        if self.daten.testmodus and eintrag.quelle == g.QUELLE_SCHLOSS:
            return
        if eintrag.art in (g.ZUGANG, g.TUER) or (
            eintrag.art == g.SCHLOSS and eintrag.aktion in g.OEFFNENDE_AKTIONEN
        ):
            self.waechter.geoeffnet(eintrag.person_id, dt_util.utcnow())

    @callback
    def neu_lesen(self, person: g.Person) -> None:
        """Gerät oder Ortung dieser Person ist neu."""
        self.waechter.vergessen(person.id)
        self._orte_lesen()
        self._signale_lesen()

    # --- Entscheiden und öffnen -----------------------------------------------------

    def _schon_offen(self) -> bool:
        kontakt = self.hass.states.get(self.portier.kontakt) if self.portier.kontakt else None
        if kontakt is not None and kontakt.state == "on":
            return True
        schloss = self.hass.states.get(self.portier.schloss) if self.portier.schloss else None
        return (
            self.daten.aktion == u.AUFSCHLIESSEN
            and not self.daten.testmodus
            and schloss is not None
            and schloss.state in ("unlocked", "open")
        )

    @callback
    def _pruefen(self) -> None:
        if not self.daten.aktiv:
            return
        personen = {p.id: p for p in self._personen()}
        for e in self.waechter.pruefen(personen, self.daten, self._schon_offen(), dt_util.utcnow()):
            self.letzte.appendleft(e)
            if e.ergebnis == u.AUFMACHEN:
                self._aufmachen(personen[e.person_id])
            async_dispatcher_send(self.hass, SIGNAL_AKTUALISIERT)

    @callback
    def _aufmachen(self, person: g.Person) -> None:
        if self.daten.testmodus:
            self.portier.ereignis_eintragen(g.AUTO, person_id=person.id)
            return
        self.portier.config_entry.async_create_task(
            self.hass, self._oeffnen(person), f"{DOMAIN} Auto-Unlock"
        )

    async def _oeffnen(self, person: g.Person) -> None:
        befehl = "oeffnen" if self.daten.aktion == u.OEFFNEN else "entriegeln"
        try:
            await self.portier.schloss_ausfuehren(befehl, person.name, g.QUELLE_AUTO)
        except HomeAssistantError as err:
            _LOGGER.warning("Auto-Unlock: Das Schloss hat nicht geöffnet: %s", err)
            self.portier.ereignis_eintragen(g.AUTO, person_id=person.id, aktion=g.GESCHEITERT)

    @callback
    def einstellen(self, werte: dict[str, Any]) -> None:
        if (
            {**asdict(self.daten), **werte}["testmodus"] is False
            and not self.portier.schloss
            and not self.portier.demo
        ):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="kein_schloss")
        for name, wert in werte.items():
            setattr(self.daten, name, wert)

    # --- Koppeln --------------------------------------------------------------------

    def _belegt(self) -> set[int]:
        personen = self.portier.verzeichnis.personen.values()
        return {platz for p in personen for platz in p.geraete.values()}

    async def koppeln(self, person_id: str, geraet: str) -> None:
        """Der ESP zeigt sich 2 Minuten in den Bluetooth-Einstellungen von iPhone und Watch."""
        person = self.portier.verzeichnis.personen.get(person_id)
        if person is None:
            raise g.VerzeichnisFehler("person_unbekannt")
        if not self.moeglich:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="handys_fehlen")
        belegt = self._belegt()
        platz = person.geraete.get(geraet) or next(
            (p for p in range(1, u.PLAETZE + 1) if p not in belegt), None
        )
        if platz is None:
            raise g.VerzeichnisFehler("handys_voll")
        lauf = {"person_id": person_id, "geraet": geraet, "platz": platz, "status": "laeuft"}
        if self.portier.demo:
            self.kopplung = lauf
            self._fertig("fertig")
            return
        # Plätze, die niemandem mehr gehören, hielten sonst ihr Gerät fest
        for rest in (self._am_esp() or set()) - belegt:
            await self.portier.esp_aktion("handy_loeschen", {"platz": rest})
        self.kopplung = lauf
        try:
            await self.portier.esp_aktion("handy_koppeln", {"platz": platz})
        except HomeAssistantError:
            self.kopplung = None
            raise
        async_dispatcher_send(self.hass, SIGNAL_AKTUALISIERT)

    def _am_esp(self) -> set[int] | None:
        """Plätze, die auf dem ESP einen Schlüssel haben; None, wenn er nichts meldet."""
        text = self._zustand("handy_gekoppelt")
        if text is None or text in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return None
        return {int(t) for t in text.split() if t.isdigit()}

    async def abbrechen(self) -> None:
        lauf, self.kopplung = self.kopplung, None
        if lauf and lauf["status"] == "laeuft" and not self.portier.demo:
            await self.portier.esp_aktion("handy_koppeln", {"platz": 0})
        async_dispatcher_send(self.hass, SIGNAL_AKTUALISIERT)

    @callback
    def _bei_kopplung(self, event: Event[EventStateChangedData]) -> None:
        neu, lauf = event.data["new_state"], self.kopplung
        if neu is None or lauf is None or lauf["status"] != "laeuft":
            return
        wort, _, platz = neu.state.partition(" ")
        if wort in KOPPLUNG and platz == str(lauf["platz"]):
            self._fertig(KOPPLUNG[wort])

    @callback
    def _fertig(self, status: str) -> None:
        assert self.kopplung is not None
        self.kopplung["status"] = status
        person = self.portier.verzeichnis.personen.get(self.kopplung["person_id"])
        if status == "fertig" and person is not None:
            person.geraete[self.kopplung["geraet"]] = self.kopplung["platz"]
            self.neu_lesen(person)
        self.portier.geaendert()

    async def geraet_loeschen(self, person: g.Person, geraet: str) -> None:
        platz = person.geraete.get(geraet)
        if platz is None:
            return
        if not self.portier.demo:
            await self.portier.esp_aktion("handy_loeschen", {"platz": platz})
        del person.geraete[geraet]
        self.portier.geaendert()

    async def alle_loeschen(self, person: g.Person) -> None:
        for geraet in list(person.geraete):
            await self.geraet_loeschen(person, geraet)

    # --- Panel und Diagnose ---------------------------------------------------------

    def stand(self) -> dict[str, Any] | None:
        if not self.moeglich:
            return None
        am_esp = self._am_esp()
        personen = self.portier.verzeichnis.personen.values()
        return {
            **asdict(self.daten),
            "kopplung": self.kopplung,
            "bewohner": [
                {"entitaet": z.entity_id, "name": z.name, "ortung": _ortung(z)}
                for z in self.hass.states.async_all("person")
            ],
            "personen": {
                p.id: {
                    "bewohner": z.entity_id if (z := self.bewohner(p)) else None,
                    "ortung": z is not None and _ortung(z),
                    # Nach einem neuen ESP sind die Schlüssel weg, Portier kennt die Plätze noch
                    "fehlt": []
                    if am_esp is None
                    else [n for n, platz in p.geraete.items() if platz not in am_esp],
                }
                for p in personen
                if p.geraete
            },
            "letzte": [
                {
                    "zeit": e.zeit.isoformat(),
                    "person": p.name
                    if (p := self.portier.verzeichnis.personen.get(e.person_id))
                    else None,
                    "ergebnis": e.ergebnis,
                    "signal": e.signal,
                    "test": e.test,
                }
                for e in self.letzte
            ],
        }

    def diagnose(self) -> dict[str, Any]:
        stand = self.stand()
        if stand is not None:
            # Statt der Entitäten, in denen Namen stecken, nur ob es passt
            stand["bewohner"] = len(stand["bewohner"])
            for werte in stand["personen"].values():
                werte["bewohner"] = werte["bewohner"] is not None
        return {
            "moeglich": self.moeglich,
            "stand": stand,
            "gemeldet": {r: self._zustand(r) for r in ROLLEN},
        }


def _ortung(person: State) -> bool:
    return bool(person.attributes.get("device_trackers"))
