"""ESPHome-Baustein für Portier: Handys und Uhren an der Tür über Bluetooth erkennen.

iPhone und Apple Watch wechseln laufend ihre Bluetooth-Adresse. Beim einmaligen Koppeln geben sie
dem ESP den Schlüssel (IRK), mit dem er die wechselnden Adressen wiedererkennt. Er bleibt auf dem
ESP und wird nie an Home Assistant gesendet.
"""

import esphome.codegen as cg
from esphome.components import esp32_ble, esp32_ble_tracker, text_sensor
from esphome.components.esp32_ble import CONF_BLE_ID
import esphome.config_validation as cv
from esphome.const import CONF_ID, ENTITY_CATEGORY_DIAGNOSTIC

AUTO_LOAD = ["text_sensor"]
DEPENDENCIES = ["esp32_ble_tracker"]

CONF_SIGNAL = "signal"
CONF_GEKOPPELT = "gekoppelt"
CONF_KOPPLUNG = "kopplung"

PortierHandys = cg.esphome_ns.namespace("portier_handys").class_(
    "PortierHandys", cg.Component, esp32_ble_tracker.ESPBTDeviceListener
)

_TEXT = text_sensor.text_sensor_schema(entity_category=ENTITY_CATEGORY_DIAGNOSTIC)

CONFIG_SCHEMA = (
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(PortierHandys),
            cv.GenerateID(CONF_BLE_ID): cv.use_id(esp32_ble.ESP32BLE),
            cv.Required(CONF_SIGNAL): _TEXT,
            cv.Required(CONF_GEKOPPELT): _TEXT,
            cv.Required(CONF_KOPPLUNG): _TEXT,
        }
    )
    .extend(esp32_ble_tracker.ESP_BLE_DEVICE_SCHEMA)
    .extend(cv.COMPONENT_SCHEMA)
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await esp32_ble_tracker.register_ble_device(var, config)
    # Schaltet in esp32_ble die Meldungen für eingehende Verbindungen frei
    cg.add_define("USE_ESP32_BLE_SERVER")
    ble = await cg.get_variable(config[CONF_BLE_ID])
    esp32_ble.register_gap_event_handler(ble, var)
    esp32_ble.register_gatts_event_handler(ble, var)
    for feld in (CONF_SIGNAL, CONF_GEKOPPELT, CONF_KOPPLUNG):
        sensor = await text_sensor.new_text_sensor(config[feld])
        cg.add(getattr(var, f"set_{feld}")(sensor))
