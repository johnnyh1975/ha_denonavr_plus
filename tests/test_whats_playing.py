"""Tests for whats_playing.py: what a zone plays, in plain words."""

from __future__ import annotations

from types import SimpleNamespace

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import whats_playing
from custom_components.denonavr_plus.no_sound import async_texts

ENTITY = "media_player.test_zone"


def _player(entry: MockConfigEntry, zone_id: str = "main") -> SimpleNamespace:
    return SimpleNamespace(entity_id=ENTITY, zone_id=zone_id, coordinator=entry.runtime_data)


async def test_a_zone_that_is_off_says_so(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    texts = await async_texts(hass)
    hass.states.async_set(ENTITY, "off", {"friendly_name": "Living room"})
    speech, parts = whats_playing.describe(hass, _player(loaded_entry), texts)  # type: ignore[arg-type]
    assert speech == "Living room is off."
    assert parts == {"zone": "Living room", "on": False}


async def test_title_and_artist_come_with_the_input(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    texts = await async_texts(hass)
    hass.states.async_set(
        ENTITY,
        "playing",
        {"friendly_name": "Kitchen", "source": "Network", "media_title": "So What", "media_artist": "Miles Davis"},
    )
    speech, parts = whats_playing.describe(hass, _player(loaded_entry, "zone2"), texts)  # type: ignore[arg-type]
    # Zone 2 has no sound mode or formats of its own.
    assert speech == "Kitchen plays Network. Now: So What by Miles Davis."
    assert parts["artist"] == "Miles Davis"
    hass.states.async_set(ENTITY, "playing", {"friendly_name": "Kitchen", "media_title": "News"})
    speech, _ = whats_playing.describe(hass, _player(loaded_entry, "zone2"), texts)  # type: ignore[arg-type]
    assert speech == "Now: News."


async def test_a_zone_on_with_nothing_known_is_said_to_be_on(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    texts = await async_texts(hass)
    hass.states.async_set(ENTITY, "on", {"friendly_name": "Kitchen"})
    speech, _ = whats_playing.describe(hass, _player(loaded_entry, "zone2"), texts)  # type: ignore[arg-type]
    assert speech == "Kitchen is on."


async def test_the_answer_in_another_language(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    texts = await async_texts(hass, "de")
    hass.states.async_set(ENTITY, "on", {"friendly_name": "Wohnen", "source": "TV Audio"})
    speech, _ = whats_playing.describe(hass, _player(loaded_entry, "zone2"), texts)  # type: ignore[arg-type]
    assert speech == "Wohnen spielt TV Audio."


async def test_a_text_with_a_wrong_placeholder_is_said_as_it_is(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    hass.states.async_set(ENTITY, "off", {"friendly_name": "Kitchen"})
    speech, _ = whats_playing.describe(hass, _player(loaded_entry), {"intent_playing_off": "{room} is off."})  # type: ignore[arg-type]
    assert speech == "{room} is off."


async def test_the_main_zone_without_signal_or_sound_mode(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    texts = await async_texts(hass)
    hass.states.async_set(ENTITY, "on", {"friendly_name": "Living room", "source": "CD"})
    loaded_entry.runtime_data.data.signal.clear()
    loaded_entry.runtime_data.data.readonly.pop("decoder", None)
    speech, parts = whats_playing.describe(hass, _player(loaded_entry), texts)  # type: ignore[arg-type]
    assert speech == "Living room plays CD."
    assert set(parts) == {"zone", "on", "source"}
