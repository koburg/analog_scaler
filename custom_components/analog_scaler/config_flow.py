import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import *

DEVICE_CLASSES = [
    "temperature", "humidity", "pressure",
    "power", "current", "voltage",
    "battery", "signal_strength",
]

STATE_CLASSES = [
    "measurement", "total", "total_increasing",
]


def range_schema(data):
    schema = {}
    for key, default in RANGE_DEFAULTS.items():
        schema[vol.Required(key, default=data.get(key, default))] = selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=-100000, max=100000, step=1 if key in (CONF_MIN_ANALOG, CONF_MAX_ANALOG) else 0.1
            )
        )
        entity_key = RANGE_ENTITY_KEYS[key]
        entity = data.get(entity_key)
        schema[vol.Optional(
            entity_key,
            description={"suggested_value": entity} if entity else None,
        )] = selector.EntitySelector()
    return schema


def range_errors(data):
    for minimum, maximum, error in (
        (CONF_MIN_ANALOG, CONF_MAX_ANALOG, "analog_range_invalid"),
        (CONF_MIN_LIMIT, CONF_MAX_LIMIT, "output_range_invalid"),
    ):
        if (
            not data.get(RANGE_ENTITY_KEYS[minimum])
            and not data.get(RANGE_ENTITY_KEYS[maximum])
            and data[minimum] == data[maximum]
        ):
            return {"base": error}
    return {}


class AnalogScalerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            errors = range_errors(user_input)

            if not errors:
                return self.async_create_entry(
                    title=user_input["name"],
                    data=user_input
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self._get_schema(user_input),
            errors=errors,
            description_placeholders=self._preview(user_input)
        )

    def _get_schema(self, user_input):
        return vol.Schema({
            vol.Required("name", default=(user_input or {}).get("name", "Analog Scaler")): str,

            vol.Required(CONF_SOURCE): selector.EntitySelector(
            selector.EntitySelectorConfig(
            domain=["sensor", "input_number", "number"]
                )
            ),

            **range_schema(user_input or {}),

            vol.Optional(CONF_UNIT): selector.TextSelector(),

            vol.Optional(CONF_DEVICE_CLASS): selector.SelectSelector(
                selector.SelectSelectorConfig(options=DEVICE_CLASSES)
            ),

            vol.Optional(CONF_STATE_CLASS): selector.SelectSelector(
                selector.SelectSelectorConfig(options=STATE_CLASSES)
            ),
        })

    def _preview(self, user_input):
        """Live preview af scaling"""
        if not user_input:
            return {"preview": "Indtast værdier for preview"}

        if any(user_input.get(key) for key in RANGE_ENTITY_KEYS.values()):
            return {"preview": "Preview er ikke tilgængeligt med dynamiske grænser"}
        current = 12345
        min_a = user_input.get(CONF_MIN_ANALOG, 0)
        max_a = user_input.get(CONF_MAX_ANALOG, 1)
        min_l = user_input.get(CONF_MIN_LIMIT, 0)
        max_l = user_input.get(CONF_MAX_LIMIT, 1)
        if max_a == min_a:
            return {"preview": "Ugyldigt range"}
        norm = max(0.0, min(1.0, (current - min_a) / (max_a - min_a)))
        return {"preview": f"Eksempel: {current} → {round(norm * (max_l - min_l) + min_l, 2)}"}

    @staticmethod
    def async_get_options_flow(entry):
        return AnalogScalerOptionsFlow(entry)


class AnalogScalerOptionsFlow(config_entries.OptionsFlow):

    def __init__(self, entry):
        self._entry = entry

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            # Explicitly clear any entity stored in the original entry data.
            for key in RANGE_ENTITY_KEYS.values():
                user_input.setdefault(key, None)
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=self._get_schema(),
        )

    def _get_schema(self):
        data = {**self._entry.data, **self._entry.options}

        return vol.Schema({
            vol.Required(CONF_SOURCE, default=data.get(CONF_SOURCE)): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=["sensor", "input_number", "number"]
                )
            ),
            **range_schema(data),
        })
        