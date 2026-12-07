"""Events when the input, the sound mode or the signal format changes.

Each change fires ``denonavr_plus_changed`` on the event bus with the device
of the zone, so automations can start from it, in the UI through the device
triggers in device_trigger.py: *Input changed*, *Sound mode changed*, *Audio
format changed* and *Video format changed*, each optionally only for a value
that contains a text ("Atmos", "HDR"), or for one input by its code or name.

Watching starts once the start has settled (the receiver has reported what it
has), so what a zone had then is no change: only a value seen before and
different now fires. While telnet is down nothing is compared; after it is
back, values settle for RECONNECT_QUIET seconds without events. Neither an
announcement (its input switch, and on the main zone the sound mode and
format it brings, and their return) nor the receiver test fires one.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import DenonAvrCoordinator

EVENT_CHANGED = f"{DOMAIN}_changed"

INPUT = "input"
SOUND_MODE = "sound_mode"
AUDIO_FORMAT = "audio_format"
VIDEO_FORMAT = "video_format"
#: A value the receiver has not reported yet: from or to it is no change.
UNKNOWN = "\x00unknown"

#: Seconds after telnet comes back in which values settle without events.
RECONNECT_QUIET = 10.0

#: What changes, in the order the device triggers list them.
KINDS = (INPUT, SOUND_MODE, AUDIO_FORMAT, VIDEO_FORMAT)
#: The kinds of the main zone only: the receiver has one decoder, one
#: sound mode and one video path.
MAIN_ONLY = frozenset({SOUND_MODE, AUDIO_FORMAT, VIDEO_FORMAT})


#: How receivers write "no HDR".
_NO_HDR = frozenset({"", "---", "SDR", "NONE", "NON", "OFF", "NO"})


def hdr_value(text: str | None) -> str | None:
    """The HDR format, or None where the receiver says there is none."""

    value = (text or "").strip()
    return None if value.upper() in _NO_HDR else value


def _text(value: object) -> str | None:
    text = str(value).strip() if value is not None else ""
    return text or None


def video_format(signal: dict[str, str | None]) -> str | None:
    """The input's resolution with its HDR, as one value ("3840x2160p 60Hz HDR10")."""

    return _video(signal)


def _video(signal: dict[str, str | None]) -> str | None:
    """The input's resolution with its HDR, as one value ("3840x2160p 60Hz HDR10")."""

    resolution = _text(signal.get("video_input_resolution"))
    hdr = hdr_value(signal.get("video_input_hdr"))
    if resolution is None:
        return None
    return f"{resolution} {hdr}" if hdr else resolution


class ChangeWatch:
    """Remembers the last values and fires an event for each change."""

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        self._coordinator = coordinator
        self._last: dict[tuple[str, str], str | None] = {}
        # After telnet comes back, values settle without events until then
        # (the receiver answers the resync; HTTP spelled the input its way).
        self._quiet_until: float | None = None
        self._seen = False
        self._seen_keys: set[tuple[str, str]] = set()

    def _current(self) -> dict[tuple[str, str], str | None]:
        """The values now; UNKNOWN where the receiver has not said yet.

        An input or sound mode is never "none"; a format is none without a
        signal, once the receiver has reported one.
        """

        device = self._coordinator.device
        state = device.state
        values: dict[tuple[str, str], str | None] = {}
        for zone in device.discovery.zones:
            values[(zone.id, INPUT)] = _text(state.zone(zone.id).source) or UNKNOWN
        values[("main", SOUND_MODE)] = _text(state.values.get("sound_mode")) or UNKNOWN
        values[("main", AUDIO_FORMAT)] = (
            _text(state.readonly.get("decoder")) if "decoder" in state.readonly else UNKNOWN
        )
        values[("main", VIDEO_FORMAT)] = _video(state.signal) if state.signal else UNKNOWN
        return values

    def _quiet(self, zone_id: str) -> bool:
        """Changes that are no one's: an announcement on the zone (or, for the
        receiver's sound and signal, on the main zone) and the receiver test."""

        coordinator = self._coordinator
        if coordinator.capabilities.lock.locked():
            return True
        if self._quiet_until is not None and time.monotonic() < self._quiet_until:
            return True
        return zone_id in coordinator.announcing

    @callback
    def check(self) -> None:
        """Fire an event for each value that changed since the last update."""

        coordinator = self._coordinator
        if not coordinator.start_settled.is_set():
            return
        if not coordinator.device.telnet_connected:
            # Compared afresh once telnet is back and the resync has settled.
            self._last.clear()
            self._quiet_until = None
            return
        if not self._last and self._quiet_until is None and self._seen:
            self._quiet_until = time.monotonic() + RECONNECT_QUIET
        current = self._current()
        for key, value in current.items():
            before = self._last.get(key, value)
            self._last[key] = value
            if key not in self._seen_keys:
                self._seen_keys.add(key)
                continue
            if value == before or UNKNOWN in (value, before) or self._quiet(key[0]):
                continue
            self._fire(key[0], key[1], before, value)
        self._seen = True

    def _fire(self, zone_id: str, kind: str, before: str | None, after: str | None) -> None:
        device_id = zone_device_id(self._coordinator, zone_id)
        if device_id is None:
            return
        data: dict[str, Any] = {
            "device_id": device_id,
            "zone": zone_id,
            "kind": kind,
            "from": before,
            "to": after,
        }
        if kind == INPUT:
            data["to_name"] = self._coordinator.device.discovery.source_name(after) if after else None
        self._coordinator.hass.bus.async_fire(EVENT_CHANGED, data)


def zone_device_id(coordinator: DenonAvrCoordinator, zone_id: str) -> str | None:
    """The device of a zone: the receiver for the main zone, its own for the others."""

    entry = coordinator.config_entry
    if entry is None:
        return None
    identifier = coordinator.device.identifier
    key = identifier if zone_id == "main" else f"{identifier}_{zone_id}"
    device = dr.async_get(coordinator.hass).async_get_device_by_identifier(
        (DOMAIN, key), entry.entry_id
    )
    return device.id if device else None


def matches(wanted: str | None, data: dict[str, Any]) -> bool:
    """Whether a change is to the wanted value (any case).

    An input is the one with that code or name ("TV" is not "Apple TV"); a
    sound mode or format contains the text ("atmos" in "DOLBY ATMOS").
    """

    if not wanted:
        return True
    needle = wanted.strip().casefold()
    fields = [str(data.get(name) or "").casefold() for name in ("to", "to_name")]
    if data.get("kind") == INPUT:
        return needle in fields
    return any(needle in field for field in fields)
