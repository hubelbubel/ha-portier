"""Gemeinsame Basis der Entitäten."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import PortierCoordinator


class PortierEntity(CoordinatorEntity[PortierCoordinator]):
    """Eine Entität am Dienst „Portier“; Name kommt aus der Übersetzung."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: PortierCoordinator, key: str) -> None:
        super().__init__(coordinator)
        eintrag = coordinator.config_entry.entry_id
        self._attr_translation_key = key
        self._attr_unique_id = f"{eintrag}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, eintrag)},
            translation_key="portier",
            entry_type=DeviceEntryType.SERVICE,
            manufacturer="Portier",
        )
