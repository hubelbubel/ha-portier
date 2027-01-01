"""Verzeichnis ohne Home Assistant: Zuordnung, freie IDs, Fehlversuche, Aufräumen."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.portier import geraet as g

JETZT = datetime(2026, 12, 15, 9, 0, tzinfo=ZoneInfo("Europe/Berlin"))


def test_freie_id_beachtet_altbestand_und_gesehene() -> None:
    v = g.Verzeichnis(altbestand=3)
    assert v.naechste_freie_id(200) == 3
    v.ereignis(g.ZUGANG, JETZT, finger_id=3)
    assert v.naechste_freie_id(200) == 4
    p = v.person_speichern("Alex")
    v.finger_zuordnen(5, p.id, "rechts_daumen")
    assert v.naechste_freie_id(200) == 4
    with pytest.raises(g.VerzeichnisFehler):
        v.naechste_freie_id(4)


def test_ereignis_kennt_person_und_finger() -> None:
    v = g.Verzeichnis()
    p = v.person_speichern("Sam")
    v.finger_zuordnen(7, p.id, "links_zeige")
    e = v.ereignis(g.ZUGANG, JETZT, finger_id=7, konfidenz=150)
    assert (e.person_id, e.finger, e.konfidenz) == (p.id, "links_zeige", 150)
    assert v.ohne_namen() == []
    v.ereignis(g.ZUGANG, JETZT, finger_id=9)
    assert v.ohne_namen() == [9]


def test_finger_wechselt_besitzer_und_doppelt_belegt() -> None:
    v = g.Verzeichnis()
    a, b = v.person_speichern("A"), v.person_speichern("B")
    v.finger_zuordnen(1, a.id, "rechts_daumen")
    v.finger_zuordnen(1, b.id, "links_daumen")
    assert a.finger == {} and b.finger == {"links_daumen": 1}
    with pytest.raises(g.VerzeichnisFehler, match="finger_belegt"):
        v.finger_zuordnen(2, b.id, "links_daumen")
    with pytest.raises(g.VerzeichnisFehler, match="name_fehlt"):
        v.person_speichern("  ")


def test_fehlversuche_zaehlen_wie_der_esp() -> None:
    v = g.Verzeichnis()
    v.ereignis(g.UNBEKANNT, JETZT - timedelta(minutes=30))
    v.ereignis(g.ZUGANG, JETZT - timedelta(minutes=20), finger_id=1)
    for minuten in (9, 5, 1):
        v.ereignis(g.UNBEKANNT, JETZT - timedelta(minutes=minuten))
    assert v.fehlversuche(JETZT) == 3
    v.ereignis(g.SPERRE, JETZT)
    assert v.fehlversuche(JETZT) == 0


def test_alte_fotos_und_abgelaufene_gaeste() -> None:
    v = g.Verzeichnis()
    e = v.ereignis(g.KLINGEL, JETZT - timedelta(days=40))
    e.bild = True
    assert v.aufraeumen(JETZT) == [e]
    gast = v.person_speichern("Gast", gueltig_bis="2026-12-14")
    v.finger_zuordnen(3, gast.id, "rechts_zeige")
    assert v.abgelaufene(date(2026, 12, 15)) == [gast]
    assert v.abgelaufene(date(2026, 12, 14)) == []


def test_speichern_und_laden() -> None:
    v = g.demo(JETZT)
    neu = g.Verzeichnis.aus_dict(v.als_dict())
    assert neu.als_dict() == v.als_dict()
    assert len(neu.personen) == 4 and neu.ereignisse


def test_protokoll_begrenzt() -> None:
    v = g.Verzeichnis()
    for _ in range(g.MAX_EREIGNISSE + 5):
        v.ereignis(g.KLINGEL, JETZT)
    assert len(v.ereignisse) == g.MAX_EREIGNISSE


def test_fotos_abgeschnittener_ereignisse_werden_geloescht() -> None:
    v = g.Verzeichnis()
    erstes = v.ereignis(g.KLINGEL, JETZT)
    erstes.bild, erstes.bilder = True, 3
    for _ in range(g.MAX_EREIGNISSE):
        v.ereignis(g.KLINGEL, JETZT)
    assert v.finde(erstes.id) is None
    v = g.Verzeichnis.aus_dict(v.als_dict())  # auch nach einem Neustart
    assert [(e.id, e.bilder) for e in v.aufraeumen(JETZT)] == [(erstes.id, 3)]
    assert v.aufraeumen(JETZT) == []


def test_schloss_verfolger_auto_unlock_und_falle() -> None:
    s = g.SchlossVerfolger()
    s.start("locked")
    t = JETZT
    assert s.zustand("unlocking", t) is None
    a = s.zustand("unlocked", t)
    assert (a.aktion, a.quelle, a.wer) == (g.ENTRIEGELT, g.QUELLE_SCHLOSS, None)
    assert s.zustand("unavailable", t) is None  # Funkloch: Zustand bleibt gemerkt
    assert s.zustand("unlocked", t) is None
    assert s.zustand("opening", t) is None
    assert s.zustand("open", t).aktion == g.GEOEFFNET
    assert s.zustand("unlocked", t) is None  # Nuki fällt nach dem Falle-Ziehen zurück
    assert s.zustand("locked", t, am_schloss="Keypad").wer == "Keypad"
    assert s.zustand("jammed", t).aktion == g.BLOCKIERT


def test_schloss_verfolger_nur_opening_dann_unlocked_ist_oeffnen() -> None:
    s = g.SchlossVerfolger()
    s.start("unlocked")
    s.zustand("opening", JETZT)
    assert s.zustand("unlocked", JETZT).aktion == g.GEOEFFNET


def test_schloss_verfolger_erster_zustand_zaehlt_nicht() -> None:
    s = g.SchlossVerfolger()
    s.start("unavailable")
    assert s.zustand("locked", JETZT) is None
    assert s.zustand("unlocked", JETZT) is not None


def test_schloss_befehl_aus_portier_traegt_den_benutzer() -> None:
    s = g.SchlossVerfolger()
    s.start("locked")
    s.befohlen(g.GEOEFFNET, "Sam", JETZT)
    # verriegelt: erst entriegeln, dann Falle ziehen; beides gehört zum Befehl
    assert s.zustand("unlocked", JETZT) == g.SchlossAenderung(g.ENTRIEGELT, g.QUELLE_HA, "Sam")
    assert s.zustand("open", JETZT) == g.SchlossAenderung(g.GEOEFFNET, g.QUELLE_HA, "Sam")
    # Befehl verbraucht: die nächste Änderung kommt vom Schloss
    assert s.zustand("locked", JETZT).quelle == g.QUELLE_SCHLOSS
    # Zu alter Befehl zählt nicht mehr
    s.befohlen(g.ENTRIEGELT, "Sam", JETZT)
    assert s.zustand("unlocked", JETZT + timedelta(minutes=5)).quelle == g.QUELLE_SCHLOSS


def test_schloss_ereignis_braucht_aktion() -> None:
    v = g.Verzeichnis()
    with pytest.raises(g.VerzeichnisFehler):
        v.ereignis(g.SCHLOSS, JETZT)
    with pytest.raises(g.VerzeichnisFehler):
        v.ereignis(g.ZUGANG, JETZT, aktion=g.VERRIEGELT)
    e = v.ereignis(g.SCHLOSS, JETZT, quelle=g.QUELLE_SCHLOSS, aktion=g.GEOEFFNET)
    assert g.Verzeichnis.aus_dict(v.als_dict()).ereignisse[0] == e


def test_alte_einstellungen_ohne_schloss_foto() -> None:
    v = g.Verzeichnis.aus_dict({"einstellungen": {"aufbewahrung_tage": 7}})
    assert v.einstellungen.schloss_foto == "bewegung"


def test_tuer_nach_finger_ist_in_ordnung_und_dauer() -> None:
    v = g.Verzeichnis()
    zugang = v.ereignis(g.ZUGANG, JETZT, finger_id=1)
    t = v.tuer_geoeffnet(JETZT + timedelta(seconds=8), verriegelt=False)
    assert (t.bewertung, t.bezug) == (g.TUER_OK, zugang.id)
    assert v.tuer_geschlossen(JETZT + timedelta(seconds=68)) is t
    assert t.dauer == 60
    assert v.tuer_geschlossen(JETZT + timedelta(seconds=90)) is None


def test_tuer_ohne_zugang_von_innen_oder_einbruch() -> None:
    v = g.Verzeichnis()
    v.ereignis(g.ZUGANG, JETZT, finger_id=1)
    spaeter = JETZT + g.TUER_FENSTER + timedelta(seconds=1)
    assert v.tuer_geoeffnet(spaeter, verriegelt=False).bewertung == g.TUER_OHNE
    assert v.tuer_geoeffnet(spaeter, verriegelt=True).bewertung == g.TUER_EINBRUCH
    # Verriegeln zählt nicht als Zugang
    v.ereignis(g.SCHLOSS, spaeter, quelle=g.QUELLE_SCHLOSS, aktion=g.VERRIEGELT)
    assert v.zugang_vor(spaeter) is None


def test_tuer_nachpruefen_wenn_das_schloss_spaet_meldet() -> None:
    v = g.Verzeichnis()
    t = v.tuer_geoeffnet(JETZT, verriegelt=True)
    assert t.bewertung == g.TUER_EINBRUCH
    s = v.ereignis(
        g.SCHLOSS, JETZT + timedelta(seconds=3), quelle=g.QUELLE_SCHLOSS, aktion=g.ENTRIEGELT
    )
    assert v.tuer_nachpruefen(t, JETZT + timedelta(seconds=10))
    assert (t.bewertung, t.bezug) == (g.TUER_OK, s.id)


def test_zuordnen_traegt_fruehere_eintraege_nach() -> None:
    v = g.Verzeichnis()
    alt = v.ereignis(g.ZUGANG, JETZT, finger_id=5)
    neu = v.ereignis(g.ZUGANG, JETZT + timedelta(hours=1), finger_id=5)
    sam = v.person_speichern("Sam")
    v.finger_zuordnen(5, sam.id, "rechts_zeige")
    assert (alt.person_id, alt.finger) == (sam.id, "rechts_zeige")
    assert neu.person_id == sam.id


def test_nachtragen_nicht_ueber_frueheren_besitzer_hinaus() -> None:
    v = g.Verzeichnis()
    alex = v.person_speichern("Alex")
    v.finger_zuordnen(5, alex.id, "links_daumen")
    von_alex = v.ereignis(g.ZUGANG, JETZT, finger_id=5)
    v.finger_entfernen(5)
    unbekannt = v.ereignis(g.ZUGANG, JETZT + timedelta(days=1), finger_id=5)
    sam = v.person_speichern("Sam")
    v.finger_zuordnen(5, sam.id, "rechts_zeige")
    assert unbekannt.person_id == sam.id
    assert von_alex.person_id == alex.id


def test_alte_daten_werden_beim_laden_nachgetragen() -> None:
    v = g.Verzeichnis()
    e = v.ereignis(g.ZUGANG, JETZT, finger_id=5)
    sam = v.person_speichern("Sam")
    sam.finger["rechts_zeige"] = 5  # so stand es in 0.4.0 gespeichert
    neu = g.Verzeichnis.aus_dict(v.als_dict())
    assert neu.alle_nachtragen() == 1
    assert neu.ereignisse[0].person_id == sam.id
    assert e.person_id is None


def test_zuordnung_loesen_laesst_den_finger_im_sensor() -> None:
    v = g.Verzeichnis()
    sam = v.person_speichern("Sam")
    v.finger_zuordnen(4, sam.id, "rechts_zeige")
    v.finger_loesen(4)
    assert sam.finger == {}
    assert v.ohne_namen() == [4]
    assert v.naechste_freie_id(200) == 0  # 4 bleibt belegt
    with pytest.raises(g.VerzeichnisFehler):
        v.finger_loesen(4)


def _am(tag: int, stunde: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, tag, stunde, minute, tzinfo=JETZT.tzinfo)


def test_auszug_zaehlt_nur_tage_mit_eintraegen() -> None:
    v = g.Verzeichnis()
    for tag in (1, 2, 5, 9, 14):
        v.ereignis(g.KLINGEL, _am(tag, 10))
        v.ereignis(g.POST, _am(tag, 11))
    v.ereignis(g.ZUGANG, _am(15, 8), finger_id=1)

    def tage(filter_: str, n: int) -> tuple[list[int], bool]:
        eintraege, _, weitere = v.auszug(filter_, n, JETZT)
        return [datetime.fromisoformat(e.zeit).day for e in eintraege], weitere

    assert tage("alle", 3) == ([15, 14, 14, 9, 9], True)
    assert tage("klingel", 3) == ([14, 9, 5], True)
    assert tage("klingel", 5) == ([14, 9, 5, 2, 1], False)
    assert tage("zugang", 3) == ([15], False)
    assert tage("schloss", 3) == ([], False)


def test_auszug_rechnet_tage_in_der_zeitzone_von_home_assistant() -> None:
    v = g.Verzeichnis()
    # 23:30 UTC ist in Berlin schon der nächste Tag
    v.ereignis(g.KLINGEL, datetime(2026, 12, 13, 23, 30, tzinfo=ZoneInfo("UTC")))
    v.ereignis(g.KLINGEL, _am(14, 10))
    eintraege, _, weitere = v.auszug("klingel", 1, JETZT)
    assert len(eintraege) == 2 and not weitere


def test_auszug_filter() -> None:
    v = g.Verzeichnis()
    zugang = v.ereignis(g.ZUGANG, _am(15, 7), finger_id=1)
    ok = v.tuer_geoeffnet(_am(15, 7, 1), verriegelt=False)
    v.ereignis(g.UNBEKANNT, _am(15, 7, 30))
    v.ereignis(g.SPERRE, _am(15, 7, 31))
    scharf = v.tuer_geoeffnet(_am(15, 8), verriegelt=False, scharf=True)
    eintraege, bezuege, _ = v.auszug("alle", 3, JETZT)
    # Die Öffnung nach Zugang steht beim Zugang, kommt aber für dessen Text mit
    assert ok not in eintraege and zugang in eintraege and bezuege == [ok]
    assert [e.art for e in v.auszug("unbekannt", 3, JETZT)[0]] == [g.SPERRE, g.UNBEKANNT]
    assert v.auszug("tuer", 3, JETZT)[:2] == ([scharf, ok], [zugang])
    assert v.auszug("anlage", 3, JETZT)[0] == [scharf]


def test_klingeln_mit_antwort_und_zahlen_der_woche() -> None:
    v = g.Verzeichnis()
    v.ereignis(g.KLINGEL, _am(1, 11))
    v.ereignis(g.KLINGEL, _am(12, 11))
    v.ereignis(g.ZUGANG, _am(12, 11, 6), finger_id=1)  # zu spät, keine Antwort
    v.ereignis(g.KLINGEL, _am(15, 8, 15))
    v.ereignis(g.SCHLOSS, _am(15, 8, 16), aktion=g.VERRIEGELT, quelle=g.QUELLE_SCHLOSS)
    antwort = v.ereignis(g.ZUGANG, _am(15, 8, 18), finger_id=1)
    assert v.auszug("klingel", 3, JETZT)[1] == [antwort]
    assert v.klingel_zahlen(JETZT) == {"heute": 1, "woche": 2, "verpasst": 1}


def test_aktuelle_heute_gestern_und_je_art_der_neueste() -> None:
    v = g.Verzeichnis()
    v.ereignis(g.ZUGANG, _am(3, 8), finger_id=1)
    alt = v.ereignis(g.ZUGANG, _am(4, 8), finger_id=1)
    gestern = v.ereignis(g.KLINGEL, _am(14, 0, 5))
    heute = v.ereignis(g.KLINGEL, _am(15, 8))
    assert v.aktuelle(JETZT) == [heute, gestern, alt]


def test_umfeld_eines_alten_eintrags() -> None:
    v = g.Verzeichnis()
    v.ereignis(g.POST, _am(3, 8))
    klingel = v.ereignis(g.KLINGEL, _am(3, 10))
    zugang = v.ereignis(g.ZUGANG, _am(3, 10, 2), finger_id=1)
    v.ereignis(g.POST, _am(3, 12))
    assert v.umfeld(klingel.id) == [zugang, klingel]
    with pytest.raises(g.VerzeichnisFehler, match="ereignis_unbekannt"):
        v.umfeld("weg")


def test_finger_aktionen_vom_esp_lesen() -> None:
    assert g.finger_aktionen("3:1 7:3 12:2") == {
        3: "nuki_oeffnen",
        7: "nuki_abschliessen",
        12: "nuki_aufschliessen",
    }
    assert g.finger_aktionen("nur Summer") == {}
    assert g.finger_aktionen("unavailable") is None
    assert g.finger_aktionen("5:9") == {}
