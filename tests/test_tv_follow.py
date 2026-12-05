"""Tests for tv_follow.py: the main zone on and off with the TV."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .fakes import FakeTelnet

TV = "media_player.lg_tv"


async def _settle(hass: HomeAssistant) -> None:
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()


# The TV's input here is DVD: the test receiver lists its inputs without
# telnet names, so TV Audio's listed code differs from the one it reports.


async def _with_tv(
    hass: HomeAssistant, entry: MockConfigEntry, tv_state: str, *lines: str, tv_input: str | None = "DVD"
) -> FakeTelnet:
    telnet = FakeTelnet.instances[-1]
    telnet.push(*lines)
    await _settle(hass)
    hass.states.async_set(TV, tv_state)
    options = {**entry.options, "television": TV}
    if tv_input:
        options["tv_input"] = tv_input
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()
    telnet.sent.clear()
    return telnet


async def test_the_main_zone_turns_on_with_the_tv(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _with_tv(hass, loaded_entry, "off", "PWSTANDBY", "ZMOFF", "SICD")
    # The receiver takes each command, so turning on waits for nothing.
    telnet.echo = True
    hass.states.async_set(TV, "on")
    await _settle(hass)
    assert "ZMON" in telnet.sent
    assert "SIDVD" in telnet.sent


async def test_the_tv_turns_the_zone_on_also_with_inputs_chosen_in_standby(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Choose the input in standby sends the input alone; the TV still turns it on."""
    hass.config_entries.async_update_entry(
        loaded_entry, options={**loaded_entry.options, "source_in_standby": True}
    )
    telnet = await _with_tv(hass, loaded_entry, "off", "PWSTANDBY", "ZMOFF", "SICD")
    hass.states.async_set(TV, "on")
    await _settle(hass)
    assert telnet.sent.index("ZMON") < telnet.sent.index("SIDVD")


async def test_the_main_zone_turns_off_with_the_tv_on_its_input(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _with_tv(hass, loaded_entry, "on", "PWON", "ZMON", "SIDVD")
    hass.states.async_set(TV, "off")
    await _settle(hass)
    assert "ZMOFF" in telnet.sent


async def test_music_on_another_input_keeps_playing_when_the_tv_goes_off(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _with_tv(hass, loaded_entry, "on", "PWON", "ZMON", "SICD")
    hass.states.async_set(TV, "standby")
    await _settle(hass)
    assert telnet.sent == []


async def test_a_tv_that_appears_or_comes_back_switches_nothing(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _with_tv(hass, loaded_entry, "unavailable", "PWON", "ZMON", "SICD")
    hass.states.async_set(TV, "on")
    await _settle(hass)
    hass.states.async_set(TV, "playing")
    await _settle(hass)
    assert telnet.sent == []


async def test_without_an_input_the_zone_does_not_follow(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _with_tv(hass, loaded_entry, "off", "PWSTANDBY", "ZMOFF", tv_input=None)
    hass.states.async_set(TV, "on")
    await _settle(hass)
    assert telnet.sent == []


async def test_nothing_follows_during_an_announcement(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _with_tv(hass, loaded_entry, "off", "PWSTANDBY", "ZMOFF")
    loaded_entry.runtime_data.announcing.add("main")
    hass.states.async_set(TV, "on")
    await _settle(hass)
    loaded_entry.runtime_data.announcing.clear()
    assert telnet.sent == []


async def test_another_tv_is_watched_instead_and_unloading_stops(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _with_tv(hass, loaded_entry, "off", "PWSTANDBY", "ZMOFF")
    other = "media_player.other_tv"
    hass.states.async_set(other, "off")
    hass.config_entries.async_update_entry(
        loaded_entry, options={**loaded_entry.options, "television": other}
    )
    await hass.async_block_till_done()
    hass.states.async_set(TV, "on")
    await _settle(hass)
    assert telnet.sent == []
    assert await hass.config_entries.async_unload(loaded_entry.entry_id)
    hass.states.async_set(other, "on")
    await _settle(hass)
    assert "SIDVD" not in telnet.sent


async def test_a_refused_switch_is_logged(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    await _with_tv(hass, loaded_entry, "off", "PWSTANDBY", "ZMOFF")
    refuse = AsyncMock(side_effect=HomeAssistantError("refused"))
    with patch("homeassistant.core.ServiceRegistry.async_call", refuse):
        hass.states.async_set(TV, "on")
        await _settle(hass)
    assert "with the TV did not work" in caplog.text
