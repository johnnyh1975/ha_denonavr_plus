"""Zones that turn off by themselves after a quiet while.

A zone on an input whose linked player has stopped (paused, idle, off,
standby; a TV that is just "on" counts as in use)
turns off after the minutes set for that input (Configure → Playback, the
linked input's *Turn off after*). Anyone touching the zone in between
starts the wait over: a change of input or volume, or a new time set. A player that plays
again, or a zone switched off or to another input, ends it.

The wait is kept in memory: after a restart of Home Assistant or a reload
it starts over, so a zone turns off later rather than earlier.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.media_player import DOMAIN as MEDIA_PLAYER, MediaPlayerState
from homeassistant.const import ATTR_ENTITY_ID, SERVICE_TURN_OFF, STATE_STANDBY
from homeassistant.core import CALLBACK_TYPE, Context, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

from . import linked_players

if TYPE_CHECKING:
    from .coordinator import DenonAvrConfigEntry

_LOGGER = logging.getLogger(__name__)

#: Player states in which it has stopped. Anything else (playing,
#: buffering, a TV that is just "on", unavailable) starts no wait: a zone
#: turns off later rather than earlier.
_STOPPED = (
    MediaPlayerState.PAUSED,
    MediaPlayerState.IDLE,
    MediaPlayerState.OFF,
    STATE_STANDBY,
)


@dataclass(frozen=True)
class _Wait:
    """A countdown for one zone and what it began with."""

    cancel: CALLBACK_TYPE
    #: The zone's input and volume when the wait began (a change of either
    #: means someone is there), and the minutes set then.
    started_with: tuple[str | None, float | None, int]


class IdleOff:
    """Turns zones off after their linked player has been quiet for a while."""

    def __init__(self, hass: HomeAssistant, entry: DenonAvrConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self._waits: dict[str, _Wait] = {}
        self._players: frozenset[str] = frozenset()
        self._unsub_players: CALLBACK_TYPE | None = None

    @callback
    def async_start(self) -> Callable[[], None]:
        """Start watching; returns what stops it again."""

        unsub = self._entry.runtime_data.async_add_listener(self._refresh)
        self._refresh()

        def stop() -> None:
            unsub()
            if self._unsub_players is not None:
                self._unsub_players()
                self._unsub_players = None
            for wait in self._waits.values():
                wait.cancel()
            self._waits.clear()

        return stop

    def _links(self) -> dict[str, linked_players.Link]:
        """The linked players with a time to turn off, by the code a zone reports."""

        coordinator = self._entry.runtime_data
        return {
            wire: link
            for wire, link in linked_players.links_on_wire(
                dict(self._entry.options), coordinator.device
            ).items()
            if link.off_after
        }

    @callback
    def _watch_players(self, players: frozenset[str]) -> None:
        if players == self._players:
            return
        if self._unsub_players is not None:
            self._unsub_players()
            self._unsub_players = None
        self._players = players
        if players:
            self._unsub_players = async_track_state_change_event(
                self._hass, sorted(players), self._player_changed
            )

    @callback
    def _player_changed(self, _event: Event[EventStateChangedData]) -> None:
        self._refresh()

    def _minutes(self, zone_id: str, links: dict[str, linked_players.Link]) -> int | None:
        """The minutes this zone waits now, or None when it does not wait.

        It waits while it is on, plays an input with a time set, and the
        player of that input is known and not playing.
        """

        coordinator = self._entry.runtime_data
        if not coordinator.data.zone(zone_id).power:
            return None
        link = links.get(coordinator.device.zone_source(zone_id) or "")
        if link is None:
            return None
        state = self._hass.states.get(link.entity_id)
        if state is None or state.state not in _STOPPED:
            return None
        return link.off_after

    def _started_with(self, zone_id: str) -> tuple[str | None, float | None]:
        coordinator = self._entry.runtime_data
        return (
            coordinator.device.zone_source(zone_id),
            coordinator.data.zone(zone_id).volume_raw,
        )

    @callback
    def _refresh(self) -> None:
        """Start, keep, start over or end each zone's wait."""

        coordinator = self._entry.runtime_data
        links = self._links()
        self._watch_players(frozenset(link.entity_id for link in links.values()))
        if coordinator.announcing:
            # An announcement switches inputs and volume for a moment only.
            return
        for zone_id in coordinator.data.zones:
            minutes = self._minutes(zone_id, links)
            wait = self._waits.get(zone_id)
            if minutes is None:
                if wait is not None:
                    wait.cancel()
                    del self._waits[zone_id]
                continue
            started_with = (*self._started_with(zone_id), minutes)
            if wait is not None and wait.started_with == started_with:
                continue
            if wait is not None:
                wait.cancel()
            self._waits[zone_id] = _Wait(
                async_call_later(self._hass, minutes * 60, self._waited(zone_id)),
                started_with,
            )

    def _waited(self, zone_id: str) -> Callable[[Any], None]:
        @callback
        def waited(_now: Any) -> None:
            wait = self._waits.pop(zone_id, None)
            if wait is None or self._minutes(zone_id, self._links()) is None:
                return
            if wait.started_with[:2] != self._started_with(zone_id):
                self._refresh()
                return
            target = self._zone_player(zone_id)
            if target is None:
                return
            _LOGGER.info("Nothing played on %s for a while; turning it off", target)
            self._entry.async_create_background_task(
                self._hass, self._async_turn_off(target), f"denonavr_plus idle off {target}"
            )

        return waited

    def _zone_player(self, zone_id: str) -> str | None:
        registry = er.async_get(self._hass)
        return next(
            (
                item.entity_id
                for item in er.async_entries_for_config_entry(registry, self._entry.entry_id)
                if item.domain == MEDIA_PLAYER and item.unique_id.endswith(f"_media_player_{zone_id}")
            ),
            None,
        )

    async def _async_turn_off(self, entity_id: str) -> None:
        """Through the zone's own action, so the logbook and automations see it."""

        try:
            await self._hass.services.async_call(
                MEDIA_PLAYER,
                SERVICE_TURN_OFF,
                {ATTR_ENTITY_ID: entity_id},
                blocking=True,
                context=Context(),
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Could not turn %s off after the quiet while: %s", entity_id, err)
