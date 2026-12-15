"""Sensoren: wer zuletzt kam, wann, und wie viele Fehlversuche gerade zählen."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import geraet as g
from .coordinator import PortierConfigEntry, PortierCoordinator
from .entity import PortierEntity

PARALLEL_UPDATES = 0


def _letzter_zugang(v: g.Verzeichnis) -> g.Ereignis | None:
    return next((e for e in v.ereignisse if e.art == g.ZUGANG), None)


def _zuletzt_von(v: g.Verzeichnis) -> str | None:
    e = _letzter_zugang(v)
    if e is None:
        return None
    person = v.personen.get(e.person_id or "")
    return person.name if person else f"ID {e.finger_id}"


def _zuletzt_um(v: g.Verzeichnis) -> datetime | None:
    e = _letzter_zugang(v)
    return datetime.fromisoformat(e.zeit) if e else None


@dataclass(frozen=True, kw_only=True)
class PortierSensorDescription(SensorEntityDescription):
    value_fn: Callable[[g.Verzeichnis], str | int | datetime | None]


SENSORS: tuple[PortierSensorDescription, ...] = (
    PortierSensorDescription(
        key="zuletzt_von", translation_key="zuletzt_von", value_fn=_zuletzt_von
    ),
    PortierSensorDescription(
        key="zuletzt_um",
        translation_key="zuletzt_um",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_zuletzt_um,
    ),
    PortierSensorDescription(
        key="fehlversuche",
        translation_key="fehlversuche",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda v: v.fehlversuche(dt_util.now()),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PortierConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(PortierSensor(entry.runtime_data, d) for d in SENSORS)


class PortierSensor(PortierEntity, SensorEntity):
    entity_description: PortierSensorDescription

    def __init__(
        self, coordinator: PortierCoordinator, description: PortierSensorDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> str | int | datetime | None:
        return self.entity_description.value_fn(self.coordinator.data)
