#pragma once

#include "esphome/components/ble_client/ble_client.h"
#include "esphome/core/component.h"

#ifdef USE_TIME
#include "esphome/components/time/real_time_clock.h"
#endif
#ifdef USE_DATETIME_DATETIME
#include "esphome/components/datetime/datetime_entity.h"
#endif
#ifdef USE_TEXT_SENSOR
#include "esphome/components/text_sensor/text_sensor.h"
#endif

#include <esp_gattc_api.h>

#include <array>
#include <map>
#include <string>
#include <vector>

#include "energomera_ble_sensor.h"

namespace esphome {
namespace energomera_ble {

const uint8_t VAL_NUM = 12;
using ValueRefsArray = std::array<char *, VAL_NUM>;
using SensorMap = std::multimap<std::string, EnergomeraBleSensorBase *>;

using ble_defer_fn_t = std::function<void()>;  // NOLINT

static constexpr size_t RX_HANDLES_NUM = 15;
static constexpr size_t TX_BUFFER_SIZE = 64;
static constexpr size_t DEFAULT_RX_BUFFER_SIZE = 384;  // 15 RX chars * (MTU 23 - 1) = 330 bytes + margin

static constexpr size_t DESIRED_MTU = 64;

#ifdef USE_DATETIME_DATETIME
class EnergomeraLastUpdateDatetime : public datetime::DateTimeEntity {
 public:
  void control(const datetime::DateTimeCall &call) override {
    if (call.get_year().has_value())
      this->year_ = *call.get_year();
    if (call.get_month().has_value())
      this->month_ = *call.get_month();
    if (call.get_day().has_value())
      this->day_ = *call.get_day();
    if (call.get_hour().has_value())
      this->hour_ = *call.get_hour();
    if (call.get_minute().has_value())
      this->minute_ = *call.get_minute();
    if (call.get_second().has_value())
      this->second_ = *call.get_second();
    this->publish_state();
  }
};
#endif

class EnergomeraBleComponent : public PollingComponent, public ble_client::BLEClientNode {
 public:
  EnergomeraBleComponent(){};

  void setup() override;
  void loop() override;
  void update() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::AFTER_BLUETOOTH; };

  void set_passkey(uint32_t passkey) { this->passkey_ = passkey % 1000000U; };
  void set_signal_strength(sensor::Sensor *signal_strength) { signal_strength_ = signal_strength; }
  void set_last_poll_duration_sensor(sensor::Sensor *s) { this->last_poll_duration_sensor_ = s; }
  void set_successful_cycles_sensor(sensor::Sensor *s) { this->successful_cycles_sensor_ = s; }
  void set_failed_cycles_sensor(sensor::Sensor *s) { this->failed_cycles_sensor_ = s; }
#ifdef USE_DATETIME_DATETIME
  void set_last_update_datetime(datetime::DateTimeEntity *dt) { this->last_update_datetime_ = dt; }
#endif
#ifdef USE_TEXT_SENSOR
  void set_last_update_text_sensor(text_sensor::TextSensor *s) { this->last_update_text_sensor_ = s; }
#endif
  void set_rx_buffer_size(size_t size) { this->rx_buffer_size_ = size; }
  void set_tries_till_reboot(uint16_t tries) { this->tries_till_reboot_ = tries; };
  void register_sensor(EnergomeraBleSensorBase *sensor);

  void try_connect();
  void remove_bonding();

#ifdef USE_TIME
  void set_time_source(time::RealTimeClock *rtc) { this->time_source_ = rtc; };
  void sync_device_time();  // set current time from RTC
#endif

 protected:
  void log_hex_(const char *dir, const uint8_t *data, size_t len);
  bool set_sensor_value_(EnergomeraBleSensorBase *sensor, ValueRefsArray &vals);

  enum class FsmState : uint8_t {
    NOT_INITIALIZED = 0,
    IDLE,
    STARTING,
    PREPARING_COMMAND,
    SENDING_COMMAND,
    READING_RESPONSE,
    GOT_RESPONSE,
    PUBLISH,
    ERROR,
    DISCONNECTED
  };
  FsmState state_{FsmState::NOT_INITIALIZED};
  const char *state_to_string_(FsmState state) const;
  void set_state_(FsmState state);

  void prepare_request_frame_(const std::string &request);
  void send_next_fragment_();

  // BLE send/receive
  uint16_t get_max_payload_() const;
  void run_in_ble_thread_(const ble_defer_fn_t &fn);
  ble_defer_fn_t ble_defer_fn_{nullptr};

  // BLE Thread functions
  bool ble_discover_characteristics_();
  void ble_set_error_();
  bool ble_send_next_fragment_();
  void ble_initiate_fragment_reads_(uint8_t slots);
  void ble_request_next_fragment_();
  void ble_read_fragment_(const esp_ble_gattc_cb_param_t::gattc_read_char_evt_param &param);

  void gattc_event_handler(esp_gattc_cb_event_t event, esp_gatt_if_t gattc_if,
                           esp_ble_gattc_cb_param_t *param) override;
  void gap_event_handler(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *param) override;

  uint16_t mtu_{23};

  union {
    uint8_t raw;
    struct {
      bool notifications_enabled : 1;
      bool pin_code_was_requested : 1;
      bool tx_error : 1;
      bool rx_reply : 1;
      bool already_disconnected : 1;
      bool connection_successful : 1;
    };
  } flags_{0};

  // Handles
  uint16_t ch_version_{0};
  uint16_t ch_handle_tx_{0};
  uint16_t ch_handle_cccd_{0};
  uint8_t tx_properties_{0};
  uint16_t ch_handles_rx_[RX_HANDLES_NUM]{0};

  uint8_t tx_buffer_[TX_BUFFER_SIZE];
  uint8_t *tx_ptr_{nullptr};
  uint8_t tx_data_remaining_{0};
  uint8_t tx_packet_size_{19};
  uint8_t tx_sequence_counter_{0};
  bool tx_fragment_started_{false};

  std::vector<uint8_t> rx_buffer_;
  size_t rx_buffer_size_{DEFAULT_RX_BUFFER_SIZE};
  size_t rx_len_{0};
  uint8_t rx_fragments_expected_{0};
  uint8_t rx_current_fragment_{0};

  int8_t rssi_{0};
  uint32_t passkey_{0};
  
  uint16_t error_states{0};
  uint16_t tries_till_reboot_{60};
  
#ifdef USE_TIME
  time::RealTimeClock *time_source_{nullptr};
  bool time_sync_requested_{false};
#endif

  SensorMap sensors_{};
  SensorMap::iterator request_iter{nullptr};
  SensorMap::iterator sensor_iter{nullptr};
  sensor::Sensor *signal_strength_{nullptr};
  sensor::Sensor *last_poll_duration_sensor_{nullptr};
  sensor::Sensor *successful_cycles_sensor_{nullptr};
  sensor::Sensor *failed_cycles_sensor_{nullptr};
#ifdef USE_DATETIME_DATETIME
  datetime::DateTimeEntity *last_update_datetime_{nullptr};
#endif
#ifdef USE_TEXT_SENSOR
  text_sensor::TextSensor *last_update_text_sensor_{nullptr};
#endif

  uint32_t successful_cycles_{0};
  uint32_t failed_cycles_{0};
  uint32_t poll_started_ms_{0};
  bool poll_active_{false};

  void mark_poll_start_();
  void mark_poll_success_();
  void mark_poll_failed_();

  void internal_safeguard_();

  char *get_nth_value_from_csv_(char *line, uint8_t idx);
  uint8_t get_values_from_brackets_(char *line, size_t max_len, ValueRefsArray &vals);
};

}  // namespace energomera_ble
}  // namespace esphome
