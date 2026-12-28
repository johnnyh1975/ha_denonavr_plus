"""An Apple TV, a TV and a music player that play made-up titles.

The covers are drawn here, so no picture of anyone else ends up in the
documentation.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.util import dt as dt_util

FILM = """<svg xmlns="http://www.w3.org/2000/svg" width="600" height="600" viewBox="0 0 600 600">
<defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="#1f3f9e"/><stop offset="1" stop-color="#5b8ba3"/></linearGradient></defs>
<rect width="600" height="600" fill="url(#s)"/><circle cx="440" cy="150" r="46" fill="#ffd88a"/>
<path d="M0 420 L170 220 L300 380 L420 250 L600 440 V600 H0Z" fill="#2c4a52"/>
<path d="M0 520 L220 380 L380 500 L600 400 V600 H0Z" fill="#182a30"/></svg>"""

MUSIC = """<svg xmlns="http://www.w3.org/2000/svg" width="600" height="600" viewBox="0 0 600 600">
<defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="#5b2a86"/><stop offset="1" stop-color="#e0605a"/></linearGradient></defs>
<rect width="600" height="600" fill="url(#s)"/><g fill="none" stroke="#ffd88a" stroke-width="12">
<circle cx="300" cy="300" r="50"/><circle cx="300" cy="300" r="110"/>
<circle cx="300" cy="300" r="170"/><circle cx="300" cy="300" r="230"/></g></svg>"""


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    async_add_entities(
        [
            Player("Apple TV", FILM, MediaType.TVSHOW, "Rivers of the North", 1486, 3120, series="Wild Places"),
            Player("Music player", MUSIC, MediaType.MUSIC, "Northern Lights", 101, 236, artist="The Fjord Ensemble"),
            Player("Living room TV", None, None, None, 0, 0),
        ]
    )


class Player(MediaPlayerEntity):
    """A player whose position moves on, as a real one's does."""

    _attr_should_poll = False
    _attr_volume_level = 0.4
    _attr_is_volume_muted = False
    _attr_supported_features = (
        MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
        | MediaPlayerEntityFeature.SEEK
        | MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.VOLUME_SET
    )

    def __init__(
        self,
        name: str,
        cover: str | None,
        kind: MediaType | None,
        title: str | None,
        position: int,
        duration: int,
        *,
        artist: str | None = None,
        series: str | None = None,
    ) -> None:
        self._attr_name = name
        self._attr_unique_id = f"example_home_{name.lower().replace(' ', '_')}"
        self._attr_device_class = MediaPlayerDeviceClass.TV if title is None else None
        self._cover = cover
        self._attr_media_content_type = kind
        self._attr_media_title = title
        self._attr_media_artist = artist
        self._attr_media_series_title = series
        if series:
            self._attr_media_season, self._attr_media_episode = "1", "3"
        self._attr_media_duration = duration or None
        self._attr_media_position = position if duration else None
        self._attr_media_position_updated_at: datetime | None = dt_util.utcnow() if duration else None
        self._attr_state = MediaPlayerState.PLAYING if title else MediaPlayerState.OFF
        self._attr_media_image_hash = name if cover else None

    async def async_get_media_image(self) -> tuple[bytes | None, str | None]:
        return (self._cover.encode(), "image/svg+xml") if self._cover else (None, None)

    async def async_media_play(self) -> None:
        self._attr_state = MediaPlayerState.PLAYING
        self._attr_media_position_updated_at = dt_util.utcnow() - timedelta(seconds=1)
        self.async_write_ha_state()

    async def async_media_pause(self) -> None:
        self._attr_state = MediaPlayerState.PAUSED
        self.async_write_ha_state()

    async def async_media_next_track(self) -> None:
        """One title is enough for a picture."""

    async def async_media_previous_track(self) -> None:
        """One title is enough for a picture."""

    async def async_turn_on(self) -> None:
        await self.async_media_play()

    async def async_turn_off(self) -> None:
        self._attr_state = MediaPlayerState.OFF
        self.async_write_ha_state()

    async def async_set_volume_level(self, volume: float) -> None:
        self._attr_volume_level = volume
        self.async_write_ha_state()
