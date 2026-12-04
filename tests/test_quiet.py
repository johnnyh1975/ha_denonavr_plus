"""Tests for quiet.py: a lower limit and clearer speech while it matters."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import quiet

from .fakes import FakeTelnet

NIGHT = "input_boolean.night"
SWITCH = "switch.avc_x3700h_quiet_mode"
PLAYER = "media_player.avc_x3700h"


async def _push(hass: HomeAssistant, *lines: str) -> None:
    FakeTelnet.instances[-1].push(*lines)
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()


async def _quiet(hass: HomeAssistant, entry: MockConfigEntry, **more: Any) -> FakeTelnet:
    """Quiet mode for the main zone below -30 dB (raw 50), on with the night helper."""
    hass.states.async_set(NIGHT, "off")
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            quiet.OPT_QUIET_ZONES: ["main"],
            quiet.OPT_QUIET_WHEN: [NIGHT],
            quiet.OPT_QUIET_MAX_VOLUME: -30.0,
            **more,
        },
    )
    await hass.async_block_till_done()
    await _push(hass, "PWON", "ZMON", "SICD", "MV60")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    return telnet


async def _switch(hass: HomeAssistant, service: str) -> None:
    await hass.services.async_call("switch", service, {"entity_id": SWITCH}, blocking=True)
    await hass.async_block_till_done()


def test_settings_without_options_hold_nothing() -> None:
    found = quiet.settings({quiet.OPT_QUIET_ZONES: "main", quiet.OPT_QUIET_MAX_VOLUME: "loud"})
    assert found == quiet.QuietSettings(frozenset(), (), quiet.DEFAULT_MAX_DB, False)
    assert not quiet.configured({})


async def test_on_with_an_entity_it_brings_the_zone_down_and_keeps_it_there(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _quiet(hass, loaded_entry)
    assert hass.states.get(SWITCH).state == "off"
    hass.states.async_set(NIGHT, "on")
    await hass.async_block_till_done()
    assert telnet.sent == ["MV50"]
    state = hass.states.get(SWITCH)
    assert state.state == "on"
    assert state.attributes["held_by"] == [NIGHT]
    # The knob on the receiver: brought down again, each time.
    await _push(hass, "MV50")
    await _push(hass, "MV60")
    assert telnet.sent == ["MV50", "MV50"]
    # From Home Assistant: never above the limit.
    await _push(hass, "MV50")
    await hass.services.async_call(
        "media_player", "volume_set", {"entity_id": PLAYER, "volume_level": 0.9}, blocking=True
    )
    assert telnet.sent[-1] == "MV50"
    # Off: the volume stays, the limit goes.
    telnet.sent.clear()
    hass.states.async_set(NIGHT, "off")
    await hass.async_block_till_done()
    assert telnet.sent == []
    assert hass.states.get(SWITCH).state == "off"
    await hass.services.async_call(
        "media_player", "volume_set", {"entity_id": PLAYER, "volume_level": 0.7}, blocking=True
    )
    assert telnet.sent[-1] != "MV50"


async def test_the_switch_turns_it_on_and_off_by_hand(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _quiet(hass, loaded_entry)
    await _switch(hass, "turn_on")
    assert hass.states.get(SWITCH).state == "on"
    assert hass.states.get(SWITCH).attributes["manual"] is True
    assert telnet.sent == ["MV50"]
    await _switch(hass, "turn_off")
    assert hass.states.get(SWITCH).state == "off"


async def test_off_by_hand_while_an_entity_holds_it_is_refused(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _quiet(hass, loaded_entry)
    hass.states.async_set(NIGHT, "on")
    await hass.async_block_till_done()
    with pytest.raises(ServiceValidationError) as err:
        await _switch(hass, "turn_off")
    assert err.value.translation_key == "quiet_mode_held"
    assert hass.states.get(SWITCH).state == "on"


async def test_speech_clarity_comes_and_goes_with_it(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    calls: list[tuple[str, str]] = []

    async def record(call: Any) -> None:
        entity = call.data["entity_id"]
        calls.append((call.service, entity if isinstance(entity, str) else entity[0]))

    await _quiet(hass, loaded_entry, **{quiet.OPT_QUIET_CLARITY: True})
    clarity = next(
        state.entity_id
        for state in hass.states.async_all("switch")
        if state.entity_id.endswith("speech_clarity")
    )
    hass.services.async_register("switch", "turn_on", record)
    hass.services.async_register("switch", "turn_off", record)
    hass.states.async_set(NIGHT, "on")
    await hass.async_block_till_done()
    hass.states.async_set(NIGHT, "off")
    await hass.async_block_till_done()
    assert calls == [("turn_on", clarity), ("turn_off", clarity)]


async def test_speech_clarity_already_on_is_left_on(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    calls: list[str] = []

    async def record(call: Any) -> None:
        calls.append(call.service)

    await _quiet(hass, loaded_entry, **{quiet.OPT_QUIET_CLARITY: True})
    clarity = next(
        state.entity_id
        for state in hass.states.async_all("switch")
        if state.entity_id.endswith("speech_clarity")
    )
    hass.states.async_set(clarity, "on")
    hass.services.async_register("switch", "turn_on", record)
    hass.services.async_register("switch", "turn_off", record)
    hass.states.async_set(NIGHT, "on")
    await hass.async_block_till_done()
    hass.states.async_set(NIGHT, "off")
    await hass.async_block_till_done()
    assert calls == []


async def test_without_zones_there_is_no_switch(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    assert hass.states.get(SWITCH) is None


async def test_the_options_step_sets_it_up(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    from .common import options_step

    result = await options_step(hass, loaded_entry, "quiet")
    fields = [str(key) for key in result["data_schema"].schema]
    assert fields[:3] == [quiet.OPT_QUIET_ZONES, quiet.OPT_QUIET_WHEN, quiet.OPT_QUIET_MAX_VOLUME]
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            quiet.OPT_QUIET_ZONES: ["main"],
            quiet.OPT_QUIET_WHEN: [NIGHT],
            quiet.OPT_QUIET_MAX_VOLUME: -25,
        },
    )
    await hass.async_block_till_done()
    assert loaded_entry.options[quiet.OPT_QUIET_ZONES] == ["main"]
    assert loaded_entry.options[quiet.OPT_QUIET_MAX_VOLUME] == -25.0
    # The switch came with the first zone (a reload).
    assert hass.states.get(SWITCH) is not None


async def test_switched_on_by_hand_it_stays_on_after_a_restart(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _quiet(hass, loaded_entry)
    await _switch(hass, "turn_on")
    assert await hass.config_entries.async_reload(loaded_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SWITCH).state == "on"


async def test_a_receiver_gone_or_a_refused_clarity_is_logged(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    from unittest.mock import AsyncMock, patch

    from homeassistant.exceptions import HomeAssistantError

    from custom_components.denonavr_plus.avr.errors import CommandNotSent

    caplog.set_level("DEBUG", logger="custom_components.denonavr_plus.quiet")
    await _quiet(hass, loaded_entry, **{quiet.OPT_QUIET_CLARITY: True})
    device = loaded_entry.runtime_data.device
    with (
        patch.object(device, "async_set_volume_raw", AsyncMock(side_effect=CommandNotSent("gone"))),
        patch(
            "homeassistant.core.ServiceRegistry.async_call",
            AsyncMock(side_effect=HomeAssistantError("refused")),
        ),
    ):
        hass.states.async_set(NIGHT, "on")
        await hass.async_block_till_done()
    assert "could not bring main down" in caplog.text
    assert "could not switch speech clarity" in caplog.text
