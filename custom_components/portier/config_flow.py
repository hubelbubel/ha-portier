"""Einrichtung: ESP, Kamera, Schloss, Bewegungsmelder, Türkontakt wählen, prüfen, anlegen."""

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
)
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
            probatio.Optional(
                CONF_TALK,
                description={"suggested_value": defaults.get(CONF_TALK)},
            ): EntitySelector(EntitySelectorConfig(domain="camera")),
            probatio.Optional(
                CONF_LOCK,
                description={"suggested_value": defaults.get(CONF_LOCK)},
            ): EntitySelector(EntitySelectorConfig(domain="lock")),
            probatio.Optional(
                CONF_MOTION,
                description={"suggested_value": defaults.get(CONF_MOTION)},
            ): EntitySelector(EntitySelectorConfig(domain="binary_sensor")),
            probatio.Optional(
                CONF_DOOR,
                description={"suggested_value": defaults.get(CONF_DOOR)},
            ): EntitySelector(EntitySelectorConfig(domain="binary_sensor")),
            probatio.Optional(
                CONF_MAILBOX,
                description={"suggested_value": defaults.get(CONF_MAILBOX)},
            ): EntitySelector(EntitySelectorConfig(domain="binary_sensor")),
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
        for feld, fehler in (
            (CONF_CAMERA, "kamera_fehlt"),
            (CONF_TALK, "kamera_fehlt"),
            (CONF_LOCK, "schloss_fehlt"),
            (CONF_MOTION, "bewegung_fehlt"),
            (CONF_DOOR, "bewegung_fehlt"),
            (CONF_MAILBOX, "bewegung_fehlt"),
        ):
            wert = user_input.get(feld)
            if wert and self.hass.states.get(wert) is None:
                return {feld: fehler}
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
