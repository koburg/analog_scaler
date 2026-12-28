"""Focused tests for dynamic range limits without a running Home Assistant."""

import asyncio
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "analog_scaler"


def load_modules():
    package = types.ModuleType("scaler_test")
    package.__path__ = [str(ROOT)]

    class ConfigFlow:
        def __init_subclass__(cls, **kwargs):
            super().__init_subclass__()

    class OptionsFlow:
        def async_create_entry(self, **kwargs):
            return kwargs

        def async_show_form(self, **kwargs):
            return kwargs

    class SensorEntity:
        def async_on_remove(self, remove):
            self.remove = remove

        def async_write_ha_state(self):
            self.writes += 1

    class Marker:
        def __init__(self, key, **kwargs):
            self.key = key
            self.kwargs = kwargs

    selector = types.ModuleType("homeassistant.helpers.selector")
    for name in ("Entity", "Number", "Text", "Select"):
        setattr(selector, f"{name}Selector", lambda *args: args)
        setattr(selector, f"{name}SelectorConfig", lambda **kwargs: kwargs)

    modules = {
        "scaler_test": package,
        "voluptuous": types.SimpleNamespace(Required=Marker, Optional=Marker, Schema=lambda schema: schema),
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.config_entries": types.SimpleNamespace(
            ConfigFlow=ConfigFlow, OptionsFlow=OptionsFlow, ConfigEntry=object
        ),
        "homeassistant.core": types.SimpleNamespace(HomeAssistant=object, callback=lambda fn: fn),
        "homeassistant.components": types.ModuleType("homeassistant.components"),
        "homeassistant.components.sensor": types.SimpleNamespace(SensorEntity=SensorEntity),
        "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
        "homeassistant.helpers.selector": selector,
        "homeassistant.helpers.event": types.SimpleNamespace(
            async_track_state_change_event=lambda hass, entities, listener: hass.track(entities, listener)
        ),
    }
    with patch.dict(sys.modules, modules):
        loaded = []
        for name in ("const", "config_flow", "sensor"):
            spec = importlib.util.spec_from_file_location(f"scaler_test.{name}", ROOT / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
            loaded.append(module)
        return loaded


const, flow, sensor = load_modules()


class States:
    def __init__(self, values):
        self.values = values

    def get(self, entity_id):
        value = self.values.get(entity_id)
        if value is None:
            return None
        return types.SimpleNamespace(state=str(value), attributes={}, name=entity_id)


class Hass:
    def __init__(self, values):
        self.states = States(values)

    def track(self, entities, listener):
        self.entities = set(entities)
        self.listener = listener
        return lambda: None


def entry(**overrides):
    data = {"source": "sensor.source", **const.RANGE_DEFAULTS, **overrides}
    return types.SimpleNamespace(data=data, options={}, title="Scaler", entry_id="test")


class DynamicRangesTest(unittest.TestCase):
    def make_sensor(self, values, **overrides):
        hass = Hass(values)
        entity = sensor.AnalogScalerSensor(hass, entry(**overrides))
        entity.writes = 0
        asyncio.run(entity.async_added_to_hass())
        return hass, entity

    def test_existing_fixed_ranges_and_reversed_range(self):
        _, entity = self.make_sensor(
            {"sensor.source": 25}, min_analog=100, max_analog=0, min_limit=0, max_limit=100
        )
        self.assertEqual(entity.state, 75)
        entity._hass.states.values["sensor.source"] = 120
        entity._update_state()
        self.assertEqual(entity.state, 0)

    def test_existing_equal_fixed_input_range_keeps_previous_behavior(self):
        _, entity = self.make_sensor(
            {"sensor.source": 50}, min_analog=10, max_analog=10, min_limit=20
        )
        self.assertEqual(entity.state, 20)

    def test_every_dynamic_limit_updates_and_subscribes(self):
        entities = {key: f"input_number.{key}" for key in const.RANGE_DEFAULTS}
        values = {
            "sensor.source": 50,
            entities["min_analog"]: "0",
            entities["max_analog"]: "100",
            entities["min_limit"]: "10",
            entities["max_limit"]: "110",
        }
        hass, entity = self.make_sensor(
            values, **{const.RANGE_ENTITY_KEYS[key]: value for key, value in entities.items()}
        )
        self.assertEqual(hass.entities, {"sensor.source", *entities.values()})
        self.assertEqual(entity.state, 60)
        for key, new_value, expected in (
            ("min_analog", "20", 47.5),
            ("max_analog", "200", 35),
            ("min_limit", "30", 70),
            ("max_limit", "210", 110),
        ):
            original = values[entities[key]]
            values[entities[key]] = new_value
            hass.listener(None)
            self.assertEqual(entity.state, expected, key)
            values[entities[key]] = original
        self.assertEqual(entity.writes, 4)

    def test_missing_invalid_equal_and_recovery(self):
        values = {"sensor.source": 50, "input_number.bound": "100"}
        hass, entity = self.make_sensor(values, max_analog_entity="input_number.bound")
        for invalid in ("unknown", "unavailable", "abc", "nan", "0", None):
            values["input_number.bound"] = invalid
            hass.listener(None)
            self.assertIsNone(entity.state, invalid)
        values["input_number.bound"] = "200,0"
        hass.listener(None)
        self.assertEqual(entity.state, 25)

    def test_mixed_static_dynamic_limits(self):
        _, entity = self.make_sensor(
            {"sensor.source": 50, "counter.upper": 200},
            min_analog=0, max_analog=100, min_limit=10, max_limit=100,
            max_limit_entity="counter.upper",
        )
        self.assertEqual(entity.state, 105)

    def test_form_validation_and_clearing_original_entity(self):
        settings = {"source": "sensor.source", **const.RANGE_DEFAULTS}
        invalid = {**settings, "max_analog": 0}
        self.assertEqual(flow.range_errors(invalid), {"base": "analog_range_invalid"})
        invalid["max_analog_entity"] = "sensor.bound"
        self.assertEqual(flow.range_errors(invalid), {})
        original = entry(max_analog_entity="sensor.bound")
        options = flow.AnalogScalerOptionsFlow(original)
        form = options._get_schema()
        entity_marker = next(key for key in form if key.key == "max_analog_entity")
        self.assertEqual(entity_marker.kwargs["description"]["suggested_value"], "sensor.bound")
        self.assertEqual(form[entity_marker], ())
        result = asyncio.run(options.async_step_init(settings.copy()))
        self.assertIsNone(result["data"]["max_analog_entity"])
        original.options = result["data"]
        self.assertIsNone({**original.data, **original.options}["max_analog_entity"])
        self.assertIsNone(next(
            key for key in options._get_schema() if key.key == "max_analog_entity"
        ).kwargs["description"])


if __name__ == "__main__":
    unittest.main()
