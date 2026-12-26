"""Portier: Zutrittskontrolle für einen Fingerabdruck-ESP mit Protokoll, Fotos und eigenem Panel."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.typing import ConfigType

from . import websocket
from .bild import BildView
from .const import (
    CONF_CAMERA,
    CONF_DEVICE,
    CONF_DOOR,
    CONF_LOCK,
    CONF_MAILBOX,
    CONF_MOTION,
    CONF_TALK,
    DEMO,
    DOMAIN,
    ISSUE_KEIN_EMPFAENGER,
    PANEL_URL,
    STATIC_URL,
)
from .coordinator import PortierConfigEntry, PortierCoordinator
from .esp import finde

PLATFORMS: list[Platform] = [
    Platform.ALARM_CONTROL_PANEL,
    Platform.EVENT,
    Platform.SENSOR,
]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Einmal je Start: Dateien des Panels, Fotos und Websocket-Befehle bereitstellen."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False)]
    )
    hass.http.register_view(BildView())
    websocket.async_register(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PortierConfigEntry) -> bool:
    esp = None
    if entry.data[CONF_DEVICE] != DEMO:
        esp = finde(hass, entry.data[CONF_DEVICE])
        if esp is None or not esp.vollstaendig:
            raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="esp_fehlt")
    coordinator = PortierCoordinator(
        hass,
        entry,
        esp,
        entry.data.get(CONF_CAMERA),
        sprechkamera=entry.data.get(CONF_TALK),
        schloss=entry.data.get(CONF_LOCK),
        bewegung=entry.data.get(CONF_MOTION),
        tuerkontakt=entry.data.get(CONF_DOOR),
        briefkasten=entry.data.get(CONF_MAILBOX),
    )
    await coordinator.async_laden()
    entry.runtime_data = coordinator
    coordinator.async_starten()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="portier-panel",
        sidebar_title="Portier",
        sidebar_icon="mdi:door-closed-lock",
        module_url=f"{STATIC_URL}/portier-panel.js",
        require_admin=False,
        config={},
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PortierConfigEntry) -> bool:
    frontend.async_remove_panel(hass, PANEL_URL)
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    await entry.runtime_data.async_beenden()
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: PortierConfigEntry) -> None:
    """Der Hinweis auf fehlende Handys gehört zum Eintrag. Beim Neuladen bleibt er, sonst
    vergäße Home Assistant, dass der Nutzer ihn ignoriert hat."""
    ir.async_delete_issue(hass, DOMAIN, ISSUE_KEIN_EMPFAENGER)
