"""Tests for media_player_linked.py: the player linked to an input."""

from __future__ import annotations

import asyncio

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, ServiceCall
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from .common import entity_id
from .common_media import _APPLE_TV, _APPLE_TV_FEATURES, _eventually, _link, _push
from .fakes import FakeTelnet


async def test_a_linked_player_shows_on_the_zone_that_plays_its_input(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _push(hass, "PWON", "ZMON", "SIDVD")
    main = entity_id(hass, loaded_entry, "media_player_main")
    hass.states.async_set(
        _APPLE_TV,
        "playing",
        {
            "media_title": "Severance",
            "media_artist": "Apple TV+",
            "media_series_title": "Severance",
            "media_duration": 3000,
            "media_position": 120,
            "app_name": "TV",
            "entity_picture": "/api/media_player_proxy/media_player.apple_tv?token=x",
            "supported_features": _APPLE_TV_FEATURES,
        },
    )
    _link(hass, loaded_entry)
    await hass.async_block_till_done()
    state = hass.states.get(main)
    assert state.state == "playing"
    assert state.attributes["media_title"] == "Severance"
    assert state.attributes["media_artist"] == "Apple TV+"
    assert state.attributes["media_series_title"] == "Severance"
    assert state.attributes["media_duration"] == 3000
    assert state.attributes["app_name"] == "TV"
    assert state.attributes["entity_picture"].startswith("/api/media_player_proxy/media_player.apple_tv")
    assert state.attributes["linked_player"] == _APPLE_TV
    # The player's transport, the receiver's power, volume and source.
    features = state.attributes["supported_features"]
    assert features & 2 and features & 4096 and features & 4  # seek, play, volume set
    assert not features & 1 << 15  # no shuffle: the player has none

    # A change on the player shows at once.
    hass.states.async_set(_APPLE_TV, "paused", {**hass.states.get(_APPLE_TV).attributes})
    await hass.async_block_till_done()
    assert hass.states.get(main).state == "paused"

    # Idle: the input shows again, as without a player.
    hass.states.async_set(_APPLE_TV, "idle", {"supported_features": _APPLE_TV_FEATURES})
    await hass.async_block_till_done()
    state = hass.states.get(main)
    assert state.state == "idle"
    assert state.attributes["media_title"] == "DVD"

    # Another input: the receiver's own information.
    await _push(hass, "SICD")
    state = hass.states.get(main)
    assert state.state == "on"
    assert "linked_player" not in state.attributes


async def test_an_unreachable_linked_player_leaves_the_zone_on(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _push(hass, "PWON", "ZMON", "SIDVD")
    main = entity_id(hass, loaded_entry, "media_player_main")
    hass.states.async_set(_APPLE_TV, STATE_UNAVAILABLE)
    _link(hass, loaded_entry)
    await hass.async_block_till_done()
    state = hass.states.get(main)
    assert state.state == "on"
    assert state.attributes["linked_player"] == _APPLE_TV


async def test_transport_goes_to_the_linked_player(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.components.media_player import DATA_COMPONENT, RepeatMode
    from pytest_homeassistant_custom_component.common import async_mock_service

    await _push(hass, "PWON", "ZMON", "SIDVD")
    main = entity_id(hass, loaded_entry, "media_player_main")
    hass.states.async_set(_APPLE_TV, "playing", {"supported_features": _APPLE_TV_FEATURES})
    _link(hass, loaded_entry)
    await hass.async_block_till_done()
    player = hass.data[DATA_COMPONENT].get_entity(main)
    assert player is not None
    calls = {
        service: async_mock_service(hass, "media_player", service)
        for service in (
            "media_play", "media_pause", "media_stop", "media_next_track",
            "media_previous_track", "media_seek", "shuffle_set", "repeat_set",
        )
    }
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    await player.async_media_play()
    await player.async_media_pause()
    await player.async_media_stop()
    await player.async_media_next_track()
    await player.async_media_previous_track()
    await player.async_media_seek(42)
    await player.async_set_shuffle(True)
    await player.async_set_repeat(RepeatMode.ALL)
    for service, received in calls.items():
        assert [call.data["entity_id"] for call in received] == [_APPLE_TV], service
    assert calls["media_seek"][0].data["seek_position"] == 42
    assert calls["repeat_set"][0].data["repeat"] == RepeatMode.ALL
    # Nothing went to the receiver.
    assert telnet.sent == []


async def test_zone2_shows_the_linked_player_of_its_input(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _push(hass, "PWON", "Z2ON", "Z2DVD")
    zone2 = entity_id(hass, loaded_entry, "media_player_zone2")
    hass.states.async_set(_APPLE_TV, "playing", {"media_title": "Severance"})
    _link(hass, loaded_entry)
    await hass.async_block_till_done()
    assert hass.states.get(zone2).attributes["media_title"] == "Severance"


async def test_a_linked_player_decides_over_the_signal(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    main = entity_id(hass, loaded_entry, "media_player_main")
    await _push(hass, "PWON", "ZMON", "SIDVD", "SSINFAISFSV48K")
    hass.states.async_set(_APPLE_TV, "paused", {"media_title": "Severance"})
    # A paused streamer often keeps its signal.
    _link(hass, loaded_entry, signal_state=True)
    await hass.async_block_till_done()
    assert hass.states.get(main).state == "paused"


async def test_network_details_stay_off_an_input_with_a_linked_player(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """A paused network session lends the linked input no title or cover."""
    from custom_components.denonavr_plus.avr.models import NowPlaying

    await _push(hass, "PWON", "ZMON", "SIDVD")
    main = entity_id(hass, loaded_entry, "media_player_main")
    loaded_entry.runtime_data.data.now_playing = NowPlaying(
        state="pause", title="Old song", image_url="http://192.0.2.1/cover.jpg"
    )
    # The linked player plays, but has no title or picture.
    hass.states.async_set(_APPLE_TV, "playing", {"supported_features": _APPLE_TV_FEATURES})
    _link(hass, loaded_entry)
    await hass.async_block_till_done()
    state = hass.states.get(main)
    assert state.state == "playing"
    assert state.attributes["media_title"] == "DVD"
    from homeassistant.components.media_player import DATA_COMPONENT

    player = hass.data[DATA_COMPONENT].get_entity(main)
    assert player is not None and player.media_image_url is None


async def test_turning_a_zone_off_pauses_its_linked_player(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Else the Apple TV or Music Assistant's queue plays on to a receiver that is off."""
    _link(hass, loaded_entry)
    await hass.async_block_till_done()
    hass.states.async_set(_APPLE_TV, "playing", {"supported_features": _APPLE_TV_FEATURES})
    await _push(hass, "PWON", "ZMON", "SIDVD", "Z2OFF")
    main = entity_id(hass, loaded_entry, "media_player_main")
    zone2 = entity_id(hass, loaded_entry, "media_player_zone2")
    paused = async_mock_service(hass, "media_player", "media_pause")
    await hass.services.async_call("media_player", "turn_off", {"entity_id": main}, blocking=True)
    await hass.async_block_till_done()
    assert [call.data["entity_id"] for call in paused] == [_APPLE_TV]

    # Zone 2 still plays the input: it keeps playing.
    await _push(hass, "ZMON", "SIDVD", "Z2ON", "Z2DVD")
    await hass.services.async_call("media_player", "turn_off", {"entity_id": zone2}, blocking=True)
    assert len(paused) == 1

    # Not with the option off, nor for a player that does not play.
    await _push(hass, "Z2OFF", "ZMON")
    hass.config_entries.async_update_entry(
        loaded_entry, options={**loaded_entry.options, "pause_on_off": False}
    )
    await hass.async_block_till_done()
    await hass.services.async_call("media_player", "turn_off", {"entity_id": main}, blocking=True)
    assert len(paused) == 1
    hass.config_entries.async_update_entry(
        loaded_entry, options={**loaded_entry.options, "pause_on_off": True}
    )
    await hass.async_block_till_done()
    hass.states.async_set(_APPLE_TV, "idle", {"supported_features": _APPLE_TV_FEATURES})
    await _push(hass, "ZMON")
    await hass.services.async_call("media_player", "turn_off", {"entity_id": main}, blocking=True)
    assert len(paused) == 1


async def test_a_linked_player_that_refuses_or_hangs_does_not_hold_up_turn_off(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _link(hass, loaded_entry)
    await hass.async_block_till_done()
    hass.states.async_set(_APPLE_TV, "playing", {"supported_features": _APPLE_TV_FEATURES})
    await _push(hass, "PWON", "ZMON", "SIDVD")
    release = asyncio.Event()
    calls: list[str] = []

    async def refuse(call: ServiceCall) -> None:
        calls.append("pause")
        if len(calls) == 1:
            raise OSError("player asleep")
        await release.wait()

    hass.services.async_register("media_player", "media_pause", refuse)
    main = entity_id(hass, loaded_entry, "media_player_main")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    # A player that fails with any error.
    await hass.services.async_call("media_player", "turn_off", {"entity_id": main}, blocking=True)
    assert "ZMOFF" in telnet.sent
    # A player that hangs: the turn off does not wait for it.
    await _push(hass, "ZMON")
    async with asyncio.timeout(2):
        await hass.services.async_call(
            "media_player", "turn_off", {"entity_id": main}, blocking=True
        )
    await _eventually(lambda: len(calls) == 2)
    release.set()
    await hass.async_block_till_done()


async def test_standby_of_the_whole_receiver_pauses_every_zones_player(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Main zone off = standby: Zone 2's player on another input goes quiet too."""
    from custom_components.denonavr_plus import choices

    streamer = "media_player.streamer"
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={
            **loaded_entry.options,
            choices.OPT_MAIN_OFF_STANDBY: True,
            "linked_players": {
                "DVD": {"player": _APPLE_TV, "follow": False, "full_volume": False},
                "CD": {"player": streamer, "follow": False, "full_volume": False},
            },
        },
    )
    await hass.async_block_till_done()
    hass.states.async_set(_APPLE_TV, "playing", {"supported_features": _APPLE_TV_FEATURES})
    hass.states.async_set(streamer, "playing", {"supported_features": _APPLE_TV_FEATURES})
    await _push(hass, "PWON", "ZMON", "SIDVD", "Z2ON", "Z2CD")
    paused = async_mock_service(hass, "media_player", "media_pause")
    main = entity_id(hass, loaded_entry, "media_player_main")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    await hass.services.async_call("media_player", "turn_off", {"entity_id": main}, blocking=True)
    await hass.async_block_till_done()
    assert "PWSTANDBY" in telnet.sent
    assert sorted(call.data["entity_id"] for call in paused) == sorted([_APPLE_TV, streamer])
