"""Tests for delay_rules.py: the main zone's audio delay by the kind of picture."""

from __future__ import annotations

import asyncio
import time
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.denonavr_plus import delay_rules
from custom_components.denonavr_plus.avr import refresh
from custom_components.denonavr_plus.avr.device import DenonAvrDevice
from custom_components.denonavr_plus.avr.errors import CommandNotSent
from custom_components.denonavr_plus.avr.models import AvrState
from custom_components.denonavr_plus.avr.transport import GoformClient, WebConfigClient

from .common import x2600h_entry
from .fakes import FakeTelnet

#: The lines an AVR-X2600H sends by itself, in its order (docs/protocol/07).
SDR = ("SYSDVIN 1080p:50Hz", "SSINFSIGHDR I ---")
HDR10 = ("SYSDVIN 4K:24Hz", "SSINFSIGHDR IHDR10")
NO_PICTURE = ("SYSDVIN ---", "SSINFSIGHDR I ---")


def _kind(hdr: str | None, resolution: str | None = "4K:60Hz") -> str | None:
    state = AvrState()
    state.signal.update({"video_input_resolution": resolution, "video_input_hdr": hdr})
    return delay_rules.kind_of(state)


@pytest.mark.assumed(
    "HDR10 is recorded (AVR-X2600H, AVC-A10H); how a receiver writes HLG, HDR10+ and Dolby "
    "Vision is not. A diagnostics file with a Dolby Vision film playing would settle it"
)
def test_the_kind_of_picture() -> None:
    assert _kind("HDR10") == _kind("HLG") == _kind("HDR10+") == delay_rules.HDR
    assert _kind("Dolby Vision") == _kind("DV") == delay_rules.DOLBY_VISION
    assert _kind(None) == _kind("---") == delay_rules.SDR
    assert _kind(None, resolution=None) is None
    # Without the HDR field nothing tells SDR from HDR.
    state = AvrState()
    state.signal["video_input_resolution"] = "4K:60Hz"
    assert delay_rules.kind_of(state) is None


def test_a_delay_of_zero_is_a_delay() -> None:
    options = {"delay_for_sdr": 0.0, "delay_for_hdr": 120.0, "delay_for_dolby_vision": None}
    assert delay_rules.rules(options) == {"sdr": 0, "hdr": 120}


async def _push(hass: HomeAssistant, *lines: str) -> None:
    FakeTelnet.instances[-1].push(*lines)
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()


async def _picture(hass: HomeAssistant, *lines: str) -> None:
    """A picture that lasts."""
    await _push(hass, *lines)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=delay_rules.SETTLE + 1))
    await asyncio.sleep(0)
    await hass.async_block_till_done(wait_background_tasks=True)


async def _with_rules(hass: HomeAssistant, entry: MockConfigEntry, **more: Any) -> FakeTelnet:
    await asyncio.wait_for(entry.runtime_data.start_settled.wait(), 10)
    await _push(hass, "PWON", "ZMON", "SIBD")
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "delay_for_sdr": 0, "delay_for_hdr": 120, **more}
    )
    await hass.async_block_till_done()
    await _picture(hass, *SDR)
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    return telnet


def _delays(telnet: FakeTelnet) -> list[str]:
    return [line for line in telnet.sent if line.startswith("PSDELAY ") and "?" not in line]


async def test_another_kind_of_picture_sets_its_delay(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _with_rules(hass, loaded_entry)
    await _picture(hass, *HDR10)
    assert _delays(telnet) == ["PSDELAY 120"]
    # The same picture, also after a gap: a delay set by hand holds.
    await _picture(hass, *NO_PICTURE)
    await _picture(hass, *HDR10)
    assert _delays(telnet) == ["PSDELAY 120"]
    await _picture(hass, *SDR)
    assert _delays(telnet) == ["PSDELAY 120", "PSDELAY 000"]


async def test_another_input_with_the_same_picture_sets_it_again(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = await _with_rules(hass, loaded_entry)
    await _picture(hass, *HDR10)
    await _picture(hass, "SIMPLAY")
    assert _delays(telnet) == ["PSDELAY 120", "PSDELAY 120"]


async def test_hdr_comes_after_the_resolution(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """The first line alone looks like SDR; it does not last, so it sets nothing."""
    telnet = await _with_rules(hass, loaded_entry)
    await _picture(hass, *HDR10)
    telnet.sent.clear()
    await _push(hass, "SIMPLAY", *SDR)
    await _push(hass, "SSINFSIGHDR IHDR10")
    await _picture(hass)
    assert _delays(telnet) == ["PSDELAY 120"]


@pytest.mark.parametrize("case", ["skipped", "no delay", "zone off", "announcement", "activity"])
async def test_what_leaves_the_delay_alone(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, case: str
) -> None:
    more: dict[str, Any] = {
        "skipped": {"delay_rules_skip": ["BD"]},
        "no delay": {"delay_for_hdr": None},
    }.get(case, {})
    telnet = await _with_rules(hass, loaded_entry, **more)
    coordinator = loaded_entry.runtime_data
    if case == "zone off":
        await _push(hass, "ZMOFF")
    if case == "announcement":
        coordinator.announcing.add("main")
    if case == "activity":
        coordinator.audio_delay_held = time.monotonic() + 30
    await _picture(hass, *HDR10)
    assert _delays(telnet) == []
    coordinator.announcing.clear()


async def test_an_unreachable_receiver_is_logged(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    await _with_rules(hass, loaded_entry)
    refused = AsyncMock(side_effect=CommandNotSent("unreachable"))
    with patch.object(DenonAvrDevice, "async_set_control", refused):
        await _picture(hass, *HDR10)
    assert "Could not set the audio delay 120 ms" in caplog.text


async def test_a_picture_from_standby_gets_its_delay_when_the_zone_is_on(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """The player starts first and the receiver passes its picture through."""
    telnet = await _with_rules(hass, loaded_entry)
    await _push(hass, "ZMOFF")
    await _picture(hass, *HDR10)
    assert _delays(telnet) == []
    await _picture(hass, "ZMON")
    assert _delays(telnet) == ["PSDELAY 120"]


@pytest.mark.parametrize("busy", ["receiver test", "announcement"])
async def test_a_picture_gets_its_delay_after_what_held_it_up(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, busy: str
) -> None:
    telnet = await _with_rules(hass, loaded_entry)
    coordinator = loaded_entry.runtime_data
    if busy == "announcement":
        coordinator.announcing.add("main")
        await _picture(hass, *HDR10)
        coordinator.announcing.clear()
    else:
        async with coordinator.capabilities.lock:
            await _picture(hass, *HDR10)
    assert _delays(telnet) == []
    # Without another line from the receiver.
    await _picture(hass)
    assert _delays(telnet) == ["PSDELAY 120"]


def _setup_signal(resolution: str, hdr: str) -> None:
    """What the setup interface tells about the picture (info type 3)."""
    get = WebConfigClient.async_get
    recorded = get.side_effect  # type: ignore[attr-defined]
    page = (
        f"<Video><Resolution><Input>{resolution}</Input><Output>{resolution}</Output></Resolution>"
        f"<HDR><Input>{hdr}</Input><Output>{hdr}</Output></HDR></Video>"
    )

    async def other(section: str, type_id: int, extra: Any = None) -> str | None:
        if (section, type_id) == ("info", 3):
            return page
        return await recorded(section, type_id, extra)

    get.side_effect = other  # type: ignore[attr-defined]


async def _x2600h_on(
    hass: HomeAssistant, picture: bool = True
) -> tuple[MockConfigEntry, FakeTelnet]:
    """The recorded AVR-X2600H, started while an HDR10 film plays, or nothing."""
    entry = await x2600h_entry(hass)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "delay_for_sdr": 0, "delay_for_hdr": 120}
    )
    if not picture:
        _setup_signal("---", "---")
        await entry.runtime_data.device.async_refresh_signal()
    # The receiver answers the questions of the start before that is through.
    telnet = FakeTelnet.instances[-1]
    await _push(hass, "PWON", "ZMON", "SIBD")
    await asyncio.wait_for(entry.runtime_data.start_settled.wait(), 10)
    telnet.sent.clear()
    return entry, telnet


@pytest.fixture
def quick_start(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("custom_components.denonavr_plus.avr.discovery.RESYNC_QUIET", 0.5)


@pytest.mark.parametrize(
    ("resolution", "hdr", "sent"), [("---", "---", []), ("1080p:50Hz", "---", ["PSDELAY 000"])]
)
async def test_another_input_is_judged_by_its_own_picture(
    hass: HomeAssistant,
    receiver_network: Any,
    quick_start: None,
    resolution: str,
    hdr: str,
    sent: list[str],
) -> None:
    """Only the setup interface tells the signal, and only a while after the input."""
    entry, telnet = await _x2600h_on(hass)
    _setup_signal(resolution, hdr)
    # In real time: firing Home Assistant's timers would fire the reading, too.
    with patch.object(refresh, "SIGNAL_SETTLE", 0.6), patch.object(delay_rules, "SETTLE", 0.1):
        await _push(hass, "SICD")
        await asyncio.sleep(0.25)
        # It lasts, but the signal is still that of the input before.
        assert entry.runtime_data.device.state.signal["video_input_hdr"] == "HDR10"
        assert _delays(telnet) == []
        await asyncio.sleep(0.8)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert _delays(telnet) == sent


async def test_what_plays_at_the_start_is_no_change(
    hass: HomeAssistant, receiver_network: Any, quick_start: None
) -> None:
    """A delay set by hand holds through a restart, also when the signal is read only later."""
    entry, telnet = await _x2600h_on(hass)
    await _picture(hass)
    assert _delays(telnet) == []

    # A second watcher starts while the signal is not read yet.
    device = entry.runtime_data.device
    told, device.state.signal = device.state.signal, {}
    stop = delay_rules.DelayRules(hass, entry).async_start()
    await _picture(hass, "MV50")
    device.state.signal = told
    await _picture(hass, "MV51")
    assert _delays(telnet) == []
    # The next picture is a change, for both.
    await _picture(hass, *SDR)
    assert _delays(telnet) == ["PSDELAY 000"] * 2
    stop()


async def test_a_film_after_a_start_without_a_picture_is_a_change(
    hass: HomeAssistant, receiver_network: Any, quick_start: None
) -> None:
    _entry, telnet = await _x2600h_on(hass, picture=False)
    _setup_signal("4K:24Hz", "HDR10")
    await _picture(hass, *HDR10)
    assert _delays(telnet) == ["PSDELAY 120"]


async def test_without_telnet_nothing_follows_the_old_picture(
    hass: HomeAssistant, receiver_network: Any, quick_start: None
) -> None:
    """The input still comes over HTTP then, the picture does not."""
    entry, telnet = await _x2600h_on(hass)
    sent = AsyncMock(return_value=True)
    with (
        patch.object(
            GoformClient, "async_get_status", AsyncMock(return_value={"power": True, "source": "TV"})
        ),
        patch.object(GoformClient, "async_send_command", sent),
    ):
        telnet.set_available(False)
        await entry.runtime_data.async_refresh()
        await _picture(hass)
        assert entry.runtime_data.device.zone_source("main") == "TV"
    assert not [call for call in sent.call_args_list if "PSDELAY" in str(call)]


async def test_http_only_does_not_offer_the_rules(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _push(hass, *HDR10)
    coordinator = loaded_entry.runtime_data
    assert delay_rules.offered(hass, coordinator)
    with patch.dict(coordinator.connection, {"http_only": True}):
        assert not delay_rules.offered(hass, coordinator)


async def test_a_picture_in_standby_at_the_start_gets_its_delay_later(
    hass: HomeAssistant, receiver_network: Any, quick_start: None
) -> None:
    entry = await x2600h_entry(hass)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "delay_for_sdr": 0, "delay_for_hdr": 120}
    )
    telnet = FakeTelnet.instances[-1]
    await _push(hass, "PWSTANDBY", "ZMOFF", "SIBD")
    await asyncio.wait_for(entry.runtime_data.start_settled.wait(), 10)
    telnet.sent.clear()
    await _picture(hass, "PWON", "ZMON")
    assert _delays(telnet) == ["PSDELAY 120"]


async def test_the_picture_is_read_again_after_a_reconnect_on_another_input(
    hass: HomeAssistant, receiver_network: Any, quick_start: None
) -> None:
    entry, telnet = await _x2600h_on(hass)
    device = entry.runtime_data.device
    _setup_signal("1080p:50Hz", "---")
    with patch.object(refresh, "SIGNAL_SETTLE", 0.3), patch.object(delay_rules, "SETTLE", 0.1):
        telnet.set_available(False)
        await asyncio.sleep(0.1)
        telnet.set_available(True)
        # The first report after connecting.
        device._seen_triggers.clear()
        await _push(hass, "SITV")
        assert not device.signal_current
        await asyncio.sleep(0.6)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert device.signal_current
    assert _delays(telnet) == ["PSDELAY 000"]


async def test_the_picture_is_read_again_after_an_outage(
    hass: HomeAssistant, receiver_network: Any, quick_start: None
) -> None:
    """The input chosen meanwhile is known from HTTP, its picture is not."""
    entry, telnet = await _x2600h_on(hass)
    _setup_signal("1080p:50Hz", "---")
    with (
        patch.object(
            GoformClient, "async_get_status", AsyncMock(return_value={"power": True, "source": "TV"})
        ),
        patch.object(refresh, "SIGNAL_SETTLE", 0.5),
        patch.object(delay_rules, "SETTLE", 0.1),
    ):
        telnet.set_available(False)
        await entry.runtime_data.async_refresh()
        telnet.set_available(True)
        await _push(hass, "PWON", "ZMON", "SITV")
        await asyncio.sleep(1)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert _delays(telnet) == ["PSDELAY 000"]
