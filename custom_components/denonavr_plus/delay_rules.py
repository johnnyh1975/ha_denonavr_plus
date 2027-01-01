"""The main zone's audio delay by the picture that comes in.

A TV takes longer for some pictures than for others, so one audio delay does
not fit all. Configure → Audio delay by picture names a delay for SDR, for
HDR (HDR10, HDR10+ and HLG) and for Dolby Vision. When another kind of picture
comes in on the main zone, or another input plays, the receiver gets that
kind's delay. Nothing happens while both stay the same, so a delay set by hand
holds until the next change; a kind without a delay, an input left out and the
first seconds after an activity set its own delay change nothing. In standby,
during an announcement, a restore or the receiver test the change waits.

The input counts too, as the receiver may keep a delay for each one.

The kind comes from the input signal's HDR field, pushed over telnet
(SSINFSIGHDR) or read from the setup interface. It comes a moment after the
resolution, so a change has to last a little before it counts: an HDR film
would else be SDR first.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from .activities import AUDIO_DELAY_CONTROL, zone_entity_id
from .avr.errors import CommandNotSent
from .changes import hdr_value
from .const import OPT_HTTP_ONLY
from .linked_players import wire_code

if TYPE_CHECKING:
    from .avr.models import AvrState
    from .coordinator import DenonAvrConfigEntry, DenonAvrCoordinator

_LOGGER = logging.getLogger(__name__)

SDR = "sdr"
HDR = "hdr"
DOLBY_VISION = "dolby_vision"
#: The kinds, in the order the options show them.
KINDS = (SDR, HDR, DOLBY_VISION)
#: Options: the delay in ms per kind (KIND_KEY + kind) and the inputs left out.
KIND_KEY = "delay_for_"
OPT_DELAY_RULES_SKIP = "delay_rules_skip"
#: Seconds a new picture has to last before its delay is set.
SETTLE = 2.0
MAIN_ZONE = "main"


def option_key(kind: str) -> str:
    return f"{KIND_KEY}{kind}"


def rules(options: dict[str, Any]) -> dict[str, int]:
    """The delay chosen for each kind that has one; 0 ms is one."""

    found: dict[str, int] = {}
    for kind in KINDS:
        value = options.get(option_key(kind))
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            found[kind] = int(value)
    return found


def offered(hass: HomeAssistant, coordinator: DenonAvrCoordinator) -> bool:
    """Whether the receiver has an audio delay and reports the picture's HDR."""

    # Over HTTP only, a new picture is never told.
    return (
        not coordinator.connection[OPT_HTTP_ONLY]
        and "video_input_hdr" in coordinator.device.state.signal
        and bool(zone_entity_id(hass, coordinator, "number", f"number_{AUDIO_DELAY_CONTROL}"))
    )


def kind_of(state: AvrState) -> str | None:
    """The kind of picture that comes in, or None without one."""

    signal = state.signal
    if not signal.get("video_input_resolution") or "video_input_hdr" not in signal:
        return None
    hdr = (hdr_value(signal["video_input_hdr"]) or "").upper()
    if not hdr:
        return SDR
    return DOLBY_VISION if "DOLBY" in hdr or hdr.startswith("DV") else HDR


class DelayRules:
    """Sets the audio delay when another kind of picture or another input plays."""

    def __init__(self, hass: HomeAssistant, entry: DenonAvrConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self._last: tuple[str | None, str] | None = None
        self._waiting: tuple[str | None, str] | None = None
        self._cancel: CALLBACK_TYPE | None = None
        # Whether the signal at the start was told, and whether it is settled
        # what played then, a picture or none.
        self._told = False
        self._started = False

    @callback
    def async_start(self) -> Callable[[], None]:
        """Start watching; what plays at the start is no change."""

        self._started_with()
        remove = self._entry.runtime_data.async_add_listener(self._updated)

        @callback
        def stop() -> None:
            remove()
            self._forget()

        return stop

    def _started_with(self) -> bool:
        """Take what plays at the start as it is; False once that is known.

        The delay then may be one set by hand, so a restart or a reload of the
        integration leaves it. The signal comes a while after the start, now and
        then only with a later reading.
        """

        if self._started:
            return False
        coordinator = self._entry.runtime_data
        device = coordinator.device
        settled = coordinator.start_settled.is_set()
        if settled and (
            self._told or not (coordinator.data.zone(MAIN_ZONE).power and device.signal_supported)
        ):
            # Told before the start was through; or nothing played, or the
            # receiver tells only changes.
            self._started = True
            return False
        if "video_input_hdr" in device.state.signal:
            # A picture passed through in standby was not handled: it gets its
            # delay when the zone is turned on.
            on = coordinator.data.zone(MAIN_ZONE).power is not False
            self._last = self._now() if on else None
            self._told = True
            self._started = settled
        return True

    def _now(self) -> tuple[str | None, str] | None:
        """The input and the kind of picture on it; None without a picture."""

        device = self._entry.runtime_data.device
        kind = kind_of(device.state)
        return None if kind is None else (device.zone_source(MAIN_ZONE), kind)

    def _forget(self) -> None:
        self._waiting = None
        if self._cancel is not None:
            self._cancel()
            self._cancel = None

    @callback
    def _updated(self) -> None:
        if self._started_with():
            return
        now = self._now()
        if now is None or now == self._last or not self._entry.runtime_data.device.signal_current:
            # Also a gap (pause, input switch, turning on): it ends nothing.
            self._forget()
        elif now != self._waiting:
            self._wait_for(now)

    def _wait_for(self, now: tuple[str | None, str]) -> None:
        self._forget()
        self._waiting = now
        self._cancel = async_call_later(self._hass, SETTLE, self._settled)

    @callback
    def _settled(self, _now: datetime) -> None:
        self._cancel = None
        now, self._waiting = self._waiting, None
        coordinator = self._entry.runtime_data
        if now is None or not coordinator.data.zone(MAIN_ZONE).power:
            # In standby the receiver may pass a picture through. It gets its
            # delay when the zone is turned on, which is an update.
            return
        if MAIN_ZONE in coordinator.announcing or coordinator.capabilities.lock.locked():
            # The receiver test, a restore and an announcement change settings
            # themselves. The picture gets its delay after them.
            self._wait_for(now)
            return
        self._last = now
        source, kind = now
        device = coordinator.device
        options = dict(self._entry.options)
        delay = rules(options).get(kind)
        skipped = {wire_code(device, str(code)) for code in options.get(OPT_DELAY_RULES_SKIP) or []}
        if (
            delay is None
            or source in skipped
            # An activity just set its own delay (activities.py).
            or coordinator.audio_delay_held > time.monotonic()
        ):
            return
        _LOGGER.info("The picture is %s now; audio delay %s ms", kind, delay)
        self._entry.async_create_background_task(
            self._hass, self._async_set(delay), f"denonavr_plus delay rule {kind}"
        )

    async def _async_set(self, delay: int) -> None:
        try:
            await self._entry.runtime_data.device.async_set_control(AUDIO_DELAY_CONTROL, delay)
        except CommandNotSent as err:
            _LOGGER.warning("Could not set the audio delay %s ms for the picture: %s", delay, err)
