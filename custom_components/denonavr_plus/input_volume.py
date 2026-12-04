"""Each input gets back the volume it was last played at (194).

With *Remember the volume per input* on for a zone (Configure → Volume),
the volume the zone plays an input at is remembered; when the zone, being
on, switches to another input, that input's volume comes back, as many TVs
do it. The turntable is not too quiet after the TV, the TV not too loud
after the console.

What does not count: turning the zone on (the turn-on volume applies
there), an announcement, the input the zone takes from the main zone
(Zone 2 on SOURCE keeps its own volume), and an activity that sets its own
volume (coordinator.volume_held). The volumes are kept in the entry's
store and survive restarts; the zone's volume limit applies.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant, callback

from . import volume as _volume
from .avr.errors import CommandNotSent

if TYPE_CHECKING:
    from .coordinator import DenonAvrConfigEntry

_LOGGER = logging.getLogger(__name__)

#: The marker that keeps the volumes: zone -> reported input -> raw volume.
MARKER = "input_volumes"


class InputVolume:
    """Remembers each zone's volume per input and brings it back."""

    def __init__(self, hass: HomeAssistant, entry: DenonAvrConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        # Each zone's input and power at the last update, to see a switch.
        self._last: dict[str, tuple[bool, str | None]] = {}

    @callback
    def async_start(self) -> Callable[[], None]:
        """Start watching; returns what stops it again."""

        self._last = self._now()
        return self._entry.runtime_data.async_add_listener(self._updated)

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

    @callback
    def _updated(self) -> None:
        coordinator = self._entry.runtime_data
        options = dict(self._entry.options)
        now = self._now()
        last, self._last = self._last, now
        if coordinator.announcing:
            # Its input and volume are the announcement's, for a moment only.
            return
        stored = self._stored()
        changed = False
        for zone_id, (power, source) in now.items():
            if not _volume.zone_options(options, zone_id).per_input or not power or source is None:
                continue
            was_on, before = last.get(zone_id, (False, None))
            volume = coordinator.data.zone(zone_id).volume_raw
            if was_on and before is not None and before != source:
                if self._restore(zone_id, source, stored.get(zone_id, {}).get(source), volume):
                    # Remembered once the receiver reports the restored volume.
                    continue
            if volume is not None and stored.get(zone_id, {}).get(source) != volume:
                stored.setdefault(zone_id, {})[source] = volume
                changed = True
        if changed:
            coordinator.markers.set(MARKER, stored)

    def _restore(
        self, zone_id: str, source: str, remembered: float | None, volume: float | None
    ) -> bool:
        """Bring the input's volume back; whether a volume was sent."""

        coordinator = self._entry.runtime_data
        if remembered is None or coordinator.volume_held.get(zone_id, 0.0) > time.monotonic():
            return False
        device = coordinator.device
        raw = _volume.clamp_raw(device, zone_id, remembered, dict(self._entry.options))
        if raw == volume:
            return False
        _LOGGER.debug("Volume of %s on %s back to %s", zone_id, source, raw)
        self._entry.async_create_background_task(
            self._hass, self._async_set(zone_id, raw), f"denonavr_plus input volume {zone_id}"
        )
        return True

    async def _async_set(self, zone_id: str, raw: float) -> None:
        try:
            await self._entry.runtime_data.device.async_set_volume_raw(zone_id, raw)
        except CommandNotSent as err:
            # The receiver went away in between: nothing to restore then.
            _LOGGER.warning("Could not set the volume of %s for its input: %s", zone_id, err)
