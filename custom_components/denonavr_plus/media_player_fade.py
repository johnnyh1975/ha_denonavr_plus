"""Gentle volume: no big jumps, fading out before off and before sleep (197, 84, 112).

Three options per zone, all off by default:

- *Largest jump up* (Configure → Volume): a volume set that would raise the
  zone by more than this many dB at once (an automation, a voice assistant,
  an AI agent, Music Assistant) is moved there as a ramp, `JUMP_RATE_DB` dB a
  second. Down goes at once.
- *Fade out before off* (Configure → Fade and turn off): turning the zone
  off from Home Assistant first lowers it by `FADE_DEPTH_DB` dB over the
  seconds set, then switches it off. Touching the volume or switching the
  zone on during the fade keeps it on.
- *Fade out before the sleep timer*: the same, timed to end when the
  receiver's sleep timer runs out; the receiver switches itself off.

After a fade the zone would start at the faded volume next time. When it
comes on again at exactly that volume (the receiver starts at its last
volume), the volume from before the fade comes back; a turn-on volume from
the options, or a receiver that starts at a fixed level, wins. What to bring
back is kept in the markers, so it holds over a restart of Home Assistant.
"""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from . import volume as _volume
from .entity import receiver_action
from .volume import OPT_FADE_OUT, OPT_SLEEP_FADE, fade_seconds, largest_jump
from .avr.errors import CommandNotSent
from .media_player_duck import DuckMixin

_LOGGER = logging.getLogger(__name__)

#: dB a second a jump is ramped at: 30 dB take six seconds.
JUMP_RATE_DB = 5.0
#: dB a fade lowers the zone by (not below the receiver's minimum).
FADE_DEPTH_DB = 40.0
#: dB below the target a wake-up starts at, when no start is given.
WAKE_START_BELOW_DB = 30.0
#: The markers key: per zone the volume before a fade and the one it ended at.
FADED = "faded_volume"
#: Seconds after a zone reports on before the volume from before a fade is
#: set: the receiver takes no volume while it is still starting.
RESTORE_SETTLE = 1.0

def sleep_key(zone_id: str) -> str:
    """The state value of a zone's sleep timer, in minutes."""

    return "sleep_timer" if zone_id == "main" else f"{zone_id}_sleep_timer"


class FadeMixin(DuckMixin):
    """Jumps as ramps, fading out before off and before the sleep timer."""

    _was_on: bool | None = None
    #: A fade that ends in switching off runs (switching on stops it).
    _fading_off: bool = False
    #: The sleep timer the fade is set for (a new value sets it again).
    _sleep_minutes: int | None = None
    _sleep_fade: CALLBACK_TYPE | None = None

    # Jumps ----------------------------------------------------------------

    def _jump_ramp(self, target: float) -> bool:
        """Start a ramp to `target` when it is a jump up the options hold back."""

        limit = largest_jump(self._entry_options, self._zone.id)
        state = self._zone_state
        current = state.volume_raw
        if limit is None or not state.power or current is None or target - current <= limit:
            return False
        duration = max(1.0, (target - current) / JUMP_RATE_DB)
        self._ramp_task = self.hass.async_create_background_task(
            self._ramp_volume(current, target, duration),
            f"denonavr_plus volume jump {self._zone.id}",
        )
        return True

    # Waking up (198) -----------------------------------------------------------

    @receiver_action
    async def async_wake_up(
        self, source: str | None, level: float, duration: float, start_level: float | None
    ) -> None:
        """Switch the zone on quietly, choose the source, and ramp up to `level`.

        The zone comes on (with its turn-on volume, if set), goes to the
        start (`start_level`, or `WAKE_START_BELOW_DB` dB below the target),
        switches to the source (a source, a quick select or a favorite, as
        the source list names them), and rises over `duration` seconds in
        the background. Touching the volume stops the rise where it is.
        """

        if source:
            # An unknown source is said before anything is switched on.
            self._source_target(source)
        self._cancel_volume_ramp()
        self._forget_fade()
        options = self._entry_options
        target = _volume.raw_from_level(self._device, self._zone.id, level, options)
        if start_level is not None:
            start = _volume.raw_from_level(self._device, self._zone.id, start_level, options)
        else:
            start = _volume.clamp_raw(self._device, self._zone.id, target - WAKE_START_BELOW_DB, options)
        start = min(start, target)
        await self._ensure_on()
        await self._device.async_set_volume_raw(self._zone.id, start)
        if source:
            await self.async_select_source(source)
        if start == target:
            return
        if duration <= 0:
            await self._device.async_set_volume_raw(self._zone.id, target)
            return
        self._ramp_task = self.hass.async_create_background_task(
            self._ramp_volume(start, target, duration),
            f"denonavr_plus wake up {self._zone.id}",
        )

    # Fading out -------------------------------------------------------------

    @callback
    def _stop_fading_off(self) -> None:
        """Switched on while a fade before off runs: it stays on, at its volume."""

        if self._fading_off:
            self._cancel_volume_ramp()

    def _fade_seconds(self) -> float:
        return fade_seconds(self._entry_options, self._zone.id, OPT_FADE_OUT)

    def _start_fade(self, seconds: float, then: Callable[[], Any] | None) -> bool:
        """Fade the zone out over `seconds`, then run `then` (switching it off).

        False when there is nothing to fade (off, volume unknown, already at
        the bottom); the caller switches off at once then.
        """

        state = self._zone_state
        start = state.volume_raw
        if not state.power or start is None or seconds <= 0:
            return False
        target = _volume.clamp_raw(self._device, self._zone.id, start - FADE_DEPTH_DB, self._entry_options)
        if target >= start:
            return False
        self._fading_off = then is not None
        self._ramp_task = self.hass.async_create_background_task(
            self._fade(start, target, seconds, then),
            f"denonavr_plus fade out {self._zone.id}",
        )
        return True

    async def _fade(
        self, start: float, target: float, seconds: float, then: Callable[[], Any] | None
    ) -> None:
        self._remember_fade(start, None)
        try:
            done = await self._ramp_volume(start, target, seconds)
        except asyncio.CancelledError:
            # Switched on or the volume set during the fade: it stays on.
            self._forget_fade()
            raise
        finally:
            self._fading_off = False
        if not done:
            state = self._zone_state
            if state.power is False and state.volume_raw is not None:
                # Switched off on the way (the sleep timer ran out a little
                # early): it starts where the fade got to.
                self._remember_fade(start, state.volume_raw)
            else:
                self._forget_fade()
            return
        self._remember_fade(start, target)
        if then is not None:
            try:
                await then()
            except CommandNotSent:
                # A background task: the receiver went away; nothing to report to.
                _LOGGER.debug("Zone %s not switched off after the fade; receiver unreachable", self._zone.id)

    def _remember_fade(self, before: float, after: float | None) -> None:
        markers = self.coordinator.markers
        faded = dict(markers.get(FADED) or {})
        faded[self._zone.id] = {"before": before, "after": after}
        markers.set(FADED, faded)

    def _forget_fade(self) -> None:
        markers = self.coordinator.markers
        faded = dict(markers.get(FADED) or {})
        if faded.pop(self._zone.id, None) is not None:
            markers.set(FADED, faded)

    @callback
    def _bring_back_after_fade(self) -> None:
        """On a zone that just came on: the volume from before the last fade."""

        faded = (self.coordinator.markers.get(FADED) or {}).get(self._zone.id)
        if not isinstance(faded, dict):
            return
        entry = self.coordinator.config_entry
        if entry is None:
            return
        entry.async_create_background_task(
            self.hass,
            self._async_bring_back(faded),
            f"denonavr_plus volume after fade {self._zone.id}",
        )

    async def _async_bring_back(self, faded: dict[str, Any]) -> None:
        await asyncio.sleep(RESTORE_SETTLE)
        self._forget_fade()
        before, after = faded.get("before"), faded.get("after")
        state = self._zone_state
        if (
            not isinstance(before, (int, float))
            or not isinstance(after, (int, float))
            or not state.power
            or state.volume_raw is None
            or not math.isclose(state.volume_raw, after, abs_tol=0.01)
            or _volume.zone_options(self._entry_options, self._zone.id).turn_on_db is not None
        ):
            # Not where the fade left it: a turn-on volume, the receiver's
            # own Power On Level or someone's hand set it; theirs stands.
            return
        raw = _volume.clamp_raw(self._device, self._zone.id, float(before), self._entry_options)
        try:
            await self._device.async_set_volume_raw(self._zone.id, raw)
        except CommandNotSent:
            _LOGGER.debug("Zone %s volume after the fade not set; receiver unreachable", self._zone.id)

    # The sleep timer ----------------------------------------------------------

    @callback
    def _cancel_sleep_fade(self) -> None:
        if self._sleep_fade is not None:
            self._sleep_fade()
            self._sleep_fade = None

    @callback
    def _follow_power_and_sleep(self) -> None:
        """From each update: a zone that came on, and the sleep timer's end."""

        power = self._zone_state.power
        if power and self._was_on is False:
            self._bring_back_after_fade()
        if power is not None:
            self._was_on = bool(power)
        value = self.coordinator.data.values.get(sleep_key(self._zone.id))
        minutes = int(value) if isinstance(value, (int, float)) and value > 0 else None
        seconds = fade_seconds(self._entry_options, self._zone.id, OPT_SLEEP_FADE)
        if not power or minutes is None or not seconds:
            self._sleep_minutes = None
            self._cancel_sleep_fade()
            return
        if minutes == self._sleep_minutes:
            # Set already, or done: a report of the same time changes nothing.
            return
        # A new time, or the receiver counting down: the end from this report.
        self._sleep_minutes = minutes
        self._cancel_sleep_fade()
        delay = max(0.0, minutes * 60 - seconds)
        self._sleep_fade = async_call_later(self.hass, delay, self._sleep_fade_due(seconds))
        _LOGGER.debug(
            "Zone %s fades out at %s, before its sleep timer",
            self._zone.id,
            dt_util.now() + timedelta(seconds=delay),
        )

    def _sleep_fade_due(self, seconds: float) -> Callable[[Any], None]:
        @callback
        def due(_now: Any) -> None:
            self._sleep_fade = None
            if self._sleep_minutes is None:
                return
            self._cancel_volume_ramp()
            # The receiver switches off by itself when its timer ends.
            self._start_fade(seconds, None)

        return due
