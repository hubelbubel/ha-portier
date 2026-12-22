"""Türschloss (Nuki) in Portier: Bedienung, Protokoll, Foto nach Bewegung."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock, patch

from homeassistant.components.camera import Image
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import Context, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.portier import geraet as g
from custom_components.portier.const import (
    CONF_CAMERA,
    CONF_DEVICE,
    CONF_DOOR,
    CONF_LOCK,
    CONF_MAILBOX,
    CONF_MOTION,
    DOMAIN,
)
from custom_components.portier.coordinator import PortierCoordinator

from .conftest import Esp

BILD = Image("image/jpeg", b"\xff\xd8jpeg")
SCHLOSS = "lock.nuki_haustuer"
TUER = "binary_sensor.nuki_haustuer_tuer"
BATTERIE = "sensor.nuki_haustuer_batterie"
BEWEGUNG = "binary_sensor.einfahrt_bewegung"
KONTAKT = "binary_sensor.haustuer_kontakt"


_INIT = g.Einstellungen.__init__


def _ohne_nachlauf(self: g.Einstellungen, *args, **kwargs) -> None:
    _INIT(self, *args, **{"tuer_nachlauf": 0, **kwargs})


@pytest.fixture(autouse=True)
def ohne_warten():
    with (
        patch("custom_components.portier.coordinator.SCHLOSS_SERIE", (0, 0)),
        patch("custom_components.portier.coordinator.SCHLOSS_WARTEN", 0.05),
        patch.object(g.Einstellungen, "__init__", _ohne_nachlauf),
    ):
        yield


@pytest.fixture
async def nuki(hass: HomeAssistant) -> None:
    """Ein Nuki wie von der Nuki-Integration: Schloss, Türsensor, Batterie an einem Gerät."""
    quelle = MockConfigEntry(domain="nuki")
    quelle.add_to_hass(hass)
    geraet = dr.async_get(hass).async_get_or_create(
        config_entry_id=quelle.entry_id, identifiers={("nuki", "123")}, name="Haustür"
    )
    reg = er.async_get(hass)
    for plattform, objekt, klasse in (
        ("lock", "nuki_haustuer", None),
        ("binary_sensor", "nuki_haustuer_tuer", "door"),
        ("sensor", "nuki_haustuer_batterie", "battery"),
    ):
        reg.async_get_or_create(
            plattform,
            "nuki",
            objekt,
            suggested_object_id=objekt,
            device_id=geraet.id,
            config_entry=quelle,
            original_device_class=klasse,
        )
    hass.states.async_set(SCHLOSS, "locked", {"supported_features": 1, "friendly_name": "Haustür"})
    hass.states.async_set(TUER, "off")
    hass.states.async_set(BATTERIE, "80")
    hass.states.async_set(BEWEGUNG, "off")
    hass.states.async_set(KONTAKT, "off")


@pytest.fixture
async def mit_schloss(hass: HomeAssistant, esp: Esp, nuki: None) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_DEVICE: esp.device_id,
            CONF_CAMERA: "camera.haustuer",
            CONF_LOCK: SCHLOSS,
            CONF_MOTION: BEWEGUNG,
        },
        unique_id=esp.device_id,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def portier(entry: MockConfigEntry) -> PortierCoordinator:
    return entry.runtime_data


async def setzen(hass: HomeAssistant, entity_id: str, zustand: str, **kw) -> None:
    alt = hass.states.get(entity_id)
    hass.states.async_set(entity_id, zustand, alt.attributes if alt else None, **kw)
    await hass.async_block_till_done()


async def test_zubehoer_am_geraet_gefunden(hass: HomeAssistant, mit_schloss: MockConfigEntry) -> None:
    stand = portier(mit_schloss).stand()["schloss"]
    assert stand["tuer"] == TUER
    assert stand["batterie"] == BATTERIE
    assert stand["kann_oeffnen"] is True
    assert portier(mit_schloss).ausloeser == [BEWEGUNG, TUER]


async def test_auto_unlock_ohne_bewegung_kein_foto_mit_bewegung_foto(
    hass: HomeAssistant, mit_schloss: MockConfigEntry
) -> None:
    p = portier(mit_schloss)
    kamera = AsyncMock(return_value=BILD)
    with (
        patch("custom_components.portier.coordinator.async_get_image", kamera),
        patch("custom_components.portier.coordinator.SCHLOSS_WARTEN", 30),
    ):
        hass.states.async_set(SCHLOSS, "unlocked", hass.states.get(SCHLOSS).attributes)
        for _ in range(5):
            await asyncio.sleep(0)
        e = p.verzeichnis.ereignisse[0]
        assert (e.art, e.aktion, e.quelle) == ("schloss", "entriegelt", "schloss")
        assert e.bild is False  # niemand vor der Tür: wartet
        assert kamera.await_count == 0
        await setzen(hass, BEWEGUNG, "on")
        await hass.async_block_till_done()
    assert e.bild is True
    assert e.bilder == 2
    ereignis = hass.states.get("event.portier_ereignis")
    assert ereignis.attributes["event_type"] == "schloss"
    assert ereignis.attributes["aktion"] == "entriegelt"


async def test_bewegung_schon_da_foto_sofort(hass: HomeAssistant, mit_schloss: MockConfigEntry) -> None:
    await setzen(hass, BEWEGUNG, "on")
    with patch("custom_components.portier.coordinator.async_get_image", AsyncMock(return_value=BILD)):
        await setzen(hass, SCHLOSS, "unlocked")
        await hass.async_block_till_done()
    assert portier(mit_schloss).verzeichnis.ereignisse[0].bild is True


async def test_verriegeln_ohne_foto(hass: HomeAssistant, mit_schloss: MockConfigEntry) -> None:
    await setzen(hass, BEWEGUNG, "on")
    kamera = AsyncMock(return_value=BILD)
    with patch("custom_components.portier.coordinator.async_get_image", kamera):
        await setzen(hass, SCHLOSS, "unlocked")
        await setzen(hass, SCHLOSS, "locked")
        await hass.async_block_till_done()
    e = portier(mit_schloss).verzeichnis.ereignisse[0]
    assert (e.aktion, e.bild) == ("verriegelt", False)


async def test_foto_aus(hass: HomeAssistant, mit_schloss: MockConfigEntry) -> None:
    portier(mit_schloss).verzeichnis.einstellungen.schloss_foto = "aus"
    await setzen(hass, BEWEGUNG, "on")
    kamera = AsyncMock(return_value=BILD)
    with patch("custom_components.portier.coordinator.async_get_image", kamera):
        await setzen(hass, SCHLOSS, "unlocked")
        await hass.async_block_till_done()
    assert kamera.await_count == 0


async def test_bedienen_im_panel_mit_benutzer(
    hass: HomeAssistant, mit_schloss: MockConfigEntry, hass_ws_client, hass_admin_user
) -> None:
    aufrufe = {d: async_mock_service(hass, "lock", d) for d in ("lock", "unlock", "open")}
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/schloss", "befehl": "oeffnen"})
    antwort = await ws.receive_json()
    assert antwort["success"], antwort
    assert aufrufe["open"][0].data == {"entity_id": SCHLOSS}
    # Das Schloss meldet sich später, ohne Benutzer im Kontext
    await setzen(hass, SCHLOSS, "unlocked")
    await setzen(hass, SCHLOSS, "open")
    await setzen(hass, SCHLOSS, "unlocked")
    arten = [(e.aktion, e.quelle, e.wer) for e in portier(mit_schloss).verzeichnis.ereignisse]
    name = hass_admin_user.name
    assert arten == [("geoeffnet", "ha", name), ("entriegelt", "ha", name)]
    await ws.send_json_auto_id({"type": "portier/schloss", "befehl": "verriegeln"})
    assert (await ws.receive_json())["success"]
    assert len(aufrufe["lock"]) == 1


async def test_dashboard_mit_benutzer_im_kontext(
    hass: HomeAssistant, mit_schloss: MockConfigEntry, hass_admin_user
) -> None:
    await setzen(hass, SCHLOSS, "unlocked", context=Context(user_id=hass_admin_user.id))
    e = portier(mit_schloss).verzeichnis.ereignisse[0]
    assert (e.quelle, e.wer) == ("ha", hass_admin_user.name)


async def test_ohne_falle_kein_oeffnen(
    hass: HomeAssistant, mit_schloss: MockConfigEntry, hass_ws_client
) -> None:
    hass.states.async_set(SCHLOSS, "locked", {"supported_features": 0})
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/schloss", "befehl": "oeffnen"})
    antwort = await ws.receive_json()
    assert not antwort["success"]


async def test_ohne_schloss_fehler(hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/schloss", "befehl": "entriegeln"})
    antwort = await ws.receive_json()
    assert not antwort["success"]
    assert portier(loaded).stand()["schloss"] is None


async def test_nachricht_beim_oeffnen_nicht_beim_verriegeln(
    hass: HomeAssistant, mit_schloss: MockConfigEntry
) -> None:
    nachrichten = async_mock_service(hass, "notify", "mobile_app_iphone")
    einst = portier(mit_schloss).verzeichnis.einstellungen
    einst.benachrichtigen = ["mobile_app_iphone"]
    einst.benachrichtigen_bei = [g.SCHLOSS]
    einst.schloss_foto = "aus"
    await setzen(hass, SCHLOSS, "unlocked")
    await setzen(hass, SCHLOSS, "locked")
    await hass.async_block_till_done()
    assert [n.data["title"] for n in nachrichten] == ["Haustür entriegelt"]


async def test_demo_schloss(hass: HomeAssistant, hass_ws_client) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_DEVICE: "demo"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/schloss", "befehl": "oeffnen"})
    assert (await ws.receive_json())["success"]
    p = portier(entry)
    assert p.verzeichnis.ereignisse[0].aktion == "geoeffnet"
    assert p.stand()["schloss"]["demo_zustand"] == "unlocked"


async def test_einrichten_mit_schloss(hass: HomeAssistant, esp: Esp, nuki: None) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_DEVICE: esp.device_id, CONF_LOCK: "lock.gibtsnicht"}
    )
    assert result["errors"] == {CONF_LOCK: "schloss_fehlt"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_DEVICE: esp.device_id, CONF_LOCK: SCHLOSS, CONF_MOTION: BEWEGUNG}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_LOCK] == SCHLOSS


@pytest.fixture
async def mit_kontakt(hass: HomeAssistant, esp: Esp, nuki: None) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_DEVICE: esp.device_id,
            CONF_CAMERA: "camera.haustuer",
            CONF_LOCK: SCHLOSS,
            CONF_DOOR: KONTAKT,
        },
        unique_id=esp.device_id,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_eigener_kontakt_vor_dem_des_schlosses(
    hass: HomeAssistant, mit_kontakt: MockConfigEntry
) -> None:
    p = portier(mit_kontakt)
    assert p.kontakt == KONTAKT
    assert p.stand()["tuerkontakt"] == KONTAKT


async def test_tuer_nach_entriegeln_in_ordnung(hass: HomeAssistant, mit_kontakt: MockConfigEntry) -> None:
    p = portier(mit_kontakt)
    p.verzeichnis.einstellungen.schloss_foto = "aus"
    await setzen(hass, SCHLOSS, "unlocked")
    await setzen(hass, KONTAKT, "on")
    await hass.async_block_till_done()
    t = p.verzeichnis.ereignisse[0]
    assert (t.art, t.bewertung, t.bezug) == ("tuer", "ok", p.verzeichnis.ereignisse[1].id)
    assert t.bild is False  # „Tür geöffnet“ ist nicht bei den Fotos gewählt
    await setzen(hass, KONTAKT, "off")
    assert t.dauer is not None
    ereignis = hass.states.get("event.portier_ereignis")
    assert ereignis.attributes["event_type"] == "tuer"
    assert ereignis.attributes["bewertung"] == "ok"


async def test_einbruch_bei_verriegeltem_schloss_mit_foto_und_alarm(
    hass: HomeAssistant, mit_kontakt: MockConfigEntry
) -> None:
    nachrichten = async_mock_service(hass, "notify", "mobile_app_iphone")
    p = portier(mit_kontakt)
    p.verzeichnis.einstellungen.benachrichtigen = ["mobile_app_iphone"]
    p.verzeichnis.einstellungen.benachrichtigen_bei = []  # Alarm kommt trotzdem
    with patch("custom_components.portier.coordinator.async_get_image", AsyncMock(return_value=BILD)):
        await setzen(hass, KONTAKT, "on")
        await hass.async_block_till_done()
    t = p.verzeichnis.ereignisse[0]
    assert (t.bewertung, t.bild) == ("einbruch", True)
    assert nachrichten[0].data["title"] == "Haustür geöffnet – ohne Zugang!"
    assert nachrichten[0].data["data"]["push"]["sound"]["critical"] == 1


async def test_von_innen_ohne_alarm(hass: HomeAssistant, mit_kontakt: MockConfigEntry) -> None:
    nachrichten = async_mock_service(hass, "notify", "mobile_app_iphone")
    p = portier(mit_kontakt)
    p.verzeichnis.einstellungen.benachrichtigen = ["mobile_app_iphone"]
    hass.states.async_set(SCHLOSS, "unlocked", {"supported_features": 1})
    await hass.async_block_till_done()
    p.verzeichnis.ereignisse.clear()
    with patch("custom_components.portier.coordinator.async_get_image", AsyncMock(return_value=BILD)):
        await setzen(hass, KONTAKT, "on")
        await hass.async_block_till_done()
    assert p.verzeichnis.ereignisse[0].bewertung == "ohne_zugang"
    assert nachrichten == []


BRIEFKASTEN = "binary_sensor.briefkasten_klappe"


@pytest.fixture
async def mit_briefkasten(hass: HomeAssistant, esp: Esp) -> MockConfigEntry:
    hass.states.async_set(BRIEFKASTEN, "off")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_DEVICE: esp.device_id, CONF_CAMERA: "camera.haustuer", CONF_MAILBOX: BRIEFKASTEN},
        unique_id=esp.device_id,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_post_mit_foto_nachricht_und_sperrzeit(
    hass: HomeAssistant, mit_briefkasten: MockConfigEntry, freezer
) -> None:
    nachrichten = async_mock_service(hass, "notify", "mobile_app_iphone")
    p = portier(mit_briefkasten)
    p.verzeichnis.einstellungen.benachrichtigen = ["mobile_app_iphone"]
    p.verzeichnis.einstellungen.benachrichtigen_bei = []  # Post hat eine eigene Einstellung
    with (
        patch("custom_components.portier.coordinator.async_get_image", AsyncMock(return_value=BILD)),
        patch("custom_components.portier.coordinator.POST_SERIE", (0, 0)),
    ):
        await setzen(hass, BRIEFKASTEN, "on")
        await setzen(hass, BRIEFKASTEN, "off")
        await hass.async_block_till_done()
        # Klappe nochmal auf und zu (Bote, Leeren): in der Sperrzeit keine zweite Meldung
        freezer.tick(timedelta(minutes=5))
        await setzen(hass, BRIEFKASTEN, "on")
        await setzen(hass, BRIEFKASTEN, "off")
        freezer.tick(timedelta(minutes=6))
        await setzen(hass, BRIEFKASTEN, "on")
        await hass.async_block_till_done()
    post = [e for e in p.verzeichnis.ereignisse if e.art == "post"]
    assert len(post) == 2
    assert post[-1].bilder == 2
    assert [n.data["title"] for n in nachrichten] == ["Post ist da", "Post ist da"]
    assert nachrichten[0].data["data"]["image"].startswith("/api/portier/bild/")


async def test_post_ohne_nachricht_wenn_ausgeschaltet(
    hass: HomeAssistant, mit_briefkasten: MockConfigEntry
) -> None:
    nachrichten = async_mock_service(hass, "notify", "mobile_app_iphone")
    p = portier(mit_briefkasten)
    p.verzeichnis.einstellungen.benachrichtigen = ["mobile_app_iphone"]
    p.verzeichnis.einstellungen.post_melden = False
    await setzen(hass, BRIEFKASTEN, "on")
    await hass.async_block_till_done()
    assert p.verzeichnis.ereignisse[0].art == "post"
    assert nachrichten == []


async def test_schloss_meldet_spaet_kein_fehlalarm(
    hass: HomeAssistant, mit_kontakt: MockConfigEntry, freezer
) -> None:
    """Das Schloss meldet das Entriegeln erst 25 s nach dem Öffnen der Tür."""
    nachrichten = async_mock_service(hass, "notify", "mobile_app_iphone")
    p = portier(mit_kontakt)
    p.verzeichnis.einstellungen.benachrichtigen = ["mobile_app_iphone"]
    gewartet: list[float] = []

    for nachlauf, bewertung in ((30, "ok"), (10, "einbruch")):
        p.verzeichnis.einstellungen.tuer_nachlauf = nachlauf
        p.verzeichnis.ereignisse.clear()

        async def warten(sekunden: float) -> None:
            gewartet.append(sekunden)
            if sekunden >= 25:
                freezer.tick(timedelta(seconds=25))
                p.verzeichnis.ereignis("schloss", dt_util.now(), quelle="schloss", aktion="entriegelt")

        with (
            patch("custom_components.portier.coordinator.asyncio.sleep", warten),
            patch("custom_components.portier.coordinator.async_get_image", AsyncMock(return_value=BILD)),
        ):
            await setzen(hass, KONTAKT, "on")
            await hass.async_block_till_done()
        tuer = next(e for e in p.verzeichnis.ereignisse if e.art == "tuer")
        assert tuer.bewertung == bewertung
        await setzen(hass, KONTAKT, "off")
    assert [s for s in gewartet if s] == [30, 10]
    assert len(nachrichten) == 1


async def test_hinweis_ohne_empfaenger_fuer_den_alarm(
    hass: HomeAssistant, mit_kontakt: MockConfigEntry, hass_ws_client, freezer
) -> None:
    def hinweis() -> bool:
        return ir.async_get(hass).async_get_issue(DOMAIN, "kein_empfaenger") is not None

    p = portier(mit_kontakt)
    assert p.stand()["alarm_ohne_empfaenger"] is True
    assert hinweis()
    async_mock_service(hass, "notify", "mobile_app_iphone")
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/einstellungen", "benachrichtigen": ["mobile_app_iphone"]})
    assert (await ws.receive_json())["success"]
    assert not hinweis()
    # Das Handy verschwindet aus Home Assistant: spätestens nach einer Stunde fällt es auf
    hass.services.async_remove("notify", "mobile_app_iphone")
    freezer.tick(timedelta(hours=1, seconds=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hinweis()
    assert await hass.config_entries.async_remove(mit_kontakt.entry_id)
    assert not hinweis()


async def test_entriegeln_nur_fuer_ausgewaehlte(
    hass: HomeAssistant, mit_kontakt: MockConfigEntry, hass_admin_user, hass_read_only_user
) -> None:
    p = portier(mit_kontakt)
    aufrufe = {d: async_mock_service(hass, "lock", d) for d in ("lock", "unlock", "open")}
    p.verzeichnis.einstellungen.oeffnen_nur = []
    gast = Context(user_id=hass_read_only_user.id)
    for befehl in ("entriegeln", "oeffnen"):
        for kontext in (gast, None):
            with pytest.raises(HomeAssistantError) as err:
                await p.schloss_befehl(befehl, kontext)
            assert err.value.translation_key == "nicht_erlaubt"
    await p.schloss_befehl("verriegeln", gast)
    await p.schloss_befehl("oeffnen", Context(user_id=hass_admin_user.id))
    p.verzeichnis.einstellungen.oeffnen_nur = [hass_read_only_user.id]
    await p.schloss_befehl("entriegeln", gast)
    assert {d: len(a) for d, a in aufrufe.items()} == {"lock": 1, "unlock": 1, "open": 1}
