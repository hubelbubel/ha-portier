"""Nuki direkt am Tür-ESP: Aktion je Finger, Koppeln, Protokoll, Speicher in der Diagnose."""

from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import patch

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)

from custom_components.portier import geraet as g
from custom_components.portier.const import CONF_DEVICE, CONF_DOOR, CONF_LOCK, DOMAIN
from custom_components.portier.coordinator import PortierCoordinator

from .conftest import KNOTEN, Esp

KONTAKT = "binary_sensor.haustuer_kontakt"
# Rolle: (Plattform, Name in ESPHome, Startzustand)
NUKI = {
    "nuki": ("lock", "Nuki", "locked"),
    "nuki_koppeln": ("switch", "Nuki koppeln", "off"),
    "nuki_gekoppelt": ("binary_sensor", "Nuki gekoppelt", "on"),
    "nuki_verbunden": ("binary_sensor", "Nuki verbunden", "on"),
    "nuki_entkoppeln": ("button", "Nuki entkoppeln", "unknown"),
    "nuki_batterie": ("sensor", "Nuki Batterie", "80"),
    "nuki_signal": ("sensor", "Nuki Signal", "-61"),
    "finger_aktionen": ("sensor", "Finger Aktionen", "3:1 4:3"),
    "speicher_frei": ("sensor", "Speicher frei", "81920"),
    "speicher_tief": ("sensor", "Speicher Tiefststand", "51200"),
    "speicher_block": ("sensor", "Speicher größter Block", "40960"),
    "neustartgrund": ("sensor", "Neustartgrund", "Power On Reset"),
    "laufzeit": ("sensor", "Uptime", "3600"),
}


@pytest.fixture(autouse=True)
def ohne_warten() -> Iterator[None]:
    init = g.Einstellungen.__init__

    def ohne_nachlauf(self: g.Einstellungen, *args, **kwargs) -> None:
        init(self, *args, **{"tuer_nachlauf": 0, **kwargs})

    with (
        patch("custom_components.portier.nuki.BESTAETIGUNG", 0.05),
        patch.object(g.Einstellungen, "__init__", ohne_nachlauf),
    ):
        yield


@pytest.fixture
async def esp_nuki(hass: HomeAssistant, esp: Esp) -> Esp:
    """Der ESP mit der Datei ab Portier 0.14.0; er bestätigt jede Aktion wie das echte Gerät."""
    reg = er.async_get(hass)
    quelle = hass.config_entries.async_entries("esphome")[0]
    for rolle, (plattform, name, zustand) in NUKI.items():
        objekt = name.lower().replace(" ", "_").replace("ö", "o").replace("ß", "ss")
        esp.ids[rolle] = reg.async_get_or_create(
            plattform,
            "esphome",
            f"aa:bb:cc-{plattform}-{objekt}",
            suggested_object_id=f"{KNOTEN}_{objekt}",
            device_id=esp.device_id,
            config_entry=quelle,
            original_name=name,
            original_device_class="battery" if rolle == "nuki_batterie" else None,
        ).entity_id
        hass.states.async_set(
            esp.ids[rolle], zustand, {"supported_features": 1} if rolle == "nuki" else {}
        )
    hass.states.async_set(KONTAKT, "off")

    async def finger_aktion(call: ServiceCall) -> None:
        text = hass.states.get(esp.ids["finger_aktionen"]).state
        belegt = {k: g.FINGER_AKTIONEN.index(v) for k, v in (g.finger_aktionen(text) or {}).items()}
        belegt[call.data["finger_id"]] = call.data["aktion"]
        neu = " ".join(f"{k}:{v}" for k, v in sorted(belegt.items()) if v)
        hass.states.async_set(esp.ids["finger_aktionen"], neu or "nur Summer")

    hass.services.async_register("esphome", f"{KNOTEN}_finger_aktion", finger_aktion)
    return esp


@pytest.fixture
async def mit_nuki(hass: HomeAssistant, esp_nuki: Esp) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_DEVICE: esp_nuki.device_id,
            CONF_LOCK: esp_nuki.ids["nuki"],
            CONF_DOOR: KONTAKT,
        },
        unique_id=esp_nuki.device_id,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def portier(entry: MockConfigEntry) -> PortierCoordinator:
    return entry.runtime_data


async def finger(hass: HomeAssistant, esp: Esp, typ: str, finger_id: int, zeit: int = 1) -> None:
    esp.setzen(hass, "letzte_id", str(finger_id))
    esp.setzen(hass, "konfidenz", "170")
    esp.setzen(hass, "scan", f"2027-01-01T08:00:0{zeit}+00:00", event_type=typ)
    await hass.async_block_till_done()


async def schloss(hass: HomeAssistant, esp: Esp, *zustaende: str) -> None:
    for z in zustaende:
        esp.setzen(hass, "nuki", z, supported_features=1)
        await hass.async_block_till_done()


async def tuer_auf(hass: HomeAssistant) -> None:
    hass.states.async_set(KONTAKT, "on")
    await hass.async_block_till_done()


async def test_finger_oeffnet_nuki_ein_eintrag_und_tuer_in_ordnung(
    hass: HomeAssistant, mit_nuki: MockConfigEntry, esp_nuki: Esp
) -> None:
    v = portier(mit_nuki).verzeichnis
    sam = v.person_speichern("Sam")
    v.finger_zuordnen(3, sam.id, "links_daumen")
    await finger(hass, esp_nuki, "nuki_open", 3)
    await schloss(hass, esp_nuki, "unlocking", "unlocked")
    assert [(e.art, e.aktion, e.person_id) for e in v.ereignisse] == [
        (g.ZUGANG, g.GEOEFFNET, sam.id)
    ]
    await tuer_auf(hass)
    assert v.ereignisse[0].bewertung == g.TUER_OK
    assert v.ereignisse[0].bezug == v.ereignisse[1].id


async def test_finger_schliesst_ab_ist_kein_zugang(
    hass: HomeAssistant, mit_nuki: MockConfigEntry, esp_nuki: Esp
) -> None:
    v = portier(mit_nuki).verzeichnis
    await schloss(hass, esp_nuki, "unlocking", "unlocked")
    v.ereignisse.clear()
    await finger(hass, esp_nuki, "nuki_lock", 4)
    await schloss(hass, esp_nuki, "locking", "locked")
    (e,) = v.ereignisse
    assert (e.art, e.aktion, e.quelle, e.finger_id) == (
        g.SCHLOSS,
        g.VERRIEGELT,
        g.QUELLE_FINGER,
        4,
    )
    # Später zugeordnet: Auch dieser Eintrag bekommt den Namen
    sam = v.person_speichern("Sam")
    v.finger_zuordnen(4, sam.id, "links_klein")
    assert e.person_id == sam.id
    await tuer_auf(hass)
    assert v.ereignisse[0].bewertung == g.TUER_EINBRUCH


async def test_nuki_reagiert_nicht(
    hass: HomeAssistant, mit_nuki: MockConfigEntry, esp_nuki: Esp
) -> None:
    v = portier(mit_nuki).verzeichnis
    await finger(hass, esp_nuki, "nuki_lock", 4)
    await schloss(hass, esp_nuki, "locking", "unknown")
    await finger(hass, esp_nuki, "nuki_failed", 4, zeit=2)
    assert [(e.aktion, e.finger_id) for e in v.ereignisse] == [
        (g.GESCHEITERT, 4),
        (g.VERRIEGELT, 4),
    ]
    titel, text = portier(mit_nuki)._text(v.ereignisse[0])
    assert titel == "Nuki hat nicht reagiert"
    assert text.startswith("Finger 4 · ")
    # Der gescheiterte Befehl darf die nächste Änderung am Schloss nicht verschlucken
    await schloss(hass, esp_nuki, "unlocked")
    assert (v.ereignisse[0].aktion, v.ereignisse[0].quelle) == (g.ENTRIEGELT, g.QUELLE_SCHLOSS)


async def test_falle_ziehen_bei_nur_zugezogener_tuer_ist_ein_zugang(
    hass: HomeAssistant, mit_nuki: MockConfigEntry, esp_nuki: Esp
) -> None:
    """Das Nuki am ESP meldet kein „open“: unlocked → unlocking → unlocked muss reichen."""
    v = portier(mit_nuki).verzeichnis
    await schloss(hass, esp_nuki, "unlocking", "unlocked", "unlocking", "unlocked")
    assert [e.aktion for e in v.ereignisse] == [g.ENTRIEGELT, g.ENTRIEGELT]
    await schloss(hass, esp_nuki, "unlocking", "unavailable", "unlocked")
    assert len(v.ereignisse) == 2  # nur neu verbunden


async def test_oeffnen_aus_portier_ein_eintrag_mit_falle(
    hass: HomeAssistant, mit_nuki: MockConfigEntry, esp_nuki: Esp, hass_ws_client
) -> None:
    aufrufe = async_mock_service(hass, "lock", "open")
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/schloss", "befehl": "oeffnen"})
    assert (await ws.receive_json())["success"]
    assert aufrufe[0].data["entity_id"] == esp_nuki.ids["nuki"]
    await schloss(hass, esp_nuki, "unlocking", "unlocked")
    (e,) = portier(mit_nuki).verzeichnis.ereignisse
    assert (e.aktion, e.quelle) == (g.GEOEFFNET, g.QUELLE_HA)


async def test_finger_aktion_am_esp_setzen(
    hass: HomeAssistant, mit_nuki: MockConfigEntry, esp_nuki: Esp, hass_ws_client
) -> None:
    ws = await hass_ws_client(hass)

    async def ruf(**nachricht):
        await ws.send_json_auto_id(nachricht)
        return await ws.receive_json()

    stand = (await ruf(type="portier/stand"))["result"]
    assert stand["nuki"]["finger"] == {"3": "nuki_oeffnen", "4": "nuki_abschliessen"}
    assert stand["nuki"]["in_portier"] is True
    assert (await ruf(type="portier/finger/aktion", finger_id=7, aktion="nuki_aufschliessen"))[
        "success"
    ]
    assert hass.states.get(esp_nuki.ids["finger_aktionen"]).state == "3:1 4:3 7:2"
    assert (await ruf(type="portier/finger/aktion", finger_id=3, aktion="summer"))["success"]
    assert portier(mit_nuki).nuki.finger == {4: "nuki_abschliessen", 7: "nuki_aufschliessen"}
    # Ist der ESP kurz weg, bleibt stehen, was er zuletzt gemeldet hat
    esp_nuki.setzen(hass, "finger_aktionen", "unavailable")
    await hass.async_block_till_done()
    assert portier(mit_nuki).nuki.finger[4] == "nuki_abschliessen"


async def test_finger_aktion_ohne_bestaetigung_ist_ein_fehler(
    hass: HomeAssistant, mit_nuki: MockConfigEntry, hass_ws_client
) -> None:
    async_mock_service(hass, "esphome", f"{KNOTEN}_finger_aktion")
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(
        {"type": "portier/finger/aktion", "finger_id": 9, "aktion": "nuki_oeffnen"}
    )
    assert (await ws.receive_json())["error"]["code"] == "finger_aktion_unbestaetigt"


async def test_koppeln_entkoppeln_und_uebernehmen(
    hass: HomeAssistant, entry: MockConfigEntry, esp_nuki: Esp, hass_ws_client
) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    an, aus = (async_mock_service(hass, "switch", d) for d in ("turn_on", "turn_off"))
    druck = async_mock_service(hass, "button", "press")
    assert portier(entry).stand()["nuki"]["in_portier"] is False
    ws = await hass_ws_client(hass)
    for befehl in ("koppeln", "abbrechen", "entkoppeln", "verwenden"):
        await ws.send_json_auto_id({"type": "portier/nuki", "befehl": befehl})
        assert (await ws.receive_json())["success"]
    assert [a[0].data["entity_id"] for a in (an, aus, druck)] == [
        esp_nuki.ids["nuki_koppeln"],
        esp_nuki.ids["nuki_koppeln"],
        esp_nuki.ids["nuki_entkoppeln"],
    ]
    await hass.async_block_till_done()
    assert portier(entry).schloss == esp_nuki.ids["nuki"]
    assert portier(entry).schloss_zubehoer["batterie"] == esp_nuki.ids["nuki_batterie"]
    assert portier(entry).stand()["nuki"]["in_portier"] is True


async def test_nur_administratoren(
    hass: HomeAssistant, mit_nuki: MockConfigEntry, hass_ws_client, hass_read_only_access_token
) -> None:
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    for nachricht in (
        {"type": "portier/nuki", "befehl": "entkoppeln"},
        {"type": "portier/finger/aktion", "finger_id": 3, "aktion": "summer"},
    ):
        await ws.send_json_auto_id(nachricht)
        assert (await ws.receive_json())["error"]["code"] == "unauthorized"


async def test_esp_ohne_nuki(hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client) -> None:
    assert portier(loaded).stand()["nuki"] is None
    ws = await hass_ws_client(hass)
    for nachricht in (
        {"type": "portier/nuki", "befehl": "koppeln"},
        {"type": "portier/finger/aktion", "finger_id": 3, "aktion": "nuki_oeffnen"},
    ):
        await ws.send_json_auto_id(nachricht)
        assert (await ws.receive_json())["error"]["code"] == "nuki_fehlt"


async def test_speicher_und_nuki_in_der_diagnose(
    hass: HomeAssistant, mit_nuki: MockConfigEntry, esp_nuki: Esp, hass_client
) -> None:
    ergebnis = await get_diagnostics_for_config_entry(hass, hass_client, mit_nuki)
    teil = ergebnis["portier"]["nuki_am_esp"]
    assert teil["esp"] == {
        "speicher_frei": "81920",
        "speicher_tief": "51200",
        "speicher_block": "40960",
        "neustartgrund": "Power On Reset",
        "laufzeit": "3600",
    }
    assert teil["gemeldet"] == "3:1 4:3"
    assert teil["zustand"]["nuki_gekoppelt"] == "on"
    # Auch als Entitäten, damit der Verlauf des Speichers dabei ist
    assert esp_nuki.ids["speicher_tief"] in str({k: v for k, v in ergebnis.items() if k != "portier"})
