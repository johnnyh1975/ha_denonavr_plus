"""Helpers shared by the media player tests (media_player, media_browser, media_player_linked)."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
)

from .fakes import FakeTelnet


async def _push(hass: HomeAssistant, *lines: str) -> None:
    FakeTelnet.instances[-1].push(*lines)
    # Device updates are debounced by 0.1 s before they reach the coordinator.
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()


def _heos_state(state: str | None) -> dict[str, Any]:
    return {
        "state": state,
        "media_type": "station" if state else None,
        "title": "Announcement" if state else None,
        "artist": None,
        "album": None,
        "image_url": None,
        "position": None,
        "duration": None,
        "position_at": None,
        "repeat": None,
        "shuffle": None,
    }


async def _eventually(condition: Any, timeout: float = 3.0) -> None:
    """Wait until a condition holds (fails the test after `timeout` seconds)."""
    async with asyncio.timeout(timeout):
        while not condition():
            await asyncio.sleep(0.01)


_APPLE_TV = "media_player.apple_tv"


_APPLE_TV_FEATURES = 1 | 2 | 16 | 32 | 4096  # pause, seek, previous, next, play


def _link(
    hass: HomeAssistant, entry: MockConfigEntry, code: str = "DVD", **options: Any
) -> None:
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            "linked_players": {code: {"player": _APPLE_TV, "follow": False, "full_volume": False}},
            **options,
        },
    )


_MASS = "media_player.living_room_music_assistant"
