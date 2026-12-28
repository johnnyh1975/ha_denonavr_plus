"""The presence sensor that the option "Off when the room is empty" shows."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    async_add_entities([Presence()])


class Presence(BinarySensorEntity):
    _attr_name = "Living room presence"
    _attr_unique_id = "example_home_presence"
    _attr_device_class = BinarySensorDeviceClass.OCCUPANCY
    _attr_is_on = True
    _attr_should_poll = False
