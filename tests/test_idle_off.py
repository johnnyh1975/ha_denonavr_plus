"""Tests for idle_off.py: a zone turns off after its linked player has been quiet."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import idle_off

from .fakes import FakeTelnet

APPLE_TV = "media_player.apple_tv"


@dataclass
class _Timer:
    delay: float
    action: Any
    active: bool = True


class _Timers:
    """The waits idle_off schedules, fired by the test instead of the clock."""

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
        """The pending waits run out."""
        due = [timer for timer in self.all if timer.active]
        for timer in due:
            timer.active = False
            timer.action(None)
        await hass.async_block_till_done()


@pytest.fixture
def timers(monkeypatch: pytest.MonkeyPatch) -> _Timers:
    fake = _Timers()
    monkeypatch.setattr(idle_off, "async_call_later", fake.call_later)
    return fake


async def _settle(hass: HomeAssistant) -> None:
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()


async def _linked(hass: HomeAssistant, entry: MockConfigEntry, **link: Any) -> FakeTelnet:
    """The main zone on DVD, its Apple TV playing and linked with `link`."""
    telnet = FakeTelnet.instances[-1]
    telnet.push("PWON", "ZMON", "SIDVD", "MV40")
    await _settle(hass)
    hass.states.async_set(APPLE_TV, "playing")
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, "linked_players": {"DVD": {"player": APPLE_TV, **link}}},
    )
    await hass.async_block_till_done()
    telnet.sent.clear()
    return telnet


async def test_the_zone_turns_off_after_the_player_stopped(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    telnet = await _linked(hass, loaded_entry, off_after=30)
    assert timers.pending() == []  # playing
    hass.states.async_set(APPLE_TV, "paused")
    await hass.async_block_till_done()
    assert timers.pending() == [30 * 60]
    await timers.fire(hass)
    assert "ZMOFF" in telnet.sent


async def test_playing_again_or_another_input_ends_the_wait(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    await _linked(hass, loaded_entry, off_after=10)
    hass.states.async_set(APPLE_TV, "idle")
    await hass.async_block_till_done()
    hass.states.async_set(APPLE_TV, "playing")
    await hass.async_block_till_done()
    assert timers.pending() == []
    hass.states.async_set(APPLE_TV, "idle")
    await hass.async_block_till_done()
    assert timers.pending() == [600]
    FakeTelnet.instances[-1].push("SICD")
    await _settle(hass)
    assert timers.pending() == []


async def test_a_volume_change_starts_the_wait_over(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    """Someone turning the volume is there: the zone stays on for now."""
    telnet = await _linked(hass, loaded_entry, off_after=10)
    hass.states.async_set(APPLE_TV, "idle")
    await hass.async_block_till_done()
    first = timers.all[-1]
    telnet.push("MV35")
    await _settle(hass)
    assert not first.active
    assert timers.pending() == [600]
    await timers.fire(hass)
    assert "ZMOFF" in telnet.sent


async def test_without_a_time_nothing_turns_off(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    await _linked(hass, loaded_entry, follow=True)
    hass.states.async_set(APPLE_TV, "off")
    await hass.async_block_till_done()
    assert timers.pending() == []


async def test_an_unavailable_player_starts_no_wait(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    """Unavailable says nothing about whether it plays."""
    await _linked(hass, loaded_entry, off_after=5)
    hass.states.async_set(APPLE_TV, "unavailable")
    await hass.async_block_till_done()
    assert timers.pending() == []


async def test_nothing_waits_during_an_announcement(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    await _linked(hass, loaded_entry, off_after=5)
    loaded_entry.runtime_data.announcing.add("main")
    hass.states.async_set(APPLE_TV, "idle")
    await hass.async_block_till_done()
    assert timers.pending() == []
    loaded_entry.runtime_data.announcing.clear()


async def test_unloading_ends_the_wait(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    await _linked(hass, loaded_entry, off_after=5)
    hass.states.async_set(APPLE_TV, "idle")
    await hass.async_block_till_done()
    assert timers.pending() == [300]
    assert await hass.config_entries.async_unload(loaded_entry.entry_id)
    assert timers.pending() == []


async def test_a_change_the_wait_missed_starts_it_over(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    """The volume moved without an update reaching the wait: no turn-off yet."""
    telnet = await _linked(hass, loaded_entry, off_after=10)
    hass.states.async_set(APPLE_TV, "idle")
    await hass.async_block_till_done()
    loaded_entry.runtime_data.data.zone("main").volume_raw = 20.0
    await timers.fire(hass)
    assert "ZMOFF" not in telnet.sent
    assert timers.pending() == [600]


async def test_a_wait_that_runs_out_after_the_player_started_does_nothing(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    telnet = await _linked(hass, loaded_entry, off_after=5)
    hass.states.async_set(APPLE_TV, "idle")
    await hass.async_block_till_done()
    wait = timers.all[-1]
    # Playing again, and the wait runs out before the change reaches it.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(idle_off.IdleOff, "_refresh", lambda self: None)
        hass.states.async_set(APPLE_TV, "playing")
        await hass.async_block_till_done()
    wait.action(None)
    await hass.async_block_till_done()
    assert "ZMOFF" not in telnet.sent


async def test_a_refused_turn_off_is_logged(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    timers: _Timers,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from homeassistant.exceptions import HomeAssistantError
    from homeassistant.helpers import entity_registry as er

    await _linked(hass, loaded_entry, off_after=5)
    hass.states.async_set(APPLE_TV, "idle")
    await hass.async_block_till_done()

    from unittest.mock import AsyncMock, patch

    refuse = AsyncMock(side_effect=HomeAssistantError("refused"))
    with patch("homeassistant.core.ServiceRegistry.async_call", refuse):
        await timers.fire(hass)
    assert "Could not turn" in caplog.text
    # Without the zone's player in the registry, nothing is called.
    hass.states.async_set(APPLE_TV, "playing")
    hass.states.async_set(APPLE_TV, "idle")
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    for item in er.async_entries_for_config_entry(registry, loaded_entry.entry_id):
        if item.domain == "media_player":
            registry.async_remove(item.entity_id)
    await timers.fire(hass)


async def test_a_player_that_is_just_on_is_in_use(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    """A TV reports "on" while someone watches: no wait."""
    await _linked(hass, loaded_entry, off_after=30)
    hass.states.async_set(APPLE_TV, "on")
    await hass.async_block_till_done()
    assert timers.pending() == []


async def test_a_new_time_applies_to_a_running_wait(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, timers: _Timers
) -> None:
    await _linked(hass, loaded_entry, off_after=60)
    hass.states.async_set(APPLE_TV, "idle")
    await hass.async_block_till_done()
    assert timers.pending() == [3600]
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={
            **loaded_entry.options,
            "linked_players": {"DVD": {"player": APPLE_TV, "off_after": 5}},
        },
    )
    await hass.async_block_till_done()
    assert timers.pending() == [300]
