"""Tests for media_player_duck.py: a zone lower for a moment, then back."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import media_player_duck
from custom_components.denonavr_plus.avr.errors import CommandNotSent

from .fakes import FakeTelnet

PLAYER = "media_player.avc_x3700h"


async def _push(hass: HomeAssistant, *lines: str) -> None:
    FakeTelnet.instances[-1].push(*lines)
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()


async def _call(hass: HomeAssistant, service: str, **data: Any) -> None:
    await hass.services.async_call(
        "denonavr_plus", service, {"entity_id": PLAYER, **data}, blocking=True
    )
    await hass.async_block_till_done()


async def _on_at_50(hass: HomeAssistant) -> FakeTelnet:
    await _push(hass, "PWON", "ZMON", "SICD", "MV50")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    return telnet


async def test_a_duck_lowers_and_unduck_brings_it_back(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _on_at_50(hass)
    await _call(hass, "duck")
    assert telnet.sent == ["MV30"]
    await _push(hass, "MV30")
    await _call(hass, "unduck", duration=0)
    assert telnet.sent[-1] == "MV50"


async def test_ducking_again_counts_from_before_the_first(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _on_at_50(hass)
    await _call(hass, "duck", db=10)
    await _push(hass, "MV40")
    await _call(hass, "duck", db=25)
    assert telnet.sent[-1] == "MV25"
    await _push(hass, "MV25")
    await _call(hass, "unduck", duration=0)
    assert telnet.sent[-1] == "MV50"


async def test_a_volume_set_in_between_stays(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    telnet = await _on_at_50(hass)
    await _call(hass, "duck")
    await _push(hass, "MV30", "MV35")  # someone turned it up
    telnet.sent.clear()
    await _call(hass, "unduck", duration=0)
    assert telnet.sent == []


async def test_a_zone_that_is_off_is_left_alone(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _push(hass, "PWSTANDBY", "ZMOFF")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    await _call(hass, "duck")
    await _call(hass, "unduck")
    assert telnet.sent == []


async def test_the_way_back_is_a_ramp(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    telnet = await _on_at_50(hass)
    await _call(hass, "duck", db=4)
    await _push(hass, "MV46")
    telnet.echo = True
    await _call(hass, "unduck", duration=1)
    await asyncio.sleep(1.3)
    await hass.async_block_till_done()
    steps = [line for line in telnet.sent if line.startswith("MV")][1:]
    assert len(steps) > 1
    assert steps[-1] == "MV50"


async def test_a_duck_with_a_duration_comes_back_on_its_own(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, monkeypatch: pytest.MonkeyPatch
) -> None:
    ends: list[Any] = []
    monkeypatch.setattr(
        media_player_duck, "async_call_later", lambda _hass, _delay, action: ends.append(action) or (lambda: None)
    )
    monkeypatch.setattr(media_player_duck, "DEFAULT_UNDUCK_SECONDS", 0)
    telnet = await _on_at_50(hass)
    await _call(hass, "duck", duration=30)
    await _push(hass, "MV30")
    ends[-1](None)
    await hass.async_block_till_done()
    assert telnet.sent[-1] == "MV50"


async def test_a_receiver_gone_before_the_end_of_the_duck_is_no_error(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("DEBUG", logger="custom_components.denonavr_plus.media_player_duck")
    ends: list[Any] = []
    monkeypatch.setattr(
        media_player_duck, "async_call_later", lambda _hass, _delay, action: ends.append(action) or (lambda: None)
    )
    monkeypatch.setattr(media_player_duck, "DEFAULT_UNDUCK_SECONDS", 0)
    await _on_at_50(hass)
    await _call(hass, "duck", duration=30)
    await _push(hass, "MV30")
    device = loaded_entry.runtime_data.device
    with patch.object(
        device, "async_set_volume_raw", AsyncMock(side_effect=CommandNotSent("unreachable"))
    ):
        ends[-1](None)
        await hass.async_block_till_done()
    assert "not brought back" in caplog.text


async def test_a_duck_after_the_volume_was_set_counts_from_there(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Ducked, never brought back, the volume set by hand: the next duck starts afresh."""
    telnet = await _on_at_50(hass)
    await _call(hass, "duck")
    await _push(hass, "MV30", "MV45")
    await _call(hass, "duck")
    assert telnet.sent[-1] == "MV25"
    await _push(hass, "MV25")
    await _call(hass, "unduck", duration=0)
    assert telnet.sent[-1] == "MV45"


async def test_switching_off_forgets_the_duck(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _on_at_50(hass)
    await _call(hass, "duck")
    assert "main" in loaded_entry.runtime_data.ducked
    await _push(hass, "MV30", "ZMOFF")
    assert "main" not in loaded_entry.runtime_data.ducked
    await _push(hass, "ZMON", "MV30")
    telnet.sent.clear()
    await _call(hass, "unduck", duration=0)
    assert telnet.sent == []
