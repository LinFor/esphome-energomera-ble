import re
from esphome import pins
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import ble_client, binary_sensor, time
from esphome.components import sensor as esphome_sensor
from esphome.components import text_sensor as esphome_text_sensor
from esphome.components import datetime as esphome_datetime
from esphome.const import (
    CONF_ID,
    CONF_NAME,
    CONF_PIN,
    CONF_SIGNAL_STRENGTH,
    CONF_TIME_ID,
    CONF_UPDATE_INTERVAL,
    ENTITY_CATEGORY_DIAGNOSTIC,
    DEVICE_CLASS_DURATION,
    DEVICE_CLASS_SIGNAL_STRENGTH,
    DEVICE_CLASS_TIMESTAMP,
    STATE_CLASS_MEASUREMENT,
    STATE_CLASS_TOTAL_INCREASING,
    UNIT_DECIBEL_MILLIWATT,
    UNIT_MILLISECOND,
)

CODEOWNERS = ["@latonita"]

AUTO_LOAD = ["binary_sensor", "datetime", "text_sensor"]

DEPENDENCIES = ["ble_client", "sensor"]

MULTI_CONF = True

DEFAULTS_MAX_SENSOR_INDEX = 12
DEFAULTS_UPDATE_INTERVAL = "60s"
DEFAULTS_RX_BUFFER_SIZE = 1024

CONF_ENERGOMERA_BLE_ID = "energomera_ble_id"
CONF_REQUEST = "request"
CONF_SUB_INDEX = "sub_index"
CONF_TRIES_TILL_REBOOT = "tries_till_reboot"
CONF_RX_BUFFER_SIZE = "rx_buffer_size"
CONF_LAST_POLL_DURATION = "last_poll_duration"
CONF_SUCCESSFUL_CYCLES = "successful_cycles"
CONF_FAILED_CYCLES = "failed_cycles"
CONF_LAST_UPDATE = "last_update"
CONF_LAST_UPDATE_TEXT = "last_update_text"

energomera_ble_ns = cg.esphome_ns.namespace("energomera_ble")
EnergomeraBle = energomera_ble_ns.class_(
    "EnergomeraBleComponent", cg.Component, ble_client.BLEClientNode
)
EnergomeraLastUpdateDatetime = energomera_ble_ns.class_(
    "EnergomeraLastUpdateDatetime", esphome_datetime.DateTimeEntity
)


def validate_request_format(value):
    if not value.endswith(")"):
        value += "()"

    pattern = r"\b[a-zA-Z_][a-zA-Z0-9_]*\s*\(.*\)$"
    if not re.match(pattern, value):
        raise cv.Invalid(
            "Invalid request format. Proper is 'REQUEST' or 'REQUEST()' or 'REQUEST(ARGS)'"
        )

    if len(value) > 60:
        raise cv.Invalid(
            "Request length must be no longer than 60 characters including ()"
        )
    return value

CONFIG_SCHEMA = cv.All(
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(EnergomeraBle),
            cv.Optional(
                CONF_UPDATE_INTERVAL, default=DEFAULTS_UPDATE_INTERVAL
            ): cv.update_interval,
            cv.Optional(CONF_RX_BUFFER_SIZE, default=DEFAULTS_RX_BUFFER_SIZE): cv.int_range(
                min=64, max=4096
            ),
            cv.Optional(CONF_SIGNAL_STRENGTH): cv.maybe_simple_value(
                esphome_sensor.sensor_schema(
                    unit_of_measurement=UNIT_DECIBEL_MILLIWATT,
                    accuracy_decimals=0,
                    device_class=DEVICE_CLASS_SIGNAL_STRENGTH,
                    state_class=STATE_CLASS_MEASUREMENT,
                    entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
                ),
                key=CONF_NAME,
            ),
            cv.Optional(CONF_LAST_POLL_DURATION): cv.maybe_simple_value(
                esphome_sensor.sensor_schema(
                    unit_of_measurement=UNIT_MILLISECOND,
                    accuracy_decimals=0,
                    device_class=DEVICE_CLASS_DURATION,
                    state_class=STATE_CLASS_MEASUREMENT,
                    entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
                ),
                key=CONF_NAME,
            ),
            cv.Optional(CONF_SUCCESSFUL_CYCLES): cv.maybe_simple_value(
                esphome_sensor.sensor_schema(
                    accuracy_decimals=0,
                    state_class=STATE_CLASS_TOTAL_INCREASING,
                    entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
                ),
                key=CONF_NAME,
            ),
            cv.Optional(CONF_FAILED_CYCLES): cv.maybe_simple_value(
                esphome_sensor.sensor_schema(
                    accuracy_decimals=0,
                    state_class=STATE_CLASS_TOTAL_INCREASING,
                    entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
                ),
                key=CONF_NAME,
            ),
            cv.Optional(CONF_LAST_UPDATE): cv.maybe_simple_value(
                esphome_datetime.datetime_schema(EnergomeraLastUpdateDatetime),
                key=CONF_NAME,
            ),
            cv.Optional(CONF_LAST_UPDATE_TEXT): cv.maybe_simple_value(
                esphome_text_sensor.text_sensor_schema(
                    entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
                ),
                key=CONF_NAME,
            ),
            cv.Optional(CONF_TIME_ID): cv.use_id(time.RealTimeClock),
            cv.Required(CONF_PIN): cv.int_range(min=0,max=999999),
            cv.Optional(CONF_TRIES_TILL_REBOOT, default=60): cv.int_range(min=1, max=9999),
        }
    )
    .extend(ble_client.BLE_CLIENT_SCHEMA)
    .extend(cv.polling_component_schema("60s"))
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await ble_client.register_ble_node(var, config)

    if signal_strength_config := config.get(CONF_SIGNAL_STRENGTH):
        sens = await esphome_sensor.new_sensor(signal_strength_config)
        cg.add(var.set_signal_strength(sens))

    if last_poll_duration_config := config.get(CONF_LAST_POLL_DURATION):
        sens = await esphome_sensor.new_sensor(last_poll_duration_config)
        cg.add(var.set_last_poll_duration_sensor(sens))

    if successful_cycles_config := config.get(CONF_SUCCESSFUL_CYCLES):
        sens = await esphome_sensor.new_sensor(successful_cycles_config)
        cg.add(var.set_successful_cycles_sensor(sens))

    if failed_cycles_config := config.get(CONF_FAILED_CYCLES):
        sens = await esphome_sensor.new_sensor(failed_cycles_config)
        cg.add(var.set_failed_cycles_sensor(sens))

    if last_update_config := config.get(CONF_LAST_UPDATE):
        dt = await esphome_datetime.new_datetime(last_update_config)
        cg.add(var.set_last_update_datetime(dt))

    if last_update_text_config := config.get(CONF_LAST_UPDATE_TEXT):
        sens = await esphome_text_sensor.new_text_sensor(last_update_text_config)
        cg.add(var.set_last_update_text_sensor(sens))

    if CONF_TIME_ID in config:
        time_ = await cg.get_variable(config[CONF_TIME_ID])
        cg.add(var.set_time_source(time_))


    cg.add(var.set_update_interval(config[CONF_UPDATE_INTERVAL]))

    cg.add(var.set_rx_buffer_size(config[CONF_RX_BUFFER_SIZE]))
    cg.add(var.set_passkey(config[CONF_PIN]))
    cg.add(var.set_tries_till_reboot(config[CONF_TRIES_TILL_REBOOT]))
