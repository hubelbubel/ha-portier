"""Findet am Gerät des Türschlosses (etwa Nuki) Türkontakt und Batterie."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er


def am_esphome(hass: HomeAssistant, schloss: str) -> bool:
    """Kommt das Schloss von ESPHome, also vom Nuki am Tür-ESP?"""
    eintrag = er.async_get(hass).async_get(schloss)
    return eintrag is not None and eintrag.platform == "esphome"


def zubehoer(hass: HomeAssistant, schloss: str) -> dict[str, str]:
    """Entitäten am selben Gerät wie das Schloss: `tuer` (Türkontakt), `batterie`.

    Der Nuki meldet den Türsensor als binary_sensor mit device_class `door`, die Batterie
    als sensor mit `battery` (Prozent) oder als binary_sensor mit `battery` (kritisch).
    """
    reg = er.async_get(hass)
    eintrag = reg.async_get(schloss)
    if eintrag is None or eintrag.device_id is None:
        return {}
    gefunden: dict[str, str] = {}
    for e in er.async_entries_for_device(reg, eintrag.device_id):
        klasse = e.device_class or e.original_device_class
        if e.domain == "binary_sensor" and klasse == BinarySensorDeviceClass.DOOR:
            gefunden.setdefault("tuer", e.entity_id)
        elif e.domain == "sensor" and klasse == SensorDeviceClass.BATTERY:
            gefunden["batterie"] = e.entity_id  # Prozent schlägt „kritisch“
        elif e.domain == "binary_sensor" and klasse == BinarySensorDeviceClass.BATTERY:
            gefunden.setdefault("batterie", e.entity_id)
    return gefunden
