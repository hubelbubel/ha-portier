"""Licht und Ton der Alarmanlage: Lampen blinken, Lautsprecher spielen die Sirene.

Beides läuft auf Zeit und stellt danach den Zustand von vorher wieder her. Eine Lampe oder ein
Lautsprecher, der nicht antwortet, hält die anderen nicht auf.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import asyncio
from collections.abc import Callable, Coroutine, Iterable
import contextlib
import logging
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_RGB_COLOR,
    ATTR_SUPPORTED_COLOR_MODES,
    ATTR_TRANSITION,
    DOMAIN as LICHT,
    LightEntityFeature,
    brightness_supported,
    color_supported,
)
from homeassistant.components.media_player import (
    ATTR_MEDIA_CONTENT_ID,
    ATTR_MEDIA_CONTENT_TYPE,
    ATTR_MEDIA_VOLUME_LEVEL,
    DOMAIN as LAUTSPRECHER,
    MediaPlayerEntityFeature,
    MediaType,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_SUPPORTED_FEATURES,
    STATE_ON,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.helpers.state import async_reproduce_state

from .const import STATIC_URL

_LOGGER = logging.getLogger(__name__)

TAKT = 2.0  # Sekunden an, Sekunden aus; schneller kommen viele Funklampen nicht mit
ROT = (255, 0, 0)
GEDULD = 5.0  # Sekunden: so lange auf ausstehende Befehle warten
NACHLAUF = 1.0  # Sekunden, bis die Geräte ihren Zustand gemeldet haben
TON_LAENGE = 60.0  # Sekunden: Länge von alarm.mp3
TON_DATEI = f"{STATIC_URL}/alarm.mp3"


class Signal(ABC):
    """Läuft bis zu einem Zeitpunkt; ein zweiter Start verlängert nur."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry[Any]) -> None:
        self.hass = hass
        self.entry = entry
        self.fertig: Callable[[], None] | None = None  # wird nach dem Ende gerufen
        self._ende = 0.0
        self._halt = asyncio.Event()
        self._lauf: asyncio.Task[None] | None = None
        self.ziele: list[str] = []
        self.fehler: dict[str, str] = {}  # Entität -> letzter Fehler, für die Diagnose

    @property
    def laeuft(self) -> bool:
        return self._lauf is not None and not self._lauf.done()

    @callback
    def starten(self, ziele: Iterable[str], sekunden: float) -> None:
        self.ziele = list(ziele)
        if not self.ziele:
            return
        self._ende = max(self._ende, self.hass.loop.time() + sekunden)
        self._halt.clear()
        if not self.laeuft:
            self.fehler = {}
            self._lauf = self.entry.async_create_background_task(
                self.hass, self._laufen(), f"portier {type(self).__name__}"
            )

    @callback
    def anhalten(self) -> None:
        """Sofort aufhören; das Wiederherstellen läuft im Hintergrund weiter."""
        self._ende = 0.0
        self._halt.set()

    async def beenden(self) -> None:
        self.anhalten()
        if self._lauf is not None and self.laeuft:
            await asyncio.wait({self._lauf}, timeout=4 * GEDULD)

    async def _laufen(self) -> None:
        # Kommt während des Wiederherstellens ein neuer Alarm, geht es von vorn los
        while self.hass.loop.time() < self._ende:
            await self._durchlauf()
        if self.fertig:
            self.hass.loop.call_soon(self.fertig)

    async def _warten(self, sekunden: float) -> bool:
        """Wartet, höchstens bis zum Ende. Gibt False zurück, wenn Schluss ist."""
        rest = self._ende - self.hass.loop.time()
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(max(0.0, min(sekunden, rest))):
                await self._halt.wait()
        return self.hass.loop.time() < self._ende

    @abstractmethod
    async def _durchlauf(self) -> None:
        """Signal geben bis zum Ende und dann alles zurückstellen."""

    async def _rufen(self, domain: str, dienst: str, ziel: str, **daten: Any) -> None:
        try:
            await self.hass.services.async_call(
                domain, dienst, {ATTR_ENTITY_ID: ziel, **daten}, blocking=True
            )
        except Exception as err:  # fremde Integrationen: hier darf nichts den Alarm stoppen
            self.fehler[ziel] = f"{dienst}: {err}"
            _LOGGER.debug("%s.%s für %s fehlgeschlagen: %s", domain, dienst, ziel, err)

    def _auftrag(self, auftrag: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
        return self.hass.async_create_background_task(auftrag, "portier Alarmsignal")

    async def _alle(self, auftraege: Iterable[Coroutine[Any, Any, None]]) -> None:
        """Gleichzeitig, höchstens GEDULD Sekunden lang."""
        if offen := {self._auftrag(a) for a in auftraege}:
            await asyncio.wait(offen, timeout=GEDULD)

    def _da(self) -> list[State]:
        alle = (self.hass.states.get(z) for z in self.ziele)
        return [z for z in alle if z is not None and z.state != STATE_UNAVAILABLE]


class Lampen(Signal):
    """Alle Lampen blinken, farbige rot und so hell wie möglich."""

    async def _durchlauf(self) -> None:
        vorher = {z.entity_id: z for z in self._da()}
        aus = [e for e, z in vorher.items() if z.state != STATE_ON]
        # Lampen, die aus waren, zuerst ohne Vorgabe einschalten: So zeigen sie die Farbe und
        # Helligkeit, die sie sich gemerkt haben, und bekommen sie danach zurück.
        for lampe in aus:
            self._auftrag(self._rufen(LICHT, "turn_on", lampe))
        weiter = await self._warten(TAKT)
        gemerkt = {
            e: z for e in aus if (z := self.hass.states.get(e)) is not None and z.state == STATE_ON
        }
        laufend: dict[str, asyncio.Task[None]] = {}
        an = True
        while weiter:
            for lampe, zustand in vorher.items():
                if (alt := laufend.get(lampe)) is not None and not alt.done():
                    continue  # antwortet noch auf den letzten Befehl
                daten = self._hell(zustand) if an else {}
                laufend[lampe] = self._auftrag(
                    self._rufen(LICHT, "turn_on" if an else "turn_off", lampe, **daten)
                )
            an = not an
            weiter = await self._warten(TAKT)
        if offen := {t for t in laufend.values() if not t.done()}:
            await asyncio.wait(offen, timeout=GEDULD)
        await self._zurueck({**vorher, **gemerkt}, aus)

    async def _zurueck(self, zustaende: dict[str, State], aus: list[str]) -> None:
        # Zweimal, weil manche Lampen ihren Zustand spät melden oder einen Befehl verlieren
        for _ in range(2):
            await asyncio.sleep(NACHLAUF)
            await self._alle(
                self._zustand_setzen(z) for z in zustaende.values() if z.state == STATE_ON
            )
        await asyncio.sleep(NACHLAUF if aus else 0)
        await self._alle(self._rufen(LICHT, "turn_off", lampe) for lampe in aus)

    async def _zustand_setzen(self, zustand: State) -> None:
        try:
            await async_reproduce_state(self.hass, zustand)
        except Exception as err:  # wie in _rufen
            self.fehler[zustand.entity_id] = f"wiederherstellen: {err}"

    @staticmethod
    def _hell(zustand: State) -> dict[str, Any]:
        modi = zustand.attributes.get(ATTR_SUPPORTED_COLOR_MODES)
        daten: dict[str, Any] = {}
        if brightness_supported(modi):
            daten[ATTR_BRIGHTNESS] = 255
        if color_supported(modi):
            daten[ATTR_RGB_COLOR] = ROT
        if zustand.attributes.get(ATTR_SUPPORTED_FEATURES, 0) & LightEntityFeature.TRANSITION:
            daten[ATTR_TRANSITION] = 0
        return daten


class Ton(Signal):
    """Die Sirene auf allen gewählten Lautsprechern, danach die Lautstärke von vorher."""

    lautstaerke = 0.6

    async def _durchlauf(self) -> None:
        try:
            # Die Datei braucht keine Anmeldung, jeder Lautsprecher im Haus kann sie holen
            url = f"{get_url(self.hass)}{TON_DATEI}"
        except NoURLAvailableError:
            _LOGGER.warning(
                "Kein Alarmton: Home Assistant kennt seine eigene Adresse nicht "
                "(Einstellungen → System → Netzwerk)"
            )
            self.fehler["url"] = "keine Adresse"
            self._ende = 0.0
            return
        spieler = [z.entity_id for z in self._da()]
        leise: dict[str, float] = {}
        laeufe = {self._auftrag(self._spielen(s, url, leise)) for s in spieler}
        while await self._warten(TON_LAENGE):
            pass
        for lauf in laeufe:
            lauf.cancel()
        if laeufe:
            await asyncio.wait(laeufe, timeout=GEDULD)
        await self._alle(self._still(s, leise.get(s)) for s in spieler)

    def _kann(self, spieler: str, was: MediaPlayerEntityFeature) -> bool:
        zustand = self.hass.states.get(spieler)
        return bool(zustand and zustand.attributes.get(ATTR_SUPPORTED_FEATURES, 0) & was)

    async def _laut(self, spieler: str, wert: float) -> None:
        if self._kann(spieler, MediaPlayerEntityFeature.VOLUME_SET):
            await self._rufen(LAUTSPRECHER, "volume_set", spieler, volume_level=wert)

    async def _merken_und_laut(self, spieler: str, leise: dict[str, float]) -> bool:
        zustand = self.hass.states.get(spieler)
        vorher = zustand.attributes.get(ATTR_MEDIA_VOLUME_LEVEL) if zustand else None
        if vorher is None:
            return False  # aus: Die Lautstärke meldet er erst, wenn er spielt
        leise[spieler] = vorher
        await self._laut(spieler, self.lautstaerke)
        return True

    async def _spielen(self, spieler: str, url: str, leise: dict[str, float]) -> None:
        laut = await self._merken_und_laut(spieler, leise)
        daten = {ATTR_MEDIA_CONTENT_ID: url, ATTR_MEDIA_CONTENT_TYPE: MediaType.MUSIC}
        while True:
            start = self.hass.loop.time()
            # Manche Lautsprecher (AirPlay) antworten erst, wenn die Datei zu Ende ist
            abspielen = asyncio.create_task(
                self._rufen(LAUTSPRECHER, "play_media", spieler, **daten)
            )
            try:
                while not laut and self.hass.loop.time() - start < GEDULD:
                    await asyncio.sleep(NACHLAUF)
                    laut = await self._merken_und_laut(spieler, leise)
                await abspielen
            finally:
                abspielen.cancel()
            await asyncio.sleep(max(1.0, TON_LAENGE - (self.hass.loop.time() - start)))

    async def _still(self, spieler: str, lautstaerke: float | None) -> None:
        if self._kann(spieler, MediaPlayerEntityFeature.STOP):
            await self._rufen(LAUTSPRECHER, "media_stop", spieler)
        elif self._kann(spieler, MediaPlayerEntityFeature.PAUSE):
            await self._rufen(LAUTSPRECHER, "media_pause", spieler)
        if lautstaerke is not None:
            await self._laut(spieler, lautstaerke)


def lampen_auswahl(hass: HomeAssistant, versteckt: set[str]) -> list[State]:
    """Lampen, die blinken können: ohne Gruppen (ihre Lampen sind selbst dabei) und ohne
    `versteckt` (Anzeige-LEDs und andere technische Entitäten)."""
    return [
        z
        for z in hass.states.async_all(LICHT)
        if z.entity_id not in versteckt
        and not z.attributes.get(ATTR_ENTITY_ID)
        and not z.attributes.get("is_hue_group")
    ]


def lautsprecher_auswahl(hass: HomeAssistant) -> list[State]:
    """Media-Player, die eine Datei abspielen können. Wer gerade fehlt, steht mit dabei."""
    return [
        z
        for z in hass.states.async_all(LAUTSPRECHER)
        if z.state == STATE_UNAVAILABLE
        or z.attributes.get(ATTR_SUPPORTED_FEATURES, 0) & MediaPlayerEntityFeature.PLAY_MEDIA
    ]
