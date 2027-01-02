"""Alarmanlage: Einstellungen, PIN und die Regel „erst melden, dann Alarm“. Ohne Home Assistant."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
import hashlib
import hmac
import re
import secrets
from typing import Any

# Zustände der Anlage
UNSCHARF = "unscharf"
WIRD_SCHARF = "wird_scharf"  # die Verzögerung läuft, man darf noch hinausgehen
SCHARF = "scharf"
PRUEFT = "prueft"  # Tür ging auf, Portier wartet noch auf Finger, Schloss oder PIN
ALARM = "alarm"

# Aktionen im Protokoll (Ereignis der Art „anlage“)
AN_SCHARF = "scharf"
AN_UNSCHARF = "unscharf"
AN_BEWEGUNG = "bewegung"  # erste Bewegung: nur gemeldet
AN_ALARM = "alarm"  # weitere Bewegung: Licht und Ton
AN_AUSFALL = "ausfall"  # scharf, aber seit AUSFALL_NACH wird etwas nicht überwacht
ANLAGE_AKTIONEN: tuple[str, ...] = (AN_SCHARF, AN_UNSCHARF, AN_BEWEGUNG, AN_ALARM, AN_AUSFALL)

# Eine weitere Bewegung in diesem Zeitraum nach der ersten löst den Alarm aus
BEWEGUNG_FENSTER = timedelta(minutes=10)
# Derselbe Melder zählt erst nach dieser Zeit als weitere Bewegung. Manche Geräte melden eine
# Bewegung über zwei Entitäten gleichzeitig.
BEWEGUNG_ABSTAND = timedelta(seconds=10)
# So lange darf bei scharfer Anlage ein Melder, der Türkontakt oder der ESP fehlen, bevor eine
# Nachricht kommt. Kurze Aussetzer im Funk und ein Neustart zählen nicht.
AUSFALL_NACH = timedelta(minutes=5)

PIN_MUSTER = re.compile(r"\d{4,8}")
PIN_VERSUCHE = 5  # so viele falsche PINs hintereinander, dann Pause
PIN_PAUSE = timedelta(seconds=60)
PIN_RUNDEN = 20_000

VERZOEGERUNG_MAX = 300  # Sekunden
DAUER_MIN, DAUER_MAX = 30, 600  # Sekunden


@dataclass
class AnlageDaten:
    """Einstellungen der Alarmanlage und ob sie scharf ist. Wird gespeichert."""

    aktiv: bool = False  # die ganze Funktion
    testbetrieb: bool = False  # meldet nur, ohne Licht und Ton
    scharf: bool = False  # übersteht einen Neustart von Home Assistant
    # Melder im Haus -> setzt er aus, solange ein Saugroboter fährt?
    melder: dict[str, bool] = field(default_factory=dict)
    verzoegerung: int = 60  # Sekunden vom Einschalten bis scharf
    automatisch: bool = False  # scharf, wenn niemand mehr zu Hause ist
    pin: str | None = None  # Salz und Prüfwert, nie die PIN selbst
    pin_scharf: bool = False  # PIN auch zum Scharfschalten
    dauer: int = 180  # Sekunden für Licht und Ton
    licht: bool = True
    licht_ohne: list[str] = field(default_factory=list)  # diese Lampen blinken nicht mit
    lautsprecher: list[str] = field(default_factory=list)  # leer: kein Ton
    lautstaerke: int = 60  # Prozent

    def ohne_pin(self) -> dict[str, Any]:
        """Für Panel und Diagnose."""
        daten = asdict(self)
        daten["pin_gesetzt"] = daten.pop("pin") is not None
        return daten


def pin_verschluesseln(pin: str, salz: str | None = None) -> str:
    salz = salz or secrets.token_hex(8)
    wert = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salz), PIN_RUNDEN)
    return f"{salz}${wert.hex()}"


def pin_stimmt(pin: str | None, gespeichert: str) -> bool:
    salz = gespeichert.partition("$")[0]
    return hmac.compare_digest(pin_verschluesseln(pin or "", salz), gespeichert)


@dataclass
class PinSperre:
    """Bremst das Durchprobieren der PIN."""

    falsch: int = 0
    bis: datetime | None = None

    def gesperrt(self, zeit: datetime) -> bool:
        return self.bis is not None and zeit < self.bis

    def versuch(self, richtig: bool, zeit: datetime) -> None:
        self.falsch = 0 if richtig else self.falsch + 1
        self.bis = None
        if self.falsch >= PIN_VERSUCHE:
            self.falsch, self.bis = 0, zeit + PIN_PAUSE


@dataclass
class Ausfaelle:
    """Was bei scharfer Anlage länger fehlt; jeder Ausfall wird einmal gemeldet."""

    seit: dict[str, datetime] = field(default_factory=dict)
    gemeldet: set[str] = field(default_factory=set)

    def beginnen(self, bekannt: list[str]) -> None:
        """Anlage scharf: Was jetzt schon fehlt, stand in der Nachricht dazu."""
        self.seit, self.gemeldet = {}, set(bekannt)

    def pruefen(self, fehlt: list[str], zeit: datetime) -> list[str]:
        """Gibt zurück, was jetzt neu zu melden ist."""
        self.gemeldet &= set(fehlt)
        self.seit = {f: self.seit.get(f, zeit) for f in fehlt}
        neu = [f for f in fehlt if f not in self.gemeldet and zeit - self.seit[f] >= AUSFALL_NACH]
        self.gemeldet.update(neu)
        return neu


@dataclass
class Bewegungen:
    """Erste Bewegung nur melden, eine weitere innerhalb von BEWEGUNG_FENSTER ist ein Alarm."""

    erste: datetime | None = None
    geraet: str | None = None

    def vergessen(self) -> None:
        self.erste = self.geraet = None

    def bewegung(self, zeit: datetime, geraet: str) -> str | None:
        """`geraet` fasst Entitäten zusammen, die zum selben Melder gehören. Gibt AN_BEWEGUNG,
        AN_ALARM oder None (zählt nicht) zurück."""
        if self.erste is None or zeit - self.erste > BEWEGUNG_FENSTER:
            self.erste, self.geraet = zeit, geraet
            return AN_BEWEGUNG
        if geraet == self.geraet and zeit - self.erste < BEWEGUNG_ABSTAND:
            return None
        return AN_ALARM
