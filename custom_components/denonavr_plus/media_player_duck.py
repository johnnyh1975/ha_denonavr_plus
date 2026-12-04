"""Ducking: a zone a few dB lower for a moment, then back (101).

`denonavr_plus.duck` lowers a zone that is on by some dB, for the doorbell,
a phone call or an announcement on another speaker, without changing the
input. `denonavr_plus.unduck`, or the duration given, brings it back with a
short ramp. Ducking again while ducked lowers from the volume before the
first duck, and moves the end. If someone set the volume in between (the
remote, a slider), it stays as they set it. A zone that is off is left alone.
The duck is kept in memory: after a restart there is nothing to bring back.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Any

from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later

from . import volume as _volume
from .entity import receiver_action
from .media_player_ramp import VolumeRampMixin

_LOGGER = logging.getLogger(__name__)

#: dB a duck lowers by when no amount is given.
DEFAULT_DUCK_DB = 20.0
#: Seconds the way back takes when no ramp is given.
DEFAULT_UNDUCK_SECONDS = 2.0


@dataclass(frozen=True)
class Duck:
    """A zone's duck: the volume before it and the volume it went down to."""

    before: float
    ducked: float


class DuckMixin(VolumeRampMixin):
    """Ducking of one zone."""

    _duck: Duck | None = None
    _duck_end: CALLBACK_TYPE | None = None

    @callback
    def _cancel_duck_end(self) -> None:
        if self._duck_end is not None:
            self._duck_end()
            self._duck_end = None

    @callback
    def _end_duck(self) -> None:
        """No duck any more: nothing to bring back, its end cancelled."""

        self._duck = None
        self.coordinator.ducked.discard(self._zone.id)
        self._cancel_duck_end()

    @receiver_action
    async def async_duck(self, db: float, duration: float | None) -> None:
        """Lower the zone by `db` dB; back after `duration` seconds if given."""

        state = self._zone_state
        if not state.power or state.volume_raw is None:
            self._end_duck()
            return
        self._cancel_volume_ramp()
        duck = self._duck
        # Ducked still (nobody set the volume since): count from before the first.
        still = duck is not None and math.isclose(state.volume_raw, duck.ducked, abs_tol=0.01)
        before = duck.before if duck is not None and still else state.volume_raw
        ducked = _volume.clamp_raw(self._device, self._zone.id, before - db, self._entry_options)
        self._duck = Duck(before, ducked)
        self.coordinator.ducked.add(self._zone.id)
        self._cancel_duck_end()
        if duration:
            self._duck_end = async_call_later(self.hass, duration, self._duck_ran_out)
        if ducked != state.volume_raw:
            await self._device.async_set_volume_raw(self._zone.id, ducked)

    @callback
    def _duck_ran_out(self, _now: Any) -> None:
        self._duck_end = None
        self.hass.async_create_background_task(
            self._async_unduck_quietly(), f"denonavr_plus unduck {self._zone.id}"
        )

    async def _async_unduck_quietly(self) -> None:
        try:
            await self.async_unduck(DEFAULT_UNDUCK_SECONDS)
        except HomeAssistantError:
            # A background task: the receiver went away (receiver_action
            # turns that into this error); nothing to bring back to.
            _LOGGER.debug("Zone %s not brought back after the duck; receiver unreachable", self._zone.id)

    @receiver_action
    async def async_unduck(self, duration: float) -> None:
        """Back to the volume before the duck, over `duration` seconds."""

        duck = self._duck
        self._end_duck()
        state = self._zone_state
        if duck is None or not state.power or state.volume_raw is None:
            return
        if not math.isclose(state.volume_raw, duck.ducked, abs_tol=0.01):
            # Set by someone in between: theirs stands.
            return
        target = _volume.clamp_raw(self._device, self._zone.id, duck.before, self._entry_options)
        self._cancel_volume_ramp()
        if duration <= 0 or target == duck.ducked:
            await self._device.async_set_volume_raw(self._zone.id, target)
            return
        self._ramp_task = self.hass.async_create_background_task(
            self._ramp_volume(duck.ducked, target, duration),
            f"denonavr_plus unduck ramp {self._zone.id}",
        )
