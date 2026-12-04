"""Tests for input_volume.py: each input gets back the volume it was last played at."""

from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import input_volume
from custom_components.denonavr_plus.avr.errors import CommandNotSent

from .fakes import FakeTelnet


async def _push(hass: HomeAssistant, *lines: str) -> None:
    FakeTelnet.instances[-1].push(*lines)
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()


async def _per_input(hass: HomeAssistant, entry: MockConfigEntry, on: bool = True) -> FakeTelnet:
    """The main zone on CD at 40, the option as given."""
    await _push(hass, "PWON", "ZMON", "SICD", "MV40")
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "main": {"volume_per_input": on}}
    )
    await hass.async_block_till_done()
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    return telnet


async def test_an_input_gets_its_volume_back(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "MV41")  # remembered for CD
    await _push(hass, "SIDVD")  # DVD has none yet: stays at 41
    assert not any(line.startswith("MV") for line in telnet.sent)
    await _push(hass, "MV30")  # DVD at 30
    await _push(hass, "SICD")
    assert telnet.sent[-1] == "MV41"
    await _push(hass, "MV41", "SIDVD")
    assert telnet.sent[-1] == "MV30"
    assert loaded_entry.runtime_data.markers.get(input_volume.MARKER) == {
        "main": {"CD": 41.0, "DVD": 30.0}
    }


async def test_without_the_option_the_volume_stays(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _per_input(hass, loaded_entry, on=False)
    await _push(hass, "SIDVD", "MV30", "SICD")
    assert not any(line.startswith("MV") for line in telnet.sent)


async def test_turning_on_keeps_the_turn_on_volume(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD", "MV30", "ZMOFF")
    await _push(hass, "ZMON", "SICD")
    assert not any(line.startswith("MV") for line in telnet.sent)


async def test_an_activitys_volume_wins(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD", "MV30")
    loaded_entry.runtime_data.volume_held["main"] = time.monotonic() + 60
    await _push(hass, "SICD")
    assert not any(line.startswith("MV") for line in telnet.sent)


async def test_an_announcement_changes_nothing(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD", "MV30")
    loaded_entry.runtime_data.announcing.add("main")
    await _push(hass, "SINET", "MV20")
    loaded_entry.runtime_data.announcing.clear()
    assert not any(line.startswith("MV") for line in telnet.sent)
    assert "NET" not in loaded_entry.runtime_data.markers.get(input_volume.MARKER)["main"]


async def test_the_zones_limit_applies(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    """Remembered above a limit set since: it comes back at the limit."""
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "MV70")
    await _push(hass, "SIDVD")
    await _push(hass, "MV30")
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={**loaded_entry.options, "main": {"volume_per_input": True, "max_volume": -20}},
    )
    await hass.async_block_till_done()
    telnet.sent.clear()
    await _push(hass, "SICD")
    assert telnet.sent[-1] == "MV60"


async def test_a_receiver_gone_in_between_is_logged(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD", "MV30")
    device = loaded_entry.runtime_data.device
    with patch.object(
        device, "async_set_volume_raw", AsyncMock(side_effect=CommandNotSent("unreachable"))
    ):
        await _push(hass, "SICD")
    assert "Could not set the volume of main" in caplog.text


async def test_a_damaged_store_counts_as_empty(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    markers = loaded_entry.runtime_data.markers
    markers.set(input_volume.MARKER, ["not", "a", "mapping"])
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD")
    assert not any(line.startswith("MV") for line in telnet.sent)
    assert markers.get(input_volume.MARKER) == {"main": {"CD": 40.0, "DVD": 40.0}}
