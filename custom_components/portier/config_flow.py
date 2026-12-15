"""Einrichtung: Fingerabdruck-ESP und Kamera wählen, prüfen, anlegen."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.selector import (
    DeviceSelector,
    DeviceSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
)
import probatio

from .const import CONF_CAMERA, CONF_DEVICE, DEMO, DOMAIN
from .esp import finde

TITLE = "Portier"


def _schema(defaults: Mapping[str, Any]) -> probatio.Schema:
    return probatio.Schema(
        {
            probatio.Required(
                CONF_DEVICE, default=defaults.get(CONF_DEVICE, probatio.UNDEFINED)
            ): DeviceSelector(DeviceSelectorConfig(integration="esphome")),
            probatio.Optional(
                CONF_CAMERA,
                description={"suggested_value": defaults.get(CONF_CAMERA)},
            ): EntitySelector(EntitySelectorConfig(domain="camera")),
        }
    )


class PortierConfigFlow(ConfigFlow, domain=DOMAIN):
    """Richtet Portier für einen Fingerabdruck-ESP ein."""

    VERSION = 1

    def _pruefen(self, user_input: dict[str, Any]) -> dict[str, str]:
        if user_input[CONF_DEVICE] == DEMO:
            return {}
        esp = finde(self.hass, user_input[CONF_DEVICE])
        if esp is None or not esp.vollstaendig:
            return {CONF_DEVICE: "keine_entitaeten"}
        if "enroll" not in esp.aktionen or "delete" not in esp.aktionen:
            return {CONF_DEVICE: "keine_aktionen"}
        kamera = user_input.get(CONF_CAMERA)
        if kamera and self.hass.states.get(kamera) is None:
            return {CONF_CAMERA: "kamera_fehlt"}
        return {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = self._pruefen(user_input)
            if not errors:
                await self.async_set_unique_id(user_input[CONF_DEVICE])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=TITLE, data=user_input)
        return self.async_show_form(
            step_id="user", data_schema=_schema(user_input or {}), errors=errors
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = self._pruefen(user_input)
            if not errors:
                await self.async_set_unique_id(user_input[CONF_DEVICE])
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure", data_schema=_schema(user_input or entry.data), errors=errors
        )
