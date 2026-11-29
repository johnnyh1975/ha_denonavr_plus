"""Tests for avr/http_fallback.py."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.denonavr_plus.avr.transport import GoformClient

from .fakes import FakeTelnet

_TONE_AND_MODE = (
    "<rx><cmd><surround>Multi Ch Stereo  </surround></cmd>"
    "<cmd><status>1</status><adjust>1</adjust><basslevel>+2dB</basslevel>"
    "<treblelevel>-1dB</treblelevel></cmd></rx>"
)
_AUDYSSEY = (
    '<rx><cmd><list><param name="multeq">1</param><param name="dynamiceq">0</param>'
    '<param name="dynamicvol">2</param></list></cmd></rx>'
)


async def test_a_command_over_http_reads_the_zones_again(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    telnet = FakeTelnet.instances[-1]
    telnet.connected = False
    telnet.set_available(False)
    status = AsyncMock(return_value={"power": True, "volume_db": -30.0})
    send = AsyncMock(return_value=True)
    with (
        patch.object(GoformClient, "async_get_status", status),
        patch.object(GoformClient, "async_send_command", send),
        patch("custom_components.denonavr_plus.avr.http_fallback._HTTP_COMMAND_SETTLE", 0),
    ):
        freezer.tick(timedelta(seconds=11))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        reads = status.await_count
        await loaded_entry.runtime_data.device.async_send_command("PSDYNEQ ON")
        # The read runs as a task after a settle time, here zero.
        for _ in range(5):
            await asyncio.sleep(0)
        await hass.async_block_till_done()
    send.assert_awaited_once_with("PSDYNEQ ON")
    assert status.await_count > reads


async def test_without_telnet_the_sound_state_is_read_over_http(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Sound mode, tone and Audyssey over AppCommand(0300).xml until telnet is back."""
    device = loaded_entry.runtime_data.device
    telnet = FakeTelnet.instances[-1]
    telnet.connected = False
    telnet.set_available(False)
    post = AsyncMock(side_effect=_answers)
    status = {"power": True, "source": "CD", "volume_db": -40.0, "muted": False}
    with (
        patch.object(GoformClient, "async_get_status", AsyncMock(return_value=status)),
        patch.object(GoformClient, "async_post", post),
    ):
        freezer.tick(timedelta(seconds=11))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    values = device.state.values
    assert values["sound_mode_display"] == "Multi Ch Stereo"
    assert (values["tone_control"], values["bass"], values["treble"]) == (True, 2.0, -1.0)
    assert (values["multeq"], values["dynamic_eq"], values["dynamic_volume"]) == (
        "FLAT",
        False,
        "MED",
    )
    assert device.http_values == {
        "sound_mode_display", "tone_control", "bass", "treble",
        "multeq", "dynamic_eq", "dynamic_volume",
    }
    telnet.connected = True
    telnet.set_available(True)
    assert device.http_values == frozenset()


async def test_values_read_over_http_follow_the_page_and_yield_to_telnet(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Tone control off the list leaves bass and treble unknown; telnet back wins."""
    device = loaded_entry.runtime_data.device
    telnet = FakeTelnet.instances[-1]
    telnet.connected = False
    status = AsyncMock(return_value={"power": True})
    post = AsyncMock(side_effect=_answers)
    with (
        patch.object(GoformClient, "async_get_status", status),
        patch.object(GoformClient, "async_post", post),
    ):
        await device.async_poll()
        assert device.state.values["bass"] == 2.0
        no_tone = "<rx><cmd><surround>Direct</surround></cmd><cmd><status>0</status></cmd></rx>"
        post.side_effect = lambda path, body: (
            _AUDYSSEY if path.endswith("AppCommand0300.xml") else no_tone
        )
        await device.async_poll()
        assert "bass" not in device.state.values
        assert "bass" not in device.http_values
        assert device.state.values["sound_mode_display"] == "Direct"

        # Telnet came back while a page was on its way: telnet's values stand.
        telnet.push("PSBAS 47")

        async def answer_late(path: str, body: str) -> str:
            telnet.connected = True
            return _TONE_AND_MODE

        post.side_effect = answer_late
        await device.async_poll()
    assert device.state.values["bass"] == -3.0


def _answers(path: str, body: str) -> str | None:
    return _AUDYSSEY if path.endswith("AppCommand0300.xml") else _TONE_AND_MODE


@pytest.mark.parametrize(("level", "posts"), [(None, 0), (220, 1)])
async def test_older_receivers_are_asked_only_what_their_level_has(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, level: int | None, posts: int
) -> None:
    """No AppCommand.xml before level 0210, no AppCommand0300.xml before 0300."""
    device = loaded_entry.runtime_data.device
    telnet = FakeTelnet.instances[-1]
    telnet.connected = False
    post = AsyncMock(side_effect=_answers)
    identity = replace(device.discovery.device, comm_api_version=level)
    with (
        patch.object(device.discovery, "device", identity),
        patch.object(GoformClient, "async_get_status", AsyncMock(return_value={"power": True})),
        patch.object(GoformClient, "async_post", post),
    ):
        await device.async_poll()
    assert post.await_count == posts
