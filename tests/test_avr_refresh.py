"""Tests for avr/refresh.py."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
)

from .common import registry_entry, x2600h_entry
from .fakes import FakeTelnet


async def test_the_resync_asks_what_the_receivers_answer(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Seen on an AVR-X2000 and an AVR-X2600H: both answer SLP? and Z2MU?, not SLP ?.

    Without them the sleep timer and the zone 2 mute stayed unknown until
    they changed (tests/fixtures/capability_check).
    """
    queries = loaded_entry.runtime_data.device._resync_queries()
    assert "SLP?" in queries and "SLP ?" not in queries
    assert "Z2MU?" in queries


async def test_a_repeated_signal_line_starts_no_new_query(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """An AVR-X2600H repeats its signal lines after every OPSML query.

    Re-reading the sound mode lists on each repeat brought the next repeat:
    two queries every 3.6 s for as long as the receiver was on.
    """
    telnet = FakeTelnet.instances[-1]
    # The answers to the resync, then a change of signal.
    telnet.push("SSINFAISSIG 03", "SYSDA DOLBY")
    telnet.push("SSINFAISSIG 17", "SYSDA PCM")
    await asyncio.sleep(1.1)
    assert "OPSMLALL ?" in telnet.sent
    telnet.sent.clear()
    telnet.push("SSINFAISSIG 17", "SYSDA PCM")
    await asyncio.sleep(1.1)
    assert "OPSMLALL ?" not in telnet.sent


async def test_a_new_sound_mode_reads_the_channels_not_the_speaker_setup(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """AVR-X2600H diagnostics of 2026-12-06: after each of five mode changes
    the speaker setup (SSLEV, SSSPC, SSCFR, SSSDE) came back unchanged, about
    100 lines and 1.2 s each time. The channels in use do change (CV?)."""
    telnet = FakeTelnet.instances[-1]
    # The answer to the resync, then a change of mode.
    telnet.push("MSMCH STEREO")
    await asyncio.sleep(0.05)
    telnet.sent.clear()
    telnet.push("MSDOLBY AUDIO-DD")
    await asyncio.sleep(1.4)  # the group's debounce
    assert "CV?" in telnet.sent
    assert not {"SSLEV ?", "SSSPC ?", "SSCFR ?", "SSSDE ?"} & set(telnet.sent)


@pytest.mark.assumed(
    "that a speaker preset holds the whole speaker setup comes from "
    "LaserGuruGuy/denon_avr (AVC-X3900H); neither the AVR-X2600H nor the "
    "AVR-X2000 answers SPPR ?, a receiver with presets would settle it"
)
async def test_a_new_speaker_preset_reads_the_speaker_setup_again(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Sizes, levels and crossovers belong to the preset: they change with it."""
    telnet = FakeTelnet.instances[-1]
    device = loaded_entry.runtime_data.device
    with patch.object(type(device), "async_refresh_setup", AsyncMock()) as setup:
        # The answer to the resync is no change.
        telnet.push("SPPR 1")
        await asyncio.sleep(0.05)
        telnet.sent.clear()
        assert setup.await_count == 0
        telnet.push("SPPR 2")
        await asyncio.sleep(1.7)  # the group's debounce
        assert {"CV?", "SSLEV ?", "SSSPC ?", "SSCFR ?", "SSSDE ?"} <= set(telnet.sent)
        assert setup.await_count == 1
        # The same preset again changes nothing.
        telnet.sent.clear()
        telnet.push("SPPR 2")
        await asyncio.sleep(1.7)
        assert "SSSPC ?" not in telnet.sent


@pytest.mark.assumed(
    "that OPINFINS (not documented) changes with the channel layout of the "
    "signal: an AVC-X3900H sent 222222 with 3/2/.1, an AVR-X2600H 22 after "
    "its TV's sound changed; a capture of a change from 5.1 to 2.0 with "
    "SSINFAISFOR asked before and after would settle it"
)
async def test_a_new_input_channel_map_reads_the_audio_format_again(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """AVR-X2600H diagnostics of 2026-12-05: the TV's sound changed.

    The receiver sent SSINFAISSIG 03 and SYSDA as before and OPINFINS with
    two channels, but no SSINFAISFOR: the audio format stayed 3/2/.1.
    """
    telnet = FakeTelnet.instances[-1]
    # The answers to the resync, then the same map again: no change.
    telnet.push("SSINFAISSIG 03", "SYSDA Dolby Audio - DD     ", "SSINFAISFOR 3/2/.1")
    telnet.push("OPINFINS 22222211111111000000")
    await asyncio.sleep(0.05)
    telnet.sent.clear()
    telnet.push("OPINFINS 22222211111111000000")
    await asyncio.sleep(1.1)
    assert "SSINFAISFOR ?" not in telnet.sent
    telnet.push("SSINFAISSIG 03", "OPINFINS 22111111111111000000", "SYSDA Dolby Audio - DD     ")
    await asyncio.sleep(1.1)
    assert "SSINFAISFOR ?" in telnet.sent


async def test_the_answers_to_the_resync_start_no_new_query(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """AVR-X2600H diagnostics (0.9.4): in its first five seconds the sound mode
    list was asked for five times and the full list twice; the first answers
    after connecting counted as changes."""
    telnet = FakeTelnet.instances[-1]
    asked = telnet.sent.count("OPSML ?"), telnet.sent.count("OPSMLALL ?")
    telnet.push("SSINFAISSIG 12", "SSINFAISFSV NON", "SYSDA Unknown", "SIAUX2", "MSDOLBY AUDIO-DD+DSUR")
    # The end of the answer to the resync's own OPSMLALL query.
    telnet.push("OPSMLALL MOV010Stereo", "OPSMLALL END")
    await asyncio.sleep(1.2)
    assert (telnet.sent.count("OPSML ?"), telnet.sent.count("OPSMLALL ?")) == asked
    # A pushed list right after (a change of genre) still brings the OPSML
    # query: each own query takes one END, not every END for a while.
    telnet.push("OPSMLALL MUS080Stereo", "OPSMLALL END")
    await asyncio.sleep(0.05)
    assert telnet.sent.count("OPSML ?") == asked[0] + 1


async def test_the_network_check_waits_little(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from custom_components.denonavr_plus.avr import refresh
    from custom_components.denonavr_plus.avr.transport import WebConfigClient

    device = loaded_entry.runtime_data.device
    nothing = {"router": None, "internet": None}

    async def slow(section: str, type_id: int, extra: object = None) -> str:
        await asyncio.sleep(1)
        return "<Diag><RouterAccess>2</RouterAccess></Diag>"

    with (
        patch.object(refresh, "SETUP_ANSWER_TIMEOUT", 0.05),
        patch.object(WebConfigClient, "async_get", AsyncMock(side_effect=slow)) as asked,
    ):
        # A receiver that does not answer in time: no finding, and soon.
        async with asyncio.timeout(0.5):
            assert await device.async_network_access() == nothing
        asked.assert_called_once()


async def test_a_pushed_hdr_line_reads_the_signal_again(
    hass: HomeAssistant, receiver_network: object
) -> None:
    """The setup interface tells the rest of the video fields (colour, depth)."""
    from homeassistant.const import CONF_HOST

    from custom_components.denonavr_plus.avr.transport import WebConfigClient
    from custom_components.denonavr_plus.const import CONFIG_MINOR_VERSION, DOMAIN

    from .test_avr_signal_info import AUDIO, VIDEO

    async def get(section: str, type_id: int, extra: object = None) -> str | None:
        return {3: VIDEO, 2: AUDIO}.get(type_id) if section == "info" else None

    with (
        patch.object(WebConfigClient, "async_get", AsyncMock(side_effect=get)) as asked,
        patch("custom_components.denonavr_plus.avr.refresh.SIGNAL_SETTLE", 0.01),
    ):
        entry = MockConfigEntry(
            domain=DOMAIN, data={CONF_HOST: "192.0.2.10"}, minor_version=CONFIG_MINOR_VERSION
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        telnet = FakeTelnet.instances[-1]
        # The first line after connecting is what the receiver had.
        telnet.push("SSINFSIGHDR I --- ")
        await asyncio.sleep(0.1)
        asked.reset_mock()
        telnet.push("SSINFSIGHDR IHDR10")
        await asyncio.sleep(0.2)
        assert any(call.args[:2] == ("info", 3) for call in asked.call_args_list)
        await hass.config_entries.async_unload(entry.entry_id)


CHANNEL_SENSORS = ("sensor_audio_input_channels", "sensor_audio_active_speakers")


async def test_the_channel_sensors_are_left_out_where_the_receiver_has_none(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    """The recorded AVR-X2600H reports the picture and answers HTTP 500 for the channels."""
    entry = await x2600h_entry(hass)
    device = entry.runtime_data.device
    assert device.signal_supported and device.channels_supported is None
    for _ in range(2):
        await device.async_refresh_signal()
    assert device.channels_supported is False
    FakeTelnet.instances[-1].push("SSSPCFRO SMA", "SSSPCCEN LAR", "SSSPCSWF YES", "SSSPC END")
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()

    planned = entry.runtime_data.planned["sensor"]
    assert any(key.endswith("audio_input_channels") for key in planned)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    planned = entry.runtime_data.planned["sensor"]
    assert not [key for key in planned if key.endswith(CHANNEL_SENSORS)]
    assert any(key.endswith("video_input_resolution") for key in planned)
    # What the user did with them stays in the registry.
    assert registry_entry(hass, entry, CHANNEL_SENSORS[0])


@pytest.mark.parametrize("case", ["no picture", "answered before"])
async def test_a_refused_page_of_the_channels_alone_proves_nothing(
    hass: HomeAssistant, receiver_network: Any, case: str
) -> None:
    fixtures = Path(__file__).parent / "fixtures"
    video = (fixtures / "AVR-X2600H" / "ajax_info_3.xml").read_text("utf-8")
    channels = (fixtures / "denon-control" / "ajax_info_2_x3800h.xml").read_text("utf-8")
    entry = await x2600h_entry(hass)
    device = entry.runtime_data.device
    device._webconfig.async_get = AsyncMock(
        side_effect=[video, channels] if case == "answered before" else ["<Video/>", None]
    )
    await device.async_refresh_signal()
    picture = video if case == "answered before" else "<Video/>"
    device._webconfig.async_get = AsyncMock(side_effect=[picture, None] * 5)
    for _ in range(5):
        await device.async_refresh_signal()
    assert device.channels_supported is (True if case == "answered before" else None)
