"""Quiet mode: a lower limit and clearer speech while it matters (124).

The options (Configure → Quiet mode) name the zones it holds for, the
entities that switch it on (a child's room occupied, someone on the phone,
a night helper: any of them on), the limit in dB and whether speech clarity
comes on with it. The *Quiet mode* switch turns it on by hand, or by voice.

While it is on, Home Assistant sets no volume above the limit in those
zones (volume.set_temporary_ceiling), a zone above it is brought down, also
when the receiver's knob or remote raises it, and speech clarity is on
where chosen. When it ends, speech clarity goes off again if quiet mode
turned it on; the volume stays where it is.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.const import ATTR_ENTITY_ID, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event

from . import volume as _volume
from .activities import zone_entity_id
from .avr.errors import CommandNotSent

if TYPE_CHECKING:
    from .coordinator import DenonAvrConfigEntry

_LOGGER = logging.getLogger(__name__)

OPT_QUIET_ZONES = "quiet_zones"
OPT_QUIET_WHEN = "quiet_when"
OPT_QUIET_MAX_VOLUME = "quiet_max_volume"
OPT_QUIET_CLARITY = "quiet_clarity"
#: The limit when none is set, in dB.
DEFAULT_MAX_DB = -30.0
#: The marker for "quiet mode switched speech clarity on".
CLARITY_MARKER = "quiet_clarity_on"
#: What switches it on: these domains, when on.
WHEN_DOMAINS = ("binary_sensor", "input_boolean", "switch", "schedule")


@dataclass(frozen=True)
class QuietSettings:
    """What quiet mode does, from the options."""

    zones: frozenset[str]
    when: tuple[str, ...]
    max_db: float
    clarity: bool


def settings(options: dict[str, Any]) -> QuietSettings:
    zones = options.get(OPT_QUIET_ZONES)
    when = options.get(OPT_QUIET_WHEN)
    max_db = options.get(OPT_QUIET_MAX_VOLUME)
    return QuietSettings(
        zones=frozenset(str(zone) for zone in zones) if isinstance(zones, list) else frozenset(),
        when=tuple(str(entity) for entity in when) if isinstance(when, list) else (),
        max_db=float(max_db) if isinstance(max_db, (int, float)) else DEFAULT_MAX_DB,
        clarity=bool(options.get(OPT_QUIET_CLARITY, False)),
    )


def configured(options: dict[str, Any]) -> bool:
    """Quiet mode has zones to hold for (and so a switch)."""

    return bool(settings(options).zones)


class QuietMode:
    """Quiet mode of one receiver: on by hand or by the chosen entities."""

    def __init__(self, hass: HomeAssistant, entry: DenonAvrConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self.manual = False
        self.active = False
        #: The entities that hold it on now.
        self.reasons: list[str] = []
        self._limited: frozenset[str] = frozenset()
        # Per zone, the reported volume a bring-down was sent for: sent once
        # until the receiver reports another volume.
        self._brought_down: dict[str, float] = {}
        # The speech clarity switching that is on its way (None: none).
        self._clarity_pending: bool | None = None
        self._watched: tuple[str, ...] = ()
        self._unsub_when: CALLBACK_TYPE | None = None

    @callback
    def async_start(self) -> Callable[[], None]:
        """Start watching; returns what stops it again."""

        unsub = self._entry.runtime_data.async_add_listener(self._updated)
        self._updated()

        def stop() -> None:
            unsub()
            if self._unsub_when is not None:
                self._unsub_when()
                self._unsub_when = None
            self._limit(frozenset())

        return stop

    @property
    def _clarity_ours(self) -> bool:
        """Quiet mode switched speech clarity on (kept in the entry's store, so a
        restart or reload still switches it off when quiet mode ends)."""

        return bool(self._entry.runtime_data.markers.get(CLARITY_MARKER, False))

    @_clarity_ours.setter
    def _clarity_ours(self, value: bool) -> None:
        self._entry.runtime_data.markers.set(CLARITY_MARKER, value)

    @property
    def zones(self) -> frozenset[str]:
        """The zones it holds down now (none while it is off)."""

        return self._limited

    @callback
    def set_manual(self, on: bool) -> None:
        """The switch: on or off by hand (the entities may still hold it on)."""

        self.manual = on
        self._evaluate()

    def _settings(self) -> QuietSettings:
        return settings(dict(self._entry.options))

    @callback
    def _watch(self, when: tuple[str, ...]) -> None:
        if when == self._watched:
            return
        if self._unsub_when is not None:
            self._unsub_when()
            self._unsub_when = None
        self._watched = when
        if when:
            self._unsub_when = async_track_state_change_event(self._hass, list(when), self._when_changed)

    @callback
    def _when_changed(self, _event: Event[EventStateChangedData]) -> None:
        self._evaluate()

    @callback
    def _updated(self) -> None:
        """A receiver update or new options: watch, decide, and keep zones below the limit."""

        quiet = self._settings()
        self._watch(quiet.when)
        self._evaluate()
        if self.active:
            self._bring_down()
        # Also once the speech clarity switch is there after a start, and to
        # switch it off after a restart that ended quiet mode.
        self._clarity(self.active and quiet.clarity)

    @callback
    def _evaluate(self) -> None:
        quiet = self._settings()
        reasons = [
            entity
            for entity in quiet.when
            if (state := self._hass.states.get(entity)) is not None and state.state == STATE_ON
        ]
        reasons_before, self.reasons = self.reasons, reasons
        active = bool(quiet.zones) and (self.manual or bool(reasons))
        self._limit(quiet.zones if active else frozenset())
        if active == self.active:
            if reasons != reasons_before:
                # The switch shows which entities hold it.
                self._entry.runtime_data.async_update_listeners()
            return
        self.active = active
        _LOGGER.info("Quiet mode %s", "on" if active else "off")
        if active:
            self._bring_down()
        self._clarity(active and quiet.clarity)
        self._entry.runtime_data.async_update_listeners()

    def _limit(self, zones: frozenset[str]) -> None:
        """The temporary ceiling on these zones, and none on the others."""

        device = self._entry.runtime_data.device
        quiet = self._settings()
        for zone_id in self._limited - zones:
            _volume.set_temporary_ceiling(device, zone_id, None)
            self._brought_down.pop(zone_id, None)
        for zone_id in zones:
            _volume.set_temporary_ceiling(device, zone_id, device.volume_reference + quiet.max_db)
        self._limited = zones

    @callback
    def _bring_down(self) -> None:
        coordinator = self._entry.runtime_data
        options = dict(self._entry.options)
        for zone_id in self._limited:
            zone = coordinator.data.zone(zone_id)
            ceiling = _volume.ceiling_raw(coordinator.device, zone_id, options)
            if not zone.power or zone.volume_raw is None or zone.volume_raw <= ceiling:
                # Down (or off): the next rise is brought down again.
                self._brought_down.pop(zone_id, None)
                continue
            if self._brought_down.get(zone_id) == zone.volume_raw:
                continue
            self._brought_down[zone_id] = zone.volume_raw
            _LOGGER.debug("Quiet mode: %s down to %s", zone_id, ceiling)
            self._entry.async_create_background_task(
                self._hass, self._async_set(zone_id, ceiling), f"denonavr_plus quiet {zone_id}"
            )

    async def _async_set(self, zone_id: str, raw: float) -> None:
        try:
            await self._entry.runtime_data.device.async_set_volume_raw(zone_id, raw)
        except CommandNotSent as err:
            # Tried again with the next report.
            self._brought_down.pop(zone_id, None)
            _LOGGER.debug("Quiet mode could not bring %s down: %s", zone_id, err)

    def _clarity(self, on: bool) -> None:
        """Speech clarity on with quiet mode, and off again if quiet mode turned it on.

        Whether quiet mode turned it on is kept once the switching worked: a
        switch not set up yet (an offline start) or unavailable is tried again
        with the next update.
        """

        if on == self._clarity_ours or on == self._clarity_pending:
            return
        switch = zone_entity_id(self._hass, self._entry.runtime_data, "switch", "switch_speech_clarity")
        if switch is None:
            return
        state = self._hass.states.get(switch)
        if state is None or state.state == STATE_UNAVAILABLE:
            return
        if on and state.state == STATE_ON:
            return
        self._clarity_pending = on
        self._entry.async_create_background_task(
            self._hass,
            self._async_switch(switch, on),
            f"denonavr_plus quiet clarity {switch}",
        )

    async def _async_switch(self, entity_id: str, on: bool) -> None:
        try:
            await self._hass.services.async_call(
                "switch", "turn_on" if on else "turn_off", {ATTR_ENTITY_ID: entity_id}, blocking=True
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Quiet mode could not switch speech clarity: %s", err)
        else:
            self._clarity_ours = on
        finally:
            self._clarity_pending = None
