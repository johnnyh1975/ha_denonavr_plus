"""Tests for sound_rules.py: the main zone's sound mode by the kind of signal."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import sound_rules
from custom_components.denonavr_plus.avr.models import AvrState

from .common import options_step
from .fakes import FakeTelnet

PLAYER = "media_player.avc_x3700h"


def _state(decoder: str | None, channels: str | None = None, audio_format: str | None = None) -> AvrState:
    state = AvrState()
    if decoder is not None:
        state.readonly["decoder"] = decoder
    if channels is not None:
        state.signal["audio_input_channels"] = channels
    if audio_format is not None:
        state.readonly["audio_format"] = audio_format
    return state


@pytest.mark.assumed(
    "How a receiver names Atmos and DTS:X in SYSDA ('DOLBY ATMOS', 'DTS:X') is "
    "not recorded; only 'PCM', 'PCM ZERO', 'Dolby Audio - DD' and 'Unknown' "
    "(no signal, AVR-X2600H) are. A "
    "diagnostics file with an Atmos and a DTS:X film playing would settle it"
)
def test_the_kind_of_signal() -> None:
    assert sound_rules.kind_of(_state("DOLBY ATMOS")) == sound_rules.ATMOS
    assert sound_rules.kind_of(_state("Dolby Audio - Dolby TrueHD + Dolby Atmos")) == sound_rules.ATMOS
    assert sound_rules.kind_of(_state("DTS:X")) == sound_rules.DTS_X
    assert sound_rules.kind_of(_state("PCM", "FL FR")) == sound_rules.STEREO
    assert sound_rules.kind_of(_state("PCM", "FL FR C SL SR")) == sound_rules.MULTICHANNEL
    assert sound_rules.kind_of(_state("Dolby Audio - DD")) == sound_rules.MULTICHANNEL
    assert sound_rules.kind_of(_state("PCM")) == sound_rules.STEREO
    assert sound_rules.kind_of(_state("PCM ZERO")) is None
    assert sound_rules.kind_of(_state("Unknown")) is None
    assert sound_rules.kind_of(_state(None)) is None


def test_dolby_digital_from_a_tv_in_two_channels_is_stereo() -> None:
    """AVR-X2600H diagnostics of 2026-12-05: Dolby Digital from the TV (ARC).

    The AVR-X2600H reports no input channels (no setup interface signal
    information); its audio format says how many there are. Every Dolby
    signal counted as multichannel, also a TV's Dolby Digital 2.0.
    """
    assert sound_rules.kind_of(_state("Dolby Audio - DD", audio_format="3/2/.1")) == sound_rules.MULTICHANNEL
    assert sound_rules.kind_of(_state("Dolby Audio - DD", audio_format="2/0/.0")) == sound_rules.STEREO
    assert sound_rules.kind_of(_state("PCM", audio_format="3/2/.1")) == sound_rules.MULTICHANNEL
    # The input channels, where reported, come first; Atmos by name still.
    assert sound_rules.kind_of(_state("PCM", "FL FR", "3/2/.1")) == sound_rules.STEREO
    assert sound_rules.kind_of(_state("DOLBY ATMOS", audio_format="2/0/.0")) == sound_rules.ATMOS
    # A format without channel counts says nothing.
    assert sound_rules.kind_of(_state("Dolby Audio - DD", audio_format="NON")) == sound_rules.MULTICHANNEL


def test_channels_read_later_do_not_overrule_the_format() -> None:
    """An AVR-X2600H tells the format at once; its channels are read seconds later.

    From a film in 7.1 to stereo, the channels are still the film's for a
    moment, and the rule for multichannel must not run.
    """
    state = _state("PCM", "FL FR C LFE SL SR SBL SBR", "2/0/.0")
    state.channels_over_command = True
    assert sound_rules.kind_of(state) == sound_rules.STEREO
    # Without a format they say it.
    state = _state("PCM", "FL FR C LFE SL SR SBL SBR")
    state.channels_over_command = True
    assert sound_rules.kind_of(state) == sound_rules.MULTICHANNEL


def test_rules_keep_only_kinds_with_a_mode() -> None:
    assert sound_rules.rules({"sound_for_atmos": "Dolby Surround", "sound_for_stereo": ""}) == {
        sound_rules.ATMOS: "Dolby Surround"
    }


#: The sound modes as an AVR-X2600H lists them.
_MODES = (
    "OPSMLALL MOV010Stereo",
    "OPSMLALL MOV021Dolby Audio - DD + DSur",
    "OPSMLALL MOV030Multi Ch Stereo",
    "OPSMLALL END",
    "OPSML 010Stereo",
    "OPSML 021Dolby Audio - DD + DSur",
    "OPSML END",
)


async def _push(hass: HomeAssistant, *lines: str) -> None:
    FakeTelnet.instances[-1].push(*lines)
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()


async def _with_rules(hass: HomeAssistant, entry: MockConfigEntry, **more: Any) -> tuple[FakeTelnet, list[str]]:
    await asyncio.wait_for(entry.runtime_data.start_settled.wait(), 10)
    await _push(hass, "PWON", "ZMON", "SICD", "SYSDA PCM", *_MODES)
    modes = hass.states.get(PLAYER).attributes["sound_mode_list"]
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            "sound_for_stereo": modes[0],
            "sound_for_atmos": modes[1],
            **more,
        },
    )
    await hass.async_block_till_done()
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    # The receiver reports each sound mode step, so they wait for nothing.
    telnet.echo = True
    return telnet, modes


def _sound_modes_sent(telnet: FakeTelnet) -> list[str]:
    return [line for line in telnet.sent if line.startswith("MS")]


async def test_a_new_kind_of_signal_sets_its_sound_mode(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet, _modes = await _with_rules(hass, loaded_entry)
    await _push(hass, "SYSDA DOLBY ATMOS")
    # Dolby Audio - DD + DSur has no command of its own: Stereo, then a step.
    first = _sound_modes_sent(telnet)
    assert first == ["MSSTEREO", "MSRIGHT"]
    # The same kind again changes nothing; a hand-picked mode holds.
    await _push(hass, "SYSDA DOLBY ATMOS")
    assert _sound_modes_sent(telnet) == first
    # Back to stereo.
    await _push(hass, "SYSDA PCM")
    assert _sound_modes_sent(telnet) == [*first, "MSSTEREO"]


async def test_no_signal_and_a_kind_without_a_mode_change_nothing(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet, _modes = await _with_rules(hass, loaded_entry)
    await _push(hass, "SYSDA PCM ZERO")
    await _push(hass, "SYSDA DTS:X")
    assert _sound_modes_sent(telnet) == []


async def test_a_skipped_input_keeps_its_sound_mode(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet, _modes = await _with_rules(hass, loaded_entry, sound_rules_skip=["CD"])
    await _push(hass, "SYSDA DOLBY ATMOS")
    assert _sound_modes_sent(telnet) == []


async def test_nothing_changes_during_an_announcement_or_with_the_zone_off(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet, _modes = await _with_rules(hass, loaded_entry)
    loaded_entry.runtime_data.announcing.add("main")
    await _push(hass, "SYSDA DOLBY ATMOS")
    loaded_entry.runtime_data.announcing.clear()
    await _push(hass, "ZMOFF", "SYSDA PCM")
    assert _sound_modes_sent(telnet) == []


async def test_an_announcement_during_a_film_changes_nothing_after_it(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """The announcement's stereo is no change; the film coming back is none either."""
    telnet, _modes = await _with_rules(hass, loaded_entry)
    await _push(hass, "SYSDA DOLBY ATMOS")
    sent = len(_sound_modes_sent(telnet))
    loaded_entry.runtime_data.announcing.add("main")
    await _push(hass, "SYSDA PCM")
    loaded_entry.runtime_data.announcing.clear()
    await _push(hass, "SYSDA DOLBY ATMOS")
    # A signal gap (Unknown, AVR-X2600H) is no stereo either.
    await _push(hass, "SYSDA Unknown")
    await _push(hass, "SYSDA DOLBY ATMOS")
    assert len(_sound_modes_sent(telnet)) == sent


async def test_a_refused_sound_mode_is_logged(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    await _with_rules(hass, loaded_entry, sound_for_atmos="No such mode")
    await _push(hass, "SYSDA DOLBY ATMOS")
    assert "Could not set the sound mode No such mode" in caplog.text



async def test_an_activitys_sound_mode_holds_for_a_while(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet, _modes = await _with_rules(hass, loaded_entry)
    loaded_entry.runtime_data.sound_mode_held["main"] = time.monotonic() + 60
    await _push(hass, "SYSDA DOLBY ATMOS")
    assert _sound_modes_sent(telnet) == []
