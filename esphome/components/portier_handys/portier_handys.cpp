#include "portier_handys.h"

#ifdef USE_ESP32

#include <cstring>
#include <memory>
#include <string>

#include "esphome/components/ble_device_base/ble_aes_ccm.h"
#include "esphome/core/hal.h"
#include "esphome/core/log.h"

namespace esphome::portier_handys {

static const char *const TAG = "portier_handys";

static constexpr uint16_t APP_ID = 0x50;  // „P“, unterscheidet sich von esp32_ble_server (0)
static constexpr uint16_t PULS_DIENST = 0x180D;
static constexpr uint16_t PULS_WERT = 0x2A37;
static constexpr uint32_t KOPPELN_MS = 120000;
static constexpr uint32_t WEG_MS = 60000;  // so lange nicht gesehen: nicht mehr da
static constexpr int SPRUNG_DB = 4;

// Ein Pulsmesser, weil iPhone und Apple Watch solche Geräte in ihren Bluetooth-Einstellungen zeigen
static uint8_t WERBUNG[] = {2, 0x01, 0x06, 3, 0x19, 0x40, 0x03, 3, 0x03, 0x0D, 0x18,
                            8, 0x09, 'P',  'o', 'r', 't',  'i',  'e', 'r'};

static esp_ble_adv_params_t werbung_parameter() {
  esp_ble_adv_params_t p{};
  p.adv_int_min = 0x30;
  p.adv_int_max = 0x60;
  p.adv_type = ADV_TYPE_IND;
  p.own_addr_type = BLE_ADDR_TYPE_PUBLIC;
  p.channel_map = ADV_CHNL_ALL;
  p.adv_filter_policy = ADV_FILTER_ALLOW_SCAN_ANY_CON_ANY;
  return p;
}

// Passt die wechselnde Adresse (RPA) zum Schlüssel? Rechnet ESPHome selbst.
static bool passt(const esp_bd_addr_t adresse, const uint8_t *irk) {
  uint8_t klar[16] = {0};
  uint8_t geheim[16];
  memcpy(klar + 13, adresse, 3);
  ble_device_base::aes128_encrypt_block(irk, klar, geheim);
  return memcmp(geheim + 13, adresse + 3, 3) == 0;
}

void PortierHandys::setup() {
  this->pref_ = global_preferences->make_preference<Speicher>(fnv1_hash("portier_handys_v1"));
  if (!this->pref_.load(&this->speicher_))
    this->speicher_ = {};
  this->belegung_melden_();
  this->signal_->publish_state("keins");
  this->kopplung_->publish_state("aus");
}

void PortierHandys::dump_config() { ESP_LOGCONFIG(TAG, "Portier: Handys und Uhren an der Tür"); }

void PortierHandys::belegung_melden_() {
  std::string text;
  for (int i = 0; i < PLAETZE; i++) {
    if (this->ist_belegt_(i))
      text += (text.empty() ? "" : " ") + std::to_string(i + 1);
  }
  this->gekoppelt_->publish_state(text.empty() ? "keins" : text);
}

// --- Erkennen --------------------------------------------------------------------

bool PortierHandys::parse_device(const esp32_ble_tracker::ESPBTDevice &device) {
  // Nur wechselnde, auflösbare Adressen (oberste zwei Bits 01)
  if (this->speicher_.belegt == 0 || (device.address_uint64() >> 46) != 1)
    return false;
  for (int i = 0; i < PLAETZE; i++) {
    if (!this->ist_belegt_(i) || !device.resolve_irk(this->speicher_.irk[i].data()))
      continue;
    Sicht &s = this->sicht_[i];
    s.rssi = s.da ? s.rssi * 0.6f + device.get_rssi() * 0.4f : device.get_rssi();
    s.da = true;
    s.zuletzt = millis();
    return true;
  }
  return false;
}

// Meldet „1:-62 3:-80“ (Platz:Signal in dBm). Näherkommen nach 1 s, alles andere gedrosselt,
// damit ein Handy im Flur nicht ständig Meldungen erzeugt.
void PortierHandys::signal_melden_() {
  const uint32_t jetzt = millis();
  bool sofort = false, anders = false;
  std::array<int, PLAETZE> neu{};
  for (int i = 0; i < PLAETZE; i++) {
    Sicht &s = this->sicht_[i];
    if (s.da && jetzt - s.zuletzt > WEG_MS)
      s.da = false;
    neu[i] = s.da ? static_cast<int>(s.rssi) : 0;
    const int alt = this->gemeldet_[i];
    if ((neu[i] == 0) != (alt == 0) || (neu[i] != 0 && neu[i] - alt >= SPRUNG_DB))
      sofort = true;
    if (neu[i] != 0 && alt - neu[i] >= SPRUNG_DB)
      anders = true;
  }
  if (!sofort && !(anders && jetzt - this->letzte_meldung_ > 15000))
    return;
  this->letzte_meldung_ = jetzt;
  this->gemeldet_ = neu;
  std::string text;
  for (int i = 0; i < PLAETZE; i++) {
    if (neu[i] != 0)
      text += (text.empty() ? "" : " ") + std::to_string(i + 1) + ":" + std::to_string(neu[i]);
  }
  this->signal_->publish_state(text.empty() ? "keins" : text);
}

void PortierHandys::loop() {
  const uint32_t jetzt = millis();
  if (jetzt - this->letzte_pruefung_ < 1000)
    return;
  this->letzte_pruefung_ = jetzt;
  this->signal_melden_();
  if (this->platz_ >= 0 && jetzt - this->seit_ > KOPPELN_MS)
    this->beenden_("abgelaufen");
}

// --- Koppeln ---------------------------------------------------------------------

void PortierHandys::koppeln(int platz) {
  if (platz < 1 || platz > PLAETZE || !esp32_ble::global_ble->is_active())
    return;
  if (this->platz_ >= 0)
    this->beenden_("aus");
  this->platz_ = platz - 1;
  this->seit_ = millis();
  // Eine liegen gebliebene Kopplung verdeckte die wechselnde Adresse des Geräts
  int anzahl = esp_ble_get_bond_device_num();
  if (anzahl > 0) {
    std::unique_ptr<esp_ble_bond_dev_t[]> liste(new esp_ble_bond_dev_t[anzahl]);
    if (esp_ble_get_bond_device_list(&anzahl, liste.get()) == ESP_OK) {
      for (int i = 0; i < anzahl; i++)
        esp_ble_remove_bond_device(liste[i].bd_addr);
    }
  }

  esp_ble_auth_req_t auth = ESP_LE_AUTH_REQ_SC_BOND;
  uint8_t tausch = ESP_BLE_ENC_KEY_MASK | ESP_BLE_ID_KEY_MASK;
  esp_ble_gap_set_security_param(ESP_BLE_SM_AUTHEN_REQ_MODE, &auth, sizeof(auth));
  esp_ble_gap_set_security_param(ESP_BLE_SM_SET_INIT_KEY, &tausch, sizeof(tausch));
  esp_ble_gap_set_security_param(ESP_BLE_SM_SET_RSP_KEY, &tausch, sizeof(tausch));

  this->kopplung_->publish_state("wartet " + std::to_string(platz));
  if (this->dienst_ != 0) {
    this->werben_();
  } else if (this->gatts_if_ == ESP_GATT_IF_NONE) {
    esp_ble_gatts_app_register(APP_ID);
  }
}

void PortierHandys::werben_() {
  esp_ble_gap_config_adv_data_raw(WERBUNG, sizeof(WERBUNG));
  auto p = werbung_parameter();
  esp_ble_gap_start_advertising(&p);
}

void PortierHandys::beenden_(const char *ergebnis) {
  const int platz = this->platz_ + 1;
  this->platz_ = -1;
  esp_ble_gap_stop_advertising();
  if (this->verbunden_)
    esp_ble_gatts_close(this->gatts_if_, this->verbindung_);
  const bool nur_aus = strcmp(ergebnis, "aus") == 0;
  this->kopplung_->publish_state(nur_aus ? ergebnis : std::string(ergebnis) + " " + std::to_string(platz));
}

void PortierHandys::abbrechen() {
  if (this->platz_ >= 0)
    this->beenden_("aus");
}

void PortierHandys::loeschen(int platz) {
  if (platz < 1 || platz > PLAETZE)
    return;
  this->speicher_.irk[platz - 1].fill(0);
  this->speicher_.belegt &= ~(1 << (platz - 1));
  this->sicht_[platz - 1] = {};
  this->pref_.save(&this->speicher_);
  global_preferences->sync();
  this->belegung_melden_();
}

void PortierHandys::gatts_event_handler(esp_gatts_cb_event_t event, esp_gatt_if_t gatts_if,
                                        esp_ble_gatts_cb_param_t *param) {
  if (event == ESP_GATTS_REG_EVT) {
    if (param->reg.app_id != APP_ID)
      return;
    this->gatts_if_ = gatts_if;
    esp_gatt_srvc_id_t id{};
    id.is_primary = true;
    id.id.uuid.len = ESP_UUID_LEN_16;
    id.id.uuid.uuid.uuid16 = PULS_DIENST;
    esp_ble_gatts_create_service(gatts_if, &id, 4);
    return;
  }
  if (gatts_if != this->gatts_if_)
    return;
  switch (event) {
    case ESP_GATTS_CREATE_EVT: {
      this->dienst_ = param->create.service_handle;
      esp_bt_uuid_t wert{};
      wert.len = ESP_UUID_LEN_16;
      wert.uuid.uuid16 = PULS_WERT;
      static uint8_t puls[] = {0, 0};
      esp_attr_value_t inhalt{};
      inhalt.attr_max_len = inhalt.attr_len = sizeof(puls);
      inhalt.attr_value = puls;
      esp_attr_control_t antwort{ESP_GATT_AUTO_RSP};
      // Lesen nur verschlüsselt: Auch das bringt das Handy zum Koppeln
      esp_ble_gatts_add_char(this->dienst_, &wert, ESP_GATT_PERM_READ_ENCRYPTED, ESP_GATT_CHAR_PROP_BIT_READ,
                             &inhalt, &antwort);
      break;
    }
    case ESP_GATTS_ADD_CHAR_EVT:
      esp_ble_gatts_start_service(this->dienst_);
      break;
    case ESP_GATTS_START_EVT:
      if (this->platz_ >= 0)
        this->werben_();
      break;
    case ESP_GATTS_CONNECT_EVT:
      // Verbindungen, die der ESP selbst aufbaut (Nuki), melden sich hier auch: link_role 0
      if (param->connect.link_role != 1)
        return;
      if (this->platz_ < 0) {
        esp_ble_gatts_close(gatts_if, param->connect.conn_id);
        return;
      }
      this->verbunden_ = true;
      this->verbindung_ = param->connect.conn_id;
      memcpy(this->gegenueber_, param->connect.remote_bda, sizeof(esp_bd_addr_t));
      esp_ble_set_encryption(param->connect.remote_bda, ESP_BLE_SEC_ENCRYPT_NO_MITM);
      break;
    case ESP_GATTS_DISCONNECT_EVT:
      if (!this->verbunden_ || param->disconnect.conn_id != this->verbindung_)
        return;
      this->verbunden_ = false;
      if (this->platz_ >= 0)
        this->werben_();  // abgebrochen oder fremdes Gerät: weiter warten
      break;
    default:
      break;
  }
}

void PortierHandys::gap_event_handler(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *param) {
  if (this->platz_ < 0 || !this->verbunden_)
    return;
  if (event == ESP_GAP_BLE_SEC_REQ_EVT) {
    if (memcmp(param->ble_security.ble_req.bd_addr, this->gegenueber_, sizeof(esp_bd_addr_t)) == 0)
      esp_ble_gap_security_rsp(param->ble_security.ble_req.bd_addr, true);
  } else if (event == ESP_GAP_BLE_AUTH_CMPL_EVT) {
    if (param->ble_security.auth_cmpl.success) {
      this->schluessel_uebernehmen_();
    } else {
      ESP_LOGW(TAG, "Koppeln abgelehnt, Grund 0x%x", param->ble_security.auth_cmpl.fail_reason);
      this->beenden_("fehler");
    }
  }
}

// Der Schlüssel zählt nur, wenn er die Adresse erklärt, mit der sich das Gerät gerade gemeldet hat.
// So ist auch die Reihenfolge der Bytes geprüft.
void PortierHandys::schluessel_uebernehmen_() {
  int anzahl = esp_ble_get_bond_device_num();
  bool gefunden = false;
  Schluessel irk{};
  if (anzahl > 0) {
    std::unique_ptr<esp_ble_bond_dev_t[]> liste(new esp_ble_bond_dev_t[anzahl]);
    if (esp_ble_get_bond_device_list(&anzahl, liste.get()) != ESP_OK)
      anzahl = 0;
    for (int i = 0; i < anzahl; i++) {
      if (!gefunden && (liste[i].bond_key.key_mask & ESP_BLE_ID_KEY_MASK)) {
        const uint8_t *roh = liste[i].bond_key.pid_key.irk;
        Schluessel vorn, hinten;
        for (int b = 0; b < 16; b++) {
          vorn[b] = roh[b];
          hinten[b] = roh[15 - b];
        }
        if (passt(this->gegenueber_, hinten.data())) {
          irk = hinten;
          gefunden = true;
        } else if (passt(this->gegenueber_, vorn.data())) {
          irk = vorn;
          gefunden = true;
        }
      }
      // Die Kopplung selbst braucht niemand mehr, es ging nur um den Schlüssel
      esp_ble_remove_bond_device(liste[i].bd_addr);
    }
  }
  if (!gefunden) {
    this->beenden_("fehler");
    return;
  }
  // Dasselbe Gerät noch einmal: Es soll nicht auf zwei Plätzen stehen
  for (int i = 0; i < PLAETZE; i++) {
    if (i != this->platz_ && this->ist_belegt_(i) && this->speicher_.irk[i] == irk) {
      this->beenden_("doppelt");
      return;
    }
  }
  this->speicher_.irk[this->platz_] = irk;
  this->speicher_.belegt |= 1 << this->platz_;
  this->sicht_[this->platz_] = {};
  this->pref_.save(&this->speicher_);
  global_preferences->sync();
  this->belegung_melden_();
  this->beenden_("gekoppelt");
}

}  // namespace esphome::portier_handys

#endif
