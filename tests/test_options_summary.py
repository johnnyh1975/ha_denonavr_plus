"""What the options menu says under each entry (options_summary.py)."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus.options_summary import decibels, names

from .fakes import FakeTelnet


async def _menu(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, str]:
    result: Any = await hass.config_entries.options.async_init(entry.entry_id)
    hass.config_entries.options.async_abort(result["flow_id"])
    return dict(result["description_placeholders"])


async def test_the_menu_shows_nothing_set(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    shown = await _menu(hass, loaded_entry)
    for key in ("max_volume", "fade_out", "empty_room", "television", "linked", "activities", "quiet_limit"):
        assert shown[key] == "–", key
    assert shown["sound_rules"] == shown["groups_shown"] == "0"
    # Everything the receiver has is shown until the options leave something out.
    assert shown["sources_shown"] == shown["sources_all"] != "0"
    assert shown["zones_shown"] == shown["zones_all"] == "2"
    assert shown["telnet"] == "✓"


async def test_the_menu_shows_what_is_set(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    hass.states.async_set("media_player.apple_tv", "idle", {"friendly_name": "Apple TV"})
    hass.states.async_set("media_player.tv", "on", {"friendly_name": "Living Room TV"})
    sources = [source.code for source in loaded_entry.runtime_data.device.discovery.visible_sources()]
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={
            **loaded_entry.options,
            "main": {"max_volume": -10.0},
            "turn_off": {
                "main": {"fade_out": 8, "empty_room": ["binary_sensor.room"], "empty_minutes": 20}
            },
            "zones": [],
            "television": "media_player.tv",
            "quiet_zones": ["main"],
            "quiet_max_volume": -32.5,
            "sources": {"main": sources[:2]},
            "linked_players": {sources[0]: {"player": "media_player.apple_tv"}},
            "activities": [{"name": "Film", "zone": "main", "source": sources[0]}],
            "entity_groups": ["audio"],
            "sound_for_atmos": "Dolby Atmos",
        },
    )
    await hass.async_block_till_done()

    shown = await _menu(hass, loaded_entry)

    assert shown["max_volume"] == "−10 dB"
    assert (shown["fade_out"], shown["empty_room"]) == ("8 s", "20 min")
    assert (shown["zones_shown"], shown["zones_all"]) == ("1", "2")
    assert shown["television"] == "Living Room TV"
    assert shown["quiet_limit"] == "−32.5 dB"
    assert shown["sources_shown"] == "2"
    assert shown["linked"] == "Apple TV"
    assert shown["activities"] == "Film"
    assert shown["groups_shown"] == "1"
    assert (shown["sound_rules"], shown["sound_rules_all"]) == ("1", "4")


async def test_the_menu_shows_a_lost_connection(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    FakeTelnet.instances[-1].set_available(False)
    shown = await _menu(hass, loaded_entry)
    assert shown["telnet"] == "✗"
    assert "connection" in shown["hint"]


@pytest.mark.parametrize(
    ("value", "text"), [(None, "–"), (0.0, "0 dB"), (-10.0, "−10 dB"), (2.5, "2.5 dB")]
)
def test_a_volume_of_zero_is_a_volume(value: float | None, text: str) -> None:
    assert decibels(value) == text


def test_long_lists_of_names_are_cut() -> None:
    assert names(["A", "B", "C"]) == "A, B, C"
    assert names(["A", "B", "C", "D", "E"]) == "A, B, C +2"
