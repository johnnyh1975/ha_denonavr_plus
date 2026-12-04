"""Tests for all_zones.py: mute every zone, or turn every zone off, at once."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import all_zones
from custom_components.denonavr_plus.avr.errors import CommandNotSent

from .fakes import FakeTelnet


async def _push(hass: HomeAssistant, *lines: str) -> FakeTelnet:
    telnet = FakeTelnet.instances[-1]
    telnet.push(*lines)
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()
    telnet.sent.clear()
    return telnet


async def _press(hass: HomeAssistant, entity_id: str) -> None:
    await hass.services.async_call("button", "press", {"entity_id": entity_id}, blocking=True)
    await hass.async_block_till_done()


async def test_mute_all_mutes_the_zones_that_are_on(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _push(hass, "PWON", "ZMON", "MUOFF", "Z2OFF")
    await _press(hass, "button.avc_x3700h_mute_all_zones")
    assert telnet.sent == ["MUON"]
    telnet = await _push(hass, "Z2ON", "Z2MUOFF")
    await _press(hass, "button.avc_x3700h_mute_all_zones")
    assert set(telnet.sent) == {"MUON", "Z2MUON"}


async def test_all_off_turns_the_main_zone_off_last(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _push(hass, "PWON", "ZMON", "Z2ON")
    await _press(hass, "button.avc_x3700h_all_zones_off")
    assert telnet.sent.index("Z2OFF") < telnet.sent.index("ZMOFF")


async def test_one_zone_shown_has_no_buttons(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    assert all_zones.zones_shown(loaded_entry.runtime_data, {"zones": []}) == ["main"]
    assert all_zones.zones_shown(loaded_entry.runtime_data, {}) == ["zone2", "main"]


async def test_a_zone_that_fails_stops_none_of_the_others(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Zone 2 refuses: the main zone still goes off, and the press says it failed."""
    telnet = await _push(hass, "PWON", "ZMON", "Z2ON")
    send = FakeTelnet.async_send

    async def refusing(self: FakeTelnet, command: str) -> None:
        if command == "Z2OFF":
            raise CommandNotSent("unreachable")
        await send(self, command)

    with patch.object(FakeTelnet, "async_send", refusing), pytest.raises(HomeAssistantError):
        await _press(hass, "button.avc_x3700h_all_zones_off")
    assert "ZMOFF" in telnet.sent
