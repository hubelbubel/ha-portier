"""Alarmanlage: verbindet die Regeln aus `geraet/anlage.py` mit Home Assistant.

Scharf wird sie von Hand (Panel, Entität) oder auf Wunsch, wenn niemand mehr zu Hause ist.
Unscharf wird sie mit Finger, Summer, Schloss oder PIN. Die Haustür löst nach der Wartezeit auf
Finger und Schloss sofort aus, Bewegungsmelder melden zuerst nur.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.vacuum import DOMAIN as SAUGROBOTER, VacuumActivity
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Context,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    TrackStates,
    async_call_later,
    async_track_state_change_event,
    async_track_state_change_filtered,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from . import geraet as g
from .const import DOMAIN, SIGNAL_AKTUALISIERT
from .geraet import anlage as a
from .signale import Lampen, Signal, Ton, lampen_auswahl, lautsprecher_auswahl

if TYPE_CHECKING:
    from .coordinator import PortierCoordinator

MELDER_KLASSEN = (
    BinarySensorDeviceClass.MOTION,
    BinarySensorDeviceClass.OCCUPANCY,
    BinarySensorDeviceClass.PRESENCE,
)
ROBOTER_UNTERWEGS = (VacuumActivity.CLEANING, VacuumActivity.RETURNING)
ROBOTER_NACHLAUF = timedelta(minutes=2)  # so lange nach der Fahrt pausieren die Melder noch
# Sekunden: Der Melder sieht den Roboter losfahren, bevor Home Assistant den neuen Zustand hat
ROBOTER_PRUEFEN = 5
AUTOMATISCH_NACH = 300  # Sekunden, die das Haus leer sein muss (Ortung springt manchmal)
PRUEFT_RESERVE = 15  # Sekunden: Kommt keine Bewertung der Tür, löst die Anlage trotzdem aus
TEST_DAUER = 10  # Sekunden
AUSFALL_TAKT = timedelta(minutes=1)


def _fehler(schluessel: str) -> ServiceValidationError:
    return ServiceValidationError(translation_domain=DOMAIN, translation_key=schluessel)


class Alarmanlage:
    """Zustand der Anlage, ihre Fristen und die Signale."""

    def __init__(self, hass: HomeAssistant, portier: PortierCoordinator) -> None:
        self.hass = hass
        self.portier = portier
        self.zustand = a.UNSCHARF
        self.bis: datetime | None = None  # Ende der laufenden Frist
        self.durch: str | None = None  # wer zuletzt scharf oder unscharf geschaltet hat
        self._quelle: str | None = None  # QUELLE_HA oder None: von selbst scharf geworden
        self.bewegungen = a.Bewegungen()
        self.pin_sperre = a.PinSperre()
        self.ausfaelle = a.Ausfaelle()
        self._ausfall_takt: CALLBACK_TYPE | None = None
        self.pausiert = 0  # wegen eines Saugroboters übergangene Bewegungen, für die Diagnose
        self.lampen = Lampen(hass, portier.config_entry)
        self.ton = Ton(hass, portier.config_entry)
        for signal in (self.lampen, self.ton):
            signal.fertig = self._zeigen
        self._frist: CALLBACK_TYPE | None = None
        self._automatik: CALLBACK_TYPE | None = None
        self._beobachtet: CALLBACK_TYPE | None = None
        self._pruefungen: dict[str, CALLBACK_TYPE] = {}  # Melder, die auf den Roboter warten
        self._roboter_beobachtet: CALLBACK_TYPE | None = None
        self._roboter_zuletzt: datetime | None = None  # Ende der letzten Fahrt
        self._leer = False

    @property
    def daten(self) -> a.AnlageDaten:
        return self.portier.verzeichnis.anlage

    @property
    def ist_scharf(self) -> bool:
        return self.zustand in (a.SCHARF, a.PRUEFT, a.ALARM)

    # --- Start, Ende, Einstellungen ---------------------------------------------------

    @callback
    def starten(self) -> None:
        if self.daten.aktiv and self.daten.scharf:
            self.zustand = a.SCHARF
        self._leer = self.portier.haus_leer()
        self._roboter_beobachtet = async_track_state_change_filtered(
            self.hass, TrackStates(False, set(), {SAUGROBOTER}), self._bei_roboter
        ).async_remove
        self._ausfall_takt = async_track_time_interval(
            self.hass, self._ausfall_pruefen, AUSFALL_TAKT
        )
        self._beobachten()

    async def beenden(self) -> None:
        """Beim Entladen; `daten.scharf` bleibt gespeichert."""
        self._fristen_loeschen()
        if self._beobachtet:
            self._beobachtet()
            self._beobachtet = None
        if self._roboter_beobachtet:
            self._roboter_beobachtet()
            self._roboter_beobachtet = None
        if self._ausfall_takt:
            self._ausfall_takt()
            self._ausfall_takt = None
        await self.signale_beenden()

    async def signale_beenden(self, _event: Event | None = None) -> None:
        self.lampen.anhalten()
        await self.ton.beenden()
        await self.lampen.beenden()

    @callback
    def _beobachten(self) -> None:
        if self._beobachtet:
            self._beobachtet()
            self._beobachtet = None
        if self.daten.aktiv and self.daten.melder:
            self._beobachtet = async_track_state_change_event(
                self.hass, list(self.daten.melder), self._bei_bewegung
            )

    @callback
    def einstellen(self, aenderungen: dict[str, Any]) -> None:
        """Einstellungen aus dem Panel. `pin`: neue PIN oder None zum Löschen."""
        d = self.daten
        if self.zustand != a.UNSCHARF and {"aktiv", "testbetrieb", "pin", "pin_scharf"} & set(
            aenderungen
        ):
            raise _fehler("anlage_erst_unscharf")
        if (pin := aenderungen.pop("pin", False)) is not False:
            if pin is not None and not a.PIN_MUSTER.fullmatch(pin):
                raise _fehler("pin_ungueltig")
            d.pin = a.pin_verschluesseln(pin) if pin else None
            if not pin:
                d.pin_scharf = False
        for feld, wert in aenderungen.items():
            setattr(d, feld, wert)
        if not (d.aktiv and d.automatisch):
            self._automatik_loeschen()
        self._beobachten()

    @callback
    def _fristen_loeschen(self) -> None:
        if self._frist:
            self._frist()
            self._frist = None
        self.bis = None
        for abbrechen in self._pruefungen.values():
            abbrechen()
        self._pruefungen.clear()
        self._automatik_loeschen()

    @callback
    def _automatik_loeschen(self) -> None:
        if self._automatik:
            self._automatik()
            self._automatik = None

    @callback
    def _wechseln(
        self, zustand: str, sekunden: float = 0, dann: Callable[[], None] | None = None
    ) -> None:
        """Neuer Zustand, auf Wunsch befristet."""
        self._fristen_loeschen()
        self.zustand = zustand
        if dann is None:
            return

        @callback
        def um(_jetzt: datetime) -> None:
            self._frist = None
            dann()

        self.bis = dt_util.utcnow() + timedelta(seconds=sekunden)
        self._frist = async_call_later(self.hass, sekunden, um)

    @callback
    def _zeigen(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL_AKTUALISIERT)

    # --- Scharf und unscharf ----------------------------------------------------------

    def _pin_pruefen(self, pin: str | None) -> None:
        if self.daten.pin is None:
            return
        jetzt = dt_util.utcnow()
        if self.pin_sperre.gesperrt(jetzt):
            raise _fehler("pin_gesperrt")
        richtig = a.pin_stimmt(pin, self.daten.pin)
        self.pin_sperre.versuch(richtig, jetzt)
        if not richtig:
            raise _fehler("pin_falsch")

    async def _wer(self, context: Context | None) -> str | None:
        user = (
            await self.hass.auth.async_get_user(context.user_id)
            if context and context.user_id
            else None
        )
        return user.name if user else None

    async def scharf_schalten(self, pin: str | None, context: Context | None = None) -> None:
        if not self.daten.aktiv:
            raise _fehler("anlage_aus")
        if self.daten.pin_scharf:
            self._pin_pruefen(pin)
        if not self.daten.melder and self.portier.kontakt is None:
            raise _fehler("anlage_ohne_melder")
        wer = await self._wer(context)
        if self.zustand != a.UNSCHARF:
            return
        # Schon jetzt merken: Startet Home Assistant in der Verzögerung neu, ist sie danach scharf
        self.daten.scharf = True
        self.durch, self._quelle = wer, g.QUELLE_HA
        if self.daten.verzoegerung:
            self._wechseln(a.WIRD_SCHARF, self.daten.verzoegerung, self._ist_scharf)
            self.portier.geaendert()
        else:
            self._ist_scharf()

    @callback
    def _ist_scharf(self) -> None:
        self._wechseln(a.SCHARF)
        self.bewegungen.vergessen()
        self.daten.scharf = True
        fehlt = self.probleme()
        self.ausfaelle.beginnen(fehlt)
        self.portier.ereignis_eintragen(
            g.ANLAGE,
            aktion=a.AN_SCHARF,
            quelle=self._quelle,
            wer=self.durch,
            ort=", ".join(fehlt) or None,
        )

    async def unscharf_schalten(self, pin: str | None, context: Context | None = None) -> None:
        if self.zustand == a.UNSCHARF:
            return
        self._pin_pruefen(pin)
        self._unscharf(await self._wer(context), g.QUELLE_HA)

    @callback
    def _unscharf(self, wer: str | None, quelle: str | None) -> None:
        self._wechseln(a.UNSCHARF)
        self.daten.scharf = False
        self.durch = wer
        self.lampen.anhalten()
        self.ton.anhalten()
        self.portier.ereignis_eintragen(g.ANLAGE, aktion=a.AN_UNSCHARF, quelle=quelle, wer=wer)

    @callback
    def zugang(self, eintrag: g.Ereignis) -> None:
        """Jemand kam mit Finger, Summer oder Schloss herein.

        Beim Hinausgehen (Verzögerung läuft) öffnet man Schloss und Tür selbst, da zählt nur der
        Finger am Sensor draußen. Er gilt auch als einziger während eines Alarms: Das Schloss
        lässt sich von innen aufdrehen.
        """
        finger = eintrag.art == g.ZUGANG and eintrag.quelle is None
        oeffnet = eintrag.art == g.ZUGANG or (
            eintrag.art == g.SCHLOSS and eintrag.aktion in g.OEFFNENDE_AKTIONEN
        )
        if oeffnet:
            self._automatik_loeschen()
        if self.zustand == a.UNSCHARF or not (
            finger or (oeffnet and self.zustand in (a.SCHARF, a.PRUEFT))
        ):
            return
        person = self.portier.verzeichnis.personen.get(eintrag.person_id or "")
        self._unscharf(person.name if person else eintrag.wer, eintrag.art)

    @callback
    def anwesenheit_geaendert(self) -> None:
        """Nur der Wechsel zu „niemand da“ schaltet scharf. Wer danach mit dem Finger
        unscharf schaltet, etwa eine Putzhilfe, bleibt unbehelligt. Deshalb ist ein Aussetzer
        der Ortung keine Heimkehr: Danach ginge das Haus sonst noch einmal als leer durch."""
        orte = self.portier.anwesenheit().values()
        if "unbekannt" in orte and "zu_hause" not in orte:
            return
        vorher, self._leer = self._leer, self.portier.haus_leer()
        if not self._leer:
            self._automatik_loeschen()
        elif not vorher and self._automatisch_moeglich():
            self._automatik_loeschen()
            self._automatik = async_call_later(self.hass, AUTOMATISCH_NACH, self._automatisch)

    def _automatisch_moeglich(self) -> bool:
        d = self.daten
        return d.aktiv and d.automatisch and self.zustand == a.UNSCHARF

    @callback
    def _automatisch(self, _jetzt: datetime) -> None:
        self._automatik = None
        if self._automatisch_moeglich() and self.portier.haus_leer():
            self.durch = self._quelle = None
            self._ist_scharf()

    # --- Haustür ----------------------------------------------------------------------

    @callback
    def tuer_offen(self, warten: float) -> bool:
        """Die Haustür ging auf. Ist die Anlage scharf, wartet sie auf Finger, Schloss oder PIN;
        ob es ein Alarm wird, sagt danach `tuer_bewertet`."""
        if self.zustand in (a.SCHARF, a.PRUEFT):
            self._wechseln(a.PRUEFT, warten + PRUEFT_RESERVE, self._ohne_bewertung)
        return self.ist_scharf

    @callback
    def _ohne_bewertung(self) -> None:
        """Die Bewertung der Tür ist ausgeblieben, mit ihr auch die Nachricht."""
        self.portier.ereignis_eintragen(g.ANLAGE, aktion=a.AN_ALARM, ort="Haustür")
        self._ausloesen()

    @callback
    def tuer_bewertet(self, alarm: bool) -> None:
        if self.zustand != a.PRUEFT:
            return
        if alarm:
            self._ausloesen()
        else:
            self._wechseln(a.SCHARF)

    # --- Bewegungsmelder --------------------------------------------------------------

    def roboter(self) -> list[State]:
        return self.hass.states.async_all(SAUGROBOTER)

    def roboter_unterwegs(self) -> bool:
        if any(z.state in ROBOTER_UNTERWEGS for z in self.roboter()):
            return True
        zuletzt = self._roboter_zuletzt
        return zuletzt is not None and dt_util.utcnow() - zuletzt < ROBOTER_NACHLAUF

    @callback
    def _bei_roboter(self, event: Event[EventStateChangedData]) -> None:
        alt = event.data["old_state"]
        if alt is not None and alt.state in ROBOTER_UNTERWEGS:
            self._roboter_zuletzt = dt_util.utcnow()

    @callback
    def _bei_bewegung(self, event: Event[EventStateChangedData]) -> None:
        neu, alt = event.data["new_state"], event.data["old_state"]
        if neu is None or alt is None or alt.state != STATE_OFF or neu.state != STATE_ON:
            return
        melder = neu.entity_id
        if self.zustand != a.SCHARF or melder in self._pruefungen:
            return
        if not self.daten.melder.get(melder) or not self.roboter():
            self._bewegung(melder)
            return
        if self.roboter_unterwegs():
            self.pausiert += 1
            return

        @callback
        def pruefen(_jetzt: datetime) -> None:
            del self._pruefungen[melder]
            if self.roboter_unterwegs():
                self.pausiert += 1
            else:
                self._bewegung(melder)

        self._pruefungen[melder] = async_call_later(self.hass, ROBOTER_PRUEFEN, pruefen)

    @callback
    def _bewegung(self, melder: str) -> None:
        eintrag = er.async_get(self.hass).async_get(melder)
        geraet = (eintrag.device_id if eintrag else None) or melder
        aktion = self.bewegungen.bewegung(dt_util.utcnow(), geraet)
        if aktion is None:
            return
        self.portier.ereignis_eintragen(g.ANLAGE, aktion=aktion, ort=self._name(melder))
        if aktion == a.AN_ALARM:
            self._ausloesen()

    # --- Alarm ------------------------------------------------------------------------

    @callback
    def _ausloesen(self) -> None:
        self._wechseln(a.ALARM, self.daten.dauer, self._alarm_vorbei)
        if not self.daten.testbetrieb:
            if self.daten.licht:
                self._licht(self.daten.dauer)
            self._sirene(self.daten.dauer)
        self.portier.geaendert()

    @callback
    def _alarm_vorbei(self) -> None:
        """Licht und Ton enden von selbst; die Anlage bleibt scharf."""
        self._wechseln(a.SCHARF)
        self.bewegungen.vergessen()
        self.portier.geaendert()

    def _licht(self, sekunden: float) -> None:
        ohne = set(self.daten.licht_ohne)
        self.lampen.starten(
            [z.entity_id for z in self._lampen() if z.entity_id not in ohne], sekunden
        )

    def _sirene(self, sekunden: float) -> None:
        self.ton.lautstaerke = self.daten.lautstaerke / 100
        self.ton.starten(self.daten.lautsprecher, sekunden)

    @callback
    def testen(self, was: str, an: bool) -> None:
        """Nur Licht oder nur Ton für ein paar Sekunden, mit den echten Einstellungen."""
        if self.zustand != a.UNSCHARF:
            raise _fehler("anlage_erst_unscharf")
        signal: Signal = self.lampen if was == "licht" else self.ton
        if not an:
            signal.anhalten()
            return
        (self._licht if was == "licht" else self._sirene)(TEST_DAUER)
        if not signal.laeuft:
            raise _fehler("test_ohne_ziel")
        self._zeigen()

    # --- Für Panel und Diagnose -------------------------------------------------------

    def _name(self, entity_id: str) -> str:
        zustand = self.hass.states.get(entity_id)
        return zustand.name if zustand else entity_id

    def _bereich(self, entity_id: str) -> str | None:
        eintrag = er.async_get(self.hass).async_get(entity_id)
        if eintrag is None:
            return None
        bereich_id = eintrag.area_id
        if bereich_id is None and eintrag.device_id:
            geraet = dr.async_get(self.hass).async_get(eintrag.device_id)
            bereich_id = geraet.area_id if geraet else None
        bereich = ar.async_get(self.hass).async_get_area(bereich_id) if bereich_id else None
        return bereich.name if bereich else None

    def _lampen(self) -> list[State]:
        technisch = {
            e.entity_id
            for e in er.async_get(self.hass).entities.values()
            if e.domain == "light" and e.entity_category is not None
        }
        return lampen_auswahl(self.hass, technisch)

    def probleme(self) -> list[str]:
        """Was gerade nicht überwacht wird."""
        texte = []
        kontakt = self.hass.states.get(self.portier.kontakt) if self.portier.kontakt else None
        if kontakt is not None and kontakt.state == STATE_ON:
            texte.append("Haustür offen")
        for entity_id in [
            *([self.portier.kontakt] if self.portier.kontakt else []),
            *self.daten.melder,
        ]:
            zustand = self.hass.states.get(entity_id)
            if zustand is None or zustand.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                texte.append(f"{self._name(entity_id)} nicht erreichbar")
        if not self.portier.esp_da():
            texte.append("Fingerabdruck-ESP nicht erreichbar")
        return texte

    @callback
    def _ausfall_pruefen(self, _jetzt: datetime) -> None:
        """Fällt etwas aus, während die Anlage scharf ist, merkt es sonst niemand. Das gilt auch
        für eine Haustür, die nach einem Neustart von Home Assistant offen steht."""
        if self.zustand == a.SCHARF and (
            neu := self.ausfaelle.pruefen(self.probleme(), dt_util.utcnow())
        ):
            self.portier.ereignis_eintragen(g.ANLAGE, aktion=a.AN_AUSFALL, ort=", ".join(neu))

    def stand(self) -> dict[str, Any]:
        return {
            **self.daten.ohne_pin(),
            "zustand": self.zustand,
            "haustuer": self.portier.kontakt is not None,
            "bis": self.bis.isoformat() if self.bis else None,
            "durch": self.durch,
            "probleme": self.probleme() if self.daten.aktiv else [],
            "roboter_unterwegs": self.roboter_unterwegs(),
            "test": {"licht": self.lampen.laeuft, "ton": self.ton.laeuft},
        }

    def auswahl(self) -> dict[str, Any]:
        """Was sich im Panel wählen lässt, nach Bereich und Name sortiert."""
        reg = er.async_get(self.hass)

        def melder_passt(z: State) -> bool:
            if z.entity_id in self.daten.melder:
                return True
            eintrag = reg.async_get(z.entity_id)
            versteckt = eintrag is not None and eintrag.hidden_by is not None
            return (
                z.attributes.get(ATTR_DEVICE_CLASS) in MELDER_KLASSEN
                and z.entity_id != self.portier.bewegung
                and not versteckt
            )

        def liste(zustaende: list[State], gewaehlt: list[str]) -> list[dict[str, Any]]:
            da = {z.entity_id for z in zustaende}
            eintraege = [
                {
                    "id": z.entity_id,
                    "name": z.name,
                    "bereich": self._bereich(z.entity_id),
                    "da": z.state != STATE_UNAVAILABLE,
                }
                for z in zustaende
            ]
            # Gewählt, aber nicht mehr in Home Assistant: zeigen, damit man es abwählen kann
            eintraege += [
                {"id": e, "name": e, "bereich": None, "da": False} for e in gewaehlt if e not in da
            ]
            return sorted(
                eintraege,
                key=lambda e: (str(e["bereich"] or "\uffff").casefold(), str(e["name"]).casefold()),
            )

        return {
            "melder": liste(
                [z for z in self.hass.states.async_all("binary_sensor") if melder_passt(z)],
                list(self.daten.melder),
            ),
            "licht": liste(self._lampen(), []),
            "lautsprecher": liste(lautsprecher_auswahl(self.hass), self.daten.lautsprecher),
            "roboter": [z.name for z in self.roboter()],
        }
