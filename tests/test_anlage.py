"""Alarmanlage: scharf und unscharf, Melder, Saugroboter, Haustür, Licht und Ton."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from typing import Any
from unittest.mock import patch

from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)

from custom_components.portier import geraet as g
from custom_components.portier.coordinator import PortierCoordinator
from custom_components.portier.geraet import anlage as a

from .test_schloss import KONTAKT, SCHLOSS, mit_kontakt, nuki, ohne_warten, portier, setzen  # noqa: F401

ENTITAET = "alarm_control_panel.portier_alarmanlage"
FLUR, KUECHE, BAD = (f"binary_sensor.{n}_bewegung" for n in ("flur", "kueche", "bad"))
ROBOTER = "vacuum.eg"


@contextmanager
def fehler(schluessel: str) -> Iterator[None]:
    with pytest.raises(ServiceValidationError) as err:
        yield
    assert err.value.translation_key == schluessel


class Uhr:
    """Stellt die Uhr vor, für Fristen und für die Regeln."""

    def __init__(self, hass: HomeAssistant, freezer: Any) -> None:
        self.hass, self.freezer = hass, freezer

    async def __call__(self, sekunden: float) -> None:
        self.freezer.tick(sekunden)
        async_fire_time_changed(self.hass)
        await self.hass.async_block_till_done()


@pytest.fixture
def uhr(hass: HomeAssistant, freezer: Any) -> Uhr:
    return Uhr(hass, freezer)


@pytest.fixture
def nachrichten(hass: HomeAssistant) -> list[ServiceCall]:
    return async_mock_service(hass, "notify", "mobile_app_iphone")


@pytest.fixture
async def p(
    hass: HomeAssistant,
    mit_kontakt: MockConfigEntry,  # noqa: F811
    nachrichten: list[ServiceCall],
) -> PortierCoordinator:
    """Anlage eingeschaltet, sofort scharf, ohne Licht und Ton, drei Melder."""
    p = portier(mit_kontakt)
    p.verzeichnis.einstellungen.benachrichtigen = ["mobile_app_iphone"]
    p.verzeichnis.einstellungen.schloss_foto = "aus"  # wartet sonst, und hier steht die Uhr
    for melder in (FLUR, KUECHE, BAD):
        hass.states.async_set(melder, "off", {"device_class": "motion", "friendly_name": melder[14:18]})
    hass.states.async_set(SCHLOSS, "unlocked", {"supported_features": 1})
    await hass.async_block_till_done()
    p.anlage.einstellen(
        {"aktiv": True, "melder": {FLUR: True, KUECHE: True, BAD: False}, "verzoegerung": 0, "licht": False}
    )
    p.einstellungen_geaendert()
    await hass.async_block_till_done()
    p.verzeichnis.ereignisse.clear()
    return p


async def bewegung(hass: HomeAssistant, melder: str) -> None:
    hass.states.async_set(melder, "off", {"friendly_name": melder[14:18]})
    await hass.async_block_till_done()
    hass.states.async_set(melder, "on", {"friendly_name": melder[14:18]})
    await hass.async_block_till_done()


def aktionen(p: PortierCoordinator) -> list[str | None]:
    return [e.aktion for e in reversed(p.verzeichnis.ereignisse) if e.art == g.ANLAGE]


async def schalten(hass: HomeAssistant, dienst: str, **daten: Any) -> None:
    await hass.services.async_call(
        "alarm_control_panel", dienst, {"entity_id": ENTITAET, **daten}, blocking=True
    )
    await hass.async_block_till_done()


# --- Regeln ohne Home Assistant -------------------------------------------------------


def test_erste_bewegung_meldet_die_zweite_ist_alarm() -> None:
    b, t = a.Bewegungen(), dt_util.now()
    assert b.bewegung(t, "flur") == a.AN_BEWEGUNG
    # Zwei Entitäten desselben Melders gleichzeitig sind eine Bewegung
    assert b.bewegung(t + timedelta(seconds=1), "flur") is None
    assert b.bewegung(t + timedelta(seconds=2), "kueche") == a.AN_ALARM
    assert b.bewegung(t + timedelta(seconds=11), "flur") == a.AN_ALARM
    # Nach 10 Minuten Ruhe fängt es von vorn an
    assert b.bewegung(t + timedelta(minutes=11), "flur") == a.AN_BEWEGUNG


def test_pin_nie_im_klartext_und_sperre_nach_fuenf_versuchen() -> None:
    d = a.AnlageDaten(pin=a.pin_verschluesseln("4711"))
    assert "4711" not in str(d) and "pin" not in d.ohne_pin() and d.ohne_pin()["pin_gesetzt"]
    assert a.pin_stimmt("4711", d.pin) and not a.pin_stimmt("4712", d.pin) and not a.pin_stimmt(None, d.pin)
    s, t = a.PinSperre(), dt_util.now()
    for _ in range(5):
        assert not s.gesperrt(t)
        s.versuch(False, t)
    assert s.gesperrt(t) and not s.gesperrt(t + timedelta(seconds=61))


def test_alte_daten_ohne_anlage_und_speichern() -> None:
    v = g.Verzeichnis.aus_dict({"einstellungen": {}})
    assert not v.anlage.aktiv
    v.anlage.melder = {FLUR: True}
    v.ereignis(g.ANLAGE, dt_util.now(), aktion=a.AN_BEWEGUNG, ort="Flur")
    assert g.Verzeichnis.aus_dict(v.als_dict()) == v
    with pytest.raises(g.VerzeichnisFehler):
        v.ereignis(g.ANLAGE, dt_util.now(), aktion=g.ENTRIEGELT)


# --- Schalten -------------------------------------------------------------------------


async def test_ab_werk_aus_und_ohne_entitaet(hass: HomeAssistant, mit_kontakt: MockConfigEntry) -> None:  # noqa: F811
    assert hass.states.get(ENTITAET) is None
    p = portier(mit_kontakt)
    with fehler("anlage_aus"):
        await p.anlage.scharf_schalten(None)
    p.anlage.einstellen({"aktiv": True})
    p.einstellungen_geaendert()
    await hass.async_block_till_done()
    assert hass.states.get(ENTITAET).state == "disarmed"
    p.anlage.einstellen({"aktiv": False})
    p.einstellungen_geaendert()
    await hass.async_block_till_done()
    assert hass.states.get(ENTITAET).state == "unavailable"


async def test_verzoegerung_und_neustart(
    hass: HomeAssistant, p: PortierCoordinator, uhr: Uhr, nachrichten: list[ServiceCall]
) -> None:
    p.anlage.einstellen({"verzoegerung": 60})
    await schalten(hass, "alarm_arm_away")
    assert hass.states.get(ENTITAET).state == "arming"
    # Beim Hinausgehen: Bewegung, Schloss und Tür stören nicht
    await bewegung(hass, FLUR)
    await setzen(hass, SCHLOSS, "locked")
    await setzen(hass, SCHLOSS, "unlocked")
    await setzen(hass, KONTAKT, "on")
    await setzen(hass, KONTAKT, "off")
    assert p.anlage.zustand == a.WIRD_SCHARF
    await uhr(61)
    assert hass.states.get(ENTITAET).state == "armed_away"
    assert aktionen(p) == [a.AN_SCHARF]
    assert not nachrichten
    entry = p.config_entry
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITAET).state == "armed_away"


async def test_offene_tuer_und_fehlender_melder_werden_gemeldet(
    hass: HomeAssistant, p: PortierCoordinator, nachrichten: list[ServiceCall]
) -> None:
    hass.states.async_set(KONTAKT, "on")
    hass.states.async_set(BAD, "unavailable", {"friendly_name": "Bad"})
    await hass.async_block_till_done()
    await schalten(hass, "alarm_arm_away")
    assert nachrichten[-1].data["message"].startswith("Haustür offen, Bad nicht erreichbar")


async def test_pin(hass: HomeAssistant, p: PortierCoordinator) -> None:
    p.anlage.einstellen({"pin": "4711"})
    p.einstellungen_geaendert()
    await hass.async_block_till_done()
    attrs = hass.states.get(ENTITAET).attributes
    assert (attrs["code_format"], attrs["code_arm_required"]) == ("number", False)
    await schalten(hass, "alarm_arm_away")
    for falsch in ({}, {"code": "1234"}):
        with fehler("pin_falsch"):
            await schalten(hass, "alarm_disarm", **falsch)
    # Scharf lässt sich die Funktion nicht ausschalten und die PIN nicht ändern
    for aenderung in ({"aktiv": False}, {"pin": None}):
        with fehler("anlage_erst_unscharf"):
            p.anlage.einstellen(aenderung)
    await schalten(hass, "alarm_disarm", code="4711")
    assert hass.states.get(ENTITAET).state == "disarmed"
    with fehler("pin_ungueltig"):
        p.anlage.einstellen({"pin": "12"})
    p.anlage.einstellen({"pin_scharf": True})
    p.einstellungen_geaendert()
    with pytest.raises(ServiceValidationError):
        await schalten(hass, "alarm_arm_away")
    await schalten(hass, "alarm_arm_away", code="4711")
    assert p.anlage.zustand == a.SCHARF


async def test_automatisch_nur_wenn_gewuenscht(hass: HomeAssistant, p: PortierCoordinator, uhr: Uhr) -> None:
    async def person(zustand: str) -> None:
        hass.states.async_set("person.alex", zustand, {"device_trackers": ["device_tracker.x"]})
        await hass.async_block_till_done()

    await person("home")
    await person("not_home")
    await uhr(400)
    assert p.anlage.zustand == a.UNSCHARF  # ab Werk aus
    p.anlage.einstellen({"automatisch": True})
    await person("home")
    await person("not_home")
    await uhr(200)
    await person("home")
    await uhr(200)
    assert p.anlage.zustand == a.UNSCHARF
    await person("not_home")
    await uhr(301)
    assert p.anlage.zustand == a.SCHARF
    # Die Putzhilfe kommt mit dem Finger: unscharf, und es bleibt dabei
    p.ereignis_eintragen(g.ZUGANG, 3)
    await uhr(400)
    assert p.anlage.zustand == a.UNSCHARF


# --- Bewegung -------------------------------------------------------------------------


async def test_erst_meldung_dann_alarm_dann_wieder_scharf(
    hass: HomeAssistant, p: PortierCoordinator, uhr: Uhr, nachrichten: list[ServiceCall]
) -> None:
    await bewegung(hass, FLUR)
    assert not aktionen(p)  # unscharf
    await schalten(hass, "alarm_arm_away")
    await bewegung(hass, FLUR)
    assert p.anlage.zustand == a.SCHARF
    assert nachrichten[-1].data["title"] == "Bewegung im Haus"
    assert "sound" not in nachrichten[-1].data["data"]["push"]
    assert nachrichten[-1].data["data"]["url"] == "/portier?ansicht=protokoll"
    await uhr(30)
    await bewegung(hass, KUECHE)
    assert hass.states.get(ENTITAET).state == "triggered"
    assert nachrichten[-1].data["title"] == "Alarm: Bewegung im Haus!"
    assert nachrichten[-1].data["data"]["push"]["sound"]["critical"] == 1
    assert hass.states.get("event.portier_ereignis").attributes["ort"] == "kuec"
    await uhr(181)
    assert hass.states.get(ENTITAET).state == "armed_away"
    assert aktionen(p) == [a.AN_SCHARF, a.AN_BEWEGUNG, a.AN_ALARM]


async def test_saugroboter_pausiert_nur_markierte_melder(
    hass: HomeAssistant, p: PortierCoordinator, uhr: Uhr
) -> None:
    hass.states.async_set(ROBOTER, "docked")  # eben erst erschienen, ist nicht gefahren
    await hass.async_block_till_done()
    assert not p.anlage.roboter_unterwegs()
    await schalten(hass, "alarm_arm_away")
    # Der Melder sieht den Roboter, bevor Home Assistant „cleaning“ kennt
    await bewegung(hass, FLUR)
    hass.states.async_set(ROBOTER, "cleaning")
    await uhr(6)
    await bewegung(hass, KUECHE)
    await uhr(6)
    assert aktionen(p) == [a.AN_SCHARF]
    assert p.anlage.pausiert == 2
    await bewegung(hass, BAD)  # nicht markiert, zählt immer
    assert aktionen(p) == [a.AN_SCHARF, a.AN_BEWEGUNG]
    hass.states.async_set(ROBOTER, "docked")
    await bewegung(hass, FLUR)
    await uhr(6)
    assert p.anlage.zustand == a.SCHARF  # zwei Minuten Nachlauf
    await uhr(125)
    await bewegung(hass, FLUR)
    await uhr(6)
    assert p.anlage.zustand == a.ALARM


# --- Testbetrieb ----------------------------------------------------------------------


async def test_testbetrieb_meldet_nur(
    hass: HomeAssistant, p: PortierCoordinator, uhr: Uhr, nachrichten: list[ServiceCall]
) -> None:
    lampen = async_mock_service(hass, "light", "turn_on")
    ton = async_mock_service(hass, "media_player", "play_media")
    hass.states.async_set("light.decke", "off", {"supported_color_modes": ["onoff"]})
    hass.states.async_set("media_player.bad", "idle", {"supported_features": 512})
    p.anlage.einstellen({"testbetrieb": True, "licht": True, "lautsprecher": ["media_player.bad"]})
    await schalten(hass, "alarm_arm_away")
    assert hass.states.get(ENTITAET).attributes["testbetrieb"] is True
    with fehler("anlage_erst_unscharf"):
        p.anlage.einstellen({"testbetrieb": False})
    await bewegung(hass, FLUR)
    assert nachrichten[-1].data["title"] == "Test: Bewegung im Haus"
    await uhr(30)
    await bewegung(hass, KUECHE)
    assert p.anlage.zustand == a.ALARM
    assert nachrichten[-1].data["title"] == "Test: Alarm, Bewegung im Haus"
    # Kommt an, aber nicht als kritische Mitteilung bei stummem Handy
    assert nachrichten[-1].data["data"]["push"] == {"interruption-level": "time-sensitive"}
    assert "channel" not in nachrichten[-1].data["data"]
    assert hass.states.get("event.portier_ereignis").attributes["testbetrieb"] is True
    await uhr(4)
    assert not lampen and not ton and not p.anlage.lampen.laeuft and not p.anlage.ton.laeuft
    await schalten(hass, "alarm_disarm")
    p.anlage.einstellen({"testbetrieb": False})
    await schalten(hass, "alarm_arm_away")
    assert not p.verzeichnis.ereignisse[0].testbetrieb


async def test_testbetrieb_an_der_haustuer(
    hass: HomeAssistant, p: PortierCoordinator, nachrichten: list[ServiceCall]
) -> None:
    p.anlage.einstellen({"testbetrieb": True})
    await schalten(hass, "alarm_arm_away")
    await setzen(hass, KONTAKT, "on")
    await hass.async_block_till_done()
    assert p.anlage.zustand == a.ALARM
    assert nachrichten[-1].data["title"] == "Test: Alarm, Haustür ohne Zugang geöffnet"
    assert "sound" not in nachrichten[-1].data["data"]["push"]


async def test_echter_tueralarm_bleibt_im_testbetrieb_laut(
    hass: HomeAssistant, p: PortierCoordinator, nachrichten: list[ServiceCall]
) -> None:
    p.anlage.einstellen({"testbetrieb": True})
    await setzen(hass, SCHLOSS, "locked")
    await schalten(hass, "alarm_arm_away")
    await setzen(hass, KONTAKT, "on")
    await hass.async_block_till_done()
    assert nachrichten[-1].data["title"] == "Haustür geöffnet – ohne Zugang!"
    assert nachrichten[-1].data["data"]["push"]["sound"]["critical"] == 1


def test_leeres_haus_geht_vor_testbetrieb() -> None:
    v, t = g.Verzeichnis(), dt_util.now()
    e = v.tuer_geoeffnet(t, False, leer=True, scharf=True, test=True)
    assert (e.grund, e.testbetrieb) == (g.GRUND_LEER, False)
    # Inzwischen ist jemand zu Hause: übrig bleibt der Test
    assert v.tuer_nachpruefen(e, t, leer=False, scharf=True, test=True)
    assert (e.bewertung, e.grund, e.testbetrieb) == (g.TUER_EINBRUCH, g.GRUND_SCHARF, True)
    # Unscharf geschaltet: kein Alarm mehr
    assert v.tuer_nachpruefen(e, t)
    assert (e.bewertung, e.testbetrieb) == (g.TUER_OHNE, False)


# --- Haustür --------------------------------------------------------------------------


async def test_tuer_ohne_zugang_ist_sofort_alarm(
    hass: HomeAssistant, p: PortierCoordinator, uhr: Uhr, nachrichten: list[ServiceCall]
) -> None:
    await schalten(hass, "alarm_arm_away")
    await setzen(hass, KONTAKT, "on")
    await hass.async_block_till_done()
    assert p.anlage.zustand == a.ALARM
    tuer = next(e for e in p.verzeichnis.ereignisse if e.art == g.TUER)
    assert (tuer.bewertung, tuer.grund) == (g.TUER_EINBRUCH, g.GRUND_SCHARF)
    assert nachrichten[-1].data["message"].startswith("Die Alarmanlage ist scharf")
    # Von innen aufgedrehtes Schloss beendet den Alarm nicht, der Finger schon
    await setzen(hass, SCHLOSS, "locked")
    await setzen(hass, SCHLOSS, "unlocked")
    assert p.anlage.zustand == a.ALARM
    p.ereignis_eintragen(g.ZUGANG, 1)
    assert p.anlage.zustand == a.UNSCHARF


async def test_tuer_wartet_auf_schloss_und_pin(hass: HomeAssistant, p: PortierCoordinator) -> None:
    p.verzeichnis.einstellungen.tuer_nachlauf = 5
    weiter = asyncio.Event()

    async def schlafen(_sekunden: float) -> None:
        await weiter.wait()

    await setzen(hass, SCHLOSS, "locked")
    await schalten(hass, "alarm_arm_away")
    with patch("custom_components.portier.coordinator.asyncio.sleep", schlafen):
        hass.states.async_set(KONTAKT, "on")
        for _ in range(5):
            await hass.async_add_executor_job(lambda: None)
        assert hass.states.get(ENTITAET).state == "pending"
        await bewegung_ohne_warten(hass, FLUR)
        hass.states.async_set(SCHLOSS, "unlocked", {"supported_features": 1})
        for _ in range(5):
            await hass.async_add_executor_job(lambda: None)
        assert p.anlage.zustand == a.UNSCHARF
        weiter.set()
        await hass.async_block_till_done()
    assert next(e for e in p.verzeichnis.ereignisse if e.art == g.TUER).bewertung == g.TUER_OK
    assert aktionen(p) == [a.AN_SCHARF, a.AN_UNSCHARF]


async def bewegung_ohne_warten(hass: HomeAssistant, melder: str) -> None:
    hass.states.async_set(melder, "off")
    hass.states.async_set(melder, "on")


async def test_ohne_bewertung_der_tuer_loest_die_frist_aus(p: PortierCoordinator, uhr: Uhr) -> None:
    await p.anlage.scharf_schalten(None)
    assert p.anlage.tuer_offen(10)
    await uhr(24)
    assert p.anlage.zustand == a.PRUEFT
    await uhr(2)
    assert p.anlage.zustand == a.ALARM


# --- Licht und Ton --------------------------------------------------------------------


@pytest.fixture
def schnell():
    with (
        patch("custom_components.portier.signale.TAKT", 0.02),
        patch("custom_components.portier.signale.NACHLAUF", 0.01),
        patch("custom_components.portier.signale.GEDULD", 0.1),
    ):
        yield


def lampen_nachbau(hass: HomeAssistant) -> list[tuple[str, dict[str, Any]]]:
    """Lampen, die sich wie echte verhalten: gemerkte Farbe, Attribute nur wenn an."""
    gemerkt: dict[str, dict[str, Any]] = {
        "light.bunt_an": {"color_mode": "hs", "brightness": 100, "hs_color": (200, 50), "rgb_color": (127, 212, 255)},
        "light.bunt_aus": {"color_mode": "hs", "brightness": 30, "hs_color": (30, 20), "rgb_color": (255, 230, 204)},
        "light.schalter": {"color_mode": "onoff"},
    }
    modi = {"light.schalter": ["onoff"]}
    rufe: list[tuple[str, dict[str, Any]]] = []

    def zeigen(e: str, an: bool) -> None:
        fest = {"supported_color_modes": modi.get(e, ["hs"]), "supported_features": 0}
        hass.states.async_set(e, "on" if an else "off", {**fest, **(gemerkt[e] if an else {})})

    async def an(call: ServiceCall) -> None:
        for e in call.data["entity_id"] if isinstance(call.data["entity_id"], list) else [call.data["entity_id"]]:
            rufe.append((e, dict(call.data)))
            if e == "light.kaputt":
                raise HomeAssistantError("weg")
            for k in ("brightness", "rgb_color", "hs_color"):
                if k in call.data:
                    gemerkt[e][k] = call.data[k]
            zeigen(e, True)

    async def aus(call: ServiceCall) -> None:
        e = call.data["entity_id"]
        if e != "light.kaputt":
            zeigen(e if isinstance(e, str) else e[0], False)

    hass.services.async_register("light", "turn_on", an)
    hass.services.async_register("light", "turn_off", aus)
    zeigen("light.bunt_an", True)
    zeigen("light.bunt_aus", False)
    zeigen("light.schalter", False)
    hass.states.async_set("light.kaputt", "off", {"supported_color_modes": ["onoff"]})
    hass.states.async_set("light.weg", "unavailable")
    hass.states.async_set("light.gruppe", "on", {"entity_id": ["light.bunt_an"]})
    return rufe


async def fertig(bedingung: Callable[[], bool]) -> None:
    async with asyncio.timeout(5):
        while not bedingung():  # noqa: ASYNC110
            await asyncio.sleep(0.01)


async def test_licht_blinkt_rot_und_kehrt_zurueck(hass: HomeAssistant, p: PortierCoordinator, schnell: None) -> None:
    rufe = lampen_nachbau(hass)
    with patch("custom_components.portier.alarmanlage.TEST_DAUER", 0.2):
        p.anlage.testen("licht", True)
    assert p.stand()["anlage"]["test"] == {"licht": True, "ton": False}
    await fertig(lambda: not p.anlage.lampen.laeuft)
    assert ("light.bunt_an", {"entity_id": "light.bunt_an", "brightness": 255, "rgb_color": (255, 0, 0)}) in rufe
    assert ("light.schalter", {"entity_id": "light.schalter"}) in rufe
    assert not {"light.weg", "light.gruppe"} & {e for e, _ in rufe}
    assert "light.kaputt" in p.anlage.lampen.fehler
    an = hass.states.get("light.bunt_an")
    assert (an.state, an.attributes["brightness"], an.attributes["hs_color"]) == ("on", 100, (200, 50))
    assert hass.states.get("light.bunt_aus").state == "off"
    assert hass.states.get("light.schalter").state == "off"
    # Die Lampe, die aus war, hat ihre alte Farbe behalten
    await hass.services.async_call("light", "turn_on", {"entity_id": "light.bunt_aus"}, blocking=True)
    assert hass.states.get("light.bunt_aus").attributes["brightness"] == 30
    assert hass.states.get("light.bunt_aus").attributes["hs_color"] == (30, 20)


async def test_abgewaehlte_lampe_bleibt_ruhig_und_unscharf_beendet(
    hass: HomeAssistant, p: PortierCoordinator, schnell: None
) -> None:
    rufe = lampen_nachbau(hass)
    p.anlage.einstellen({"licht": True, "licht_ohne": ["light.schalter"]})
    await p.anlage.scharf_schalten(None)
    p.anlage._ausloesen()
    await fertig(lambda: any("rgb_color" in d for _, d in rufe))
    with fehler("anlage_erst_unscharf"):
        p.anlage.testen("licht", True)
    await p.anlage.unscharf_schalten(None)
    await fertig(lambda: not p.anlage.lampen.laeuft)
    assert "light.schalter" not in {e for e, _ in rufe}
    assert hass.states.get("light.bunt_an").attributes["brightness"] == 100


async def test_ton_laut_und_danach_leise_wie_vorher(hass: HomeAssistant, p: PortierCoordinator, schnell: None) -> None:
    await hass.config.async_update(internal_url="http://192.168.1.5:8123")
    rufe: list[tuple[str, str, Any]] = []
    kann = {"supported_features": 4 | 512 | 4096}

    async def player(call: ServiceCall) -> None:
        e = call.data["entity_id"]
        e = e if isinstance(e, str) else e[0]
        rufe.append((e, call.service, call.data.get("volume_level", call.data.get("media_content_id"))))
        if call.service == "volume_set":
            hass.states.async_set(e, "playing", {**kann, "volume_level": call.data["volume_level"]})
        elif call.service == "play_media" and e.endswith("bad"):
            hass.states.async_set(e, "playing", {**kann, "volume_level": 0.3})
        elif call.service == "play_media":
            await asyncio.sleep(30)  # AirPlay: antwortet erst am Ende

    for dienst in ("volume_set", "play_media", "media_stop"):
        hass.services.async_register("media_player", dienst, player)
    hass.states.async_set("media_player.kueche", "idle", {**kann, "volume_level": 0.2})
    hass.states.async_set("media_player.bad", "off", kann)
    with fehler("test_ohne_ziel"):
        p.anlage.testen("ton", True)
    p.anlage.einstellen({"lautsprecher": ["media_player.kueche", "media_player.bad"], "lautstaerke": 80})
    with patch("custom_components.portier.alarmanlage.TEST_DAUER", 0.3):
        p.anlage.testen("ton", True)
    await fertig(lambda: not p.anlage.ton.laeuft)
    for raum, vorher in (("kueche", 0.2), ("bad", 0.3)):
        meine = [r[1:] for r in rufe if r[0] == f"media_player.{raum}"]
        assert ("volume_set", 0.8) in meine
        assert any(d == "play_media" and w.startswith("http://192.168.1.5:8123/portier_static/") for d, w in meine)
        assert meine[-2:] == [("media_stop", None), ("volume_set", vorher)]


async def test_alarmton_ohne_anmeldung_abrufbar(p: PortierCoordinator, hass_client_no_auth: Any) -> None:
    from custom_components.portier.signale import TON_DATEI

    antwort = await (await hass_client_no_auth()).get(TON_DATEI)
    assert antwort.status == 200
    assert len(await antwort.read()) > 100_000


# --- Panel und Diagnose ---------------------------------------------------------------


async def test_websocket_auswahl_und_einstellungen(
    hass: HomeAssistant, p: PortierCoordinator, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    hass.states.async_set("binary_sensor.fenster", "off", {"device_class": "window"})
    reg = er.async_get(hass)
    geraet = dr.async_get(hass).async_get_or_create(
        config_entry_id=p.config_entry.entry_id, identifiers={("x", "ring")}
    )
    led = reg.async_get_or_create("light", "x", "led", device_id=geraet.id, entity_category=EntityCategory.CONFIG)
    hass.states.async_set(led.entity_id, "off", {})
    hass.states.async_set("light.decke", "off", {"friendly_name": "Decke"})
    p.verzeichnis.anlage.melder["binary_sensor.frueher"] = True
    admin = await hass_ws_client(hass)

    async def senden(ws: Any, **msg: Any) -> dict[str, Any]:
        await ws.send_json_auto_id(msg)
        return await ws.receive_json()

    wahl = (await senden(admin, type="portier/anlage/auswahl"))["result"]
    assert {m["id"]: m["da"] for m in wahl["melder"]} == {FLUR: True, KUECHE: True, BAD: True, "binary_sensor.frueher": False}
    assert [z["name"] for z in wahl["licht"]] == ["Decke"]
    assert (await senden(admin, type="portier/anlage/einstellungen", pin="0815", dauer=60))["success"]
    antwort = await senden(admin, type="portier/anlage/einstellungen", dauer=5)
    assert not antwort["success"]
    stand = (await senden(admin, type="portier/stand"))["result"]["anlage"]
    assert stand["pin_gesetzt"] and "pin" not in stand and stand["dauer"] == 60
    gast = await hass_ws_client(hass, hass_read_only_access_token)
    for befehl in ({"type": "portier/anlage/auswahl"}, {"type": "portier/anlage/test", "was": "ton", "an": True}):
        assert (await senden(gast, **befehl))["error"]["code"] == "unauthorized"
    assert (await senden(gast, type="portier/anlage/schalten", scharf=True))["success"]
    antwort = await senden(gast, type="portier/anlage/schalten", scharf=False, pin="1111")
    assert antwort["error"]["code"] == "pin_falsch"
    assert (await senden(gast, type="portier/anlage/schalten", scharf=False, pin="0815"))["success"]


async def test_diagnose_ohne_pin(hass: HomeAssistant, p: PortierCoordinator, hass_client: Any) -> None:
    p.anlage.einstellen({"pin": "4711"})
    d = await get_diagnostics_for_config_entry(hass, hass_client, p.config_entry)
    text = str(d)
    assert "4711" not in text and p.verzeichnis.anlage.pin not in text
    assert "'wegen_saugroboter_uebergangen': 0" in text
