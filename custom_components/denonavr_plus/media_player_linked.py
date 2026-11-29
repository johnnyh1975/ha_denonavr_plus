"""The linked player part of the zone media player (linked_players.py).

A media player linked to an input (an Apple TV, Music Assistant's player of
the receiver) shows its title, artwork and position on the zone while the
input plays, and takes the zone's transport buttons.
"""

from __future__ import annotations

import logging
from typing import Any
from homeassistant.components.media_player import (
    DOMAIN as MEDIA_PLAYER,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.const import (
    ATTR_SUPPORTED_FEATURES,
    SERVICE_MEDIA_PAUSE,
    SERVICE_MEDIA_STOP,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    Event,
    EventStateChangedData,
    State,
    callback,
)
from homeassistant.helpers.event import async_track_state_change_event
from . import linked_players
from .media_player_base import MediaPlayerBase

_LOGGER = logging.getLogger(__name__)


#: The linked player's states in which its title and artwork are shown.
_LINKED_MEDIA_STATES = {
    MediaPlayerState.PLAYING,
    MediaPlayerState.PAUSED,
    MediaPlayerState.BUFFERING,
}


class LinkedPlayerMixin(MediaPlayerBase):
    """Follow the player linked to the zone's input and pass it the buttons."""

    @callback
    def _track_linked(self) -> None:
        """Listen to the linked players, to show the one of the input that plays."""

        players = frozenset(
            link.entity_id for link in linked_players.links(self._entry_options).values()
        )
        if players == self._linked_tracked:
            return
        self._untrack_linked()
        self._linked_tracked = players
        if players:
            self._unsub_linked = async_track_state_change_event(
                self.hass, sorted(players), self._linked_changed
            )

    @callback
    def _untrack_linked(self) -> None:
        if self._unsub_linked is not None:
            self._unsub_linked()
            self._unsub_linked = None
        self._linked_tracked = frozenset()

    @callback
    def _linked_changed(self, event: Event[EventStateChangedData]) -> None:
        if event.data["entity_id"] == self._input_link:
            self.async_write_ha_state()

    @property
    def _input_link(self) -> str | None:
        """The player linked to the input this zone plays, while it is on."""

        source = self._source_code
        if not self._zone_state.power or source is None:
            return None
        link = linked_players.links_on_wire(self._entry_options, self._device).get(source)
        return link.entity_id if link is not None else None

    @property
    def _linked_entity_id(self) -> str | None:
        """The linked player that speaks for the zone.

        On a network input the network player speaks while it plays and the
        linked player does not, or while the linked player is neither playing
        nor paused: a HEOS favorite or a stream from a phone on that input
        keeps its own title and transport while Music Assistant is idle or
        paused.
        """

        entity_id = self._input_link
        if entity_id is None or self._source_code not in self._device.profile.netaudio.get(
            "sources", []
        ):
            return entity_id
        state = self.hass.states.get(entity_id) if self.hass is not None else None
        if state is not None and state.state in (MediaPlayerState.PLAYING, MediaPlayerState.BUFFERING):
            return entity_id
        now = self.coordinator.data.now_playing
        if now.state == "play":
            # Something else plays on the input (a HEOS favorite, a phone).
            return None
        if state is not None and state.state == MediaPlayerState.PAUSED:
            return entity_id
        return None if now.active else entity_id

    @property
    def _linked(self) -> State | None:
        """The linked player's state, while it can be reached."""

        entity_id = self._linked_entity_id
        if entity_id is None or self.hass is None:
            return None
        state = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        return state

    @property
    def _linked_media(self) -> State | None:
        """The linked player's state while it has something to show."""

        state = self._linked
        return state if state is not None and state.state in _LINKED_MEDIA_STATES else None

    def _linked_attr(self, name: str) -> Any:
        state = self._linked_media
        return state.attributes.get(name) if state is not None else None

    async def _async_call_linked(self, service: str, data: dict[str, Any] | None = None) -> bool:
        """An action on the linked player; False when there is none."""

        state = self._linked
        if state is None:
            return False
        await self.hass.services.async_call(
            MEDIA_PLAYER,
            service,
            {**(data or {}), "entity_id": state.entity_id},
            blocking=True,
            context=self._context,
        )
        return True

    def _linked_left_playing(self, whole: bool) -> list[State]:
        """The linked players that would play on unheard once this zone is off.

        The player of this zone's input, not while another zone stays on
        with it; with the whole receiver going to standby, those of every
        zone that is on. None with the option off.
        """

        if not self._entry_options.get(linked_players.OPT_PAUSE_ON_OFF, True):
            return []
        on_wire = linked_players.links_on_wire(self._entry_options, self._device)
        sources = {
            zone_id: self._device.zone_source(zone_id)
            for zone_id, zone in self.coordinator.data.zones.items()
            if zone.power
        }
        own = sources.get(self._zone.id)
        if whole:
            heard_on: set[str | None] = set()
            leaving = set(sources.values())
        else:
            heard_on = {source for zone_id, source in sources.items() if zone_id != self._zone.id}
            leaving = {own}
        left: list[State] = []
        for source in leaving - heard_on:
            link = on_wire.get(source) if source is not None else None
            state = self.hass.states.get(link.entity_id) if link is not None else None
            if state is not None and linked_players.is_busy(state) and state not in left:
                left.append(state)
        return left

    async def _async_pause_left(self, state: State) -> None:
        """Pause (or stop) it; a player that refuses or hangs does not fail the turn off."""

        features = MediaPlayerEntityFeature(int(state.attributes.get(ATTR_SUPPORTED_FEATURES, 0)))
        if features & MediaPlayerEntityFeature.PAUSE:
            service = SERVICE_MEDIA_PAUSE
        elif features & MediaPlayerEntityFeature.STOP:
            service = SERVICE_MEDIA_STOP
        else:
            return
        # Not waited for: a player that hangs or fails must not hold up or
        # fail the turn off (Home Assistant logs its error).
        await self.hass.services.async_call(
            MEDIA_PLAYER, service, {"entity_id": state.entity_id}, blocking=False, context=self._context
        )
