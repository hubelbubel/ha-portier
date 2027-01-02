"""Auto-Unlock in Home Assistant: koppeln, öffnen, Testmodus, Protokoll, Diagnose."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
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
from custom_components.portier.const import CONF_DEVICE, CONF_DOOR, CONF_LOCK, DOMAIN
from custom_components.portier.coordinator import PortierCoordinator
from custom_components.portier.geraet import autounlock as u

from .conftest import KNOTEN, Esp

SCHLOSS = "lock.nuki"
KONTAKT = "binary_sensor.haustuer_kontakt"
HANDY = {
    "handy_signal": ("Handy Signal", "keins"),
    "handy_gekoppelt": ("Handys gekoppelt", "1"),
    "handy_kopplung": ("Handy Kopplung", "aus"),
}


@pytest.fixture(autouse=True)
def ohne_warten() -> Iterator[None]:
    """Die Uhr steht im Test, ein Warten auf den Nachlauf der Tür endete nie."""
    init = g.Einstellungen.__init__

    def ohne_nachlauf(self: g.Einstellungen, *args, **kwargs) -> None:
        init(self, *args, **{"tuer_nachlauf": 0, **kwargs})

    with patch.object(g.Einstellungen, "__init__", ohne_nachlauf):
        yield


@pytest.fixture
async def esp_handy(hass: HomeAssistant, esp: Esp) -> Esp:
    reg = er.async_get(hass)
    quelle = hass.config_entries.async_entries("esphome")[0]
    for rolle, (name, zustand) in HANDY.items():
        objekt = name.lower().replace(" ", "_")
        esp.ids[rolle] = reg.async_get_or_create(
            "sensor",
            "esphome",
            f"aa:bb:cc-{objekt}",
            suggested_object_id=f"{KNOTEN}_{objekt}",
            device_id=esp.device_id,
            config_entry=quelle,
            original_name=name,
        ).entity_id
        hass.states.async_set(esp.ids[rolle], zustand)
    for aktion in ("handy_koppeln", "handy_loeschen"):
        esp.aufrufe[aktion] = async_mock_service(hass, "esphome", f"{KNOTEN}_{aktion}")
    esp.aufrufe["notify"] = async_mock_service(hass, "notify", "mobile_app_iphone")
    hass.states.async_set(SCHLOSS, "locked", {"supported_features": 1})
    hass.states.async_set(KONTAKT, "off")
    ort(hass, "home")
    return esp


@pytest.fixture
def schloss_aufrufe(hass: HomeAssistant) -> Iterator[list[str]]:
    aufrufe: list[str] = []

    async def bedienen(call: ServiceCall) -> None:
        aufrufe.append(call.service)
        hass.states.async_set(SCHLOSS, "unlocking", {"supported_features": 1})
        zustand = "open" if call.service == "open" else "unlocked"
        hass.states.async_set(SCHLOSS, zustand, {"supported_features": 1})

    for dienst in ("open", "unlock"):
        hass.services.async_register("lock", dienst, bedienen)
    yield aufrufe


@pytest.fixture
async def p(hass: HomeAssistant, esp_handy: Esp, schloss_aufrufe: list[str]) -> PortierCoordinator:
    """Alex mit iPhone auf Platz 1, Auto-Unlock an, Testmodus wie ab Werk."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_DEVICE: esp_handy.device_id, CONF_LOCK: SCHLOSS, CONF_DOOR: KONTAKT},
        unique_id=esp_handy.device_id,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    portier: PortierCoordinator = entry.runtime_data
    alex = portier.verzeichnis.person_speichern("Alex")
    alex.geraete["iphone"] = 1
    portier.auto.neu_lesen(alex)
    portier.verzeichnis.einstellungen.benachrichtigen = ["mobile_app_iphone"]
    portier.auto.einstellen({"aktiv": True})
    return portier


def ort(hass: HomeAssistant, zustand: str) -> None:
    attrs = {"friendly_name": "Alex", "device_trackers": ["device_tracker.iphone"]}
    hass.states.async_set("person.alex", zustand, attrs)


async def weg(hass: HomeAssistant, uhr: FrozenDateTimeFactory, minuten: int = 30) -> None:
    ort(hass, "not_home")
    await hass.async_block_till_done()
    uhr.tick(timedelta(minutes=minuten))


async def heimkommen(hass: HomeAssistant, esp: Esp, signal: str = "1:-60") -> None:
    ort(hass, "home")
    await hass.async_block_till_done()
    esp.setzen(hass, "handy_signal", signal)
    await hass.async_block_till_done()


async def test_testmodus_meldet_nur(
    hass: HomeAssistant,
    p: PortierCoordinator,
    esp_handy: Esp,
    schloss_aufrufe: list[str],
    freezer: FrozenDateTimeFactory,
) -> None:
    await weg(hass, freezer)
    await heimkommen(hass, esp_handy)
    assert schloss_aufrufe == []
    (e,) = p.verzeichnis.ereignisse
    assert (e.art, e.aktion, e.testbetrieb) == (g.AUTO, None, True)
    assert p.verzeichnis.personen[e.person_id].name == "Alex"
    (nachricht,) = esp_handy.aufrufe["notify"]
    assert nachricht.data["title"] == "Test: Jetzt würde ich für Alex aufmachen"
    # Der Eintrag ist kein Zugang: Geht die Tür jetzt verriegelt auf, bleibt es ein Alarm
    assert p.verzeichnis.zugang_vor(dt_util.now()) is None


async def test_testmodus_trotz_auto_unlock_der_nuki_app(
    hass: HomeAssistant, p: PortierCoordinator, esp_handy: Esp, freezer: FrozenDateTimeFactory
) -> None:
    await weg(hass, freezer)
    hass.states.async_set(SCHLOSS, "unlocked", {"supported_features": 1})
    await heimkommen(hass, esp_handy)
    assert [e.art for e in p.verzeichnis.ereignisse] == [g.AUTO, g.SCHLOSS]


@pytest.mark.parametrize(
    ("aktion", "dienst", "im_protokoll"),
    [(u.OEFFNEN, "open", g.GEOEFFNET), (u.AUFSCHLIESSEN, "unlock", g.ENTRIEGELT)],
)
async def test_oeffnet_wirklich(  # noqa: PLR0917
    hass: HomeAssistant,
    p: PortierCoordinator,
    esp_handy: Esp,
    schloss_aufrufe: list[str],
    freezer: FrozenDateTimeFactory,
    aktion: str,
    dienst: str,
    im_protokoll: str,
) -> None:
    p.auto.einstellen({"testmodus": False, "aktion": aktion})
    await weg(hass, freezer)
    await heimkommen(hass, esp_handy)
    assert schloss_aufrufe == [dienst]
    (e,) = p.verzeichnis.ereignisse
    assert (e.art, e.aktion, e.quelle, e.wer) == (g.SCHLOSS, im_protokoll, g.QUELLE_AUTO, "Alex")
    hass.states.async_set(KONTAKT, "on")
    await hass.async_block_till_done()
    assert p.verzeichnis.ereignisse[0].bewertung == g.TUER_OK
    # Noch ein Signal ändert nichts mehr
    esp_handy.setzen(hass, "handy_signal", "1:-45")
    await hass.async_block_till_done()
    assert schloss_aufrufe == [dienst]


async def test_nach_dem_finger_nicht_mehr(
    hass: HomeAssistant,
    p: PortierCoordinator,
    esp_handy: Esp,
    schloss_aufrufe: list[str],
    freezer: FrozenDateTimeFactory,
) -> None:
    p.auto.einstellen({"testmodus": False})
    await weg(hass, freezer)
    esp_handy.setzen(hass, "handy_signal", "1:-50")
    await hass.async_block_till_done()
    p.ereignis_eintragen(g.ZUGANG, 3)
    freezer.tick(timedelta(minutes=2))
    ort(hass, "home")
    await hass.async_block_till_done()
    assert schloss_aufrufe == []
    assert p.auto.letzte[0].ergebnis == u.SCHON_OFFEN


async def test_ausgeschaltet_passiert_nichts(
    hass: HomeAssistant,
    p: PortierCoordinator,
    esp_handy: Esp,
    schloss_aufrufe: list[str],
    freezer: FrozenDateTimeFactory,
) -> None:
    p.auto.einstellen({"aktiv": False, "testmodus": False})
    await weg(hass, freezer)
    await heimkommen(hass, esp_handy)
    assert schloss_aufrufe == [] and p.verzeichnis.ereignisse == []


async def test_schloss_reagiert_nicht(
    hass: HomeAssistant, p: PortierCoordinator, esp_handy: Esp, freezer: FrozenDateTimeFactory
) -> None:
    p.auto.einstellen({"testmodus": False})

    async def kaputt(_call: ServiceCall) -> None:
        raise HomeAssistantError("keine Verbindung")

    hass.services.async_register("lock", "open", kaputt)
    await weg(hass, freezer)
    await heimkommen(hass, esp_handy)
    (e,) = p.verzeichnis.ereignisse
    assert (e.art, e.aktion, e.testbetrieb) == (g.AUTO, g.GESCHEITERT, False)
    assert esp_handy.aufrufe["notify"][0].data["title"] == "Auto-Unlock hat nicht geöffnet"


async def test_frist_laeuft_ohne_neue_meldung_ab(
    hass: HomeAssistant, p: PortierCoordinator, esp_handy: Esp, freezer: FrozenDateTimeFactory
) -> None:
    await weg(hass, freezer)
    await heimkommen(hass, esp_handy, "1:-88")
    assert not p.auto.letzte
    freezer.tick(timedelta(minutes=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert p.auto.letzte[0].ergebnis == u.ZU_SCHWACH
    assert p.stand()["auto"]["letzte"][0]["signal"] == -88


async def test_abgelaufener_gast_kommt_nicht_rein(
    hass: HomeAssistant,
    p: PortierCoordinator,
    esp_handy: Esp,
    schloss_aufrufe: list[str],
    freezer: FrozenDateTimeFactory,
) -> None:
    p.auto.einstellen({"testmodus": False})
    (alex,) = p.verzeichnis.personen.values()
    alex.gueltig_bis = "2020-01-01"
    await weg(hass, freezer)
    await heimkommen(hass, esp_handy)
    assert schloss_aufrufe == []


async def test_koppeln_bis_zum_platz(
    hass: HomeAssistant, p: PortierCoordinator, esp_handy: Esp
) -> None:
    (alex,) = p.verzeichnis.personen.values()
    # Platz 3 gehört niemandem mehr und wird frei gemacht
    esp_handy.setzen(hass, "handy_gekoppelt", "1 3")
    await p.auto.koppeln(alex.id, "watch")
    assert [c.data for c in esp_handy.aufrufe["handy_loeschen"]] == [{"platz": 3}]
    assert [c.data for c in esp_handy.aufrufe["handy_koppeln"]] == [{"platz": 2}]
    esp_handy.setzen(hass, "handy_kopplung", "wartet 2")
    await hass.async_block_till_done()
    assert p.stand()["auto"]["kopplung"]["status"] == "laeuft"
    esp_handy.setzen(hass, "handy_kopplung", "gekoppelt 2")
    await hass.async_block_till_done()
    assert alex.geraete == {"iphone": 1, "watch": 2}
    assert p.stand()["auto"]["kopplung"]["status"] == "fertig"


async def test_koppeln_misslingt_und_abbrechen(
    hass: HomeAssistant, p: PortierCoordinator, esp_handy: Esp
) -> None:
    (alex,) = p.verzeichnis.personen.values()
    await p.auto.koppeln(alex.id, "watch")
    esp_handy.setzen(hass, "handy_kopplung", "abgelaufen 2")
    await hass.async_block_till_done()
    assert p.auto.kopplung["status"] == "abgelaufen"
    assert "watch" not in alex.geraete
    await p.auto.koppeln(alex.id, "watch")
    await p.auto.abbrechen()
    assert esp_handy.aufrufe["handy_koppeln"][-1].data == {"platz": 0}


async def test_person_loeschen_nimmt_geraete_vom_esp(
    hass: HomeAssistant, p: PortierCoordinator, esp_handy: Esp
) -> None:
    (alex,) = p.verzeichnis.personen.values()
    await p.person_loeschen(alex.id)
    assert [c.data for c in esp_handy.aufrufe["handy_loeschen"]] == [{"platz": 1}]


async def test_websocket_und_rechte(
    hass: HomeAssistant, p: PortierCoordinator, hass_ws_client, hass_admin_user
) -> None:
    (alex,) = p.verzeichnis.personen.values()
    ws = await hass_ws_client(hass)

    async def senden(**daten) -> dict:
        await ws.send_json_auto_id(daten)
        return await ws.receive_json()

    gut = await senden(type="portier/auto/einstellungen", schwelle=-60, abwesend=10)
    assert gut["success"] and (p.verzeichnis.auto.schwelle, p.verzeichnis.auto.abwesend) == (
        -60,
        10,
    )
    assert not (await senden(type="portier/auto/einstellungen", schwelle=-10))["success"]
    assert p.verzeichnis.auto.fenster == 10  # wie vor der Einstellung
    for minuten, erlaubt in ((3, True), (1, False), (31, False)):
        antwort = await senden(type="portier/auto/einstellungen", fenster=minuten)
        assert antwort["success"] is erlaubt
    assert g.Verzeichnis.aus_dict(p.verzeichnis.als_dict()).auto.fenster == 3
    assert (await senden(type="portier/auto/bewohner", person_id=alex.id, ha_person="person.sam"))[
        "success"
    ]
    assert alex.ha_person == "person.sam"
    befehl = {"type": "portier/auto/geraet", "person_id": alex.id, "geraet": "iphone"}
    assert (await senden(**befehl, befehl="loeschen"))["success"]
    assert alex.geraete == {}
    hass_admin_user.groups = []
    assert (await senden(type="portier/auto/einstellungen", aktiv=False))["error"][
        "code"
    ] == "unauthorized"


async def test_ohne_schloss_nur_testmodus(hass: HomeAssistant, p: PortierCoordinator) -> None:
    with patch.object(p, "schloss", None), pytest.raises(HomeAssistantError):
        p.auto.einstellen({"testmodus": False})
    assert p.verzeichnis.auto.testmodus is True


async def test_speichern_und_laden(p: PortierCoordinator) -> None:
    kopie = g.Verzeichnis.aus_dict(p.verzeichnis.als_dict())
    assert kopie.auto == p.verzeichnis.auto
    assert next(iter(kopie.personen.values())).geraete == {"iphone": 1}


async def test_diagnose_ohne_namen(
    hass: HomeAssistant,
    p: PortierCoordinator,
    esp_handy: Esp,
    hass_client,
    freezer: FrozenDateTimeFactory,
) -> None:
    (alex,) = p.verzeichnis.personen.values()
    alex.ha_person = "person.alex"
    await weg(hass, freezer)
    await heimkommen(hass, esp_handy)
    daten = await get_diagnostics_for_config_entry(hass, hass_client, p.config_entry)
    auto = daten["portier"]["auto_unlock"]
    assert auto["gemeldet"]["handy_signal"] == "1:-60"
    assert auto["stand"]["letzte"][0]["ergebnis"] == u.AUFMACHEN
    text = str(daten["portier"]).lower()
    assert "alex" not in text, text[max(0, text.find("alex") - 150) : text.find("alex") + 50]


async def test_alter_esp_ohne_erkennung(loaded: MockConfigEntry) -> None:
    assert loaded.runtime_data.stand()["auto"] is None
