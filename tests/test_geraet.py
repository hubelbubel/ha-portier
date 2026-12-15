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
    assert v.aufraeumen(JETZT) == [e] and e.bild is False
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
