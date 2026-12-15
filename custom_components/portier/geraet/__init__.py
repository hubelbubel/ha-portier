"""Verzeichnis der Haustür: Personen, Finger, Protokoll. Kennt Home Assistant nicht.

Der Fingerabdrucksensor speichert nur Nummern (IDs 0 … Kapazität-1). Welche Nummer zu
welcher Person und welchem Finger gehört, weiß nur dieses Verzeichnis.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from typing import Any
import uuid

# Finger in der Reihenfolge, in der das Panel sie zeichnet: linke Hand vom kleinen Finger
# zum Daumen, rechte Hand vom Daumen zum kleinen Finger.
FINGER: tuple[str, ...] = (
    "links_klein",
    "links_ring",
    "links_mittel",
    "links_zeige",
    "links_daumen",
    "rechts_daumen",
    "rechts_zeige",
    "rechts_mittel",
    "rechts_ring",
    "rechts_klein",
)

# Arten von Ereignissen im Protokoll
ZUGANG = "zugang"  # erkannt und geöffnet
UNBEKANNT = "unbekannt"  # kein Treffer
ABGELEHNT = "abgelehnt"  # erkannt, aber gesperrt oder deaktiviert
SPERRE = "sperre"  # Sperre nach zu vielen Fehlversuchen
KLINGEL = "klingel"
ARTEN: tuple[str, ...] = (ZUGANG, UNBEKANNT, ABGELEHNT, SPERRE, KLINGEL)

# Ereignistypen des ESPHome-Events „Fingerabdruck“ -> Art im Protokoll
ESPHOME_TYPEN: dict[str, str] = {
    "matched": ZUGANG,
    "unmatched": UNBEKANNT,
    "denied": ABGELEHNT,
    "lockout": SPERRE,
}

MAX_EREIGNISSE = 1000
FEHLVERSUCH_FENSTER = timedelta(minutes=10)


class VerzeichnisFehler(Exception):
    """Ungültige Änderung am Verzeichnis; `schluessel` passt zu den Übersetzungen."""

    def __init__(self, schluessel: str) -> None:
        super().__init__(schluessel)
        self.schluessel = schluessel


@dataclass
class Person:
    """Eine Person mit ihren angelernten Fingern (Finger-Name -> ID im Sensor)."""

    id: str
    name: str
    finger: dict[str, int] = field(default_factory=dict)
    gueltig_bis: str | None = None  # ISO-Datum; danach werden die Finger gelöscht

    def abgelaufen(self, heute: date) -> bool:
        return self.gueltig_bis is not None and date.fromisoformat(self.gueltig_bis) < heute


@dataclass
class Ereignis:
    """Ein Eintrag im Protokoll."""

    id: str
    zeit: str  # ISO mit Zeitzone
    art: str
    finger_id: int | None = None
    person_id: str | None = None
    finger: str | None = None
    konfidenz: int | None = None
    bild: bool = False  # mindestens ein Foto
    bilder: int = 0  # Anzahl Fotos (Klingeln: kurze Serie)
    quelle: str | None = None  # „ha“: über Home Assistant geöffnet (App, Panel, Dashboard)
    wer: str | None = None  # Name des HA-Benutzers bei quelle „ha“


@dataclass
class Einstellungen:
    aufbewahrung_tage: int = 30
    fotos_bei: list[str] = field(default_factory=lambda: [ZUGANG, UNBEKANNT])  # Klingeln immer
    sperre_ab: int = 10
    benachrichtigen: list[str] = field(
        default_factory=list
    )  # notify-Dienste, etwa mobile_app_iphone
    benachrichtigen_bei: list[str] = field(default_factory=lambda: [KLINGEL, UNBEKANNT, SPERRE])


@dataclass
class Verzeichnis:
    """Alles, was Portier sich merkt. Wird als JSON gespeichert."""

    personen: dict[str, Person] = field(default_factory=dict)
    ereignisse: list[Ereignis] = field(default_factory=list)  # neueste zuerst
    gesehen: set[int] = field(default_factory=set)  # IDs, die schon einmal erkannt wurden
    altbestand: int = 0  # so viele Finger waren beim Einrichten schon im Sensor
    einstellungen: Einstellungen = field(default_factory=Einstellungen)

    # --- Personen -------------------------------------------------------------------

    def person_speichern(
        self, name: str, person_id: str | None = None, gueltig_bis: str | None = None
    ) -> Person:
        name = name.strip()
        if not name:
            raise VerzeichnisFehler("name_fehlt")
        if gueltig_bis is not None:
            try:
                date.fromisoformat(gueltig_bis)
            except ValueError as err:
                raise VerzeichnisFehler("datum_ungueltig") from err
        if person_id is None:
            person = Person(id=uuid.uuid4().hex[:12], name=name, gueltig_bis=gueltig_bis)
            self.personen[person.id] = person
            return person
        person = self._person(person_id)
        person.name = name
        person.gueltig_bis = gueltig_bis
        return person

    def person_loeschen(self, person_id: str) -> list[int]:
        """Entfernt die Person; gibt die Finger-IDs zurück, die im Sensor zu löschen sind."""
        person = self.personen.pop(person_id, None)
        if person is None:
            raise VerzeichnisFehler("person_unbekannt")
        ids = sorted(person.finger.values())
        self.gesehen.difference_update(ids)
        return ids

    def _person(self, person_id: str) -> Person:
        if person_id not in self.personen:
            raise VerzeichnisFehler("person_unbekannt")
        return self.personen[person_id]

    # --- Finger ---------------------------------------------------------------------

    def zugeordnet(self) -> dict[int, tuple[Person, str]]:
        return {fid: (p, name) for p in self.personen.values() for name, fid in p.finger.items()}

    def wer(self, finger_id: int) -> tuple[Person, str] | None:
        return self.zugeordnet().get(finger_id)

    def finger_zuordnen(self, finger_id: int, person_id: str, finger: str) -> None:
        if finger not in FINGER:
            raise VerzeichnisFehler("finger_unbekannt")
        person = self._person(person_id)
        if finger in person.finger and person.finger[finger] != finger_id:
            raise VerzeichnisFehler("finger_belegt")
        for andere in self.personen.values():
            for name, fid in list(andere.finger.items()):
                if fid == finger_id:
                    del andere.finger[name]
        person.finger[finger] = finger_id
        self.gesehen.add(finger_id)

    def finger_entfernen(self, finger_id: int) -> None:
        for person in self.personen.values():
            for name, fid in list(person.finger.items()):
                if fid == finger_id:
                    del person.finger[name]
        self.gesehen.discard(finger_id)

    def ohne_namen(self) -> list[int]:
        """IDs, die der Sensor schon erkannt hat, die aber keiner Person gehören."""
        return sorted(self.gesehen - set(self.zugeordnet()))

    def naechste_freie_id(self, kapazitaet: int) -> int:
        """Kleinste ID, die sicher frei ist.

        Belegt sind: zugeordnete und schon erkannte IDs sowie 0 … altbestand-1, denn so
        vergibt ESPHome die Nummern ohne Portier.
        """
        belegt = set(self.zugeordnet()) | self.gesehen | set(range(self.altbestand))
        for kandidat in range(kapazitaet):
            if kandidat not in belegt:
                return kandidat
        raise VerzeichnisFehler("sensor_voll")

    def abgelaufene(self, heute: date) -> list[Person]:
        return [p for p in self.personen.values() if p.abgelaufen(heute) and p.finger]

    # --- Protokoll ------------------------------------------------------------------

    def ereignis(
        self,
        art: str,
        zeit: datetime,
        finger_id: int | None = None,
        konfidenz: int | None = None,
        *,
        quelle: str | None = None,
        wer: str | None = None,
    ) -> Ereignis:
        """Legt ein Ereignis an und ordnet bei erkanntem Finger die Person zu."""
        if art not in ARTEN:
            raise VerzeichnisFehler("art_unbekannt")
        eintrag = Ereignis(
            id=uuid.uuid4().hex[:12],
            zeit=zeit.isoformat(),
            art=art,
            konfidenz=konfidenz,
            quelle=quelle,
            wer=wer,
        )
        if art in (ZUGANG, ABGELEHNT) and finger_id is not None:
            eintrag.finger_id = finger_id
            self.gesehen.add(finger_id)
            if treffer := self.wer(finger_id):
                eintrag.person_id = treffer[0].id
                eintrag.finger = treffer[1]
        self.ereignisse.insert(0, eintrag)
        del self.ereignisse[MAX_EREIGNISSE:]
        return eintrag

    def finde(self, ereignis_id: str) -> Ereignis | None:
        return next((e for e in self.ereignisse if e.id == ereignis_id), None)

    def ereignis_loeschen(self, ereignis_id: str) -> Ereignis:
        eintrag = self.finde(ereignis_id)
        if eintrag is None:
            raise VerzeichnisFehler("ereignis_unbekannt")
        self.ereignisse.remove(eintrag)
        return eintrag

    def aufraeumen(self, jetzt: datetime) -> list[Ereignis]:
        """Entfernt Fotos, die älter als die Aufbewahrung sind; gibt die Einträge zurück."""
        grenze = jetzt - timedelta(days=self.einstellungen.aufbewahrung_tage)
        alt = [e for e in self.ereignisse if e.bild and datetime.fromisoformat(e.zeit) < grenze]
        return alt

    def zugang_per_finger_seit(self, zeit: datetime) -> bool:
        """Gab es seit `zeit` einen Zugang per Finger? (Der ESP schaltet den Summer selbst.)"""
        return any(
            e.art == ZUGANG and e.quelle is None and datetime.fromisoformat(e.zeit) >= zeit
            for e in self.ereignisse[:20]
        )

    def fehlversuche(self, jetzt: datetime) -> int:
        """Unbekannte Finger seit dem letzten Zugang oder der letzten Sperre, höchstens
        FEHLVERSUCH_FENSTER zurück (so zählt auch der ESP)."""
        anzahl = 0
        grenze = jetzt - FEHLVERSUCH_FENSTER
        for eintrag in self.ereignisse:
            per_finger = eintrag.art == ZUGANG and eintrag.quelle is None
            if per_finger or eintrag.art == SPERRE or datetime.fromisoformat(eintrag.zeit) < grenze:
                break
            if eintrag.art == UNBEKANNT:
                anzahl += 1
                grenze = datetime.fromisoformat(eintrag.zeit) - FEHLVERSUCH_FENSTER
        return anzahl

    # --- Speichern ------------------------------------------------------------------

    def als_dict(self) -> dict[str, Any]:
        return {
            "personen": [asdict(p) for p in self.personen.values()],
            "ereignisse": [asdict(e) for e in self.ereignisse],
            "gesehen": sorted(self.gesehen),
            "altbestand": self.altbestand,
            "einstellungen": asdict(self.einstellungen),
        }

    @classmethod
    def aus_dict(cls, daten: dict[str, Any]) -> Verzeichnis:
        return cls(
            personen={p["id"]: Person(**p) for p in daten.get("personen", [])},
            ereignisse=[Ereignis(**e) for e in daten.get("ereignisse", [])],
            gesehen=set(daten.get("gesehen", [])),
            altbestand=daten.get("altbestand", 0),
            einstellungen=Einstellungen(**daten.get("einstellungen", {})),
        )


def demo(jetzt: datetime) -> Verzeichnis:
    """Beispieldaten für den Sandkasten und die Screenshots."""
    v = Verzeichnis(altbestand=0)
    alex = v.person_speichern("Alex")
    sam = v.person_speichern("Sam")
    hilfe = v.person_speichern("Putzhilfe")
    gast = v.person_speichern("Gast", gueltig_bis=(jetzt.date() + timedelta(days=22)).isoformat())
    for person, finger, nummer in (
        (alex, "links_daumen", 0),
        (alex, "rechts_daumen", 1),
        (alex, "rechts_zeige", 2),
        (sam, "links_zeige", 3),
        (sam, "rechts_zeige", 4),
        (hilfe, "rechts_mittel", 5),
        (gast, "rechts_zeige", 6),
    ):
        v.finger_zuordnen(nummer, person.id, finger)
    heute = jetzt.replace(second=0, microsecond=0)
    eintraege: tuple[tuple[int, str, str, int | None], ...] = (
        (2, "10:05", KLINGEL, None),
        (1, "12:40", KLINGEL, None),
        (1, "12:41", ZUGANG, -1),  # über Home Assistant geöffnet
        (1, "16:12", ZUGANG, 5),
        (0, "07:31", ZUGANG, 3),
        (0, "07:57", UNBEKANNT, None),
        (0, "07:57", UNBEKANNT, None),
        (0, "07:58", UNBEKANNT, None),
        (0, "08:15", KLINGEL, None),
        (0, "08:42", ZUGANG, 1),
    )
    for tage, uhr, art, fid in eintraege:
        h, m = (int(x) for x in uhr.split(":"))
        zeit = (heute - timedelta(days=tage)).replace(hour=h, minute=m)
        if zeit > jetzt:
            continue
        if fid == -1:
            v.ereignis(art, zeit, quelle="ha", wer="Sam")
        else:
            v.ereignis(art, zeit, fid, 180 if fid is not None else None)
    return v
