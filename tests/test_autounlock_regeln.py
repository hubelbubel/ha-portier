"""Wann Auto-Unlock aufmacht: Ortung, Lücke, Signal und einmal je Heimkehr. Ohne HA."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from custom_components.portier.geraet import autounlock as u

T0 = datetime(2027, 1, 1, 12, 0)
ALEX, SAM = "alex", "sam"


class Haus:
    """Spielt Ortung und Signale mit einer Uhr in Minuten ab."""

    def __init__(self, **daten) -> None:
        self.w = u.Waechter()
        self.daten = u.AutoDaten(aktiv=True, testmodus=False, **daten)
        self.zeit = T0
        self.offen = False
        for person in (ALEX, SAM):
            self.w.ort(person, True, T0)
            self.w.gesehen(person, None, True, T0)

    def nach(self, minuten: float) -> Haus:
        self.zeit += timedelta(minutes=minuten)
        return self

    def ort(self, zu_hause: bool | None, person: str = ALEX) -> list[str]:
        self.w.ort(person, zu_hause, self.zeit)
        return self.pruefen()

    def ble(self, signal: int | None, person: str = ALEX, da: bool = True) -> list[str]:
        self.w.gesehen(person, signal, da, self.zeit)
        return self.pruefen()

    def auf(self, person: str | None = None) -> None:
        self.w.geoeffnet(person, self.zeit)

    def pruefen(self) -> list[str]:
        return [e.ergebnis for e in self.w.pruefen([ALEX, SAM], self.daten, self.offen, self.zeit)]


@pytest.fixture
def haus() -> Haus:
    """Alex ist seit 30 Minuten weg."""
    h = Haus()
    h.ort(False)
    return h.nach(30)


def test_erst_ortung_dann_handy(haus: Haus) -> None:
    assert haus.ort(True) == []
    assert haus.nach(1).ble(-85) == []
    assert haus.nach(0.2).ble(-66) == [u.AUFMACHEN]


def test_erst_handy_dann_ortung(haus: Haus) -> None:
    assert haus.ble(-60) == []
    assert haus.nach(2).ort(True) == [u.AUFMACHEN]


def test_nur_einmal_je_heimkehr(haus: Haus) -> None:
    haus.ort(True)
    assert haus.ble(-60) == [u.AUFMACHEN]
    haus.nach(1).ble(None)
    assert haus.nach(4).ble(-50) == []
    haus.ort(False)
    haus.nach(10).ble(None)
    haus.nach(20).ort(True)
    assert haus.ble(-60) == [u.AUFMACHEN]


def test_handy_im_flur_oeffnet_nie() -> None:
    """Die Ortung springt, das Handy liegt aber die ganze Zeit in der Nähe der Tür."""
    h = Haus()
    h.ble(-60)
    h.ort(False)
    h.nach(20).ble(-58)
    assert h.ort(True) == []
    assert h.nach(1).ble(-50) == []
    assert h.nach(10).pruefen() == [u.NICHT_GESEHEN]


def test_kurzer_aussetzer_ist_keine_luecke() -> None:
    h = Haus()
    h.ble(-60)
    h.ort(False)
    h.nach(10).ble(None)
    h.nach(1).ble(-60)
    assert h.ort(True) == []


def test_ohne_weggehen_nichts() -> None:
    h = Haus()
    assert h.nach(60).ble(-50) == []
    assert h.nach(20).pruefen() == []


def test_zu_kurz_weg() -> None:
    h = Haus()
    h.ort(False)
    h.nach(4).ble(-60)
    assert h.ort(True) == [u.ZU_KURZ]
    assert h.nach(1).ble(-50) == []


@pytest.mark.parametrize(("vorher", "erwartet"), [(2, u.SCHON_OFFEN), (4, u.AUFMACHEN)])
def test_tuer_kurz_vorher_offen(haus: Haus, vorher: float, erwartet: str) -> None:
    """Jemand anderes hat geöffnet: 3 Minuten davor zählen, länger her nicht."""
    haus.auf(SAM)
    haus.nach(vorher).ble(-60)
    assert haus.ort(True) == [erwartet]


def test_finger_war_schneller_als_die_ortung(haus: Haus) -> None:
    haus.ble(-60)
    haus.nach(0.1).auf(ALEX)
    assert haus.nach(3).ort(True) == [u.SCHON_OFFEN]


def test_eigener_finger_zaehlt_laenger(haus: Haus) -> None:
    """Das Handy taucht erst 10 Minuten nach dem Finger auf, etwa aus dem Keller."""
    haus.auf(ALEX)
    haus.nach(10).ble(-60)
    assert haus.ort(True) == [u.SCHON_OFFEN]


def test_tuer_steht_offen(haus: Haus) -> None:
    haus.offen = True
    haus.ort(True)
    assert haus.ble(-60) == [u.SCHON_OFFEN]


def test_nicht_nah_genug(haus: Haus) -> None:
    haus.ort(True)
    assert haus.ble(-82) == []
    assert haus.nach(1).ble(-78) == []
    assert haus.nach(10).pruefen() == [u.ZU_SCHWACH]
    assert haus.ble(-50) == []


@pytest.mark.parametrize("fenster", [2, 10, 30])
def test_zeit_nach_der_heimkehr_einstellbar(fenster: int) -> None:
    for spaet, erwartet in ((-0.5, [u.AUFMACHEN]), (0.5, [])):
        h = Haus(fenster=fenster)
        h.ort(False)
        h.nach(30).ort(True)
        ablauf = h.nach(fenster + spaet).pruefen()
        assert ablauf == ([] if spaet < 0 else [u.NICHT_GESEHEN])
        assert h.ble(-60) == erwartet


def test_kurze_zeit_wartet_trotzdem_auf_die_ortung() -> None:
    h = Haus(fenster=2)
    h.ort(False)
    h.nach(30).ble(-60)
    assert h.nach(6).ort(True) == [u.AUFMACHEN]


def test_finger_nach_der_heimkehr_zaehlt_die_ganze_zeit() -> None:
    """Mit dem Finger hinein, das Handy kommt erst 24 Minuten später an der Tür vorbei."""
    h = Haus(fenster=30)
    h.ort(False)
    h.nach(30).ort(True)
    h.nach(1).auf(ALEX)
    assert h.nach(24).ble(-60) == [u.SCHON_OFFEN]


def test_ortung_bleibt_aus_dann_neue_heimkehr(haus: Haus) -> None:
    """Nur vorbeigegangen (oder das Signal abgespielt): bleibt zu, die echte Heimkehr zählt."""
    haus.ble(-60)
    assert haus.nach(11).pruefen() == [u.ORT_FEHLT]
    assert haus.nach(1).ort(True) == []
    haus.ort(False)
    haus.ble(None)
    haus.nach(30).ort(True)
    assert haus.ble(-60) == [u.AUFMACHEN]


def test_esp_war_weg_zaehlt_nicht_als_luecke(haus: Haus) -> None:
    haus.ble(None, da=False)
    haus.nach(20).ort(True)
    assert haus.ble(-60) == []


def test_unbekannter_ort_aendert_nichts(haus: Haus) -> None:
    haus.ort(None)
    haus.ort(True)
    assert haus.ble(-60) == [u.AUFMACHEN]


def test_zwei_kommen_zusammen() -> None:
    h = Haus()
    h.ort(False)
    h.ort(False, SAM)
    h.nach(30).ort(True)
    h.ort(True, SAM)
    h.w.gesehen(ALEX, -60, True, h.zeit)
    h.w.gesehen(SAM, -60, True, h.zeit)
    assert h.pruefen() == [u.AUFMACHEN, u.SCHON_OFFEN]


def test_signale_lesen() -> None:
    assert u.signale("1:-62 3:-80") == {1: -62, 3: -80}
    assert u.signale("keins") == {}
    assert u.signale("unavailable") is None
    assert u.signale(None) is None
