"""Verzeichnis der Haustür: Personen, Finger, Protokoll. Kennt Home Assistant nicht.

Der Fingerabdrucksensor speichert nur Nummern (IDs 0 … Kapazität-1). Welche Nummer zu
welcher Person und welchem Finger gehört, weiß nur dieses Verzeichnis.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from datetime import UTC, date, datetime, timedelta
import re
from typing import Any
import uuid

from .anlage import ANLAGE_AKTIONEN, AnlageDaten
from .autounlock import AutoDaten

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
SCHLOSS = "schloss"  # das Türschloss (Nuki) hat entriegelt, geöffnet, verriegelt oder klemmt
TUER = "tuer"  # der Türkontakt meldet: Tür geöffnet
POST = "post"  # Briefkasten geöffnet: Post ist da
ANLAGE = "anlage"  # Alarmanlage: scharf, unscharf, Bewegung gemeldet, Alarm
AUTO = "auto"  # Auto-Unlock: hätte im Testmodus geöffnet oder konnte nicht öffnen
ARTEN: tuple[str, ...] = (
    ZUGANG,
    UNBEKANNT,
    ABGELEHNT,
    SPERRE,
    KLINGEL,
    SCHLOSS,
    TUER,
    POST,
    ANLAGE,
    AUTO,
)
POST_SPERRE = timedelta(minutes=10)  # so lange nach „Post ist da“ zählt der Briefkasten nicht

# Bewertung einer Türöffnung
TUER_OK = "ok"  # kurz davor Finger, Summer, Öffnen über HA oder Schloss entriegelt
TUER_OHNE = "ohne_zugang"  # nichts davor, Schloss nicht verriegelt: meist von innen
TUER_EINBRUCH = "einbruch"  # nichts davor, Schloss verriegelt, Anlage scharf oder Haus leer
TUER_BEWERTUNGEN: tuple[str, ...] = (TUER_OK, TUER_OHNE, TUER_EINBRUCH)
# So lange vor dem Öffnen der Tür zählt ein Zugang (Auto-Unlock entriegelt oft früher)
TUER_FENSTER = timedelta(minutes=3)
# Alarm bei leerem Haus: Nach einem Zugang darf so lange jemand drin sein, etwa ein Gast oder
# ein Bewohner, dessen Handy die Ankunft noch nicht gemeldet hat
LEER_FENSTER = timedelta(minutes=30)
GRUND_VERRIEGELT = "verriegelt"
GRUND_LEER = "leer"
GRUND_SCHARF = "scharf"  # die Alarmanlage war scharf

# Aktionen des Schlosses im Protokoll
ENTRIEGELT = "entriegelt"
GEOEFFNET = "geoeffnet"  # Falle gezogen
VERRIEGELT = "verriegelt"
BLOCKIERT = "blockiert"
GESCHEITERT = "gescheitert"  # ein Finger sollte das Schloss bedienen, es hat nicht reagiert
SCHLOSS_AKTIONEN: tuple[str, ...] = (
    ENTRIEGELT,
    GEOEFFNET,
    VERRIEGELT,
    BLOCKIERT,
    GESCHEITERT,
)
# Beim Zugang: None ist der Türsummer, sonst was der Finger am Nuki getan hat
AKTIONEN: dict[str, tuple[str | None, ...]] = {
    ZUGANG: (None, ENTRIEGELT, GEOEFFNET),
    SCHLOSS: SCHLOSS_AKTIONEN,
    ANLAGE: ANLAGE_AKTIONEN,
    AUTO: (None, GESCHEITERT),
}
OEFFNENDE_AKTIONEN: tuple[str, ...] = (ENTRIEGELT, GEOEFFNET)

# Quellen einer Schloss-Aktion
QUELLE_HA = "ha"  # über Home Assistant (Portier, App, Dashboard) von einem Benutzer
QUELLE_SCHLOSS = "schloss"  # am Schloss selbst: Nuki-App, Auto-Unlock, Keypad, Drehknauf
QUELLE_FINGER = "finger"  # ein Finger am Sensor, der ESP bedient das Nuki selbst
QUELLE_AUTO = "auto"  # Auto-Unlock von Portier

# Zustände einer HA-Entität `lock` -> Aktion im Protokoll
SCHLOSS_ZUSTAENDE: dict[str, str] = {
    "unlocked": ENTRIEGELT,
    "open": GEOEFFNET,
    "locked": VERRIEGELT,
    "jammed": BLOCKIERT,
}
# So lange ordnet Portier eine Änderung des Schlosses seinem eigenen Befehl zu
SCHLOSS_BEFEHL_GUELTIG = timedelta(seconds=60)

# Ereignistypen des ESPHome-Events „Fingerabdruck“ -> Art und Aktion im Protokoll
ESPHOME_TYPEN: dict[str, tuple[str, str | None]] = {
    "matched": (ZUGANG, None),
    "nuki_open": (ZUGANG, GEOEFFNET),
    "nuki_unlock": (ZUGANG, ENTRIEGELT),
    "nuki_lock": (SCHLOSS, VERRIEGELT),
    "nuki_failed": (SCHLOSS, GESCHEITERT),
    "unmatched": (UNBEKANNT, None),
    "denied": (ABGELEHNT, None),
    "lockout": (SPERRE, None),
}

# Was ein Finger auslöst; die Stelle in der Liste ist die Nummer am ESP (Aktion „finger_aktion“)
SUMMER = "summer"
FINGER_AKTIONEN: tuple[str, ...] = (
    SUMMER,
    "nuki_oeffnen",
    "nuki_aufschliessen",
    "nuki_abschliessen",
)


def finger_aktionen(text: str | None) -> dict[int, str] | None:
    """Liest den Text „Finger Aktionen“ vom ESP, etwa „3:1 7:3“ (Finger-ID:Nummer der Aktion).

    Wer nicht darin steht, schaltet den Türsummer. None: Der ESP hat (noch) nichts gemeldet.
    """
    if text is None or text in ("unknown", "unavailable", ""):
        return None
    return {
        int(fid): FINGER_AKTIONEN[int(nr)] for fid, nr in re.findall(r"\b(\d+):([1-3])\b", text)
    }


MAX_EREIGNISSE = 1000
# Auswahl der Listen im Panel; „klingel“ ist auch die Ansicht Klingel
FILTER: tuple[str, ...] = (
    "alle",
    ZUGANG,
    UNBEKANNT,
    KLINGEL,
    SCHLOSS,
    TUER,
    POST,
    ANLAGE,
)
# So lange nach dem Klingeln gilt ein Öffnen als Antwort darauf
KLINGEL_FENSTER = timedelta(minutes=5)
# Einträge rund um einen einzelnen, damit das Panel ihn beschreiben kann
UMFELD = timedelta(minutes=30)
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
    gueltig_bis: str | None = None  # ISO-Datum; danach werden Finger und Geräte gelöscht
    # Auto-Unlock: Gerät (iphone, watch) -> Platz am ESP, dazu die Person in Home Assistant für
    # die Ortung (None: die mit demselben Namen)
    geraete: dict[str, int] = field(default_factory=dict)
    ha_person: str | None = None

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
    # „ha“: über Home Assistant geöffnet (App, Panel, Dashboard); bei art „schloss“ auch „schloss“
    # oder „finger“
    quelle: str | None = None
    wer: str | None = None  # Name des HA-Benutzers bei quelle „ha“
    # bei art „zugang“ per Finger am Nuki: geoeffnet, entriegelt; bei „schloss“: entriegelt,
    # geoeffnet, verriegelt, blockiert, gescheitert; bei „anlage“: scharf, unscharf, bewegung, alarm
    aktion: str | None = None
    bewertung: str | None = None  # bei art „tuer“: ok, ohne_zugang, einbruch
    bezug: str | None = None  # bei art „tuer“: Ereignis, das die Tür freigegeben hat
    dauer: int | None = None  # bei art „tuer“: Sekunden, die die Tür offen stand
    grund: str | None = None  # bei „einbruch“: verriegelt, scharf oder leer (niemand zu Hause)
    ort: str | None = None  # bei art „anlage“: Name des Bewegungsmelders
    testbetrieb: bool = False  # die Alarmanlage lief dabei nur zur Probe
    # Sekunden je Foto, gemessen am Öffnen (−10 = davor); leer bei gewöhnlichen Serien
    foto_zeiten: list[int] = field(default_factory=list)


@dataclass
class Einstellungen:
    aufbewahrung_tage: int = 30
    fotos_bei: list[str] = field(default_factory=lambda: [ZUGANG, UNBEKANNT])  # Klingeln immer
    sperre_ab: int = 10
    benachrichtigen: list[str] = field(
        default_factory=list
    )  # notify-Dienste, etwa mobile_app_iphone
    benachrichtigen_bei: list[str] = field(default_factory=lambda: [KLINGEL, UNBEKANNT, SPERRE])
    # Foto, wenn das Schloss öffnet: „bewegung“ (erst wenn sich vor der Tür etwas regt),
    # „sofort“ oder „aus“
    schloss_foto: str = "bewegung"
    klingel_laut: bool = False  # Klingeln als kritische Mitteilung, auch bei stummem Handy
    post_melden: bool = True  # Benachrichtigung „Post ist da“
    leise_ms: int = 500  # Haltedauer des Summers beim leisen Öffnen
    # Türkontakt: so viele Sekunden darf die Meldung von Finger oder Schloss nachkommen
    tuer_nachlauf: int = 10
    alarm_leer: bool = True  # Tür ohne Zugang geöffnet und niemand zu Hause: Alarm
    vorher_fotos: bool = True  # dazu Bilder von kurz vor dem Öffnen
    # Wer über Portier öffnen darf: IDs der HA-Benutzer, dazu immer Administratoren.
    # None: alle Benutzer
    oeffnen_nur: list[str] | None = None

    def darf_oeffnen(self, benutzer_id: str | None, admin: bool) -> bool:
        """Darf dieser Benutzer die Tür über Portier öffnen?"""
        return self.oeffnen_nur is None or admin or benutzer_id in self.oeffnen_nur


SCHLOSS_FOTO: tuple[str, ...] = ("bewegung", "sofort", "aus")


@dataclass
class Verzeichnis:
    """Alles, was Portier sich merkt. Wird als JSON gespeichert."""

    personen: dict[str, Person] = field(default_factory=dict)
    ereignisse: list[Ereignis] = field(default_factory=list)  # neueste zuerst
    gesehen: set[int] = field(default_factory=set)  # IDs, die schon einmal erkannt wurden
    abgeschnitten: list[Ereignis] = field(default_factory=list)  # Fotos noch zu löschen
    altbestand: int = 0  # so viele Finger waren beim Einrichten schon im Sensor
    einstellungen: Einstellungen = field(default_factory=Einstellungen)
    anlage: AnlageDaten = field(default_factory=AnlageDaten)
    auto: AutoDaten = field(default_factory=AutoDaten)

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
        self._nachtragen(finger_id, person.id, finger)

    def _nachtragen(self, finger_id: int, person_id: str, finger: str) -> int:
        """Frühere Einträge dieser ID ohne Person bekommen die Person rückwirkend.

        Rückwärts nur bis zum ersten Eintrag, der schon einer Person gehört: Davor hatte die
        ID womöglich jemand anderes (gelöscht und neu vergeben).
        """
        anzahl = 0
        for e in self.ereignisse:
            if e.finger_id != finger_id:
                continue
            if e.person_id is not None:
                if e.person_id != person_id:
                    break
                continue
            e.person_id, e.finger = person_id, finger
            anzahl += 1
        return anzahl

    def alle_nachtragen(self) -> int:
        """Für Daten aus älteren Versionen, die beim Zuordnen noch nicht nachgetragen haben."""
        return sum(
            self._nachtragen(fid, person.id, name)
            for fid, (person, name) in self.zugeordnet().items()
        )

    def finger_loesen(self, finger_id: int) -> None:
        """Nur die Zuordnung zur Person entfernen; im Sensor bleibt der Finger und öffnet
        weiter. Er gilt danach als „ohne Namen“."""
        if finger_id not in self.zugeordnet():
            raise VerzeichnisFehler("finger_unbekannt")
        for person in self.personen.values():
            for name, fid in list(person.finger.items()):
                if fid == finger_id:
                    del person.finger[name]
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
        return [
            p for p in self.personen.values() if p.abgelaufen(heute) and (p.finger or p.geraete)
        ]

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
        aktion: str | None = None,
        bewertung: str | None = None,
        bezug: str | None = None,
        ort: str | None = None,
    ) -> Ereignis:
        """Legt ein Ereignis an und ordnet bei erkanntem Finger die Person zu."""
        if art not in ARTEN:
            raise VerzeichnisFehler("art_unbekannt")
        if aktion not in AKTIONEN.get(art, (None,)):
            raise VerzeichnisFehler("aktion_unbekannt")
        if (art == TUER) != (bewertung is not None) or (
            bewertung and bewertung not in TUER_BEWERTUNGEN
        ):
            raise VerzeichnisFehler("bewertung_unbekannt")
        eintrag = Ereignis(
            id=uuid.uuid4().hex[:12],
            zeit=zeit.isoformat(),
            art=art,
            konfidenz=konfidenz,
            quelle=quelle,
            wer=wer,
            aktion=aktion,
            bewertung=bewertung,
            bezug=bezug,
            ort=ort,
        )
        per_finger = art in (ZUGANG, ABGELEHNT) or quelle == QUELLE_FINGER
        if per_finger and finger_id is not None:
            eintrag.finger_id = finger_id
            self.gesehen.add(finger_id)
            if treffer := self.wer(finger_id):
                eintrag.person_id = treffer[0].id
                eintrag.finger = treffer[1]
        self.ereignisse.insert(0, eintrag)
        self.abgeschnitten += [e for e in self.ereignisse[MAX_EREIGNISSE:] if e.bild]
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
        """Einträge, deren Fotos weg sollen: älter als die Aufbewahrung oder aus dem Protokoll
        gefallen."""
        grenze = jetzt - timedelta(days=self.einstellungen.aufbewahrung_tage)
        alt = [e for e in self.ereignisse if e.bild and datetime.fromisoformat(e.zeit) < grenze]
        alt += self.abgeschnitten
        self.abgeschnitten = []
        return alt

    # --- Listen für das Panel -------------------------------------------------------

    def aktuelle(self, jetzt: datetime) -> list[Ereignis]:
        """Einträge von heute und gestern, dazu der neueste jeder Art (neueste zuerst)."""
        ab = jetzt.date() - timedelta(days=1)
        arten: set[str] = set()
        aus = []
        for e in self.ereignisse:
            if _tag(e, jetzt) >= ab or e.art not in arten:
                aus.append(e)
            arten.add(e.art)
        return aus

    def auszug(
        self, filter_: str, tage: int, jetzt: datetime
    ) -> tuple[list[Ereignis], list[Ereignis], bool]:
        """Die neuesten `tage` Tage, an denen es passende Einträge gibt.

        Gezählt werden nur Tage mit Einträgen: Wer selten Besuch hat, sieht unter Klingel
        trotzdem die letzten. Dazu die Einträge, die zur Beschreibung nötig sind (Tür und
        Zugang), und ob es ältere gibt.
        """
        gewaehlt: list[Ereignis] = []
        gesehen: set[date] = set()
        weitere = False
        for e in self.ereignisse:
            if not _passt(e, filter_):
                continue
            tag = _tag(e, jetzt)
            if tag not in gesehen and len(gesehen) == tage:
                weitere = True
                break
            gesehen.add(tag)
            gewaehlt.append(e)
        return gewaehlt, self._bezuege(gewaehlt), weitere

    def umfeld(self, ereignis_id: str) -> list[Ereignis]:
        """Ein Eintrag mit allem, was kurz davor und danach war (neueste zuerst)."""
        eintrag = self.finde(ereignis_id)
        if eintrag is None:
            raise VerzeichnisFehler("ereignis_unbekannt")
        zeit = datetime.fromisoformat(eintrag.zeit)
        nah = [e for e in self.ereignisse if abs(datetime.fromisoformat(e.zeit) - zeit) <= UMFELD]
        ids = {e.id for e in (*nah, *self._bezuege(nah))}
        return [e for e in self.ereignisse if e.id in ids]

    def _bezuege(self, eintraege: list[Ereignis]) -> list[Ereignis]:
        """Einträge außerhalb der Liste, auf die sie sich beziehen: der Zugang zu einer Öffnung
        der Tür, die Öffnung zu einem Zugang und was auf ein Klingeln folgte."""
        ids = {e.id for e in eintraege}
        bezug = {e.bezug for e in eintraege if e.bezug}
        for e in eintraege:
            if e.art == KLINGEL:
                bezug.update(x.id for x in self._nach_klingeln(e))
        return [e for e in self.ereignisse if e.id not in ids and (e.id in bezug or e.bezug in ids)]

    def _nach_klingeln(self, klingel: Ereignis) -> list[Ereignis]:
        """Zugang, Öffnen am Schloss und Tür innerhalb von KLINGEL_FENSTER nach dem Klingeln."""
        zeit = datetime.fromisoformat(klingel.zeit)
        aus = []
        for e in reversed(self.ereignisse[: self.ereignisse.index(klingel)]):
            danach = datetime.fromisoformat(e.zeit) - zeit
            if danach >= KLINGEL_FENSTER:
                break
            if danach < timedelta(0):
                continue  # verspätet gemeldet, war schon vorher
            if e.art in (ZUGANG, TUER) or (e.art == SCHLOSS and e.aktion in OEFFNENDE_AKTIONEN):
                aus.append(e)
        return aus

    def klingel_zahlen(self, jetzt: datetime) -> dict[str, int]:
        """Klingeln heute und in 7 Tagen, und wie oft danach niemand geöffnet hat."""
        ab = jetzt.date() - timedelta(days=6)
        woche = [e for e in self.ereignisse if e.art == KLINGEL and _tag(e, jetzt) >= ab]
        return {
            "heute": sum(_tag(e, jetzt) == jetzt.date() for e in woche),
            "woche": len(woche),
            "verpasst": sum(not self._nach_klingeln(e) for e in woche),
        }

    def post_gesperrt(self, zeit: datetime) -> bool:
        """Kam in den letzten POST_SPERRE schon Post? Dann ist das Öffnen nur das Nachfassen
        der Klappe (oder das Leeren) und wird nicht noch einmal gemeldet."""
        letzte = next((e for e in self.ereignisse[:100] if e.art == POST), None)
        return letzte is not None and zeit - datetime.fromisoformat(letzte.zeit) < POST_SPERRE

    def zugang_vor(self, zeit: datetime, fenster: timedelta = TUER_FENSTER) -> Ereignis | None:
        """Neuester Zugang (Finger, Summer über HA, Schloss entriegelt oder geöffnet) in
        `fenster` vor `zeit`."""
        zeit = zeit.astimezone(
            UTC
        )  # sonst ist das Fenster bei der Zeitumstellung eine Stunde daneben
        grenze = zeit - fenster
        for e in self.ereignisse[:50]:
            e_zeit = datetime.fromisoformat(e.zeit)
            if e_zeit < grenze:
                return None
            if e_zeit <= zeit and (
                e.art == ZUGANG or (e.art == SCHLOSS and e.aktion in OEFFNENDE_AKTIONEN)
            ):
                return e
        return None

    def tuer_geoeffnet(
        self,
        zeit: datetime,
        verriegelt: bool,
        leer: bool = False,
        scharf: bool = False,
        test: bool = False,
        *,
        ausfall: timedelta = timedelta(0),
    ) -> Ereignis:
        """Türkontakt meldet offen: einordnen und ins Protokoll.

        Ohne Zugang davor ist das meist jemand, der von innen öffnet. War dabei das Schloss
        verriegelt, kann das nicht sein: Dann ist es ein Einbruch (oder ein Schlüssel, den
        der Nutzer an dieser Tür nicht verwendet). Ebenso, wenn die Alarmanlage scharf ist oder
        niemand zu Hause ist (`leer`) und auch in der letzten halben Stunde niemand
        hereingekommen ist. Läuft die Anlage nur zur Probe (`test`), geht der Alarm wegen leerem
        Haus vor, denn der ist echt.
        """
        # War der Kontakt so lange weg (`ausfall`), ging die Tür irgendwann in dieser Zeit auf
        vorher = self.zugang_vor(zeit, TUER_FENSTER + ausfall)
        if vorher is not None:
            return self.ereignis(TUER, zeit, bewertung=TUER_OK, bezug=vorher.id)
        grund = None
        if verriegelt:
            grund = GRUND_VERRIEGELT
        elif scharf and not test:
            grund = GRUND_SCHARF
        elif leer and self.zugang_vor(zeit, LEER_FENSTER + ausfall) is None:
            grund = GRUND_LEER
        elif scharf:
            grund = GRUND_SCHARF
        eintrag = self.ereignis(TUER, zeit, bewertung=TUER_EINBRUCH if grund else TUER_OHNE)
        eintrag.grund = grund
        eintrag.testbetrieb = test and grund == GRUND_SCHARF
        return eintrag

    def tuer_nachpruefen(
        self,
        eintrag: Ereignis,
        bis: datetime,
        leer: bool = False,
        scharf: bool = False,
        test: bool = False,
    ) -> bool:
        """Kam der Zugang erst kurz nach dem Öffnen an (Schloss meldet verzögert)? Dann ist
        die Öffnung doch in Ordnung. Ist inzwischen jemand als zu Hause gemeldet, entfällt der
        Alarm wegen leerem Haus; ist die Anlage inzwischen unscharf (PIN), der ihretwegen.
        Gibt True zurück, wenn sich etwas geändert hat."""
        if eintrag.bewertung == TUER_OK:
            return False
        vorher = self.zugang_vor(bis)
        if vorher is None:
            if eintrag.grund == GRUND_LEER and not leer and scharf and test:
                eintrag.grund, eintrag.testbetrieb = GRUND_SCHARF, True
                return True
            if (eintrag.grund == GRUND_LEER and not leer) or (
                eintrag.grund == GRUND_SCHARF and not scharf
            ):
                eintrag.bewertung, eintrag.grund = TUER_OHNE, None
                eintrag.testbetrieb = False
                return True
            return False
        eintrag.bewertung, eintrag.grund = TUER_OK, None
        eintrag.testbetrieb = False
        eintrag.bezug = vorher.id
        return True

    def tuer_geschlossen(self, zeit: datetime) -> Ereignis | None:
        """Türkontakt meldet zu: die Dauer an der letzten offenen Tür eintragen."""
        for e in self.ereignisse[:50]:
            if e.art == TUER:
                if e.dauer is not None:
                    return None
                e.dauer = max(0, round((zeit - datetime.fromisoformat(e.zeit)).total_seconds()))
                return e
        return None

    def zugang_per_finger_seit(self, zeit: datetime) -> bool:
        """Hat seit `zeit` ein Finger den Summer geschaltet? (Das macht der ESP selbst.)"""
        return any(
            e.art == ZUGANG
            and e.quelle is None
            and e.aktion is None
            and datetime.fromisoformat(e.zeit) >= zeit
            for e in self.ereignisse[:20]
        )

    def fehlversuche(self, jetzt: datetime) -> int:
        """Unbekannte Finger seit dem letzten Zugang oder der letzten Sperre, höchstens
        FEHLVERSUCH_FENSTER zurück (so zählt auch der ESP)."""
        anzahl = 0
        grenze = jetzt.astimezone(UTC) - FEHLVERSUCH_FENSTER
        for eintrag in self.ereignisse:
            per_finger = (
                eintrag.art == ZUGANG and eintrag.quelle is None
            ) or eintrag.quelle == QUELLE_FINGER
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
            "abgeschnitten": [asdict(e) for e in self.abgeschnitten],
            "altbestand": self.altbestand,
            "einstellungen": asdict(self.einstellungen),
            "anlage": asdict(self.anlage),
            "auto": asdict(self.auto),
        }

    @classmethod
    def aus_dict(cls, daten: dict[str, Any]) -> Verzeichnis:
        return cls(
            personen={p["id"]: _lesen(Person, p) for p in daten.get("personen", [])},
            ereignisse=[_lesen(Ereignis, e) for e in daten.get("ereignisse", [])],
            gesehen=set(daten.get("gesehen", [])),
            abgeschnitten=[_lesen(Ereignis, e) for e in daten.get("abgeschnitten", [])],
            altbestand=daten.get("altbestand", 0),
            einstellungen=_lesen(Einstellungen, daten.get("einstellungen", {})),
            anlage=_lesen(AnlageDaten, daten.get("anlage", {})),
            auto=_lesen(AutoDaten, daten.get("auto", {})),
        )


def _lesen[T](klasse: type[T], daten: dict[str, Any]) -> T:
    """Felder, die diese Version nicht kennt, übergehen: Nach dem Zurücksetzen auf eine ältere
    Version startete Portier sonst gar nicht, und mit ihm fehlten alle Alarme."""
    bekannt = {f.name for f in fields(klasse)}  # type: ignore[arg-type]
    return klasse(**{k: v for k, v in daten.items() if k in bekannt})


def _tag(e: Ereignis, jetzt: datetime) -> date:
    """Kalendertag des Eintrags in der Zeitzone von `jetzt`."""
    return datetime.fromisoformat(e.zeit).astimezone(jetzt.tzinfo).date()


def _passt(e: Ereignis, filter_: str) -> bool:
    if filter_ == "alle":
        # Eine Öffnung nach Zugang steht schon beim Zugang („Tür gleich auf“)
        return not (e.art == TUER and e.bewertung == TUER_OK and e.bezug)
    if filter_ == UNBEKANNT:
        return e.art in (UNBEKANNT, ABGELEHNT, SPERRE)
    if filter_ == ANLAGE:
        return e.art == ANLAGE or e.grund == GRUND_SCHARF
    return e.art == filter_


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
    # In zeitlicher Reihenfolge, das Protokoll stellt die neuesten nach vorn
    eintraege: tuple[tuple[int, str, str, int | None], ...] = (
        (2, "07:40", SCHLOSS, -3),
        (2, "10:05", KLINGEL, None),
        (1, "12:40", KLINGEL, None),
        (1, "12:41", ZUGANG, -1),  # über Home Assistant geöffnet
        (1, "12:41", TUER, -4),
        (1, "16:12", ZUGANG, 5),
        (1, "16:12", TUER, -4),
        (0, "07:31", ZUGANG, 3),
        (0, "07:31", TUER, -4),
        (0, "07:44", TUER, -4),  # von innen, ohne Zugang davor
        (0, "07:45", SCHLOSS, -3),
        (0, "07:57", UNBEKANNT, None),
        (0, "07:57", UNBEKANNT, None),
        (0, "07:58", UNBEKANNT, None),
        (0, "08:15", KLINGEL, None),
        (0, "08:42", ZUGANG, 1),
        (0, "08:43", TUER, -4),
        (0, "10:42", POST, None),
        (0, "17:20", SCHLOSS, -2),
        (0, "17:21", TUER, -4),
    )
    for tage, uhr, art, fid in eintraege:
        h, m = (int(x) for x in uhr.split(":"))
        zeit = (heute - timedelta(days=tage)).replace(hour=h, minute=m)
        # Frische Fehlversuche nicht: Sonst hinge die Demo kurz nach 08:00 von der Uhrzeit ab
        if zeit > jetzt or (art == UNBEKANNT and jetzt - zeit <= 2 * FEHLVERSUCH_FENSTER):
            continue
        if fid == -1:
            v.ereignis(art, zeit, quelle="ha", wer="Sam")
        elif fid == -2:
            v.ereignis(art, zeit, quelle=QUELLE_SCHLOSS, aktion=GEOEFFNET)
        elif fid == -3:
            v.ereignis(art, zeit, quelle=QUELLE_SCHLOSS, aktion=VERRIEGELT)
        elif fid == -4:
            v.tuer_geoeffnet(zeit, verriegelt=False)
            v.tuer_geschlossen(zeit + timedelta(seconds=25))
        else:
            v.ereignis(art, zeit, fid, 180 if fid is not None else None)
    return v


@dataclass
class SchlossAenderung:
    """Was das Schloss getan hat und wer es war."""

    aktion: str
    quelle: str  # QUELLE_HA, QUELLE_SCHLOSS oder QUELLE_FINGER
    wer: str | None = None


@dataclass
class SchlossVerfolger:
    """Macht aus den Zuständen einer `lock`-Entität Einträge fürs Protokoll.

    Übergänge (`locking`, `unlocking`, `opening`) zählen nicht, nur der neue Endzustand. Nach
    dem Falle-Ziehen meldet ein Nuki „open“ und kurz darauf wieder „unlocked“; das zweite ist
    kein neues Entriegeln. Manche Schlösser melden nur „opening“ und dann „unlocked“; das ist
    ein Öffnen. Den ersten Zustand nach dem Start kennt Portier nur, er wird nicht eingetragen.

    `ohne_open`: Das Nuki am ESP meldet das Falle-Ziehen nie als „open“, sondern wie jedes
    Entriegeln als „unlocking“ und „unlocked“, auch wenn es schon entriegelt war. Ohne Eintrag
    dafür gälte die Tür als ohne Zugang geöffnet.
    """

    letzter: str | None = None
    oeffnet: bool = False
    ohne_open: bool = False
    entriegelt: bool = False  # „unlocking“ gesehen (nur mit ohne_open)
    # (aktion, wer, zeit, quelle)
    befehl: tuple[str, str | None, datetime, str] | None = None

    def start(self, zustand: str | None) -> None:
        self.letzter = zustand if zustand in SCHLOSS_ZUSTAENDE else None
        self.oeffnet = self.entriegelt = False

    def befohlen(
        self, aktion: str, wer: str | None, zeit: datetime, quelle: str = QUELLE_HA
    ) -> None:
        """Portier oder ein Finger hat das Schloss angewiesen; die nächste passende Änderung
        gehört dazu."""
        self.befehl = (aktion, wer, zeit, quelle)

    def zustand(
        self,
        zustand: str | None,
        zeit: datetime,
        benutzer: str | None = None,
        am_schloss: str | None = None,
    ) -> SchlossAenderung | None:
        """Neuer Zustand. `benutzer`: HA-Benutzer aus dem Kontext; `am_schloss`: was das
        Schloss selbst als Urheber meldet (Attribut `changed_by`), falls überhaupt."""
        if zustand == "opening":
            self.oeffnet = True
            return None
        if self.ohne_open and zustand == "unlocking":
            self.entriegelt = True
            return None
        if zustand not in SCHLOSS_ZUSTAENDE:
            if zustand not in ("locking", "unlocking"):
                self.entriegelt = False
            return None  # Übergang, unavailable, unknown: Endzustand bleibt gemerkt
        vorher, self.letzter = self.letzter, zustand
        oeffnet, self.oeffnet = self.oeffnet, False
        entriegelt, self.entriegelt = self.entriegelt, False
        if vorher is None:
            return None
        if zustand == "unlocked" and vorher == "open":
            return None
        if zustand == vorher and not (oeffnet or (entriegelt and zustand == "unlocked")):
            return None
        aktion = GEOEFFNET if oeffnet and zustand == "unlocked" else SCHLOSS_ZUSTAENDE[zustand]
        befehl, self.befehl = self.befehl, None
        if befehl and zeit - befehl[2] <= SCHLOSS_BEFEHL_GUELTIG:
            quelle = befehl[3]
            if self.ohne_open and befehl[0] == GEOEFFNET and aktion == ENTRIEGELT:
                aktion = GEOEFFNET
            if befehl[0] == aktion:
                return SchlossAenderung(aktion, quelle, befehl[1] or benutzer)
            if befehl[0] == GEOEFFNET and aktion == ENTRIEGELT:
                # Verriegeltes Schloss: erst entriegeln, dann die Falle ziehen
                self.befehl = befehl
                return SchlossAenderung(aktion, quelle, befehl[1] or benutzer)
        if benutzer:
            return SchlossAenderung(aktion, QUELLE_HA, benutzer)
        return SchlossAenderung(aktion, QUELLE_SCHLOSS, am_schloss or None)
