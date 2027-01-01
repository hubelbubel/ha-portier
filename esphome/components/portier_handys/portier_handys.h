#pragma once

#ifdef USE_ESP32

#include <esp_gap_ble_api.h>
#include <esp_gatts_api.h>

#include <array>

#include "esphome/components/esp32_ble/ble.h"
#include "esphome/components/esp32_ble_tracker/esp32_ble_tracker.h"
#include "esphome/components/text_sensor/text_sensor.h"
#include "esphome/core/component.h"
#include "esphome/core/preferences.h"

namespace esphome::portier_handys {

static constexpr uint8_t PLAETZE = 6;  // Handys und Uhren, in Portier Platz 1 bis 6

class PortierHandys : public Component, public esp32_ble_tracker::ESPBTDeviceListener {
 public:
  void set_signal(text_sensor::TextSensor *s) { this->signal_ = s; }
  void set_gekoppelt(text_sensor::TextSensor *s) { this->gekoppelt_ = s; }
  void set_kopplung(text_sensor::TextSensor *s) { this->kopplung_ = s; }

  void setup() override;
  void loop() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::AFTER_BLUETOOTH; }

  bool parse_device(const esp32_ble_tracker::ESPBTDevice &device) override;
  void gap_event_handler(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *param);
  void gatts_event_handler(esp_gatts_cb_event_t event, esp_gatt_if_t gatts_if, esp_ble_gatts_cb_param_t *param);

  // Der ESP zeigt sich 2 Minuten als Pulsmesser „Portier“; das erste Gerät, das koppelt,
  // bekommt den Platz. Ein belegter Platz wird erst dann überschrieben.
  void koppeln(int platz);
  void abbrechen();
  void loeschen(int platz);

 protected:
  using Schluessel = std::array<uint8_t, 16>;
  struct Speicher {
    std::array<Schluessel, PLAETZE> irk;
    uint8_t belegt;  // ein Bit je Platz
  };
  struct Sicht {
    uint32_t zuletzt{0};
    float rssi{0};
    bool da{false};
  };

  bool ist_belegt_(int platz) const { return this->speicher_.belegt & (1 << platz); }
  void werben_();
  void beenden_(const char *ergebnis);
  void schluessel_uebernehmen_();
  void belegung_melden_();
  void signal_melden_();

  text_sensor::TextSensor *signal_{nullptr};
  text_sensor::TextSensor *gekoppelt_{nullptr};
  text_sensor::TextSensor *kopplung_{nullptr};

  ESPPreferenceObject pref_;
  Speicher speicher_{};
  std::array<Sicht, PLAETZE> sicht_{};
  std::array<int, PLAETZE> gemeldet_{};  // zuletzt gemeldete Signalstärke, 0 = nicht da
  uint32_t letzte_meldung_{0};
  uint32_t letzte_pruefung_{0};

  int platz_{-1};  // >= 0: es wird gekoppelt
  uint32_t seit_{0};
  esp_gatt_if_t gatts_if_{ESP_GATT_IF_NONE};
  uint16_t dienst_{0};
  bool verbunden_{false};
  uint16_t verbindung_{0};
  esp_bd_addr_t gegenueber_{};
};

}  // namespace esphome::portier_handys

#endif
