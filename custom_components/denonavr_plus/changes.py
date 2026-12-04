"""Events when the input, the sound mode or the signal format changes.

Each change fires ``denonavr_plus_changed`` on the event bus with the device
of the zone, so automations can start from it, in the UI through the device
triggers in device_trigger.py: *Input changed*, *Sound mode changed*, *Audio
format changed* and *Video format changed*, each optionally only for a value
that contains a text ("Atmos", "HDR").

Watching starts once the start has settled (the receiver has reported what it
has), so what a zone had then is no change: only a value seen before and
different now fires; while telnet is down nothing is compared. An announcement's input switch and its
return do not fire either (coordinator.announcing).
"""

from __future__ import annotations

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
#: What changes, in the order the device triggers list them.
KINDS = (INPUT, SOUND_MODE, AUDIO_FORMAT, VIDEO_FORMAT)
#: The kinds of the main zone only: the receiver has one decoder, one
#: sound mode and one video path.
MAIN_ONLY = frozenset({SOUND_MODE, AUDIO_FORMAT, VIDEO_FORMAT})


def _text(value: object) -> str | None:
    text = str(value).strip() if value is not None else ""
    return text or None


def _video(signal: dict[str, str | None]) -> str | None:
    """The input's resolution with its HDR, as one value ("3840x2160p 60Hz HDR10")."""

    resolution = _text(signal.get("video_input_resolution"))
    hdr = _text(signal.get("video_input_hdr"))
    if resolution is None:
        return None
    return f"{resolution} {hdr}" if hdr and hdr.upper() not in ("SDR", "NONE") else resolution


class ChangeWatch:
    """Remembers the last values and fires an event for each change."""

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        self._coordinator = coordinator
        self._last: dict[tuple[str, str], str | None] = {}

    def _current(self) -> dict[tuple[str, str], str | None]:
        device = self._coordinator.device
        state = device.state
        values: dict[tuple[str, str], str | None] = {}
        for zone in device.discovery.zones:
            values[(zone.id, INPUT)] = _text(state.zone(zone.id).source)
        values[("main", SOUND_MODE)] = _text(state.values.get("sound_mode"))
        values[("main", AUDIO_FORMAT)] = _text(state.readonly.get("decoder"))
        values[("main", VIDEO_FORMAT)] = _video(state.signal)
        return values

    @callback
    def check(self) -> None:
        """Fire an event for each value that changed since the last update."""

        if (
            not self._coordinator.start_settled.is_set()
            or not self._coordinator.device.telnet_connected
        ):
            return
        current = self._current()
        for key, value in current.items():
            if key not in self._last:
                self._last[key] = value
                continue
            before = self._last[key]
            if value == before:
                continue
            self._last[key] = value
            zone_id, kind = key
            if kind == INPUT and zone_id in self._coordinator.announcing:
                continue
            self._fire(zone_id, kind, before, value)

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
    """Whether a change is to a value containing the wanted text (any case)."""

    if not wanted:
        return True
    needle = wanted.casefold()
    return any(
        needle in str(data.get(field) or "").casefold() for field in ("to", "to_name")
    )

