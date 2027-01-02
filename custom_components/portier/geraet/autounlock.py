"""Auto-Unlock: Entscheidet, ob die Tür für jemanden aufgehen soll, der gerade heimkommt.

Kennt weder Home Assistant noch die Uhr. Bluetooth allein genügt nie: Ein Handy im Flur sieht für
den ESP genauso aus wie eines vor der Tür, und sein Signal lässt sich aufzeichnen und wieder
abspielen. Deshalb müssen zusammenkommen: Die Ortung meldet „gerade heimgekommen“, das Gerät war
davor eine Weile nicht an der Tür zu sehen, und jetzt ist es nah.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import re

# Geräte je Person; jedes belegt einen Platz am ESP
GERAETE: tuple[str, ...] = ("iphone", "watch")
PLAETZE = 6

OEFFNEN = "oeffnen"  # aufschließen und die Falle ziehen
AUFSCHLIESSEN = "aufschliessen"
AKTIONEN: tuple[str, ...] = (OEFFNEN, AUFSCHLIESSEN)

SCHWELLE_MIN, SCHWELLE_MAX = -95, -40  # dBm
ABWESEND_MIN, ABWESEND_MAX = 3, 60  # Minuten
FENSTER_MIN, FENSTER_MAX = 2, 30  # Minuten

# Ist das Gerät zuerst an der Tür, darf die Ortung so lange nachhinken. Andersherum gilt die
# Einstellung `fenster`
ORTUNG_SPAETER = timedelta(minutes=10)
# So lange muss der ESP das Gerät vorher nicht gesehen haben
LUECKE = timedelta(minutes=3)
# War die Tür so kurz vor dem Auftauchen schon offen, ist nichts mehr zu tun. Beim eigenen Finger
# reicht es weiter zurück, weil die Ortung manchmal Minuten braucht
OFFEN_DAVOR = timedelta(minutes=3)
SELBST_DAVOR = timedelta(minutes=15)

# Ergebnisse einer Heimkehr
AUFMACHEN = "aufmachen"
SCHON_OFFEN = "schon_offen"
ZU_KURZ = "zu_kurz"
ZU_SCHWACH = "zu_schwach"
NICHT_GESEHEN = "nicht_gesehen"
ORT_FEHLT = "ort_fehlt"


@dataclass
class AutoDaten:
    """Einstellungen; ab Werk aus, und nach dem Einschalten zuerst im Testmodus."""

    aktiv: bool = False
    testmodus: bool = True
    aktion: str = OEFFNEN
    schwelle: int = -70  # dBm: ab hier gilt ein Gerät als an der Tür
    abwesend: int = 5  # Minuten, die jemand mindestens weg gewesen sein muss
    fenster: int = 10  # Minuten nach der Heimkehr, in denen die Tür noch aufgehen darf


def signale(text: str | None) -> dict[int, int] | None:
    """Liest „Handy Signal“ vom ESP, etwa „1:-62 3:-80“ (Platz:dBm). None: ESP nicht da."""
    if text is None or text in ("unknown", "unavailable", ""):
        return None
    return {int(p): int(s) for p, s in re.findall(r"\b([1-6]):(-\d+)\b", text)}


@dataclass
class Entscheidung:
    """Wie eine Heimkehr ausging, für Panel und Diagnose."""

    person_id: str
    zeit: datetime
    ergebnis: str
    signal: int | None = None  # stärkstes Signal dieser Heimkehr
    test: bool = False  # im Testmodus gefallen


@dataclass
class _Lage:
    weg_seit: datetime | None = None
    daheim_seit: datetime | None = None
    erledigt: bool = True  # diese Heimkehr ist entschieden; erst nach dem nächsten Weggehen neu
    signal: int | None = None
    unsichtbar_seit: datetime | None = None
    erschienen: datetime | None = None  # nach einer Lücke wieder an der Tür gesehen
    staerkstes: int | None = None
    zugang: datetime | None = None  # selbst geöffnet, etwa mit dem Finger


@dataclass
class Waechter:
    """Verfolgt je Person Ortung und Signal."""

    _lagen: dict[str, _Lage] = field(default_factory=dict)
    _offen: datetime | None = None  # letztes Öffnen, egal durch wen

    def _lage(self, person_id: str) -> _Lage:
        return self._lagen.setdefault(person_id, _Lage())

    def vergessen(self, person_id: str) -> None:
        """Gerät oder Ortung gewechselt: Die alte Lage gilt nicht mehr."""
        self._lagen.pop(person_id, None)

    def ort(self, person_id: str, zu_hause: bool | None, jetzt: datetime) -> None:
        """Was die Ortung sagt; None (unbekannt) ändert nichts."""
        lage = self._lage(person_id)
        if zu_hause is False:
            if lage.weg_seit is None or lage.daheim_seit is not None:
                lage.weg_seit, lage.daheim_seit = jetzt, None
                lage.erschienen, lage.staerkstes, lage.erledigt = None, None, False
        elif zu_hause and lage.weg_seit is not None and lage.daheim_seit is None:
            lage.daheim_seit = jetzt

    def gesehen(self, person_id: str, signal: int | None, da: bool, jetzt: datetime) -> None:
        """Stärkstes Signal der Geräte einer Person; `da` ist False, wenn der ESP nichts meldet."""
        lage = self._lage(person_id)
        lage.signal = signal if da else None
        if not da:
            lage.unsichtbar_seit = None  # unbekannt, ob es da war: Die Lücke beginnt von vorn
        elif signal is None:
            if lage.unsichtbar_seit is None:
                lage.unsichtbar_seit = jetzt
        else:
            lange_weg = lage.unsichtbar_seit and jetzt - lage.unsichtbar_seit >= LUECKE
            lage.unsichtbar_seit = None
            if lange_weg and not lage.erledigt:
                lage.erschienen, lage.staerkstes = jetzt, signal
            elif lage.erschienen is not None:
                lage.staerkstes = max(signal, lage.staerkstes or signal)

    def geoeffnet(self, person_id: str | None, jetzt: datetime) -> None:
        """Die Tür wurde auf anderem Weg geöffnet: Finger, Summer, Schloss oder von Hand."""
        self._offen = jetzt
        if person_id:
            self._lage(person_id).zugang = jetzt

    def pruefen(
        self, personen: Collection[str], daten: AutoDaten, tuer_offen: bool, jetzt: datetime
    ) -> list[Entscheidung]:
        """Entscheidungen, die jetzt fallen; je Heimkehr höchstens einmal „aufmachen“."""
        aus = []
        for person_id in personen:
            lage = self._lage(person_id)
            ergebnis = self._ergebnis(lage, daten, tuer_offen, jetzt)
            if ergebnis is None:
                continue
            aus.append(Entscheidung(person_id, jetzt, ergebnis, lage.staerkstes, daten.testmodus))
            if ergebnis == ORT_FEHLT:
                lage.erschienen = lage.staerkstes = None  # nur vorbeigegangen
            else:
                lage.erledigt = True
            if ergebnis == AUFMACHEN:
                self._offen = jetzt  # kommen zwei zusammen heim, genügt einmal
        return aus

    def _ergebnis(
        self, lage: _Lage, daten: AutoDaten, tuer_offen: bool, jetzt: datetime
    ) -> str | None:
        if lage.erledigt or lage.weg_seit is None:
            return None
        if lage.daheim_seit is None:
            zu_alt = lage.erschienen is not None and jetzt - lage.erschienen > ORTUNG_SPAETER
            return ORT_FEHLT if zu_alt else None
        if lage.daheim_seit - lage.weg_seit < timedelta(minutes=daten.abwesend):
            return ZU_KURZ
        zu_spaet = jetzt - lage.daheim_seit > timedelta(minutes=daten.fenster)
        if lage.erschienen is None:
            return NICHT_GESEHEN if zu_spaet else None
        if (
            tuer_offen
            or (self._offen is not None and self._offen >= lage.erschienen - OFFEN_DAVOR)
            # Wer seit der Heimkehr selbst geöffnet hat, ist drin, egal wie lange das her ist
            or (
                lage.zugang is not None
                and lage.zugang >= min(lage.erschienen - SELBST_DAVOR, lage.daheim_seit)
            )
        ):
            return SCHON_OFFEN
        if zu_spaet:
            return ZU_SCHWACH
        nah = lage.signal is not None and lage.signal >= daten.schwelle
        return AUFMACHEN if nah else None
