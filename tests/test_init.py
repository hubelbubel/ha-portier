"""Portier in einem echten Home Assistant: Protokoll, Fotos, Anlernen, Panel-Befehle."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.camera import Image
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)

from custom_components.portier.const import CONF_DEVICE, DOMAIN
from custom_components.portier.coordinator import PortierCoordinator

from .conftest import Esp

BILD = Image("image/jpeg", b"\xff\xd8jpeg")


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
    portier(loaded).verzeichnis.person_speichern("Geheimer Name")
    result = await get_diagnostics_for_config_entry(hass, hass_client, loaded)
    assert "Geheimer Name" not in str(result)
    assert result["aktionen"]["enroll"] == "esp32_eingangstuere_enroll"
