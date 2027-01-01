"""What the options menu says under each entry: how things are set now.

The frontend puts these values into the entry's own text, in the user's
language. So they are numbers, names and signs, never words: a word would come
in one language only.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import activities, choices, delay_rules, empty_room, entity_groups, linked_players, quiet, sound_rules
from .volume import OPT_FADE_OUT, fade_seconds, zone_options

#: Nothing is set, or it is not known now.
NONE = "–"
YES = "✓"
NO = "✗"
MAIN_ZONE = choices.MAIN_ZONE
#: More names than this make the line longer than a phone is wide.
_NAMES = 3


def decibels(value: float | None) -> str:
    """A volume as the receiver shows it, with a real minus sign."""

    if value is None:
        return NONE
    number = f"{abs(value):.1f}".removesuffix(".0")
    return f"{'−' if value < 0 else ''}{number} dB"


def names(found: list[str]) -> str:
    if len(found) > _NAMES:
        return f"{', '.join(found[:_NAMES])} +{len(found) - _NAMES}"
    return ", ".join(found) or NONE


def _state_name(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    return str(state.name) if state is not None else entity_id


def summary(
    hass: HomeAssistant,
    options: dict[str, Any],
    device: Any | None,
    zones: list[str],
    sound_modes: list[str],
    hidden: dict[str, int],
    backups: list[dict[str, Any]],
) -> dict[str, str]:
    """The values of every entry's text; also of those not offered now."""

    discovery = getattr(device, "discovery", None)
    fade = fade_seconds(options, MAIN_ZONE, OPT_FADE_OUT)
    sensors, minutes = empty_room.room_settings(options, MAIN_ZONE)
    quiet_mode = quiet.settings(options)
    television = options.get(choices.OPT_TELEVISION)
    every_zone = [zone.id for zone in discovery.zones] if discovery is not None else zones
    groups = options.get(entity_groups.OPT_ENTITY_GROUPS, [])
    offered = [group for group in entity_groups.GROUPS if hidden.get(group) or group in groups]
    chosen_modes = options.get(choices.OPT_SOUND_MODES) or sound_modes
    links = linked_players.links(options).values()
    return {
        "max_volume": decibels(zone_options(options, MAIN_ZONE).max_db),
        "fade_out": f"{fade:.0f} s" if fade else NONE,
        "empty_room": f"{minutes} min" if sensors else NONE,
        "zones_shown": str(sum(choices.zone_enabled(options, zone) for zone in every_zone)),
        "zones_all": str(len(every_zone)),
        "television": _state_name(hass, television) if television else NONE,
        # Without a zone, quiet mode is not set up and its limit holds nowhere.
        "quiet_limit": decibels(quiet_mode.max_db if quiet_mode.zones else None),
        "sources_shown": (
            str(len(choices.source_codes(discovery, options, MAIN_ZONE)))
            if discovery is not None
            else NONE
        ),
        "sources_all": str(len(discovery.visible_sources())) if discovery is not None else NONE,
        "sound_modes_shown": str(sum(mode in chosen_modes for mode in sound_modes)),
        "sound_modes_all": str(len(sound_modes)),
        "sound_rules": str(len(sound_rules.rules(options))),
        "sound_rules_all": str(len(sound_rules.KINDS)),
        "delay_rules": str(len(delay_rules.rules(options))),
        "delay_rules_all": str(len(delay_rules.KINDS)),
        "linked": names(list(dict.fromkeys(_state_name(hass, link.entity_id) for link in links))),
        "activities": names([item.name for item in activities.activities(options)]),
        "groups_shown": str(sum(group in groups for group in offered)),
        "groups_all": str(len(offered)),
        "backups": str(len(backups)),
        "telnet": YES if device is not None and device.telnet_connected else NO,
        "heos": _heos(device),
    }


def _heos(device: Any | None) -> str:
    # Off in the options, or a receiver from before HEOS.
    if device is None or not device.heos_enabled or device.telnet_media:
        return NONE
    return YES if device.heos_connected else NO
