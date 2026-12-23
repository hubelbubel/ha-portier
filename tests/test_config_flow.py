"""Einrichtung und Ändern."""

from __future__ import annotations

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.portier.const import CONF_CAMERA, CONF_DEVICE, CONF_TALK, DOMAIN

from .conftest import Esp


async def test_einrichten_mit_esp_und_kamera(hass: HomeAssistant, esp: Esp) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_DEVICE: esp.device_id, CONF_CAMERA: "camera.gibtsnicht"}
    )
    assert result["errors"] == {CONF_CAMERA: "kamera_fehlt"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_DEVICE: esp.device_id, CONF_CAMERA: "camera.haustuer"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == esp.device_id


async def test_geraet_ohne_fingerabdruck(hass: HomeAssistant, esp: Esp) -> None:
    quelle = MockConfigEntry(domain="esphome")
    quelle.add_to_hass(hass)
    anderes = dr.async_get(hass).async_get_or_create(
        config_entry_id=quelle.entry_id, identifiers={("esphome", "x")}, name="steckdose"
    )
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_DEVICE: anderes.id}
    )
    assert result["errors"] == {CONF_DEVICE: "keine_entitaeten"}


async def test_demo(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_DEVICE: "demo"})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_nur_einmal(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_kamera_aendern(hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp) -> None:
    result = await loaded.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_DEVICE: esp.device_id}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert CONF_CAMERA not in loaded.data


async def test_kamera_zum_sprechen(hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp) -> None:
    result = await loaded.start_reconfigure_flow(hass)
    daten = {CONF_DEVICE: esp.device_id, CONF_CAMERA: "camera.haustuer"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**daten, CONF_TALK: "camera.gibtsnicht"}
    )
    assert result["errors"] == {CONF_TALK: "kamera_fehlt"}
    hass.states.async_set("camera.hof", "idle")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**daten, CONF_TALK: "camera.hof"}
    )
    assert result["reason"] == "reconfigure_successful"
    assert loaded.data[CONF_TALK] == "camera.hof"
