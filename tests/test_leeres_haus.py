"""Alarm bei leerem Haus und Bilder von vor dem Öffnen."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import timedelta
from unittest.mock import AsyncMock, patch

from homeassistant.components.camera import Image
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.portier import geraet as g
from custom_components.portier.coordinator import PortierCoordinator
from custom_components.portier.vorlauf import Vorlauf

from .test_schloss import BILD, KONTAKT, SCHLOSS, mit_kontakt, nuki, ohne_warten, portier, setzen  # noqa: F401

GEORTET = {"device_trackers": ["device_tracker.handy"]}


def person(hass: HomeAssistant, name: str, zustand: str, geortet: bool = True) -> None:
    hass.states.async_set(f"person.{name}", zustand, GEORTET if geortet else {})


@pytest.fixture
def kamera() -> Iterator[AsyncMock]:
    bild = AsyncMock(return_value=BILD)
    with (
        patch("custom_components.portier.coordinator.async_get_image", bild),
        patch("custom_components.portier.vorlauf.async_get_image", bild),
    ):
        yield bild


@pytest.fixture
async def p(
    hass: HomeAssistant,
    mit_kontakt: MockConfigEntry,  # noqa: F811
    kamera: AsyncMock,
) -> PortierCoordinator:
    """Schloss offen (Tür nur zugezogen), beide Bewohner weg."""
    p = portier(mit_kontakt)
    p.verzeichnis.einstellungen.benachrichtigen = ["mobile_app_iphone"]
    hass.states.async_set(SCHLOSS, "unlocked", {"supported_features": 1})
    person(hass, "alex", "not_home")
    person(hass, "kim", "Arbeit")
    await hass.async_block_till_done()
    p.verzeichnis.ereignisse.clear()
    return p


async def test_leeres_haus_alarm_auch_bei_zugezogener_tuer(
    hass: HomeAssistant, p: PortierCoordinator
) -> None:
    nachrichten = async_mock_service(hass, "notify", "mobile_app_iphone")
    jetzt = hass.loop.time()
    p.vorlauf.bilder.clear()
    p.vorlauf.bilder.extend((jetzt - s, f"vor {s}".encode()) for s in (17, 11, 6, 1))
    await setzen(hass, KONTAKT, "on")
    await hass.async_block_till_done()
    t = p.verzeichnis.ereignisse[0]
    assert (t.bewertung, t.grund) == ("einbruch", "leer")
    assert (t.bilder, t.foto_zeiten) == (3, [0, -11, -6])
    assert p.bildpfad(t.id, 1).read_bytes() == b"vor 11"
    daten = nachrichten[0].data
    assert daten["message"].startswith("Es ist niemand zu Hause")
    assert daten["data"]["push"]["sound"]["critical"] == 1
    assert hass.states.get("event.portier_ereignis").attributes["grund"] == "leer"
    assert not p.vorlauf.laeuft  # Tür offen
    await setzen(hass, KONTAKT, "off")
    assert p.vorlauf.laeuft


@pytest.mark.parametrize(
    ("alex", "kim", "geortet"),
    [("home", "not_home", True), ("unknown", "not_home", True), ("not_home", "not_home", False)],
)
async def test_kein_alarm_wenn_jemand_da_ist_oder_der_ort_fehlt(
    hass: HomeAssistant, p: PortierCoordinator, alex: str, kim: str, geortet: bool
) -> None:
    nachrichten = async_mock_service(hass, "notify", "mobile_app_iphone")
    person(hass, "alex", alex, geortet)
    person(hass, "kim", kim, geortet)
    await hass.async_block_till_done()
    assert not p.vorlauf.laeuft
    await setzen(hass, KONTAKT, "on")
    await hass.async_block_till_done()
    assert p.verzeichnis.ereignisse[0].bewertung == "ohne_zugang"
    assert nachrichten == []


async def test_bewohner_ohne_handy_zaehlt_nicht(hass: HomeAssistant, p: PortierCoordinator) -> None:
    person(hass, "tablet", "unknown", geortet=False)
    assert p.haus_leer()
    assert p.anwesenheit()["tablet"] == "ohne_ortung"


async def test_abgeschaltet_kein_alarm_und_keine_bilder(
    hass: HomeAssistant, p: PortierCoordinator
) -> None:
    assert p.vorlauf.laeuft
    p.verzeichnis.einstellungen.vorher_fotos = False
    p.einstellungen_geaendert()
    assert not p.vorlauf.laeuft
    p.verzeichnis.einstellungen.alarm_leer = False
    await setzen(hass, KONTAKT, "on")
    await hass.async_block_till_done()
    assert p.verzeichnis.ereignisse[0].bewertung == "ohne_zugang"


def test_zugang_in_der_letzten_halben_stunde_und_nachpruefung() -> None:
    v = g.Verzeichnis()
    jetzt = dt_util.now()
    v.ereignis(g.ZUGANG, jetzt - timedelta(minutes=29))
    assert v.tuer_geoeffnet(jetzt, False, True).bewertung == g.TUER_OHNE
    spaeter = jetzt + timedelta(minutes=5)
    t = v.tuer_geoeffnet(spaeter, False, True)
    assert (t.bewertung, t.grund) == (g.TUER_EINBRUCH, g.GRUND_LEER)
    assert not v.tuer_nachpruefen(t, spaeter + timedelta(seconds=10), True)
    # Inzwischen meldet ein Handy „zu Hause“: kein Alarm
    assert v.tuer_nachpruefen(t, spaeter + timedelta(seconds=10), False)
    assert (t.bewertung, t.grund) == (g.TUER_OHNE, None)
    # Bei verriegeltem Schloss bleibt es beim Alarm, egal wer da ist
    t = v.tuer_geoeffnet(spaeter, True, False)
    assert not v.tuer_nachpruefen(t, spaeter + timedelta(seconds=10), False)
    assert t.grund == g.GRUND_VERRIEGELT


async def test_vorlauf_haelt_nur_neue_bilder_und_schont_die_kamera(
    hass: HomeAssistant, mit_kontakt: MockConfigEntry  # noqa: F811
) -> None:
    pausen: list[float] = []
    fertig = asyncio.Event()
    antworten = [Image("image/jpeg", b"a"), Image("image/jpeg", b"a"), HomeAssistantError("weg")]

    async def schlafen(_self: Vorlauf, sekunden: float) -> None:
        pausen.append(sekunden)
        if len(pausen) == 3:
            fertig.set()
            await asyncio.Event().wait()

    vorlauf = Vorlauf(hass, mit_kontakt, "camera.hof")
    with (
        patch("custom_components.portier.vorlauf.async_get_image", AsyncMock(side_effect=antworten)),
        patch.object(Vorlauf, "_warten", schlafen),
    ):
        vorlauf.setzen(True)
        async with asyncio.timeout(5):
            await fertig.wait()
        assert [b for _, b in vorlauf.bilder] == [b"a"]
        assert pausen == [5.0, 5.0, 60.0]
        vorlauf.setzen(False)
    assert not vorlauf.bilder
