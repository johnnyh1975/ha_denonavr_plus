"""What the parts of the zone media player share.

DenonAvrMediaPlayer (media_player.py) is split by topic: the linked player
(media_player_linked.py), the media browser, search and play_media
(media_browser.py) and the volume ramp (media_player_ramp.py). Each derives from MediaPlayerBase, so the attributes and
the calls from one part into another are declared once and type checked.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

from homeassistant.components.media_player import MediaPlayerEntity
from homeassistant.core import CALLBACK_TYPE
from homeassistant.helpers.trigger import PluggableAction

from .announcement import Announcement
from .avr.models import ZoneDescriptor, ZoneSnapshot, ZoneState
from .entity import DenonAvrEntity

if TYPE_CHECKING:
    from .media_player import DenonAvrMediaPlayer


class MediaPlayerBase(DenonAvrEntity, MediaPlayerEntity):
    """The state of one zone's media player, shared by its parts."""

    _zone: ZoneDescriptor
    _players: dict[str, DenonAvrMediaPlayer]
    _announcement: Announcement
    _snapshot: ZoneSnapshot | None
    _ramp_task: asyncio.Task[Any] | None
    _sound_mode_words: dict[str, str]
    _linked_tracked: frozenset[str]
    _unsub_linked: CALLBACK_TYPE | None
    _turn_on_action: PluggableAction

    if TYPE_CHECKING:
        # Calls from one part into another; each is defined in exactly one.

        @property
        def _zone_state(self) -> ZoneState: ...

        @property
        def _source_code(self) -> str | None: ...

        @property
        def _model(self) -> str: ...

        @property
        def _announcer(self) -> str | None: ...

        async def _async_announce(self, media_id: str, extra: dict[str, Any]) -> None: ...

        async def _ensure_on(self) -> None: ...

        def _source_target(self, source: str) -> tuple[str | None, Any, Any, Any]: ...

        async def async_select_source(self, source: str) -> None: ...

        def _stop_fading_off(self) -> None: ...
