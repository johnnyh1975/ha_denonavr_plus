"""Tests for avr/playing_channels.py: the channels, from two places to ask."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant

from custom_components.denonavr_plus.avr.playing_channels import parse_channels
from custom_components.denonavr_plus.avr.transport import GoformClient, WebConfigClient
from custom_components.denonavr_plus.const import DOMAIN

from .common import async_enable, entity_id, registry_entry, x2000_entry, x2600h_entry
from .fakes import FakeTelnet
from .x4100w_receiver import x4100w_entry

FIXTURES = Path(__file__).parent / "fixtures"
SURROUND = (FIXTURES / "AVR-X2600H" / "appcommand0300_signal_71_pcm.xml").read_text("utf-8")
STEREO = (FIXTURES / "AVR-X2600H" / "appcommand0300_signal_stereo.xml").read_text("utf-8")
#: What an AVR-X1700H answers to a request it does not take.
REFUSED = '<?xml version="1.0" encoding="utf-8" ?>\n<rx>\n</rx>\n'
INPUT, SPEAKERS = "sensor_audio_input_channels", "sensor_audio_active_speakers"


class Commands:
    """AppCommand0300.xml: what it answers when asked for the channels, and how often."""

    def __init__(self, answer: str | None) -> None:
        self.answer = answer
        self.asked = 0

    async def post(self, path: str, body: str, user_agent: str | None = None) -> str | None:
        if "GetInputSignal" not in body:
            return None
        assert path == "/goform/AppCommand0300.xml"
        self.asked += 1
        return self.answer


@pytest.fixture
def commands(receiver_network: Any) -> Any:
    told = Commands(SURROUND)
    with patch.object(GoformClient, "async_post", AsyncMock(side_effect=told.post)):
        yield told


def _planned(entry: Any) -> list[str]:
    return [key for key in entry.runtime_data.planned["sensor"] if key.endswith((INPUT, SPEAKERS))]


async def test_an_x2600h_tells_its_channels_over_appcommand(
    hass: HomeAssistant, commands: Commands
) -> None:
    """Recorded on an AVR-X2600H, whose setup interface refuses the page (HTTP 500).

    A film with 7.1 PCM on 5.1 speakers; then stereo with an upmixer, where the
    subwoofer stands at 1 and its owner heard it stay silent.
    """
    entry = await x2600h_entry(hass)
    await async_enable(hass, entry, INPUT, SPEAKERS)
    arrives = hass.states.get(entity_id(hass, entry, INPUT))
    plays = hass.states.get(entity_id(hass, entry, SPEAKERS))
    assert arrives.state == "FL FR C LFE SL SR SBL SBR"
    assert arrives.attributes["layout"] == "7.1"
    assert plays.state == "FL FR C SW SL SR"
    assert plays.attributes["layout"] == "5.1"

    commands.answer = STEREO
    await entry.runtime_data.device.async_refresh_signal()
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id(hass, entry, INPUT)).state == "FL FR"
    plays = hass.states.get(entity_id(hass, entry, SPEAKERS))
    assert (plays.state, plays.attributes["layout"]) == ("FL FR C SL SR", "5.0")
    # The picture comes from the setup interface as before.
    assert entry.runtime_data.data.signal["video_input_hdr"] == "HDR10"


async def test_a_refused_page_is_given_up_once_the_command_answers(
    hass: HomeAssistant, commands: Commands
) -> None:
    entry = await x2600h_entry(hass)
    device = entry.runtime_data.device
    for _ in range(3):
        await device.async_refresh_signal()
    WebConfigClient.async_get.reset_mock()  # type: ignore[attr-defined]
    await device.async_refresh_signal()
    asked = [call.args[:2] for call in WebConfigClient.async_get.call_args_list]  # type: ignore[attr-defined]
    assert ("info", 3) in asked and ("info", 2) not in asked
    assert device.state.signal["audio_input_channels"] == "FL FR C LFE SL SR SBL SBR"


async def test_the_page_comes_first_where_a_receiver_has_it(
    hass: HomeAssistant, commands: Commands
) -> None:
    """The AVC-X3800H's page (Denon-Control); a refusal later does not change the way."""
    entry = await x2600h_entry(hass)
    device = entry.runtime_data.device
    video = (FIXTURES / "AVR-X2600H" / "ajax_info_3.xml").read_text("utf-8")
    page = (FIXTURES / "denon-control" / "ajax_info_2_x3800h.xml").read_text("utf-8")
    device._webconfig.async_get = AsyncMock(side_effect=[video, page, video, None])
    commands.asked = 0
    await device.async_refresh_signal()
    told = device.state.signal["audio_active_speakers"]
    assert told and not device.state.channels_over_command
    await device.async_refresh_signal()
    assert commands.asked == 0
    assert device.state.signal["audio_active_speakers"] is None
    assert device.channels_supported is True


async def test_one_miss_at_the_start_does_not_cost_the_sensors(
    hass: HomeAssistant, commands: Commands
) -> None:
    commands.answer = None
    entry = await x2600h_entry(hass)
    device = entry.runtime_data.device
    assert device.channels_supported is None
    assert len(_planned(entry)) == 2
    commands.answer = SURROUND
    await device.async_refresh_signal()
    assert device.channels_supported is True


async def test_a_receiver_known_without_channels_gets_them_back(
    hass: HomeAssistant, commands: Commands, hass_storage: dict[str, Any]
) -> None:
    """2.4.0b1 asked the page only and noted an AVR-X2600H as having no channels."""
    from .test_coordinator import _restart_from_the_snapshot

    commands.answer = None
    entry = await x2600h_entry(hass)
    commands.answer = SURROUND
    with patch("custom_components.denonavr_plus.avr.discovery.RESYNC_QUIET", 0.1):
        await _restart_from_the_snapshot(
            hass, entry, hass_storage, channels_supported=False, signal_supported=True
        )
        await asyncio.sleep(1.0)
        await hass.async_block_till_done()
    assert len(_planned(entry)) == 2


@pytest.mark.assumed(
    "that a receiver without a setup interface answers GetInputSignal like the AVR-X2600H: an "
    "AVR-X4100W names the command in its Deviceinfo.xml; the answer of one would settle it"
)
async def test_a_receiver_of_2014_is_asked_too(hass: HomeAssistant, commands: Commands) -> None:
    entry = await x4100w_entry(hass)
    device = entry.runtime_data.device
    assert not device.signal_supported and device.channels_supported
    await async_enable(hass, entry, INPUT)
    assert hass.states.get(entity_id(hass, entry, INPUT)).state == "FL FR C LFE SL SR SBL SBR"
    # It has the channels only, no sensors for the picture.
    assert not [key for key in entry.runtime_data.planned["sensor"] if "video_input" in key]

    # What plays changes: read again, a little later. Once without an answer is unknown.
    telnet = FakeTelnet.instances[-1]
    telnet.push("SIDVD")
    commands.answer = None
    with patch("custom_components.denonavr_plus.avr.refresh.SIGNAL_SETTLE", 0.01):
        telnet.push("SICD")
        await asyncio.sleep(0.2)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id(hass, entry, INPUT)).state == STATE_UNKNOWN


async def test_a_receiver_of_2014_that_refuses_is_left_alone(
    hass: HomeAssistant, commands: Commands
) -> None:
    commands.answer = REFUSED
    with patch.object(GoformClient, "async_get_status", AsyncMock(return_value={"power": True})):
        entry = await x4100w_entry(hass)
        device = entry.runtime_data.device
        assert not _planned(entry)
        for _ in range(5):
            await device.async_refresh_signal()
        assert device.channels_supported is False
        asked = commands.asked
        await device.async_refresh_signal()
        assert commands.asked == asked


async def test_a_receiver_that_does_not_name_the_command_is_not_asked(
    hass: HomeAssistant, commands: Commands
) -> None:
    """An AVR-X2000 (2013): no GetInputSignal in its Deviceinfo.xml."""
    entry = await x2000_entry(hass)
    await entry.runtime_data.device.async_refresh_signal()
    assert commands.asked == 0
    assert not _planned(entry)


def test_an_answer_without_positions_is_none() -> None:
    assert parse_channels(None) is None
    assert parse_channels(REFUSED) is None
    assert parse_channels("<rx><cmd><error>2</error></cmd></rx>") is None


def test_silence_is_an_answer_and_a_new_name_stays() -> None:
    silent = STEREO.replace('control="2"', 'control="1"')
    assert parse_channels(silent) == {"audio_input_channels": None, "audio_active_speakers": None}
    new = STEREO.replace('control="1">SW<', 'control="2">SW9<')
    told = parse_channels(new)
    assert told is not None and told["audio_active_speakers"] == "FL FR C SL SR SW9"


async def test_the_diagnostics_say_which_way(hass: HomeAssistant, commands: Commands) -> None:
    from custom_components.denonavr_plus.diagnostics import async_get_config_entry_diagnostics

    entry = await x2600h_entry(hass)
    state = (await async_get_config_entry_diagnostics(hass, entry))["state"]
    assert state["channels_supported"] is True and state["channels_over_command"] is True
    assert registry_entry(hass, entry, INPUT).platform == DOMAIN
