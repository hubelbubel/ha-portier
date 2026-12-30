"""Alarmanlage als Entität: scharf und unscharf schalten, auf Wunsch mit PIN."""

from __future__ import annotations

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityFeature,
    AlarmControlPanelState,
    CodeFormat,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PortierConfigEntry, PortierCoordinator
from .entity import PortierEntity
from .geraet import anlage as a

PARALLEL_UPDATES = 0

ZUSTAENDE = {
    a.UNSCHARF: AlarmControlPanelState.DISARMED,
    a.WIRD_SCHARF: AlarmControlPanelState.ARMING,
    a.SCHARF: AlarmControlPanelState.ARMED_AWAY,
    a.PRUEFT: AlarmControlPanelState.PENDING,
    a.ALARM: AlarmControlPanelState.TRIGGERED,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PortierConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Die Entität entsteht erst, wenn jemand die Alarmanlage einschaltet."""
    coordinator = entry.runtime_data
    da = False

    @callback
    def pruefen() -> None:
        nonlocal da
        if coordinator.verzeichnis.anlage.aktiv and not da:
            da = True
            async_add_entities([PortierAlarmanlage(coordinator)])

    entry.async_on_unload(coordinator.async_add_listener(pruefen))
    pruefen()


class PortierAlarmanlage(PortierEntity, AlarmControlPanelEntity):
    """Kennt nur „Abwesend“; geregelt wird alles in `alarmanlage.py`."""

    _attr_supported_features = AlarmControlPanelEntityFeature.ARM_AWAY

    def __init__(self, coordinator: PortierCoordinator) -> None:
        super().__init__(coordinator, "alarmanlage")
        self._uebernehmen()

    @callback
    def _uebernehmen(self) -> None:
        anlage = self.coordinator.anlage
        self._attr_alarm_state = ZUSTAENDE[anlage.zustand]
        self._attr_changed_by = anlage.durch
        self._attr_code_format = CodeFormat.NUMBER if anlage.daten.pin else None
        self._attr_code_arm_required = anlage.daten.pin_scharf
        self._attr_extra_state_attributes = {"testbetrieb": anlage.daten.testbetrieb}

    @callback
    def _handle_coordinator_update(self) -> None:
        self._uebernehmen()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        return self.coordinator.verzeichnis.anlage.aktiv

    async def async_alarm_arm_away(self, code: str | None = None) -> None:
        await self.coordinator.anlage.scharf_schalten(code, self._context)

    async def async_alarm_disarm(self, code: str | None = None) -> None:
        await self.coordinator.anlage.unscharf_schalten(code, self._context)
