"""Event „Ereignis“: für Automationen wie „Wenn Sam heimkommt …“."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import geraet as g
from .coordinator import PortierConfigEntry, PortierCoordinator
from .entity import PortierEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PortierConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([PortierEreignis(entry.runtime_data)])


class PortierEreignis(PortierEntity, EventEntity):
    """Feuert bei jedem Eintrag im Protokoll; Person und Finger stehen in den Attributen."""

    def __init__(self, coordinator: PortierCoordinator) -> None:
        super().__init__(coordinator, "ereignis")
        self._attr_event_types = list(g.ARTEN)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.coordinator.ereignis_abonnieren(self._neu))

    @callback
    def _neu(self, eintrag: g.Ereignis) -> None:
        person = self.coordinator.verzeichnis.personen.get(eintrag.person_id or "")
        self._trigger_event(
            eintrag.art,
            {
                "person": person.name if person else None,
                "person_id": eintrag.person_id,
                "finger": eintrag.finger,
                "finger_id": eintrag.finger_id,
                "aktion": eintrag.aktion,
                "quelle": eintrag.quelle,
                "wer": eintrag.wer,
                "bewertung": eintrag.bewertung,
                "grund": eintrag.grund,
                "ort": eintrag.ort,
                "testbetrieb": eintrag.testbetrieb,
            },
        )
        self.async_write_ha_state()
