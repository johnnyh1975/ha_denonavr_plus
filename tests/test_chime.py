"""Tests for chime.py: a short chime before an announcement."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import chime

from .common import entity_id
from .fakes import FakeHeos
from .test_media_player import _heos_state, _push


def test_the_chime_is_ours_or_the_users(hass: HomeAssistant) -> None:
    assert chime.url(hass, {}) is None
    assert chime.url(hass, {"main": {chime.OPT_ANNOUNCE_CHIME: False}}) is None
    own = {"main": {chime.OPT_ANNOUNCE_CHIME: True, chime.OPT_CHIME_URL: " http://example.com/ding.mp3 "}}
    assert chime.url(hass, own) == "http://example.com/ding.mp3"
    hass.config.internal_url = "http://homeassistant.local:8123"
    ours = chime.url(hass, {"main": {chime.OPT_ANNOUNCE_CHIME: True}})
    assert ours == "http://homeassistant.local:8123" + chime.CHIME_PATH + chime.CHIME_QUERY
    assert chime.CHIME_FILE.is_file()


def test_without_a_url_for_the_receiver_there_is_no_chime(hass: HomeAssistant) -> None:
    from homeassistant.helpers.network import NoURLAvailableError

    with patch.object(chime, "get_url", side_effect=NoURLAvailableError):
        assert chime.url(hass, {"main": {chime.OPT_ANNOUNCE_CHIME: True}}) is None


async def test_the_announcement_plays_after_the_chime(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    hass.config.internal_url = "http://homeassistant.local:8123"
    hass.config_entries.async_update_entry(
        loaded_entry, options={"main": {chime.OPT_ANNOUNCE_CHIME: True}}
    )
    await hass.async_block_till_done()
    await _push(hass, "PWON", "ZMON", "SITV", "MV50")
    heos = FakeHeos.instances[-1]
    main = entity_id(hass, loaded_entry, "media_player_main")
    with patch.object(chime, "CHIME_POLL", 0.01):
        task = hass.async_create_task(
            hass.services.async_call(
                "media_player",
                "play_media",
                {
                    "entity_id": main,
                    "media_content_type": "music",
                    "media_content_id": "http://example.com/tts.mp3",
                    "announce": True,
                },
                blocking=True,
            )
        )
        await asyncio.sleep(0.1)
        # Unsigned: the path needs no sign-in, and a short URL suits the receiver.
        kind, played = heos.calls[-1]
        assert kind == "url"
        assert played == "http://homeassistant.local:8123" + chime.CHIME_PATH + chime.CHIME_QUERY
        heos.on_update(_heos_state("play"))
        await asyncio.sleep(0.05)
        heos.on_update(_heos_state("stop"))
        await task
    assert heos.calls[-1] == ("url", "http://example.com/tts.mp3")


async def test_a_chime_that_cannot_play_holds_nothing_up(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """An own chime the receiver refuses: the announcement plays anyway."""
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={"main": {chime.OPT_ANNOUNCE_CHIME: True, chime.OPT_CHIME_URL: "http://example.com/bell\x01.mp3"}},
    )
    await hass.async_block_till_done()
    await _push(hass, "PWON", "ZMON", "SITV", "MV50")
    heos = FakeHeos.instances[-1]
    main = entity_id(hass, loaded_entry, "media_player_main")
    await hass.services.async_call(
        "media_player",
        "play_media",
        {
            "entity_id": main,
            "media_content_type": "music",
            "media_content_id": "http://example.com/tts.mp3",
            "announce": True,
        },
        blocking=True,
    )
    assert ("url", "http://example.com/tts.mp3") in heos.calls


async def test_with_music_playing_the_chime_is_not_cut_off(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """The stop between the music and the chime is not the chime's end."""
    hass.config.internal_url = "http://homeassistant.local:8123"
    hass.config_entries.async_update_entry(
        loaded_entry, options={"main": {chime.OPT_ANNOUNCE_CHIME: True}}
    )
    await hass.async_block_till_done()
    await _push(hass, "PWON", "ZMON", "SINET", "MV50")
    heos = FakeHeos.instances[-1]
    heos.on_update(_heos_state("play"))
    await hass.async_block_till_done()
    main = entity_id(hass, loaded_entry, "media_player_main")
    with patch.object(chime, "CHIME_POLL", 0.01):
        task = hass.async_create_task(
            hass.services.async_call(
                "media_player",
                "play_media",
                {
                    "entity_id": main,
                    "media_content_type": "music",
                    "media_content_id": "http://example.com/tts.mp3",
                    "announce": True,
                },
                blocking=True,
            )
        )
        await asyncio.sleep(0.1)
        assert heos.calls[-1][1].startswith("http://homeassistant.local:8123" + chime.CHIME_PATH)
        # The music stops, the chime starts.
        heos.on_update(_heos_state("stop"))
        await asyncio.sleep(0.05)
        assert heos.calls[-1][1].startswith("http://homeassistant.local:8123" + chime.CHIME_PATH)
        heos.on_update(_heos_state("play"))
        await asyncio.sleep(0.05)
        heos.on_update(_heos_state("stop"))
        await task
    assert heos.calls[-1] == ("url", "http://example.com/tts.mp3")


async def test_a_chime_without_a_clear_end_does_not_hold_the_announcement(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    with (
        patch.object(chime, "CHIME_POLL", 0.01),
        patch.object(chime, "CHIME_START_WAIT", 0.05),
    ):
        await chime.async_wait_played(loaded_entry.runtime_data, False)


async def test_the_chime_is_served_once(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    await chime.async_register(hass)
    assert hass.data["denonavr_plus_chime_registered"] is True
