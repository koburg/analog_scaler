DOMAIN = "analog_scaler"

CONF_SOURCE = "source"
CONF_MIN_ANALOG = "min_analog"
CONF_MAX_ANALOG = "max_analog"
CONF_MIN_LIMIT = "min_limit"
CONF_MAX_LIMIT = "max_limit"

RANGE_DEFAULTS = {
    CONF_MIN_ANALOG: 0,
    CONF_MAX_ANALOG: 27648,
    CONF_MIN_LIMIT: 0.0,
    CONF_MAX_LIMIT: 100.0,
}

RANGE_ENTITY_KEYS = {key: f"{key}_entity" for key in RANGE_DEFAULTS}

CONF_UNIT = "unit"
CONF_DEVICE_CLASS = "device_class"
CONF_STATE_CLASS = "state_class"
