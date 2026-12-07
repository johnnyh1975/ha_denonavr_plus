"""Zones that turn off when their room has been empty for a while (195).

Configure → Fade and turn off names, per zone, the sensors that say someone
is in the room (occupancy, motion, presence: any entity that is on while
someone is there) and the minutes to wait. When all of them have been off
for that long while the zone is on, it turns off through its own action, so
a fade before off from the same options applies.

A sensor that is unavailable or unknown counts as someone there: a zone
turns off later rather than earlier. Anyone touching the zone in between (a
change of input or volume) starts the wait over, as does a sensor coming
on. The wait is kept in memory: after a restart of Home Assistant it starts
over.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.media_player import DOMAIN as MEDIA_PLAYER
from homeassistant.const import ATTR_ENTITY_ID, SERVICE_TURN_OFF, STATE_OFF
from homeassistant.core import CALLBACK_TYPE, Context, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

from .activities import zone_entity_id
from .volume import turn_off_options

if TYPE_CHECKING:
    from .coordinator import DenonAvrConfigEntry

_LOGGER = logging.getLogger(__name__)

OPT_EMPTY_ROOM = "empty_room"
OPT_EMPTY_MINUTES = "empty_minutes"
#: Minutes when none are set.
DEFAULT_MINUTES = 15
#: What may say someone is there.
ROOM_DOMAINS = ("binary_sensor", "input_boolean", "switch")


@dataclass(frozen=True)
class _Wait:
    cancel: CALLBACK_TYPE
    #: The zone's input and volume when the wait began, and the minutes.
    started_with: tuple[str | None, float | None, int]


def room_settings(options: dict[str, Any], zone_id: str) -> tuple[tuple[str, ...], int]:
    """The zone's room sensors and minutes; no sensors: it never turns off for this."""

    section = turn_off_options(options, zone_id)
    sensors = section.get(OPT_EMPTY_ROOM)
    minutes = section.get(OPT_EMPTY_MINUTES)
    return (
        tuple(str(item) for item in sensors) if isinstance(sensors, list) else (),
        int(minutes) if isinstance(minutes, (int, float)) and minutes > 0 else DEFAULT_MINUTES,
    )


class EmptyRoom:
    """Turns zones off after their room has been empty for a while."""

    def __init__(self, hass: HomeAssistant, entry: DenonAvrConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self._waits: dict[str, _Wait] = {}
        self._sensors: frozenset[str] = frozenset()
        self._unsub_sensors: CALLBACK_TYPE | None = None

    @callback
    def async_start(self) -> Callable[[], None]:
        """Start watching; returns what stops it again."""

        unsub = self._entry.runtime_data.async_add_listener(self._refresh)
        self._refresh()

        def stop() -> None:
            unsub()
            if self._unsub_sensors is not None:
                self._unsub_sensors()
                self._unsub_sensors = None
            for wait in self._waits.values():
                wait.cancel()
            self._waits.clear()

        return stop

    def _settings(self) -> dict[str, tuple[tuple[str, ...], int]]:
        options = dict(self._entry.options)
        coordinator = self._entry.runtime_data
        return {
            zone_id: found
            for zone_id in coordinator.data.zones
            if (found := room_settings(options, zone_id))[0]
        }

    @callback
    def _watch(self, sensors: frozenset[str]) -> None:
        if sensors == self._sensors:
            return
        if self._unsub_sensors is not None:
            self._unsub_sensors()
            self._unsub_sensors = None
        self._sensors = sensors
        if sensors:
            self._unsub_sensors = async_track_state_change_event(
                self._hass, sorted(sensors), self._sensor_changed
            )

    @callback
    def _sensor_changed(self, _event: Event[EventStateChangedData]) -> None:
        self._refresh()

    def _empty(self, sensors: tuple[str, ...]) -> bool:
        """Every sensor reports nobody (off); unknown or unavailable is somebody."""

        for entity_id in sensors:
            state = self._hass.states.get(entity_id)
            if state is None or state.state != STATE_OFF:
                return False
        return True

    def _started_with(self, zone_id: str) -> tuple[str | None, float | None]:
        coordinator = self._entry.runtime_data
        return coordinator.device.zone_source(zone_id), coordinator.data.zone(zone_id).volume_raw

    @callback
    def _refresh(self) -> None:
        """Start, keep, start over or end each zone's wait."""

        coordinator = self._entry.runtime_data
        settings = self._settings()
        self._watch(frozenset(entity for sensors, _ in settings.values() for entity in sensors))
        if coordinator.announcing:
            # An announcement switches inputs and volume for a moment only.
            return
        for zone_id in list(coordinator.data.zones):
            wait = self._waits.get(zone_id)
            found = settings.get(zone_id)
            if found is None or not coordinator.data.zone(zone_id).power or not self._empty(found[0]):
                if wait is not None:
                    wait.cancel()
                    del self._waits[zone_id]
                continue
            started_with = (*self._started_with(zone_id), found[1])
            if wait is not None and wait.started_with == started_with:
                continue
            if wait is not None:
                wait.cancel()
            self._waits[zone_id] = _Wait(
                async_call_later(self._hass, found[1] * 60, self._waited(zone_id)), started_with
            )

    def _waited(self, zone_id: str) -> Callable[[Any], None]:
        @callback
        def waited(_now: Any) -> None:
            wait = self._waits.pop(zone_id, None)
            found = self._settings().get(zone_id)
            coordinator = self._entry.runtime_data
            if wait is None or found is None or not coordinator.data.zone(zone_id).power:
                return
            if not self._empty(found[0]) or wait.started_with[:2] != self._started_with(zone_id):
                self._refresh()
                return
            target = zone_entity_id(self._hass, coordinator, MEDIA_PLAYER, f"media_player_{zone_id}")
            if target is None:
                return
            _LOGGER.info("The room of %s has been empty for a while; turning it off", target)
            self._entry.async_create_background_task(
                self._hass, self._async_turn_off(target), f"denonavr_plus empty room {target}"
            )

        return waited

    async def _async_turn_off(self, entity_id: str) -> None:
        """Through the zone's own action, so a fade, the logbook and automations see it."""

        try:
            await self._hass.services.async_call(
                MEDIA_PLAYER,
                SERVICE_TURN_OFF,
                {ATTR_ENTITY_ID: entity_id},
                blocking=True,
                context=Context(),
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Could not turn %s off in its empty room: %s", entity_id, err)
