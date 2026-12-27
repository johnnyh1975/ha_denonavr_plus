"""Tests for sensor.py."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .common import entity_id, registry_entry
from .fakes import FakeTelnet


async def test_only_the_decoder_starts_enabled(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    assert registry_entry(hass, loaded_entry, "sensor_decoder").disabled_by is None
    # Values that change with every track, and the sound mode the media player
    # already shows, start disabled.
    for key in (
        "sensor_sample_rate",
        "sensor_input_signal",
        "sensor_audio_format",
        "sensor_mode_info",
        "sensor_sound_mode",
    ):
        assert registry_entry(hass, loaded_entry, key).disabled_by is not None, key


async def test_the_sound_mode_sensor_shows_the_mode(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    import asyncio

    from .common import async_enable, entity_id
    from .fakes import FakeTelnet

    await async_enable(hass, loaded_entry, "sensor_sound_mode")
    FakeTelnet.instances[-1].push("MSSTEREO")
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()
    state = hass.states.get(entity_id(hass, loaded_entry, "sensor_sound_mode"))
    assert state is not None and state.state not in ("unknown", "unavailable")


async def test_the_source_sensor_shows_the_name_home_assistant_uses(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    import asyncio

    from custom_components.denonavr_plus import choices

    from .common import async_enable, entity_id
    from .fakes import FakeTelnet

    assert registry_entry(hass, loaded_entry, "sensor_source_main").disabled_by is not None
    hass.config_entries.async_update_entry(
        loaded_entry, options={choices.OPT_SOURCE_NAMES: {"TUNER": "Radio"}}
    )
    await async_enable(hass, loaded_entry, "sensor_source_main")
    FakeTelnet.instances[-1].push("SITUNER")
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()
    state = hass.states.get(entity_id(hass, loaded_entry, "sensor_source_main"))
    assert state is not None and state.state == "Radio"


async def test_signal_sensors_follow_the_receiver(hass: HomeAssistant, receiver_network: Any) -> None:
    """Video and channel sensors appear where the setup interface reports them, and follow an input change."""
    import asyncio
    from unittest.mock import AsyncMock, patch

    from homeassistant.const import CONF_HOST

    from custom_components.denonavr_plus.avr.transport import WebConfigClient
    from custom_components.denonavr_plus.const import CONFIG_MINOR_VERSION, DOMAIN

    from custom_components.denonavr_plus.sensor import DenonAvrSignalSensor

    from .test_avr_signal_info import AUDIO, VIDEO

    answers = {3: VIDEO, 2: AUDIO}

    async def get(section: str, type_id: int, extra: Any = None) -> str | None:
        return answers.get(type_id) if section == "info" else None

    with (
        patch.object(WebConfigClient, "async_get", AsyncMock(side_effect=get)),
        patch("custom_components.denonavr_plus.avr.refresh.SIGNAL_SETTLE", 0.01),
    ):
        entry = MockConfigEntry(
            domain=DOMAIN, data={CONF_HOST: "192.0.2.10"}, minor_version=CONFIG_MINOR_VERSION
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        resolution = entity_id(hass, entry, "sensor_video_input_resolution")
        assert hass.states.get(resolution).state == "3840x2160p 60Hz"
        assert registry_entry(hass, entry, "sensor_audio_active_speakers").disabled_by is not None

        telnet = FakeTelnet.instances[-1]
        # The answer to the resync, then a change of input.
        telnet.push("SIDVD")
        answers[3] = VIDEO.replace("3840x2160p 60Hz", "1920x1080p 50Hz")
        telnet.push("SICD")
        await asyncio.sleep(0.2)
        await hass.async_block_till_done()
        assert hass.states.get(resolution).state == "1920x1080p 50Hz"

        # A new resolution the receiver sends by itself, with no input change:
        # it shows, and the other video fields are read again.
        # (The first line after connecting is taken as what the receiver had.)
        telnet.push("SYSDVIN 1920x1080p 50Hz")
        await asyncio.sleep(0.05)
        answers[3] = VIDEO.replace("3840x2160p 60Hz", "4K:60Hz").replace("12bit", "10bit")
        telnet.push("SYSDVIN 4K:60Hz")
        await asyncio.sleep(0.2)
        await hass.async_block_till_done()
        assert hass.states.get(resolution).state == "4K:60Hz"
        await hass.async_block_till_done()
        # The channel sensors too: the channels as a list and as a layout.
        speakers = DenonAvrSignalSensor(entry.runtime_data, "audio_active_speakers")
        assert speakers.native_value == "FL FR SW TFL"
        assert speakers.extra_state_attributes == {
            "channels": ["FL", "FR", "SW", "TFL"],
            "layout": "2.1.1",
        }
        depth = DenonAvrSignalSensor(entry.runtime_data, "video_input_pixel_depth")
        assert depth.extra_state_attributes is None
        # The pixel depth sensor starts disabled: its value, as the sensor reads it.
        assert entry.runtime_data.data.signal["video_input_pixel_depth"] == "10bit"
        await hass.config_entries.async_unload(entry.entry_id)


async def test_the_activity_follows_the_input_and_the_linked_player(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    import asyncio

    from custom_components.denonavr_plus.linked_players import OPT_LINKED_PLAYERS

    def activity() -> str:
        state = hass.states.get(entity_id(hass, loaded_entry, "sensor_activity_main"))
        assert state is not None
        return state.state

    async def settle() -> None:
        await asyncio.sleep(0.15)
        await hass.async_block_till_done()

    telnet = FakeTelnet.instances[-1]
    assert registry_entry(hass, loaded_entry, "sensor_activity_main").disabled_by is None
    telnet.push("ZMON", "SIGAME")
    await settle()
    assert activity() == "game"
    telnet.push("ZMOFF")
    await settle()
    assert activity() == "off"

    # A player linked to the Blu-ray input while the zone is on it.
    hass.states.async_set("media_player.shield", "idle", {})
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={**loaded_entry.options, OPT_LINKED_PLAYERS: {"BD": {"player": "media_player.shield"}}},
    )
    telnet.push("ZMON", "SIBD")
    await settle()
    assert activity() == "film"
    hass.states.async_set("media_player.shield", "playing", {"media_content_type": "episode"})
    await settle()
    assert activity() == "tv"

    # An announcement on the zone.
    loaded_entry.runtime_data.announcing.add("main")
    loaded_entry.runtime_data.async_update_listeners()
    await settle()
    assert activity() == "announcement"
    loaded_entry.runtime_data.announcing.discard("main")


async def test_zone_2_on_the_main_zones_input_has_its_activity(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    import asyncio

    FakeTelnet.instances[-1].push("PWON", "ZMON", "SITUNER", "Z2ON", "Z2SOURCE")
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()
    state = hass.states.get(entity_id(hass, loaded_entry, "sensor_activity_zone2"))
    assert state is not None and state.state == "radio"


async def test_the_web_control_speaker_sensors(hass: HomeAssistant, web_control: Any) -> None:
    """The AVC-X3900H's connection per speaker position (recorded page)."""
    entry = web_control.entry
    front = hass.states.get(entity_id(hass, entry, "sensor_speaker_connection_2"))
    assert front.state == "speaker_and_preout"
    assert front.attributes["options"] == ["none", "speaker_and_preout", "preout_only"]
    assert entity_id(hass, entry, "sensor_speaker_connection_2").endswith("front_speaker_connection")
    assert hass.states.get(entity_id(hass, entry, "sensor_speaker_connection_5")).state == "none"


async def test_the_subwoofer_mode_and_layout(hass: HomeAssistant, web_control: Any) -> None:
    """As the AVC-X3900H answers SSSPC ? (STD, 2LR); the layout counts in directional mode only."""
    import asyncio
    from unittest.mock import patch

    from .setup_api import TELNET_ANSWERS

    entry = web_control.entry
    with patch.dict(
        TELNET_ANSWERS,
        {"SSSPC ?": ["SSSPCFRO SMA", "SSSPCSWF 2SP", "SSSPCSWM STD", "SSSPCSWL 2LR", "SSSPC END"]},
    ):
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        mode = entity_id(hass, entry, "sensor_subwoofer_directional_mode")
        layout = entity_id(hass, entry, "sensor_subwoofer_layout")
        assert hass.states.get(mode).state == "standard"
        # Standard mode drives every subwoofer alike: 2LR names no layout in use.
        assert hass.states.get(layout).state == "unknown"
        FakeTelnet.instances[-1].push("SSSPCSWM DRC")
        await asyncio.sleep(0.15)
        await hass.async_block_till_done()
        assert hass.states.get(mode).state == "directional"
        assert hass.states.get(layout).state == "left_right"
        FakeTelnet.instances[-1].push("SSSPCSWL 4XX")
        await asyncio.sleep(0.15)
        await hass.async_block_till_done()
        assert hass.states.get(layout).state == "unknown"


async def test_the_connection_sensor_reports_telnet_also_when_it_is_down(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from .common import async_enable

    await async_enable(hass, loaded_entry, "sensor_connection")
    sensor = entity_id(hass, loaded_entry, "sensor_connection")
    state = hass.states.get(sensor)
    assert state.attributes["telnet"] is True
    assert state.attributes["drops_24h"] == 0
    assert state.attributes["generation"] == "2016 on"
    telnet = FakeTelnet.instances[-1]
    telnet.connected = False
    telnet.set_available(False)
    loaded_entry.runtime_data.async_update_listeners()
    await hass.async_block_till_done()
    state = hass.states.get(sensor)
    assert state.state == "unknown"
    assert state.attributes["telnet"] is False


async def test_the_favorites_sensor_lists_heos_favorites_and_quick_selects(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from .common import async_enable

    await async_enable(hass, loaded_entry, "sensor_favorites")
    device = loaded_entry.runtime_data.device
    device.discovery.quick_select_names = {2: "Music", 1: "Film", 3: ""}
    assert device.heos is not None
    device.heos.favorites = ["Radio Bob", "", "Jazz FM"]
    loaded_entry.runtime_data.async_update_listeners()
    await hass.async_block_till_done()
    state = hass.states.get(entity_id(hass, loaded_entry, "sensor_favorites"))
    favorites = ["Radio Bob", "Jazz FM"]
    assert state.attributes["heos_favorites"] == favorites
    # In their order, unnamed ones left out.
    assert state.attributes["quick_selects"] == ["Film", "Music"]
    assert int(state.state) == 4
