"""Tests for empty_room.py: a zone turns off when its room has been empty a while."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import empty_room, volume

from .fakes import FakeTelnet

ROOM = "binary_sensor.living_room_occupancy"
SOFA = "binary_sensor.sofa_presence"


@dataclass
class _Timer:
    delay: float
    action: Any
    active: bool = True


class _Timers:
    """The waits empty_room schedules, fired by the test instead of the clock."""

    def __init__(self) -> None:
        self.all: list[_Timer] = []

    def call_later(self, _hass: HomeAssistant, delay: float, action: Any) -> Any:
        timer = _Timer(delay, action)
        self.all.append(timer)

        def cancel() -> None:
            timer.active = False

        return cancel

    def pending(self) -> list[float]:
        return [timer.delay for timer in self.all if timer.active]

    async def fire(self, hass: HomeAssistant) -> None:
        due = [timer for timer in self.all if timer.active]
        for timer in due:
            timer.active = False
            timer.action(None)
        await hass.async_block_till_done()


@pytest.fixture
def timers(monkeypatch: pytest.MonkeyPatch) -> _Timers:
    fake = _Timers()
    monkeypatch.setattr(empty_room, "async_call_later", fake.call_later)
    return fake


async def _settle(hass: HomeAssistant) -> None:
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()


async def _room(hass: HomeAssistant, entry: MockConfigEntry, **section: Any) -> FakeTelnet:
    """The main zone on, someone in the room, its sensors chosen."""
    telnet = FakeTelnet.instances[-1]
    telnet.push("PWON", "ZMON", "SIDVD", "MV40")
    await _settle(hass)
    hass.states.async_set(ROOM, "on")
    hass.states.async_set(SOFA, "on")
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            volume.OPT_TURN_OFF: {"main": {empty_room.OPT_EMPTY_ROOM: [ROOM, SOFA], **section}},
        },
    )
    await hass.async_block_till_done()
    telnet.sent.clear()
    return telnet


async def test_the_zone_turns_off_when_everyone_has_left(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    telnet = await _room(hass, loaded_entry, **{empty_room.OPT_EMPTY_MINUTES: 10})
    hass.states.async_set(ROOM, "off")
    await hass.async_block_till_done()
    # The sofa still says someone is there.
    assert timers.pending() == []
    hass.states.async_set(SOFA, "off")
    await hass.async_block_till_done()
    assert timers.pending() == [600]
    await timers.fire(hass)
    await _settle(hass)
    assert "ZMOFF" in telnet.sent


async def test_someone_back_ends_the_wait(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    telnet = await _room(hass, loaded_entry)
    hass.states.async_set(ROOM, "off")
    hass.states.async_set(SOFA, "off")
    await hass.async_block_till_done()
    assert timers.pending() == [empty_room.DEFAULT_MINUTES * 60]
    hass.states.async_set(SOFA, "on")
    await hass.async_block_till_done()
    assert timers.pending() == []
    await timers.fire(hass)
    assert "ZMOFF" not in telnet.sent


async def test_an_unavailable_sensor_counts_as_someone_there(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    await _room(hass, loaded_entry)
    hass.states.async_set(ROOM, "off")
    hass.states.async_set(SOFA, "unavailable")
    await hass.async_block_till_done()
    assert timers.pending() == []


async def test_a_hand_on_the_volume_starts_the_wait_over(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    telnet = await _room(hass, loaded_entry)
    hass.states.async_set(ROOM, "off")
    hass.states.async_set(SOFA, "off")
    await hass.async_block_till_done()
    telnet.push("MV45")
    await _settle(hass)
    assert len(timers.pending()) == 1
    assert len(timers.all) == 2


async def test_a_change_between_the_last_check_and_the_end_waits_again(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    """The wait ran out just after a change it had not seen yet."""
    telnet = await _room(hass, loaded_entry)
    hass.states.async_set(ROOM, "off")
    hass.states.async_set(SOFA, "off")
    await hass.async_block_till_done()
    wait = timers.all[-1]
    coordinator = loaded_entry.runtime_data
    coordinator.data.zone("main").volume_raw = 55.0
    wait.active = False
    wait.action(None)
    await _settle(hass)
    assert "ZMOFF" not in telnet.sent
    assert len(timers.pending()) == 1


async def test_a_zone_off_or_without_sensors_does_not_wait(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    telnet = await _room(hass, loaded_entry)
    hass.states.async_set(ROOM, "off")
    hass.states.async_set(SOFA, "off")
    await hass.async_block_till_done()
    telnet.push("ZMOFF")
    await _settle(hass)
    assert timers.pending() == []
    hass.config_entries.async_update_entry(
        loaded_entry, options={**loaded_entry.options, volume.OPT_TURN_OFF: {}}
    )
    telnet.push("ZMON")
    await _settle(hass)
    assert timers.pending() == []


async def test_a_wait_that_ran_out_after_its_zone_went_off_does_nothing(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    telnet = await _room(hass, loaded_entry)
    hass.states.async_set(ROOM, "off")
    hass.states.async_set(SOFA, "off")
    await hass.async_block_till_done()
    wait = timers.all[-1]
    loaded_entry.runtime_data.data.zone("main").power = False
    wait.active = False
    wait.action(None)
    # A second time: the wait is gone already.
    wait.action(None)
    await _settle(hass)
    assert "ZMOFF" not in telnet.sent


async def test_a_zone_without_its_player_is_left_alone(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    from homeassistant.helpers import entity_registry as er

    telnet = await _room(hass, loaded_entry)
    hass.states.async_set(ROOM, "off")
    hass.states.async_set(SOFA, "off")
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    player = next(
        item.entity_id
        for item in er.async_entries_for_config_entry(registry, loaded_entry.entry_id)
        if item.unique_id.endswith("_media_player_main")
    )
    registry.async_remove(player)
    await timers.fire(hass)
    await _settle(hass)
    assert "ZMOFF" not in telnet.sent


async def test_a_refused_turn_off_is_logged(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    timers: _Timers,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from unittest.mock import patch

    from custom_components.denonavr_plus.avr.errors import CommandNotSent

    await _room(hass, loaded_entry)
    hass.states.async_set(ROOM, "off")
    hass.states.async_set(SOFA, "off")
    await hass.async_block_till_done()
    device = loaded_entry.runtime_data.device
    with patch.object(device, "async_set_power", side_effect=CommandNotSent("gone")):
        await timers.fire(hass)
        await _settle(hass)
    assert "Could not turn" in caplog.text
