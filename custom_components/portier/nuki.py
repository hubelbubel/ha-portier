"""Nuki direkt am Tür-ESP: was jeder Finger auslöst, Koppeln und Arbeitsspeicher.

Welcher Finger was tut, ist auf dem ESP gespeichert, damit es ohne Home Assistant gilt. Portier
merkt sich nichts Eigenes, sondern liest, was der ESP im Text „Finger Aktionen“ meldet.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event

from . import geraet as g
from .const import CONF_LOCK, DOMAIN, SIGNAL_AKTUALISIERT

if TYPE_CHECKING:
    from .coordinator import PortierCoordinator

BESTAETIGUNG = 5.0  # Sekunden: so lange auf die Rückmeldung des ESP warten
SPEICHER = ("speicher_frei", "speicher_tief", "speicher_block", "neustartgrund", "laufzeit")


class EspNuki:
    """Das Nuki am ESP und die Aktionen der Finger."""

    def __init__(self, hass: HomeAssistant, portier: PortierCoordinator) -> None:
        self.hass = hass
        self.portier = portier
        self._aktionen: dict[int, str] = {}
        self._demo = {1: "nuki_oeffnen", 2: "nuki_abschliessen"}
        self._neu = asyncio.Event()

    def _entitaet(self, rolle: str) -> str | None:
        return self.portier.esp.entitaeten.get(rolle) if self.portier.esp else None

    def _zustand(self, rolle: str) -> str | None:
        entitaet = self._entitaet(rolle)
        zustand = self.hass.states.get(entitaet) if entitaet else None
        return zustand.state if zustand else None

    @callback
    def starten(self) -> list[CALLBACK_TYPE]:
        entitaet = self._entitaet("finger_aktionen")
        if entitaet is None:
            return []
        self._lesen()
        return [async_track_state_change_event(self.hass, entitaet, self._bei_aktionen)]

    @callback
    def _lesen(self) -> None:
        """Ist der ESP gerade weg, gilt weiter, was er zuletzt gemeldet hat."""
        gelesen = g.finger_aktionen(self._zustand("finger_aktionen"))
        if gelesen is not None:
            self._aktionen = gelesen

    @callback
    def _bei_aktionen(self, _event: Event[EventStateChangedData]) -> None:
        self._lesen()
        self._neu.set()
        async_dispatcher_send(self.hass, SIGNAL_AKTUALISIERT)

    @property
    def finger(self) -> dict[int, str]:
        """Finger-ID -> Aktion; wer fehlt, schaltet den Türsummer."""
        return self._demo if self.portier.demo else self._aktionen

    @property
    def moeglich(self) -> bool:
        """Hat der ESP die Datei mit Nuki und Aktionen je Finger?"""
        esp = self.portier.esp
        return self.portier.demo or (
            esp is not None
            and "finger_aktion" in esp.aktionen
            and "finger_aktionen" in esp.entitaeten
            and "nuki" in esp.entitaeten
        )

    def stand(self) -> dict[str, Any] | None:
        if not self.moeglich:
            return None
        nuki = self._entitaet("nuki")
        return {
            "finger": self.finger,
            "entitaet": nuki,
            "in_portier": self.portier.demo or self.portier.schloss == nuki,
        }

    def diagnose(self) -> dict[str, Any]:
        """Für die Diagnose-Datei: Kopplung, Aktionen und Arbeitsspeicher des ESP."""
        rollen = ("nuki", "nuki_gekoppelt", "nuki_verbunden", "nuki_koppeln", "nuki_batterie")
        return {
            "moeglich": self.moeglich,
            "stand": self.stand(),
            "gemeldet": self._zustand("finger_aktionen"),
            "zustand": {r: self._zustand(r) for r in (*rollen, "nuki_signal")},
            "esp": {r: self._zustand(r) for r in SPEICHER},
        }

    def _fehler(self, schluessel: str) -> HomeAssistantError:
        return HomeAssistantError(translation_domain=DOMAIN, translation_key=schluessel)

    async def finger_setzen(self, finger_id: int, aktion: str) -> None:
        """Aktion eines Fingers auf dem ESP speichern und warten, bis er sie bestätigt."""
        if self.portier.demo:
            self._demo[finger_id] = aktion
            self.portier.geaendert()
            return
        if not self.moeglich:
            raise self._fehler("nuki_fehlt")
        daten = {"finger_id": finger_id, "aktion": g.FINGER_AKTIONEN.index(aktion)}
        self._neu.clear()
        await self.portier.esp_aktion("finger_aktion", daten)
        try:
            async with asyncio.timeout(BESTAETIGUNG):
                while self._aktionen.get(finger_id, g.SUMMER) != aktion:
                    await self._neu.wait()
                    self._neu.clear()
        except TimeoutError as err:
            raise self._fehler("finger_aktion_unbestaetigt") from err

    async def koppeln(self, an: bool) -> None:
        """Kopplung am ESP starten oder abbrechen; er hört nach 5 Minuten selbst auf."""
        await self._dienst("switch", "turn_on" if an else "turn_off", "nuki_koppeln")

    async def entkoppeln(self) -> None:
        await self._dienst("button", "press", "nuki_entkoppeln")

    async def _dienst(self, domain: str, dienst: str, rolle: str) -> None:
        entitaet = self._entitaet(rolle)
        if entitaet is None:
            raise self._fehler("nuki_fehlt")
        await self.hass.services.async_call(domain, dienst, {"entity_id": entitaet}, blocking=True)

    @callback
    def verwenden(self) -> None:
        """Das Schloss am ESP als Türschloss von Portier eintragen und neu laden."""
        nuki = self._entitaet("nuki")
        if nuki is None:
            raise self._fehler("nuki_fehlt")
        entry = self.portier.config_entry
        self.hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_LOCK: nuki})
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
