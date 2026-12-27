"""Portier in einem echten Home Assistant: Protokoll, Fotos, Anlernen, Panel-Befehle."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import re
from unittest.mock import AsyncMock, patch
from urllib.parse import urljoin

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.camera import Image
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import device_registry as dr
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

from custom_components.portier.const import CONF_DEVICE, CONF_TALK, DOMAIN, VERSION
from custom_components.portier.coordinator import PortierCoordinator

from .conftest import Esp

BILD = Image("image/jpeg", b"\xff\xd8jpeg")


@pytest.fixture(autouse=True)
def serie_ohne_warten():
    """Die Fotoserie beim Klingeln ohne echte Wartezeit."""
    with patch("custom_components.portier.coordinator.KLINGEL_SERIE", (0, 0, 0)):
        yield


def portier(entry: MockConfigEntry) -> PortierCoordinator:
    return entry.runtime_data


async def scan(hass: HomeAssistant, esp: Esp, typ: str, finger_id: int | None = None, zeit: str = "1") -> None:
    if finger_id is not None:
        esp.setzen(hass, "letzte_id", str(finger_id))
        esp.setzen(hass, "konfidenz", "170")
    esp.setzen(hass, "scan", f"2026-12-15T08:00:0{zeit}+00:00", event_type=typ)
    await hass.async_block_till_done()


async def test_altbestand_beim_ersten_start(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert loaded.state is ConfigEntryState.LOADED
    assert portier(loaded).verzeichnis.altbestand == 2
    assert hass.states.get("sensor.portier_zuletzt_geoffnet_von").state == "unknown"


async def test_zugang_mit_person_foto_und_entitaeten(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp
) -> None:
    v = portier(loaded).verzeichnis
    alex = v.person_speichern("Alex")
    v.finger_zuordnen(1, alex.id, "rechts_daumen")
    with patch("custom_components.portier.coordinator.async_get_image", AsyncMock(return_value=BILD)):
        await scan(hass, esp, "matched", 1)
        await hass.async_block_till_done()
    e = v.ereignisse[0]
    assert (e.art, e.person_id, e.finger, e.konfidenz, e.bild) == ("zugang", alex.id, "rechts_daumen", 170, True)
    assert portier(loaded).bildpfad(e.id).read_bytes() == BILD.content
    assert hass.states.get("sensor.portier_zuletzt_geoffnet_von").state == "Alex"
    ereignis = hass.states.get("event.portier_ereignis")
    assert ereignis.attributes["event_type"] == "zugang"
    assert ereignis.attributes["person"] == "Alex"


async def test_neustart_des_esp_zaehlt_nicht(hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp) -> None:
    await scan(hass, esp, "unmatched")
    esp.setzen(hass, "scan", "unavailable")
    await hass.async_block_till_done()
    esp.setzen(hass, "scan", "2026-12-15T08:00:01+00:00", event_type="unmatched")
    await hass.async_block_till_done()
    assert [e.art for e in portier(loaded).verzeichnis.ereignisse] == ["unbekannt"]


async def test_klingel_und_fehlversuche(hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp) -> None:
    with patch("custom_components.portier.coordinator.async_get_image", AsyncMock(return_value=BILD)):
        for i in range(3):
            await scan(hass, esp, "unmatched", zeit=str(i))
        esp.setzen(hass, "klingel", "2026-12-15T08:01:00+00:00", event_type="ring")
        await hass.async_block_till_done()
    arten = [e.art for e in portier(loaded).verzeichnis.ereignisse]
    assert arten == ["klingel", "unbekannt", "unbekannt", "unbekannt"]
    assert hass.states.get("sensor.portier_fehlversuche").state == "3"


async def test_foto_fehlt_ohne_absturz(hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp) -> None:
    from homeassistant.exceptions import HomeAssistantError

    with patch(
        "custom_components.portier.coordinator.async_get_image",
        AsyncMock(side_effect=HomeAssistantError("weg")),
    ):
        await scan(hass, esp, "unmatched")
        await hass.async_block_till_done()
    assert portier(loaded).verzeichnis.ereignisse[0].bild is False


async def test_anlernen_ueber_statustext(hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, hass_ws_client) -> None:
    p = portier(loaded)
    sam = p.verzeichnis.person_speichern("Sam")
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/anlernen/start", "person_id": sam.id, "finger": "links_zeige"})
    antwort = await ws.receive_json()
    assert antwort["success"], antwort
    assert antwort["result"]["finger_id"] == 2  # 0 und 1 sind Altbestand
    assert esp.aufrufe["enroll"][0].data == {"finger_id": 2, "num_scans": 2}
    esp.setzen(hass, "zustand", "Anlernen ID 2: Scan 1 ok")
    await hass.async_block_till_done()
    assert p.anlernen.scans == 1
    esp.setzen(hass, "zustand", "Finger 2 angelernt")
    await hass.async_block_till_done()
    assert p.anlernen.status == "fertig"
    assert sam.finger == {"links_zeige": 2}


async def test_anlernen_fehlgeschlagen_und_zeitlimit(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, freezer: FrozenDateTimeFactory
) -> None:
    p = portier(loaded)
    sam = p.verzeichnis.person_speichern("Sam")
    await p.anlernen_starten(sam.id, "rechts_zeige")
    esp.setzen(hass, "zustand", "Anlernen von ID 2 fehlgeschlagen")
    await hass.async_block_till_done()
    assert p.anlernen.status == "fehler"
    await p.anlernen_abbrechen()
    assert p.anlernen is None and esp.aufrufe["cancel_enroll"] == []
    await p.anlernen_starten(sam.id, "rechts_zeige")
    freezer.tick(timedelta(seconds=95))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert p.anlernen.status == "fehler"
    assert sam.finger == {}


async def test_panel_befehle(hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)

    async def senden(**nachricht):
        await ws.send_json_auto_id(nachricht)
        antwort = await ws.receive_json()
        assert antwort["success"], antwort
        return antwort["result"]

    pid = (await senden(type="portier/person/speichern", name="Gast", gueltig_bis="2026-12-01"))["person_id"]
    await senden(type="portier/finger/zuordnen", finger_id=0, person_id=pid, finger="rechts_zeige")
    stand = await senden(type="portier/stand")
    assert stand["personen"][0]["finger"] == {"rechts_zeige": 0}
    assert stand["entitaeten"]["tueroeffner"] == esp.ids["tueroeffner"]
    # Listen des Panels: alle dürfen sie lesen, nur die verlangten Tage kommen
    portier(loaded).verzeichnis.ereignis("klingel", dt_util.now() - timedelta(days=40))
    liste = await senden(type="portier/ereignisse", filter="klingel")
    assert len(liste["eintraege"]) == 1 and liste["weitere"] is False
    (eintrag,) = await senden(type="portier/ereignis", ereignis_id=liste["eintraege"][0]["id"])
    assert eintrag == liste["eintraege"][0]
    await senden(type="portier/oeffnen")
    assert esp.aufrufe["switch"][0].data["entity_id"] == esp.ids["tueroeffner"]
    await senden(type="portier/einstellungen", aufbewahrung_tage=7, fotos_bei=["unbekannt"])
    assert portier(loaded).verzeichnis.einstellungen.fotos_bei == ["unbekannt"]
    await senden(type="portier/person/loeschen", person_id=pid)
    assert esp.aufrufe["delete"][0].data == {"finger_id": 0}
    await ws.send_json_auto_id({"type": "portier/person/loeschen", "person_id": "gibtsnicht"})
    antwort = await ws.receive_json()
    assert antwort["error"]["code"] == "person_unbekannt"


async def test_abgelaufener_gast_wird_aus_dem_sensor_geloescht(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, freezer: FrozenDateTimeFactory
) -> None:
    v = portier(loaded).verzeichnis
    gast = v.person_speichern("Gast", gueltig_bis="2000-01-01")
    v.finger_zuordnen(5, gast.id, "rechts_zeige")
    freezer.tick(timedelta(hours=1, seconds=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert esp.aufrufe["delete"][0].data == {"finger_id": 5}
    assert gast.finger == {}


async def test_foto_nur_angemeldet(hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, hass_client, hass_client_no_auth) -> None:
    with patch("custom_components.portier.coordinator.async_get_image", AsyncMock(return_value=BILD)):
        await scan(hass, esp, "unmatched")
        await hass.async_block_till_done()
    eid = portier(loaded).verzeichnis.ereignisse[0].id
    assert (await (await hass_client_no_auth()).get(f"/api/portier/bild/{eid}")).status == 401
    antwort = await (await hass_client()).get(f"/api/portier/bild/{eid}")
    assert antwort.status == 200 and await antwort.read() == BILD.content
    assert (await (await hass_client()).get("/api/portier/bild/../../etc")).status == 404


async def test_speichern_und_neu_laden(hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp) -> None:
    await scan(hass, esp, "matched", 1)
    assert await hass.config_entries.async_reload(loaded.entry_id)
    await hass.async_block_till_done()
    assert [e.art for e in portier(loaded).verzeichnis.ereignisse] == ["zugang"]


async def test_esp_entfernt(hass: HomeAssistant, entry: MockConfigEntry, esp: Esp) -> None:
    dr.async_get(hass).async_remove_device(esp.device_id)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_demo_und_entladen(hass: HomeAssistant) -> None:
    await hass.config.async_update(time_zone="Europe/Berlin")
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_DEVICE: "demo"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert len(portier(entry).verzeichnis.personen) == 4
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_diagnose_ohne_namen(hass: HomeAssistant, loaded: MockConfigEntry, hass_client) -> None:
    koordinator = portier(loaded)
    koordinator.verzeichnis.person_speichern("Geheimer Name")
    koordinator.verzeichnis.ereignis("schloss", dt_util.now(), quelle="ha", wer="Oma Erna", aktion="entriegelt")
    koordinator.geaendert()
    await hass.async_block_till_done()
    result = await get_diagnostics_for_config_entry(hass, hass_client, loaded)
    assert not [k for k, v in result.items() if isinstance(v, dict) and "fehler" in v]
    assert "Geheimer" not in str(result)
    assert "Erna" not in str(result)
    assert result["portier"]["personen"][-1]["name"].startswith("Person ")
    assert result["portier"]["aktionen"]["enroll"] == "esp32_eingangstuere_enroll"


async def test_klingel_immer_mit_fotoserie_und_nachricht(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, hass_client
) -> None:
    v = portier(loaded).verzeichnis
    v.einstellungen.fotos_bei = []
    v.einstellungen.benachrichtigen = ["mobile_app_handy", "mobile_app_weg"]
    nachrichten = async_mock_service(hass, "notify", "mobile_app_handy")
    with patch("custom_components.portier.coordinator.async_get_image", AsyncMock(return_value=BILD)):
        esp.setzen(hass, "klingel", "2026-12-15T08:01:00+00:00", event_type="ring")
        await hass.async_block_till_done()
    e = v.ereignisse[0]
    assert (e.art, e.bild, e.bilder) == ("klingel", True, 3)
    assert portier(loaded).bildpfad(e.id, 2).is_file()
    assert (await (await hass_client()).get(f"/api/portier/bild/{e.id}_2")).status == 200
    assert len(nachrichten) == 1
    daten = nachrichten[0].data
    assert daten["title"] == "Es klingelt"
    assert daten["data"]["image"] == f"/api/portier/bild/{e.id}.jpg"
    assert daten["data"]["attachment"] == {"url": daten["data"]["image"], "content-type": "jpeg"}
    assert (await (await hass_client()).get(daten["data"]["image"])).status == 200
    zeit = int(datetime.fromisoformat(e.zeit).timestamp())
    assert daten["data"]["url"] == f"/portier?ansicht=live&ereignis={e.id}&zeit={zeit}"
    assert daten["data"]["clickAction"] == daten["data"]["url"]
    assert daten["data"]["push"] == {"interruption-level": "time-sensitive"}
    live, aktion = daten["data"]["actions"]
    assert (live["action"], live["uri"]) == ("URI", daten["data"]["url"])
    assert aktion["authenticationRequired"] is True

    # Knopf in der Benachrichtigung öffnet die Tür
    hass.bus.async_fire("mobile_app_notification_action", {"action": aktion["action"]})
    await hass.async_block_till_done()
    assert esp.aufrufe["switch"][0].data["entity_id"] == esp.ids["tueroeffner"]
    # Unbekannte Aktionen und fremde IDs öffnen nichts
    hass.bus.async_fire("mobile_app_notification_action", {"action": "PORTIER_OEFFNEN_000000000000"})
    hass.bus.async_fire("mobile_app_notification_action", {"action": "ANDERES"})
    await hass.async_block_till_done()
    assert len(esp.aufrufe["switch"]) == 1


async def test_ohne_einstellung_keine_nachricht(hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp) -> None:
    nachrichten = async_mock_service(hass, "notify", "mobile_app_handy")
    portier(loaded).verzeichnis.einstellungen.benachrichtigen = ["mobile_app_handy"]
    portier(loaded).verzeichnis.einstellungen.benachrichtigen_bei = ["klingel"]
    with patch("custom_components.portier.coordinator.async_get_image", AsyncMock(return_value=BILD)):
        await scan(hass, esp, "unmatched")
        await hass.async_block_till_done()
    assert nachrichten == []


async def test_oeffnen_ueber_ha_im_protokoll(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, freezer: FrozenDateTimeFactory, hass_admin_user
) -> None:
    v = portier(loaded).verzeichnis
    esp.setzen(hass, "tueroeffner", "on")
    hass.states.async_set(esp.ids["tueroeffner"], "on", context=Context(user_id=hass_admin_user.id))
    esp.setzen(hass, "tueroeffner", "off")
    hass.states.async_set(esp.ids["tueroeffner"], "on", context=Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=4))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    e = v.ereignisse[0]
    assert (e.art, e.quelle, e.wer) == ("zugang", "ha", hass_admin_user.name)
    assert v.fehlversuche  # Zugang über HA setzt den Zähler des ESP nicht zurück

    # Öffnet der Finger, zählt das Schalten des Summers nicht noch einmal
    esp.setzen(hass, "tueroeffner", "off")
    await scan(hass, esp, "matched", 1, zeit="5")
    esp.setzen(hass, "tueroeffner", "on")
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=4))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert [(x.art, x.quelle) for x in v.ereignisse[:2]] == [("zugang", None), ("zugang", "ha")]


async def test_zuordnung_loesen_ohne_loeschen_am_esp(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, hass_ws_client
) -> None:
    p = portier(loaded)
    sam = p.verzeichnis.person_speichern("Sam")
    p.verzeichnis.finger_zuordnen(5, sam.id, "rechts_zeige")
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/finger/loesen", "finger_id": 5})
    assert (await ws.receive_json())["success"]
    assert esp.aufrufe["delete"] == []
    assert p.stand()["ohne_namen"] == [5]
    # Danach jemand anderem zuordnen
    alex = p.verzeichnis.person_speichern("Alex")
    await ws.send_json_auto_id(
        {"type": "portier/finger/zuordnen", "finger_id": 5, "person_id": alex.id, "finger": "links_daumen"}
    )
    assert (await ws.receive_json())["success"]
    assert alex.finger == {"links_daumen": 5}


async def test_event_vor_der_finger_id_nimmt_die_neue_id(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, freezer: FrozenDateTimeFactory
) -> None:
    """ESPHome sendet Events sofort und Sensorwerte gesammelt: Das Event kann vor der neuen
    Finger-ID ankommen. Früher landete dann der Finger davor im Protokoll."""
    p = portier(loaded)
    esp.setzen(hass, "letzte_id", "1")
    freezer.tick(timedelta(minutes=5))
    esp.setzen(hass, "scan", "2026-12-15T08:00:01+00:00", event_type="matched")
    await hass.async_block_till_done()
    assert p.verzeichnis.ereignisse == []  # wartet auf die Finger-ID
    esp.setzen(hass, "letzte_id", "4")
    esp.setzen(hass, "konfidenz", "120")
    await hass.async_block_till_done()
    assert p.verzeichnis.ereignisse[0].finger_id == 4


async def test_gleicher_finger_zweimal(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, freezer: FrozenDateTimeFactory
) -> None:
    p = portier(loaded)
    esp.setzen(hass, "letzte_id", "3")
    freezer.tick(timedelta(minutes=5))
    esp.setzen(hass, "scan", "2026-12-15T08:00:01+00:00", event_type="matched")
    await hass.async_block_till_done()
    esp.setzen(hass, "letzte_id", "3")  # gleicher Wert, nur gemeldet
    esp.setzen(hass, "konfidenz", "0")
    await hass.async_block_till_done()
    assert p.verzeichnis.ereignisse[0].finger_id == 3


async def test_finger_id_kommt_nie_frist_nimmt_den_letzten_wert(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, freezer: FrozenDateTimeFactory
) -> None:
    p = portier(loaded)
    esp.setzen(hass, "letzte_id", "2")
    freezer.tick(timedelta(minutes=5))
    esp.setzen(hass, "scan", "2026-12-15T08:00:01+00:00", event_type="matched")
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=3))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert p.verzeichnis.ereignisse[0].finger_id == 2


async def test_leise_oeffnen_mit_kurzer_dauer(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, hass_ws_client
) -> None:
    p = portier(loaded)
    assert p.stand()["leise_moeglich"] is True
    assert p.esp.entitaeten["summer_dauer"] == esp.ids["summer_dauer"]
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/einstellungen", "leise_ms": 300})
    assert (await ws.receive_json())["success"]
    await ws.send_json_auto_id({"type": "portier/oeffnen", "leise": True})
    assert (await ws.receive_json())["success"]
    assert esp.aufrufe["oeffnen"][0].data == {"dauer_ms": 300}
    assert esp.aufrufe["switch"] == []
    await ws.send_json_auto_id({"type": "portier/oeffnen"})
    assert (await ws.receive_json())["success"]
    assert len(esp.aufrufe["switch"]) == 1
    await ws.send_json_auto_id({"type": "portier/einstellungen", "leise_ms": 50})
    assert not (await ws.receive_json())["success"]


async def test_oeffnen_nur_fuer_ausgewaehlte_benutzer(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    esp: Esp,
    hass_ws_client,
    hass_read_only_access_token,
) -> None:
    admin = await hass_ws_client(hass)
    gast = await hass_ws_client(hass, hass_read_only_access_token)

    async def senden(ws, **nachricht):
        await ws.send_json_auto_id(nachricht)
        return await ws.receive_json()

    # Ab Werk wie bisher: alle
    assert (await senden(gast, type="portier/oeffnen"))["success"]
    stand = (await senden(gast, type="portier/stand"))["result"]
    assert stand["darf_oeffnen"] is True
    assert "benutzer" not in stand and "oeffnen_nur" not in stand["einstellungen"]
    # Nur ausgewählte, noch niemand gewählt: nur Administratoren
    assert not (await senden(gast, type="portier/einstellungen", oeffnen_nur=None))["success"]
    assert (await senden(admin, type="portier/einstellungen", oeffnen_nur=["gibtsnicht"]))["success"]
    assert portier(loaded).verzeichnis.einstellungen.oeffnen_nur == []
    antwort = await senden(gast, type="portier/oeffnen")
    assert not antwort["success"]
    assert antwort["error"]["code"] == "nicht_erlaubt"
    assert not (await senden(gast, type="portier/oeffnen", leise=True))["success"]
    assert (await senden(gast, type="portier/stand"))["result"]["darf_oeffnen"] is False
    assert (await senden(admin, type="portier/oeffnen"))["success"]
    stand = (await senden(admin, type="portier/stand"))["result"]
    (gast_id,) = [b["id"] for b in stand["benutzer"] if not b["admin"]]
    # Ausgewählt
    assert (await senden(admin, type="portier/einstellungen", oeffnen_nur=[gast_id]))["success"]
    assert (await senden(gast, type="portier/oeffnen"))["success"]
    assert len(esp.aufrufe["switch"]) == 3
    assert esp.aufrufe["oeffnen"] == []


async def test_knopf_in_der_nachricht_nur_fuer_ausgewaehlte(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, hass_admin_user, hass_read_only_user
) -> None:
    p = portier(loaded)
    nachrichten = {}
    for user, handy in ((hass_admin_user, "Handy Admin"), (hass_read_only_user, "Handy Gast")):
        MockConfigEntry(domain="mobile_app", data={"device_name": handy, "user_id": user.id}).add_to_hass(hass)
        dienst = "mobile_app_" + handy.lower().replace(" ", "_")
        nachrichten[user.id] = async_mock_service(hass, "notify", dienst)
        p.verzeichnis.einstellungen.benachrichtigen.append(dienst)
    p.verzeichnis.einstellungen.oeffnen_nur = []
    with patch("custom_components.portier.coordinator.async_get_image", AsyncMock(return_value=BILD)):
        esp.setzen(hass, "klingel", "2026-12-15T08:01:00+00:00", event_type="ring")
        await hass.async_block_till_done()
    aktion = nachrichten[hass_admin_user.id][0].data["data"]["actions"][-1]["action"]
    ohne = nachrichten[hass_read_only_user.id][0].data["data"]
    assert [a["action"] for a in ohne["actions"]] == ["URI"]
    # Auch ein Knopf aus einer älteren Nachricht öffnet dann nicht mehr
    for user, anzahl in ((hass_read_only_user, 0), (hass_admin_user, 1)):
        hass.bus.async_fire("mobile_app_notification_action", {"action": aktion}, context=Context(user_id=user.id))
        await hass.async_block_till_done()
        assert len(esp.aufrufe["switch"]) == anzahl


async def test_langsames_foto_haelt_die_klingel_nicht_auf(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp
) -> None:
    v = portier(loaded).verzeichnis
    v.einstellungen.benachrichtigen = ["mobile_app_handy"]
    nachrichten = async_mock_service(hass, "notify", "mobile_app_handy")
    fertig, gemeldet = asyncio.Event(), asyncio.Event()
    hass.bus.async_listen("call_service", lambda _: hass.loop.call_soon_threadsafe(gemeldet.set))

    async def langsam(*_args: object, **_kwargs: object) -> Image:
        await fertig.wait()
        return BILD

    with (
        patch("custom_components.portier.coordinator.async_get_image", langsam),
        patch("custom_components.portier.coordinator.KLINGEL_FOTO_WARTEN", 0.01),
    ):
        esp.setzen(hass, "klingel", "2026-12-15T08:01:00+00:00", event_type="ring")
        async with asyncio.timeout(5):
            await gemeldet.wait()
            await asyncio.sleep(0)
        assert "image" not in nachrichten[0].data["data"]
        assert nachrichten[0].data["data"]["entity_id"] == "camera.haustuer"
        fertig.set()
        await hass.async_block_till_done()
    e = v.ereignisse[0]
    assert e.bilder == 3
    # Das Bild kommt still in dieselbe Nachricht nach
    assert len(nachrichten) == 2
    erste, zweite = (n.data["data"] for n in nachrichten)
    assert zweite["tag"] == erste["tag"]
    assert zweite["image"] == f"/api/portier/bild/{e.id}.jpg"
    assert zweite["push"]["sound"] == "none"
    assert portier(loaded).klingelmeldung["vorschau"] == "keine"


async def test_vorschau_von_der_sprechkamera_wenn_die_andere_zu_langsam_ist(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp
) -> None:
    p = portier(loaded)
    p.sprechkamera = "camera.hof"
    p.verzeichnis.einstellungen.benachrichtigen = ["mobile_app_handy"]
    nachrichten = async_mock_service(hass, "notify", "mobile_app_handy")
    fertig = asyncio.Event()

    async def bild(_hass: HomeAssistant, kamera: str, **_kwargs: object) -> Image:
        if kamera == "camera.haustuer":
            await fertig.wait()
        return BILD

    with (
        patch("custom_components.portier.coordinator.async_get_image", bild),
        patch("custom_components.portier.coordinator.KLINGEL_FOTO_WARTEN", 0.3),
    ):
        esp.setzen(hass, "klingel", "2026-12-15T08:01:00+00:00", event_type="ring")
        async with asyncio.timeout(5):
            while not nachrichten:  # noqa: ASYNC110
                await asyncio.sleep(0.02)
        fertig.set()
        await hass.async_block_till_done()
    e = p.verzeichnis.ereignisse[0]
    assert [n.data["data"]["image"] for n in nachrichten] == [f"/api/portier/bild/{e.id}_9.jpg"]
    assert p.klingelmeldung["vorschau"] == "sprechkamera"
    ersatz = p.bildpfad(e.id, 9)
    assert ersatz.is_file()
    await p.ereignis_loeschen(e.id)
    assert not ersatz.exists()


async def test_klingel_laut_und_ohne_kamera(
    hass: HomeAssistant, entry: MockConfigEntry, esp: Esp, hass_ws_client
) -> None:
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, data={CONF_DEVICE: esp.device_id})
    assert await hass.config_entries.async_setup(entry.entry_id)
    nachrichten = async_mock_service(hass, "notify", "mobile_app_handy")
    portier(entry).verzeichnis.einstellungen.benachrichtigen = ["mobile_app_handy"]
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/einstellungen", "klingel_laut": True})
    assert (await ws.receive_json())["success"]
    esp.setzen(hass, "klingel", "2026-12-15T08:01:00+00:00", event_type="ring")
    await hass.async_block_till_done()
    daten = nachrichten[0].data["data"]
    assert daten["push"]["sound"]["critical"] == 1
    assert daten["url"].startswith("/portier?ansicht=klingel&")


async def test_sprechkamera_in_stand_und_diagnose(
    hass: HomeAssistant, entry: MockConfigEntry, esp: Esp, hass_client, hass_ws_client
) -> None:
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_TALK: "camera.hof"})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/stand"})
    stand = (await ws.receive_json())["result"]
    assert (stand["kamera"], stand["sprechkamera"]) == ("camera.haustuer", "camera.hof")
    diagnose = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    # Die Kameras gibt es im Test nur als Zustand: Der Grund steht dabei, statt dass etwas abbricht
    assert set(diagnose["portier"]["kameras"]) == {"camera.haustuer", "camera.hof"}


async def test_alle_dateien_des_panels_mit_version_im_pfad(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_client_no_auth
) -> None:
    """Nach einem Update darf kein Teil des Panels aus dem Zwischenspeicher der alten Version kommen."""
    adresse = hass.data[DATA_PANELS]["portier"].config["_panel_custom"]["module_url"]
    client = await hass_client_no_auth()
    offen, gesehen = [adresse], set()
    while offen:
        url = offen.pop()
        if url in gesehen:
            continue
        gesehen.add(url)
        assert f"/{VERSION}/" in url
        antwort = await client.get(url)
        assert antwort.status == 200, url
        offen += [urljoin(url, teil) for teil in re.findall(r'from "(\.[^"]+)"', await antwort.text())]
    assert {url.rsplit("/", 1)[1] for url in gesehen} == {
        "portier-panel.js", "logik.js", "live.js", "design.js", "bilder.js",
    }
