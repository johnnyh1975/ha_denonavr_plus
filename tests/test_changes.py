"""Tests for changes.py: events when the input, sound mode or signal changes."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.core import Event, HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import changes

from .common_media import _push
from .fakes import FakeTelnet


async def _events(hass: HomeAssistant, entry: MockConfigEntry) -> list[dict[str, Any]]:
    """The change events from here on, once the start has settled."""
    await asyncio.wait_for(entry.runtime_data.start_settled.wait(), 10)
    seen: list[dict[str, Any]] = []

    def store(event: Event[dict[str, Any]]) -> None:
        seen.append(dict(event.data))

    hass.bus.async_listen(changes.EVENT_CHANGED, store)
    return seen


async def test_a_new_input_fires_on_the_zones_device(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    coordinator = loaded_entry.runtime_data
    seen = await _events(hass, loaded_entry)
    await _push(hass, "SITV")
    await _push(hass, "SICD")
    await _push(hass, "Z2TUNER")
    await _push(hass, "Z2CD")
    inputs = [event for event in seen if event["kind"] == changes.INPUT]
    assert inputs[0] | {"device_id": None} == {
        "device_id": None,
        "zone": "main",
        "kind": "input",
        "from": "TV",
        "to": "CD",
        "to_name": coordinator.device.discovery.source_name("CD"),
    }
    assert inputs[0]["device_id"] == changes.zone_device_id(coordinator, "main")
    zone2 = [event for event in inputs if event["zone"] == "zone2"]
    assert zone2[-1]["to"] == "CD"
    assert zone2[-1]["device_id"] == changes.zone_device_id(coordinator, "zone2")
    assert zone2[-1]["device_id"] != inputs[0]["device_id"]
    # The same input again is no change.
    seen.clear()
    await _push(hass, "SICD")
    assert seen == []


async def test_sound_mode_and_signal_changes_fire_on_the_receiver(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    coordinator = loaded_entry.runtime_data
    state = coordinator.device.state
    seen = await _events(hass, loaded_entry)
    await _push(hass, "MSSTEREO", "SYSDA PCM")
    state.signal.update(video_input_resolution="1920x1080p 50Hz", video_input_hdr="SDR")
    await _push(hass, "MSDOLBY SURROUND", "SYSDA DOLBY ATMOS")
    state.signal.update(video_input_resolution="3840x2160p 60Hz", video_input_hdr="HDR10")
    await _push(hass, "MSDOLBY SURROUND")
    by_kind = {event["kind"]: event for event in seen}
    assert by_kind[changes.SOUND_MODE]["to"] == "DOLBY SURROUND"
    assert by_kind[changes.AUDIO_FORMAT]["from"] == "PCM"
    assert by_kind[changes.AUDIO_FORMAT]["to"] == "DOLBY ATMOS"
    assert by_kind[changes.VIDEO_FORMAT]["from"] == "1920x1080p 50Hz"
    assert by_kind[changes.VIDEO_FORMAT]["to"] == "3840x2160p 60Hz HDR10"
    main = changes.zone_device_id(coordinator, "main")
    assert {event["device_id"] for event in seen} == {main}


async def test_an_announcement_switches_the_input_unseen(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    coordinator = loaded_entry.runtime_data
    seen = await _events(hass, loaded_entry)
    await _push(hass, "SITV")
    coordinator.announcing.add("main")
    await _push(hass, "SINET")
    await _push(hass, "SITV")
    coordinator.announcing.discard("main")
    assert [event for event in seen if event["kind"] == changes.INPUT] == []


def test_a_wanted_text_matches_the_value_or_the_input_name() -> None:
    assert changes.matches(None, {"to": "PCM"})
    assert changes.matches("atmos", {"kind": "audio_format", "to": "DOLBY ATMOS"})
    assert not changes.matches("HDR", {"kind": "video_format", "to": "3840x2160p 60Hz"})
    assert not changes.matches("HDR", {"kind": "video_format", "to": None})
    # An input is one input: by its code or its name, not a part of either.
    apple = {"kind": "input", "to": "MPLAY", "to_name": "Apple TV"}
    assert changes.matches("apple tv", apple)
    assert changes.matches("mplay", apple)
    assert not changes.matches("TV", apple)
    assert not changes.matches("GAME", {"kind": "input", "to": "GAME2", "to_name": "Game 2"})


async def test_an_announcement_brings_no_sound_or_format_change(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    coordinator = loaded_entry.runtime_data
    seen = await _events(hass, loaded_entry)
    await _push(hass, "SITV", "MSDOLBY SURROUND", "SYSDA DOLBY ATMOS")
    seen.clear()
    coordinator.announcing.add("main")
    await _push(hass, "SINET", "MSSTEREO", "SYSDA PCM")
    await _push(hass, "SITV", "MSDOLBY SURROUND", "SYSDA DOLBY ATMOS")
    coordinator.announcing.discard("main")
    await _push(hass, "MSDOLBY SURROUND")
    assert seen == []


async def test_a_reconnect_and_the_receiver_test_bring_no_change(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    coordinator = loaded_entry.runtime_data
    seen = await _events(hass, loaded_entry)
    await _push(hass, "SITV")
    telnet = FakeTelnet.instances[-1]
    telnet.set_available(False)
    await _push(hass)
    # Over HTTP the input was spelt its own way; the resync answers anew.
    coordinator.device.state.zone("main").source = "Internet Radio"
    telnet.set_available(True)
    await _push(hass, "SINET")
    await _push(hass, "SITV")
    assert seen == []
    async with coordinator.capabilities.lock:
        await _push(hass, "SICD")
    assert seen == []

