"""Each input gets back the volume it was last played at (194).

With *Remember the volume per input* on for a zone (Configure → Volume),
the volume the zone plays an input at is remembered; when the zone, being
on, switches to another input, that input's volume comes back, as many TVs
do it. The turntable is not too quiet after the TV, the TV not too loud
after the console.

The volume comes back RESTORE_DELAY after the switch, and only if nothing
set the volume in between: a script or an activity that sets its own volume
right after the input wins. An input chosen while the zone turns on (the
turn-on volume applies there), an announcement, Zone 2 following the main
zone (SOURCE) and an activity with its own volume (coordinator.volume_held)
change nothing. A volume that holds only for a while is not remembered: a
duck, and quiet mode's limit or a running activity's highest volume when
the zone is at it (below it the volume is the listener's own). The volumes
are kept in the entry's store and survive restarts; the zone's volume limit
applies.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from . import volume as _volume
from .avr.errors import CommandNotSent

if TYPE_CHECKING:
    from .coordinator import DenonAvrConfigEntry

_LOGGER = logging.getLogger(__name__)

#: The marker that keeps the volumes: zone -> reported input -> raw volume.
MARKER = "input_volumes"
#: Seconds after an input switch before its volume comes back; a volume set
#: in this time wins.
RESTORE_DELAY = 1.5
#: Seconds after a zone turned on in which an input switch is part of
#: turning on (the media player's turn-on wait and settle, and a margin).
TURN_ON_GRACE = 20.0
#: The input a zone reports when it follows the main zone.
FOLLOW_MAIN = "SOURCE"


class InputVolume:
    """Remembers each zone's volume per input and brings it back."""

    def __init__(self, hass: HomeAssistant, entry: DenonAvrConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        # Each zone's input and power at the last update, to see a switch.
        self._last: dict[str, tuple[bool, str | None]] = {}
        # When each zone was last seen turning on (monotonic).
        self._on_since: dict[str, float] = {}
        # A restore on its way per zone: what cancels it.
        self._pending: dict[str, CALLBACK_TYPE] = {}

    @callback
    def async_start(self) -> Callable[[], None]:
        """Start watching; returns what stops it again."""

        self._last = self._now()
        unsub = self._entry.runtime_data.async_add_listener(self._updated)

        def stop() -> None:
            unsub()
            for cancel in self._pending.values():
                cancel()
            self._pending.clear()

        return stop

    def _now(self) -> dict[str, tuple[bool, str | None]]:
        data = self._entry.runtime_data.data
        return {zone_id: (bool(zone.power), zone.source) for zone_id, zone in data.zones.items()}

    def _stored(self) -> dict[str, dict[str, float]]:
        stored = self._entry.runtime_data.markers.get(MARKER)
        if not isinstance(stored, dict):
            return {}
        return {
            str(zone): {str(code): float(raw) for code, raw in volumes.items()}
            for zone, volumes in stored.items()
            if isinstance(volumes, dict)
        }

    def _temporary(self, zone_id: str, volume: float) -> bool:
        """The volume holds only for a while: ducked, fading or rising, or at the limit of quiet mode or an activity.

        Below such a limit it is the listener's own and is remembered.
        """

        coordinator = self._entry.runtime_data
        if zone_id in coordinator.ducked or zone_id in coordinator.moving:
            return True
        quiet = coordinator.quiet
        limited = zone_id in coordinator.activity_limits or (
            quiet is not None and quiet.active and zone_id in quiet.zones
        )
        options = dict(self._entry.options)
        return limited and volume >= _volume.ceiling_raw(coordinator.device, zone_id, options)

    @callback
    def _updated(self) -> None:
        coordinator = self._entry.runtime_data
        options = dict(self._entry.options)
        if coordinator.announcing:
            # Its input and volume are the announcement's, for a moment only:
            # what came before it is what the zone comes back to.
            return
        now = self._now()
        last, self._last = self._last, now
        stored = self._stored()
        changed = False
        for zone_id, (power, source) in now.items():
            was_on, before = last.get(zone_id, (False, None))
            if power and not was_on:
                self._on_since[zone_id] = time.monotonic()
            if (
                not _volume.zone_options(options, zone_id).per_input
                or not power
                or source is None
                or source == FOLLOW_MAIN
            ):
                self._cancel(zone_id)
                continue
            volume = coordinator.data.zone(zone_id).volume_raw
            if was_on and before is not None and before != source:
                self._cancel(zone_id)
                if self._schedule(zone_id, source, stored.get(zone_id, {}).get(source), volume):
                    continue
            if zone_id in self._pending or volume is None or self._temporary(zone_id, volume):
                # Not this input's lasting volume (yet): the restore decides it.
                continue
            if stored.get(zone_id, {}).get(source) != volume:
                stored.setdefault(zone_id, {})[source] = volume
                changed = True
        if changed:
            coordinator.markers.set(MARKER, stored)

    def _cancel(self, zone_id: str) -> None:
        if (cancel := self._pending.pop(zone_id, None)) is not None:
            cancel()

    def _schedule(
        self, zone_id: str, source: str, remembered: float | None, volume: float | None
    ) -> bool:
        """The input's volume back after RESTORE_DELAY; whether one is on its way."""

        coordinator = self._entry.runtime_data
        now = time.monotonic()
        if (
            remembered is None
            or volume is None
            or coordinator.volume_held.get(zone_id, 0.0) > now
            or now - self._on_since.get(zone_id, -math.inf) < TURN_ON_GRACE
        ):
            return False

        @callback
        def due(_now: Any) -> None:
            self._pending.pop(zone_id, None)
            zone = coordinator.data.zone(zone_id)
            if not zone.power or zone.source != source or coordinator.announcing:
                return
            if zone.volume_raw != volume:
                # Set by someone since the switch: theirs stands, and is this input's now.
                self._remember(zone_id, source, zone.volume_raw)
                return
            raw = _volume.clamp_raw(coordinator.device, zone_id, remembered, dict(self._entry.options))
            if raw == volume:
                return
            _LOGGER.debug("Volume of %s on %s back to %s", zone_id, source, raw)
            self._entry.async_create_background_task(
                self._hass, self._async_set(zone_id, raw), f"denonavr_plus input volume {zone_id}"
            )

        self._pending[zone_id] = async_call_later(self._hass, RESTORE_DELAY, due)
        return True

    def _remember(self, zone_id: str, source: str, volume: float | None) -> None:
        if volume is None or self._temporary(zone_id, volume):
            return
        stored = self._stored()
        if stored.get(zone_id, {}).get(source) != volume:
            stored.setdefault(zone_id, {})[source] = volume
            self._entry.runtime_data.markers.set(MARKER, stored)

    async def _async_set(self, zone_id: str, raw: float) -> None:
        try:
            await self._entry.runtime_data.device.async_set_volume_raw(zone_id, raw)
        except CommandNotSent as err:
            # The receiver went away in between: nothing to restore then.
            _LOGGER.warning("Could not set the volume of %s for its input: %s", zone_id, err)
