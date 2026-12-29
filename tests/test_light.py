"""Regression tests for the light entity, run against minimal Home Assistant stubs."""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest import mock

PACKAGE_PATH = Path(__file__).parents[1] / "custom_components" / "roehn_wizard"


def _load_light_module():
    """Import light.py with stubs, leaving sys.modules as it was."""

    class Entity:
        def __init__(self, coordinator=None) -> None:
            self.coordinator = coordinator

        async def async_added_to_hass(self) -> None: ...

        def async_on_remove(self, _remove) -> None: ...

        def async_write_ha_state(self) -> None: ...

        def __class_getitem__(cls, _item):
            return cls

    def module(name: str, **attrs) -> types.ModuleType:
        result = types.ModuleType(name)
        result.__dict__.update(attrs)
        return result

    names = types.SimpleNamespace(BRIGHTNESS="brightness", ONOFF="onoff")
    pkg = module("roehn_light", RoehnRuntimeData=object, module_device_info=lambda *_: {})
    pkg.__path__ = []
    stubs = {
        "homeassistant": module("homeassistant"),
        "homeassistant.components": module("components"),
        "homeassistant.components.light": module(
            "light", ATTR_BRIGHTNESS="brightness", ColorMode=names, LightEntity=type("LightEntity", (), {})
        ),
        "homeassistant.config_entries": module("config_entries", ConfigEntry=object),
        "homeassistant.core": module("core", HomeAssistant=object, callback=lambda func: func),
        "homeassistant.helpers": module("helpers"),
        "homeassistant.helpers.entity_platform": module("entity_platform", AddEntitiesCallback=object),
        "homeassistant.helpers.update_coordinator": module("update_coordinator", CoordinatorEntity=Entity),
        "roehn_light": pkg,
        "roehn_light.coordinator": module("coordinator", RoehnCoordinator=object),
        "roehn_light.protocol": module("protocol", DeviceInfo=object),
        "roehn_light.resources": module("resources", ModuleDriverInfo=object, ResourcesIndex=object),
    }
    spec = importlib.util.spec_from_file_location("roehn_light.light", PACKAGE_PATH / "light.py")
    assert spec is not None and spec.loader is not None
    result = importlib.util.module_from_spec(spec)
    # Python before 3.10 has no dataclass(slots=True); the tests do not need it.
    source = (PACKAGE_PATH / "light.py").read_text().replace("@dataclass(slots=True)", "@dataclass")
    with mock.patch.dict(sys.modules, {**stubs, spec.name: result}):
        exec(compile(source, str(PACKAGE_PATH / "light.py"), "exec"), result.__dict__)  # noqa: S102
    return result


LIGHT = _load_light_module()


class FakeCoordinator:
    """Processor stand-in that echoes levels as R:LOAD feedback."""

    def __init__(self, level: int | None = None, echo: bool = True) -> None:
        self.sent: list[int] = []
        self.level = level
        self.echo = echo
        self.listener = None

    def get_load_level(self, _address: int, _channel: int) -> int | None:
        return self.level

    def async_add_load_listener(self, listener):
        self.listener = listener
        return lambda: None

    def feedback(self, level: int) -> None:
        self.level = level
        self.listener(156, 1, level)

    async def async_set_load(self, _address: int, _channel: int, level: int) -> None:
        self.sent.append(level)
        if self.echo:
            self.feedback(level)


def _light(coordinator: FakeCoordinator, dimmer: bool = True):
    description = types.SimpleNamespace(
        serial_hex="00:01", model="ADP-DIM8", extended_model="", driver_info=None,
        channel=1, device_id=156, hsnet_id=156, supports_brightness=dimmer,
    )
    entity = LIGHT.RoehnDimmerLight(coordinator, types.SimpleNamespace(entry_id="entry"), description)
    device = types.SimpleNamespace(device_id=156, hsnet_id=156, status=3)
    patcher = mock.patch.object(type(entity), "_device", new_callable=mock.PropertyMock, return_value=device)
    patcher.start()
    asyncio.run(entity.async_added_to_hass())
    return entity, patcher


class LightTurnOnTests(unittest.TestCase):
    def _entity(self, coordinator: FakeCoordinator, dimmer: bool = True):
        entity, patcher = _light(coordinator, dimmer)
        self.addCleanup(patcher.stop)
        return entity

    def test_turn_on_after_turn_off_restores_level(self) -> None:
        for echo in (True, False):
            with self.subTest(echo=echo):
                coordinator = FakeCoordinator(echo=echo)
                entity = self._entity(coordinator)
                asyncio.run(entity.async_turn_on(brightness=102))
                asyncio.run(entity.async_turn_off())
                asyncio.run(entity.async_turn_on())
                self.assertEqual(coordinator.sent, [40, 0, 40])

    def test_turn_off_first_then_on_uses_full_level(self) -> None:
        coordinator = FakeCoordinator(level=0)
        entity = self._entity(coordinator)
        asyncio.run(entity.async_turn_off())
        asyncio.run(entity.async_turn_on())
        self.assertEqual(coordinator.sent, [0, 100])

    def test_level_set_on_keypad_is_restored(self) -> None:
        coordinator = FakeCoordinator(level=70)
        entity = self._entity(coordinator)
        coordinator.feedback(0)
        asyncio.run(entity.async_turn_on())
        coordinator.feedback(55)
        coordinator.feedback(0)
        asyncio.run(entity.async_turn_on())
        self.assertEqual(coordinator.sent, [70, 55])

    def test_lowest_brightness_does_not_switch_off(self) -> None:
        coordinator = FakeCoordinator()
        entity = self._entity(coordinator)
        asyncio.run(entity.async_turn_on(brightness=1))
        self.assertEqual(coordinator.sent, [1])

    def test_relay_always_uses_full_level(self) -> None:
        coordinator = FakeCoordinator()
        entity = self._entity(coordinator, dimmer=False)
        asyncio.run(entity.async_turn_off())
        asyncio.run(entity.async_turn_on())
        self.assertEqual(coordinator.sent, [0, 100])


if __name__ == "__main__":
    unittest.main()
