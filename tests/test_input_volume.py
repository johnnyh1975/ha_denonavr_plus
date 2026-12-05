"""Tests for input_volume.py: each input gets back the volume it was last played at."""

from __future__ import annotations

import asyncio
import time
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import input_volume
from custom_components.denonavr_plus.avr.errors import CommandNotSent

from .fakes import FakeTelnet


class _Later:
    """The restores input_volume schedules, run by the test instead of the clock."""

    def __init__(self) -> None:
        self.due: list[list[Any]] = []

    def call_later(self, _hass: HomeAssistant, delay: float, action: Any) -> Any:
        entry = [action, True]
        self.due.append(entry)

        def cancel() -> None:
            entry[1] = False

        return cancel

    async def run(self, hass: HomeAssistant) -> None:
        for entry in [entry for entry in self.due if entry[1]]:
            entry[1] = False
            entry[0](None)
        await hass.async_block_till_done()


@pytest.fixture
def later(monkeypatch: pytest.MonkeyPatch) -> _Later:
    fake = _Later()
    monkeypatch.setattr(input_volume, "async_call_later", fake.call_later)
    return fake


@pytest.fixture
def no_grace(monkeypatch: pytest.MonkeyPatch) -> None:
    """The zone turned on long ago."""
    monkeypatch.setattr(input_volume, "TURN_ON_GRACE", 0.0)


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


def _volumes(telnet: FakeTelnet) -> list[str]:
    return [line for line in telnet.sent if line.startswith("MV")]


@pytest.mark.usefixtures("no_grace")
async def test_an_input_gets_its_volume_back(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "MV41")  # remembered for CD
    await _push(hass, "SIDVD")  # DVD has none yet: stays at 41
    await later.run(hass)
    assert _volumes(telnet) == []
    await _push(hass, "MV30")  # DVD at 30
    await _push(hass, "SICD")
    assert _volumes(telnet) == []  # not at once
    await later.run(hass)
    assert _volumes(telnet) == ["MV41"]
    await _push(hass, "MV41", "SIDVD")
    await later.run(hass)
    assert _volumes(telnet)[-1] == "MV30"
    assert loaded_entry.runtime_data.markers.get(input_volume.MARKER) == {
        "main": {"CD": 41.0, "DVD": 30.0}
    }


@pytest.mark.usefixtures("no_grace")
async def test_a_volume_set_right_after_the_switch_wins(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    """A script choosing the input and then its volume: the script's volume stands."""
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD")
    await _push(hass, "MV30", "SICD")
    await _push(hass, "MV55")  # the script's volume, before the restore is due
    await later.run(hass)
    assert _volumes(telnet) == []
    assert loaded_entry.runtime_data.markers.get(input_volume.MARKER)["main"]["CD"] == 55.0


async def test_an_input_chosen_while_turning_on_keeps_the_turn_on_volume(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    """Turned on with the turn-on volume, then the input: as the receiver reports it."""
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD")
    await _push(hass, "MV30", "ZMOFF")
    await _push(hass, "ZMON")
    await _push(hass, "MV50")  # the turn-on volume
    await _push(hass, "SICD")
    await later.run(hass)
    assert _volumes(telnet) == []


@pytest.mark.usefixtures("no_grace")
async def test_without_the_option_the_volume_stays(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    telnet = await _per_input(hass, loaded_entry, on=False)
    await _push(hass, "SIDVD")
    await _push(hass, "MV30", "SICD")
    await later.run(hass)
    assert _volumes(telnet) == []


@pytest.mark.usefixtures("no_grace")
async def test_an_activitys_volume_wins(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD")
    await _push(hass, "MV30")
    loaded_entry.runtime_data.volume_held["main"] = time.monotonic() + 60
    await _push(hass, "SICD")
    await later.run(hass)
    assert _volumes(telnet) == []


@pytest.mark.usefixtures("no_grace")
async def test_an_announcement_changes_nothing(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD")
    await _push(hass, "MV30")
    loaded_entry.runtime_data.announcing.add("main")
    await _push(hass, "SINET", "MV20")
    # Back from the announcement while it still counts as one.
    await _push(hass, "SIDVD", "MV30")
    loaded_entry.runtime_data.announcing.clear()
    await _push(hass, "MV30")
    await later.run(hass)
    assert _volumes(telnet) == []
    assert "NET" not in loaded_entry.runtime_data.markers.get(input_volume.MARKER)["main"]


@pytest.mark.usefixtures("no_grace")
async def test_a_volume_for_a_while_is_not_remembered(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    """Ducked for the doorbell: the input keeps the volume from before."""
    await _per_input(hass, loaded_entry)
    loaded_entry.runtime_data.ducked.add("main")
    await _push(hass, "MV20")
    loaded_entry.runtime_data.ducked.discard("main")
    assert loaded_entry.runtime_data.markers.get(input_volume.MARKER)["main"]["CD"] == 40.0


@pytest.mark.usefixtures("no_grace")
async def test_an_activitys_limit_is_not_remembered(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    """Brought down to a running activity's highest volume: not the input's own."""
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={
            **loaded_entry.options,
            "activities": [{"name": "Music", "zone": "main", "source": "CD", "max_volume_db": -60.0}],
        },
    )
    await hass.async_block_till_done()
    await _per_input(hass, loaded_entry)
    # Music runs (the select restored it): at most raw 20 while on CD.
    loaded_entry.runtime_data.started_activities["main"] = "Music"
    await _push(hass, "MUOFF")
    assert loaded_entry.runtime_data.activity_limits
    await _push(hass, "MV20")
    assert loaded_entry.runtime_data.markers.get(input_volume.MARKER)["main"]["CD"] == 40.0
    # Below the limit it is the listener's own.
    await _push(hass, "MV15")
    assert loaded_entry.runtime_data.markers.get(input_volume.MARKER)["main"]["CD"] == 15.0


@pytest.mark.usefixtures("no_grace")
async def test_back_from_an_announcement_is_no_input_change(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    """The zone comes back to the input it had; the announcement's restore sets the volume."""
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD")
    await _push(hass, "MV30")
    loaded_entry.runtime_data.announcing.add("main")
    await _push(hass, "SINET", "MV20")
    loaded_entry.runtime_data.announcing.clear()
    await _push(hass, "SIDVD")
    await later.run(hass)
    assert _volumes(telnet) == []


@pytest.mark.usefixtures("no_grace")
async def test_zone2_following_the_main_zone_keeps_its_volume(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    await _push(hass, "PWON", "ZMON", "SICD", "Z2ON", "Z2TUNER", "Z240")
    hass.config_entries.async_update_entry(
        loaded_entry, options={**loaded_entry.options, "zone2": {"volume_per_input": True}}
    )
    await hass.async_block_till_done()
    await _push(hass, "Z2SOURCE")
    await _push(hass, "Z230", "Z2TUNER")
    await later.run(hass)
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    await _push(hass, "Z2SOURCE")
    await later.run(hass)
    assert not any(line.startswith("Z2") and line[2:].isdigit() for line in telnet.sent)
    assert "SOURCE" not in loaded_entry.runtime_data.markers.get(input_volume.MARKER).get("zone2", {})


@pytest.mark.usefixtures("no_grace")
async def test_the_zones_limit_applies(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    """Remembered above a limit set since: it comes back at the limit."""
    telnet = await _per_input(hass, loaded_entry)
    await _push(hass, "MV70")
    await _push(hass, "SIDVD")
    await later.run(hass)
    await _push(hass, "MV30")
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={**loaded_entry.options, "main": {"volume_per_input": True, "max_volume": -20}},
    )
    await hass.async_block_till_done()
    telnet.sent.clear()
    await _push(hass, "SICD")
    await later.run(hass)
    assert _volumes(telnet) == ["MV60"]


@pytest.mark.usefixtures("no_grace")
async def test_a_receiver_gone_in_between_is_logged(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    later: _Later,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD")
    await _push(hass, "MV30", "SICD")
    device = loaded_entry.runtime_data.device
    with patch.object(
        device, "async_set_volume_raw", AsyncMock(side_effect=CommandNotSent("unreachable"))
    ):
        await later.run(hass)
    assert "Could not set the volume of main" in caplog.text


async def test_a_damaged_store_counts_as_empty(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    markers = loaded_entry.runtime_data.markers
    markers.set(input_volume.MARKER, ["not", "a", "mapping"])
    await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD")
    await later.run(hass)
    assert markers.get(input_volume.MARKER) == {"main": {"CD": 40.0, "DVD": 40.0}}


@pytest.mark.usefixtures("no_grace")
async def test_unloading_drops_a_restore_on_its_way(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, later: _Later
) -> None:
    await _per_input(hass, loaded_entry)
    await _push(hass, "SIDVD")
    await _push(hass, "MV30", "SICD")
    assert any(entry[1] for entry in later.due)
    assert await hass.config_entries.async_unload(loaded_entry.entry_id)
    assert not any(entry[1] for entry in later.due)
