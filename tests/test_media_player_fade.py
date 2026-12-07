"""Tests for media_player_fade.py: no big jumps, fading out before off and sleep."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import media_player_fade as fade
from custom_components.denonavr_plus import volume

from .common_media import _eventually, _push
from .fakes import FakeTelnet

PLAYER = "media_player.avc_x3700h"
_RAMP_INTERVAL = "custom_components.denonavr_plus.media_player_ramp.RAMP_MIN_INTERVAL"


async def _player(hass: HomeAssistant, service: str, **data: Any) -> None:
    await hass.services.async_call(
        "media_player", service, {"entity_id": PLAYER, **data}, blocking=True
    )


def _options(hass: HomeAssistant, entry: MockConfigEntry, **options: Any) -> None:
    hass.config_entries.async_update_entry(
        entry, options={volume.OPT_OFFICIAL_SCALE: True, **options}
    )


async def _on_at_50(hass: HomeAssistant) -> FakeTelnet:
    await _push(hass, "PWON", "ZMON", "SICD", "MV50")
    telnet = FakeTelnet.instances[-1]
    telnet.echo = True
    telnet.sent.clear()
    return telnet


def _faded(entry: MockConfigEntry) -> Any:
    return (entry.runtime_data.markers.get(fade.FADED) or {}).get("main")


# Jumps ----------------------------------------------------------------------


async def test_a_jump_up_beyond_the_limit_is_ramped(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """An agent's "volume 80 %" from 50: 30 dB up, ramped instead of at once."""
    _options(hass, loaded_entry, main={volume.OPT_LARGEST_JUMP: 10})
    telnet = await _on_at_50(hass)
    with patch(_RAMP_INTERVAL, 0.01), patch.object(fade, "JUMP_RATE_DB", 300.0):
        await _player(hass, "volume_set", volume_level=0.8)
        assert "MV80" not in telnet.sent
        await _eventually(lambda: "MV80" in telnet.sent)
    assert len(telnet.sent) > 10
    assert telnet.sent[0] == "MV505"


async def test_small_jumps_and_any_step_down_go_at_once(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry, main={volume.OPT_LARGEST_JUMP: 10})
    telnet = await _on_at_50(hass)
    await _player(hass, "volume_set", volume_level=0.6)
    assert telnet.sent == ["MV60"]
    await _push(hass, "MV60")
    telnet.sent.clear()
    await _player(hass, "volume_set", volume_level=0.2)
    assert telnet.sent == ["MV20"]


async def test_without_a_limit_a_jump_goes_at_once(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry)
    telnet = await _on_at_50(hass)
    await _player(hass, "volume_set", volume_level=0.8)
    assert telnet.sent == ["MV80"]


# Fading out before off --------------------------------------------------------


async def test_turning_off_fades_out_first(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    _options(hass, loaded_entry, **{volume.OPT_TURN_OFF: {"main": {volume.OPT_FADE_OUT: 0.2}}})
    telnet = await _on_at_50(hass)
    with patch(_RAMP_INTERVAL, 0.01):
        await _player(hass, "turn_off")
        assert "ZMOFF" not in telnet.sent
        await _eventually(lambda: "ZMOFF" in telnet.sent)
    # 40 dB down, then off.
    assert telnet.sent.index("MV10") < telnet.sent.index("ZMOFF")
    assert _faded(loaded_entry) == {"before": 50.0, "after": 10.0}


async def test_without_a_fade_it_turns_off_at_once(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry)
    telnet = await _on_at_50(hass)
    await _player(hass, "turn_off")
    assert telnet.sent == ["ZMOFF"]
    assert _faded(loaded_entry) is None


async def test_the_volume_set_during_the_fade_keeps_it_on(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry, **{volume.OPT_TURN_OFF: {"main": {volume.OPT_FADE_OUT: 5}}})
    telnet = await _on_at_50(hass)
    await _player(hass, "turn_off")
    await asyncio.sleep(0.05)
    await _player(hass, "volume_set", volume_level=0.45)
    await asyncio.sleep(0.3)
    assert "ZMOFF" not in telnet.sent
    assert _faded(loaded_entry) is None


async def test_back_at_the_volume_before_the_fade_when_it_comes_on(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """The receiver starts at its last volume, the faded one: the one before comes back."""
    _options(hass, loaded_entry)
    loaded_entry.runtime_data.markers.set(fade.FADED, {"main": {"before": 50.0, "after": 10.0}})
    await _push(hass, "PWON", "ZMOFF", "MV10")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    with patch.object(fade, "RESTORE_SETTLE", 0):
        await _push(hass, "ZMON")
        await _eventually(lambda: "MV50" in telnet.sent)
    assert _faded(loaded_entry) is None


@pytest.mark.parametrize(
    ("options", "volume_at_start"),
    [
        # A turn-on volume of its own wins.
        ({"main": {volume.OPT_TURN_ON_VOLUME: -40}}, "MV10"),
        # The receiver's own Power On Level, or a hand on the knob.
        ({}, "MV30"),
    ],
)
async def test_nothing_comes_back_when_another_volume_wins(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    options: dict[str, Any],
    volume_at_start: str,
) -> None:
    _options(hass, loaded_entry, **options)
    loaded_entry.runtime_data.markers.set(fade.FADED, {"main": {"before": 50.0, "after": 10.0}})
    await _push(hass, "PWON", "ZMOFF", "MV10")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    with patch.object(fade, "RESTORE_SETTLE", 0):
        await _push(hass, "ZMON", volume_at_start)
        await _eventually(lambda: _faded(loaded_entry) is None)
    assert "MV50" not in telnet.sent


# Fading out before the sleep timer ---------------------------------------------


@pytest.mark.assumed(
    "SLP reports the minutes left as the receiver counts down; the documents "
    "give SLP001-120 but not whether SLP? answers what is left. The fade follows "
    "each report, so a receiver that only repeats the time set fades later"
)
async def test_the_sleep_timer_fades_out_before_it_ends(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry, **{volume.OPT_TURN_OFF: {"main": {volume.OPT_SLEEP_FADE: 0.3}}})
    telnet = await _on_at_50(hass)
    with patch(_RAMP_INTERVAL, 0.01), patch(
        "custom_components.denonavr_plus.media_player_fade.async_call_later"
    ) as later:
        # One minute left: the fade starts so that it ends with the timer.
        await _push(hass, "SLP001")
        later.assert_called_once()
        delay, due = later.call_args.args[1:]
        assert delay == pytest.approx(59.7)
        # The same report again (a poll) sets nothing new.
        await _push(hass, "SLP001")
        later.assert_called_once()
        due(None)
        await _eventually(lambda: "MV10" in telnet.sent, timeout=5)
    # The receiver switches itself off at the end of its timer.
    assert "ZMOFF" not in telnet.sent
    assert _faded(loaded_entry) == {"before": 50.0, "after": 10.0}


async def test_a_sleep_timer_switched_off_cancels_the_fade(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry, **{volume.OPT_TURN_OFF: {"main": {volume.OPT_SLEEP_FADE: 30}}})
    await _on_at_50(hass)
    cancel = []
    with patch(
        "custom_components.denonavr_plus.media_player_fade.async_call_later",
        return_value=lambda: cancel.append(True),
    ) as later:
        await _push(hass, "SLP060")
        assert later.call_args.args[1] == 60 * 60 - 30
        await _push(hass, "SLPOFF")
    assert cancel == [True]


# Waking up ----------------------------------------------------------------------


async def _wake(hass: HomeAssistant, **data: Any) -> None:
    await hass.services.async_call(
        "denonavr_plus", "wake_up", {"entity_id": PLAYER, **data}, blocking=True
    )


async def test_wake_up_switches_on_quietly_and_rises(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry)
    await _push(hass, "PWSTANDBY", "ZMOFF", "SICD", "MV50")
    telnet = FakeTelnet.instances[-1]
    telnet.echo = True
    telnet.sent.clear()
    with patch(_RAMP_INTERVAL, 0.01), patch(
        "custom_components.denonavr_plus.media_player.TURN_ON_SETTLE", 0
    ):
        await _wake(hass, source="DVD", volume_level=0.45, duration=0.2)
        # On, 30 dB below the end, then the source, then up.
        assert telnet.sent[:3] == ["ZMON", "MV15", "SIDVD"]
        await _eventually(lambda: "MV45" in telnet.sent)


async def test_wake_up_from_a_given_start_and_at_once(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry)
    telnet = await _on_at_50(hass)
    await _wake(hass, volume_level=0.40, start_volume_level=0.30, duration=0)
    # Already on: no source given, start then end at once.
    assert telnet.sent == ["MV30", "MV40"]


async def test_wake_up_never_starts_above_its_end(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry)
    telnet = await _on_at_50(hass)
    await _wake(hass, volume_level=0.30, start_volume_level=0.60, duration=10)
    assert telnet.sent == ["MV30"]


# The edges of a fade ---------------------------------------------------------------


async def test_the_knob_turned_during_the_fade_keeps_it_on(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """The receiver reports a volume the fade did not send: someone is there."""
    _options(hass, loaded_entry, **{volume.OPT_TURN_OFF: {"main": {volume.OPT_FADE_OUT: 0.5}}})
    telnet = await _on_at_50(hass)
    telnet.echo = False
    with patch(_RAMP_INTERVAL, 0.01):
        await _player(hass, "turn_off")
        await _eventually(lambda: bool(telnet.sent))
        await _push(hass, "MV55")
        await asyncio.sleep(0.6)
    assert "ZMOFF" not in telnet.sent
    assert _faded(loaded_entry) is None


async def test_switched_off_on_the_way_starts_where_the_fade_got_to(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """The sleep timer ran out a little before the fade's end."""
    _options(hass, loaded_entry, **{volume.OPT_TURN_OFF: {"main": {volume.OPT_SLEEP_FADE: 0.5}}})
    telnet = await _on_at_50(hass)
    telnet.echo = False
    with patch(_RAMP_INTERVAL, 0.01), patch(
        "custom_components.denonavr_plus.media_player_fade.async_call_later"
    ) as later:
        await _push(hass, "SLP001")
        later.call_args.args[2](None)
        await _push(hass, "MV40", "ZMOFF")
        await asyncio.sleep(0.6)
    assert _faded(loaded_entry) == {"before": 50.0, "after": 40.0}


async def test_a_zone_at_the_bottom_turns_off_at_once(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry, **{volume.OPT_TURN_OFF: {"main": {volume.OPT_FADE_OUT: 5}}})
    await _push(hass, "PWON", "ZMON", "MV00")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    await _player(hass, "turn_off")
    assert telnet.sent == ["ZMOFF"]


async def test_a_receiver_gone_after_the_fade_is_only_logged(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    from custom_components.denonavr_plus.avr.errors import CommandNotSent

    _options(hass, loaded_entry, **{volume.OPT_TURN_OFF: {"main": {volume.OPT_FADE_OUT: 0.1}}})
    await _on_at_50(hass)
    device = loaded_entry.runtime_data.device
    with patch(_RAMP_INTERVAL, 0.01), patch.object(
        device, "async_set_power", side_effect=CommandNotSent("gone")
    ):
        caplog.set_level("DEBUG", "custom_components.denonavr_plus.media_player_fade")
        await _player(hass, "turn_off")
        await _eventually(lambda: "not switched off after the fade" in caplog.text)


async def test_bringing_back_after_the_fade_with_the_receiver_gone(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    from custom_components.denonavr_plus.avr.errors import CommandNotSent

    _options(hass, loaded_entry)
    loaded_entry.runtime_data.markers.set(fade.FADED, {"main": {"before": 50.0, "after": 10.0}})
    await _push(hass, "PWON", "ZMOFF", "MV10")
    device = loaded_entry.runtime_data.device
    caplog.set_level("DEBUG", "custom_components.denonavr_plus.media_player_fade")
    with patch.object(fade, "RESTORE_SETTLE", 0), patch.object(
        device, "async_set_volume_raw", side_effect=CommandNotSent("gone")
    ):
        await _push(hass, "ZMON")
        await _eventually(lambda: "volume after the fade not set" in caplog.text)


async def test_a_sleep_fade_due_after_the_timer_was_cleared_does_nothing(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry, **{volume.OPT_TURN_OFF: {"main": {volume.OPT_SLEEP_FADE: 30}}})
    telnet = await _on_at_50(hass)
    with patch("custom_components.denonavr_plus.media_player_fade.async_call_later") as later:
        await _push(hass, "SLP060")
        due = later.call_args.args[2]
        await _push(hass, "SLPOFF")
    telnet.sent.clear()
    due(None)
    await asyncio.sleep(0.1)
    assert telnet.sent == []


async def test_switching_on_during_a_fade_keeps_it_on_but_leaves_a_wake_up_rising(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _options(hass, loaded_entry, **{volume.OPT_TURN_OFF: {"main": {volume.OPT_FADE_OUT: 5}}})
    telnet = await _on_at_50(hass)
    await _player(hass, "turn_off")
    await asyncio.sleep(0.05)
    await _player(hass, "turn_on")
    await asyncio.sleep(0.3)
    assert "ZMOFF" not in telnet.sent
    assert _faded(loaded_entry) is None
    # A rise (wake-up) is no fade before off: turn_on leaves it running.
    await _wake(hass, volume_level=0.60, start_volume_level=0.50, duration=5)
    await _player(hass, "turn_on")
    entity = hass.data["media_player"].get_entity(PLAYER)
    assert entity._ramp_task is not None and not entity._ramp_task.done()
    entity._cancel_volume_ramp()


async def test_wake_up_with_an_unknown_source_switches_nothing_on(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.exceptions import ServiceValidationError

    _options(hass, loaded_entry)
    await _push(hass, "PWSTANDBY", "ZMOFF", "SICD", "MV50")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    with pytest.raises(ServiceValidationError):
        await _wake(hass, source="Radio Nowhere", volume_level=0.45)
    assert telnet.sent == []
