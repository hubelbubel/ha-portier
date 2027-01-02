"""Bilder von kurz vor dem Öffnen: ein kleiner Ringspeicher, nur solange niemand zu Hause ist.

Die Bilder liegen nur im Arbeitsspeicher und verfallen nach wenigen Sekunden. Gespeichert werden
sie erst, wenn die Tür einen Alarm auslöst.
"""

from __future__ import annotations

import asyncio
from collections import deque
import logging
from typing import Any

from homeassistant.components.camera import async_get_image
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

_LOGGER = logging.getLogger(__name__)

ABSTAND = 5.0  # Sekunden zwischen zwei Bildern
HOECHSTLAST = 4  # eine langsame Kamera ruht mindestens so oft die Zeit, die ein Bild braucht
PAUSE_FEHLER = 60.0  # Sekunden bis zum nächsten Versuch, wenn die Kamera nicht antwortet
DAUER = 20.0  # Sekunden: ältere Bilder verfallen
ZIELE = (10, 5)  # Sekunden vor dem Öffnen: dazu wird je das nächstgelegene Bild gewählt


class Vorlauf:
    """Holt laufend Bilder einer Kamera und hält die letzten Sekunden bereit."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry[Any], kamera: str) -> None:
        self.hass = hass
        self.entry = entry
        self.kamera = kamera
        self.bilder: deque[tuple[float, bytes]] = deque()
        self.dauer: float | None = None  # so lange brauchte das letzte Bild
        self._letztes: bytes | None = None
        self._lauf: asyncio.Task[None] | None = None
        self._runde = 0  # zählt mit, damit ein abgebrochener Lauf sicher endet

    @property
    def laeuft(self) -> bool:
        return self._lauf is not None

    @callback
    def setzen(self, an: bool) -> None:
        """Ein- oder ausschalten; ausgeschaltet bleibt kein Bild liegen."""
        if an and self._lauf is None:
            self._lauf = self.entry.async_create_background_task(
                self.hass, self._holen(), "portier Bilder vor dem Öffnen"
            )
        elif not an and self._lauf is not None:
            self._runde += 1
            self._lauf.cancel()
            self._lauf = None
            self.bilder.clear()
            self._letztes = None

    @callback
    def auswahl(self) -> list[tuple[int, bytes]]:
        """(Sekunden vor jetzt, Bild), das älteste zuerst; höchstens eines je Ziel."""
        jetzt = self.hass.loop.time()
        alle = [(jetzt - zeit, bild) for zeit, bild in self.bilder if jetzt - zeit <= DAUER]
        gewaehlt = {}
        for ziel in ZIELE:
            if alle:
                alter, bild = min(alle, key=lambda b: abs(b[0] - ziel))
                gewaehlt[alter] = bild
        return [(max(1, round(alter)), gewaehlt[alter]) for alter in sorted(gewaehlt, reverse=True)]

    async def _holen(self) -> None:
        runde = self._runde
        while True:
            start = self.hass.loop.time()
            pause = PAUSE_FEHLER
            try:
                bild = await async_get_image(self.hass, self.kamera, timeout=10)
            except Exception as err:  # fremde Kameras: Hier darf nichts die Bilder beenden
                _LOGGER.debug("Kein Bild von %s: %s", self.kamera, err)
                if runde != self._runde:
                    return  # async_get_image verschluckt das Abbrechen und meldet einen Fehler
            else:
                ende = self.hass.loop.time()
                self.dauer = round(ende - start, 1)
                # Manche Kameras liefern minutenlang dasselbe Bild; das hätte die falsche Zeit
                if bild.content != self._letztes:
                    self._letztes = bild.content
                    self.bilder.append((ende, bild.content))
                pause = max(ABSTAND - self.dauer, self.dauer * HOECHSTLAST)
            while self.bilder and self.hass.loop.time() - self.bilder[0][0] > DAUER:
                self.bilder.popleft()
            await self._warten(pause)

    async def _warten(self, sekunden: float) -> None:
        await asyncio.sleep(sekunden)
