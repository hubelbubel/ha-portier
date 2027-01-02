"""Gemeinsame Fixtures: echtes Home Assistant mit einem nachgebauten Fingerabdruck-ESP."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.portier.const import CONF_CAMERA, CONF_DEVICE, DOMAIN

KNOTEN = "esp32_eingangstuere"
ENTITAETEN = {
    # Rolle: (Plattform, Objekt-ID, Name in ESPHome, Startzustand)
    "scan": ("event", "fingerabdruck", "Fingerabdruck", "unknown"),
    "letzte_id": ("sensor", "door_fingerprint_last_finger_id", "Door Fingerprint Last Finger ID", "0"),
    "konfidenz": ("sensor", "door_fingerprint_last_confidence", "Door Fingerprint Last Confidence", "0"),
    "anzahl": ("sensor", "door_fingerprint_count", "Door Fingerprint Count", "2"),
    "kapazitaet": ("sensor", "door_fingerprint_capacity", "Door Fingerprint Capacity", "200"),
    "zustand": ("sensor", "door_fingerprint_state", "Door Fingerprint State", "Bereit"),
    "klingel": ("event", "klingel", "Klingel", "unknown"),
    "tueroeffner": ("switch", "eingangstuere_summer", "Eingangstüre Summer", "off"),
    "summer_dauer": ("number", "summer_dauer", "Summer Dauer", "2.0"),
    "aktiv": ("switch", "fingerabdruck_aktiv", "Fingerabdruck aktiv", "on"),
}


@dataclass
class Esp:
    """Der nachgebaute ESP: Gerät, Entitäten und aufgezeichnete Aktionen."""

    device_id: str
    ids: dict[str, str]
    aufrufe: dict[str, list[ServiceCall]] = field(default_factory=dict)
    loescht: bool = True  # meldet nach dem Löschen einen Finger weniger

    def setzen(self, hass: HomeAssistant, rolle: str, zustand: str, **attrs: Any) -> None:
        hass.states.async_set(self.ids[rolle], zustand, attrs)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: Any) -> None:
    """Die Integration aus custom_components laden."""


@pytest.fixture
async def esp(hass: HomeAssistant) -> Esp:
    await hass.config.async_update(language="de", time_zone="Europe/Berlin")
    quelle = MockConfigEntry(domain="esphome", title="ESP")
    quelle.add_to_hass(hass)
    geraet = dr.async_get(hass).async_get_or_create(
        config_entry_id=quelle.entry_id,
        identifiers={("esphome", "aa:bb:cc")},
        name="esp32-eingangstuere",
    )
    reg = er.async_get(hass)
    ids = {}
    for rolle, (plattform, objekt, name, zustand) in ENTITAETEN.items():
        eintrag = reg.async_get_or_create(
            plattform,
            "esphome",
            f"aa:bb:cc-{plattform}-{objekt}",
            suggested_object_id=f"{KNOTEN}_{objekt}",
            device_id=geraet.id,
            config_entry=quelle,
            original_name=name,
        )
        ids[rolle] = eintrag.entity_id
        hass.states.async_set(eintrag.entity_id, zustand)
    ergebnis = Esp(geraet.id, ids)
    for aktion in ("enroll", "cancel_enroll", "oeffnen"):
        ergebnis.aufrufe[aktion] = async_mock_service(hass, "esphome", f"{KNOTEN}_{aktion}")
    ergebnis.aufrufe["delete"] = []

    async def loeschen(call: ServiceCall) -> None:
        ergebnis.aufrufe["delete"].append(call)
        if ergebnis.loescht:
            anzahl = int(hass.states.get(ids["anzahl"]).state)
            hass.states.async_set(ids["anzahl"], str(max(0, anzahl - 1)))

    hass.services.async_register("esphome", f"{KNOTEN}_delete", loeschen)
    ergebnis.aufrufe["switch"] = async_mock_service(hass, "switch", "turn_on")
    hass.states.async_set("camera.haustuer", "idle", {"friendly_name": "Haustür"})
    return ergebnis


@pytest.fixture
def entry(esp: Esp) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        data={CONF_DEVICE: esp.device_id, CONF_CAMERA: "camera.haustuer"},
        unique_id=esp.device_id,
    )


@pytest.fixture
async def loaded(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
