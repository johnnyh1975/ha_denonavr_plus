"""Tests for media_browser.py: browse, search, play_media and the HEOS queue."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, PropertyMock, patch

import pytest
from homeassistant.components.media_player import (
    BrowseError,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
)

from .common import entity_id
from .common_media import _APPLE_TV, _MASS, _heos_state, _link, _push
from .fakes import FakeTelnet


class _BrowsingPlayer(MediaPlayerEntity):
    """A linked player with a media browser, as an Apple TV or a Chromecast has."""

    _attr_name = "Apple TV"
    _attr_should_poll = False
    _attr_state = MediaPlayerState.IDLE
    _attr_supported_features = (
        MediaPlayerEntityFeature.BROWSE_MEDIA
        | MediaPlayerEntityFeature.PLAY_MEDIA
        | MediaPlayerEntityFeature.PLAY
    )

    def __init__(self) -> None:
        self.entity_id = _APPLE_TV
        self.played: list[tuple[str, str, dict[str, Any]]] = []

    async def async_browse_media(
        self, media_content_type: Any = None, media_content_id: str | None = None
    ) -> Any:
        from homeassistant.components.media_player import BrowseMedia, MediaClass

        if media_content_id == "apps":
            return BrowseMedia(
                media_class=MediaClass.DIRECTORY,
                media_content_id="apps",
                media_content_type="apps",
                title="Apps",
                can_play=False,
                can_expand=True,
                children=[
                    BrowseMedia(
                        media_class=MediaClass.APP,
                        media_content_id="com.example.tv",
                        media_content_type="app",
                        title="TV",
                        can_play=True,
                        can_expand=False,
                        thumbnail="/api/media_player_proxy/media_player.apple_tv/browse_media/app/1",
                    )
                ],
            )
        return BrowseMedia(
            media_class=MediaClass.DIRECTORY,
            media_content_id="",
            media_content_type="",
            title="Apple TV",
            can_play=False,
            can_expand=True,
            children=[
                BrowseMedia(
                    media_class=MediaClass.DIRECTORY,
                    media_content_id="apps",
                    media_content_type="apps",
                    title="Apps",
                    can_play=False,
                    can_expand=True,
                )
            ],
        )

    async def async_play_media(self, media_type: Any, media_id: str, **kwargs: Any) -> None:
        self.played.append((str(media_type), media_id, kwargs))


class _SearchingPlayer(_BrowsingPlayer):
    """A linked player that searches its library, as Music Assistant's does."""

    _attr_name = "Music Assistant"
    _attr_supported_features = (
        MediaPlayerEntityFeature.BROWSE_MEDIA
        | MediaPlayerEntityFeature.PLAY_MEDIA
        | MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.SEARCH_MEDIA
    )

    def __init__(self, entity_id: str, fails: bool = False) -> None:
        super().__init__()
        self.entity_id = entity_id
        self.fails = fails
        self.queries: list[str] = []

    async def async_search_media(self, query: Any) -> Any:
        from homeassistant.components.media_player import (
            BrowseMedia,
            MediaClass,
            SearchMedia,
        )

        self.queries.append(query.search_query)
        if self.fails:
            raise HomeAssistantError("library not reachable")
        return SearchMedia(
            result=[
                BrowseMedia(
                    media_class=MediaClass.ARTIST,
                    media_content_id="library://artist/1",
                    media_content_type="artist",
                    title="Queen",
                    can_play=True,
                    can_expand=True,
                )
            ]
        )

    async def async_play_media(self, media_type: Any, media_id: str, **kwargs: Any) -> None:
        self.played.append((str(media_type), media_id, kwargs))


async def _browsing_player(hass: HomeAssistant) -> _BrowsingPlayer:
    from homeassistant.components.media_player import DATA_COMPONENT

    player = _BrowsingPlayer()
    await hass.data[DATA_COMPONENT].async_add_entities([player])
    await hass.async_block_till_done()
    return player


def _player(hass: HomeAssistant, entity: str) -> Any:
    return next(
        item
        for item in hass.data["entity_components"]["media_player"].entities
        if item.entity_id == entity
    )


async def test_the_browser_offers_sources_and_home_assistant_media(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.components.media_player import BrowseMedia
    from homeassistant.setup import async_setup_component

    from custom_components.denonavr_plus.media_player import DenonAvrMediaPlayer

    assert await async_setup_component(hass, "media_source", {})
    main = entity_id(hass, loaded_entry, "media_player_main")
    entity = next(
        item
        for item in hass.data["entity_components"]["media_player"].entities
        if item.entity_id == main
    )
    assert isinstance(entity, DenonAvrMediaPlayer)
    media = BrowseMedia(
        media_class="directory",
        media_content_id="media-source://",
        media_content_type="",
        title="Media",
        can_play=False,
        can_expand=True,
    )
    with patch(
        "custom_components.denonavr_plus.media_player.media_source.async_browse_media",
        AsyncMock(return_value=media),
    ):
        root = await entity.async_browse_media()
    ids = [child.media_content_id for child in root.children or []]
    assert "sources" in ids
    assert any(content_id.startswith("media-source://") for content_id in ids)
    # Folders without a picture show the integration's logo (brand/).
    logo = "/api/brands/integration/denonavr_plus/logo.png"
    assert root.thumbnail == logo
    assert next(c for c in root.children or [] if c.media_content_id == "sources").thumbnail == logo
    sources = await entity.async_browse_media(None, "sources")
    assert isinstance(sources, BrowseMedia)
    assert any(
        child.media_content_id == "source/CD" for child in sources.children or []
    )

    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    await hass.services.async_call(
        "media_player",
        "play_media",
        {
            "entity_id": main,
            "media_content_type": "channel",
            "media_content_id": "source/CD",
        },
        blocking=True,
    )
    assert "SICD" in telnet.sent


async def test_a_url_goes_to_heos(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from .fakes import FakeHeos

    main = entity_id(hass, loaded_entry, "media_player_main")
    await hass.services.async_call(
        "media_player",
        "play_media",
        {
            "entity_id": main,
            "media_content_type": "music",
            "media_content_id": "http://example.com/stream.mp3",
        },
        blocking=True,
    )
    assert ("url", "http://example.com/stream.mp3") in FakeHeos.instances[-1].calls


async def test_a_url_with_a_line_break_is_refused(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.exceptions import ServiceValidationError

    from .fakes import FakeHeos

    main = entity_id(hass, loaded_entry, "media_player_main")
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": main,
                "media_content_type": "music",
                "media_content_id": "http://example.com/a.mp3\nheos://system/reboot",
            },
            blocking=True,
        )
    assert err.value.translation_key == "play_url_invalid"
    assert not [call for call in FakeHeos.instances[-1].calls if call[0] == "url"]


async def test_quick_selects_and_home_assistant_media_play(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from types import SimpleNamespace

    from homeassistant.components.media_player import BrowseMedia

    from .fakes import FakeHeos

    device = loaded_entry.runtime_data.device
    device.discovery.quick_select_names = {1: "Kino", 2: "Radio"}
    main = entity_id(hass, loaded_entry, "media_player_main")
    entity = next(
        item
        for item in hass.data["entity_components"]["media_player"].entities
        if item.entity_id == main
    )
    folder = await entity.async_browse_media(None, "quick_select")
    assert [child.title for child in folder.children or []] == ["Kino", "Radio"]
    stub = BrowseMedia(
        media_class="directory",
        media_content_id="media-source://media_source",
        media_content_type="",
        title="Media",
        can_play=False,
        can_expand=True,
    )
    with patch(
        "custom_components.denonavr_plus.media_player.media_source.async_browse_media",
        AsyncMock(return_value=stub),
    ):
        assert (
            await entity.async_browse_media(None, "media-source://media_source")
        ) is stub

    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    await hass.services.async_call(
        "media_player",
        "play_media",
        {
            "entity_id": main,
            "media_content_type": "music",
            "media_content_id": "quick_select/2",
        },
        blocking=True,
    )
    assert "MSQUICK2" in telnet.sent

    # Home Assistant's media (a TTS message, say) resolves to a URL for HEOS.
    with patch(
        "custom_components.denonavr_plus.media_player.media_source.async_resolve_media",
        AsyncMock(
            return_value=SimpleNamespace(
                url="http://192.0.2.1:8123/api/tts_proxy/x.mp3"
            )
        ),
    ):
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": main,
                "media_content_type": "music",
                "media_content_id": "media-source://tts/x",
            },
            blocking=True,
        )
    assert ("url", "http://192.0.2.1:8123/api/tts_proxy/x.mp3") in FakeHeos.instances[
        -1
    ].calls


async def test_the_browser_recalls_a_tuner_preset(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.exceptions import ServiceValidationError

    await _push(hass, "PWON", "ZMON", "SITUNER")
    main = entity_id(hass, loaded_entry, "media_player_main")
    entity = _player(hass, main)
    with patch(
        "custom_components.denonavr_plus.media_player.media_source.async_browse_media",
        AsyncMock(side_effect=BrowseError),
    ):
        root = await entity.async_browse_media()
    assert "tuner_presets" in [child.media_content_id for child in root.children or []]
    folder = await entity.async_browse_media(None, "tuner_presets")
    codes = [child.title for child in folder.children or []]
    assert (codes[0], codes[-1], len(codes)) == ("01", "56", 56)

    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    await hass.services.async_call(
        "media_player",
        "play_media",
        {
            "entity_id": main,
            "media_content_type": "channel",
            "media_content_id": "tuner_preset/05",
        },
        blocking=True,
    )
    assert telnet.sent == ["TPAN05"]
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": main,
                "media_content_type": "channel",
                "media_content_id": "tuner_preset/99",
            },
            blocking=True,
        )


async def test_play_media_turns_the_zone_on_first(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _push(hass, "PWON", "ZMOFF")
    main = entity_id(hass, loaded_entry, "media_player_main")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()

    async def answer() -> None:
        for _ in range(100):
            if "ZMON" in telnet.sent:
                telnet.push("ZMON")
                return
            await asyncio.sleep(0.01)

    task = asyncio.create_task(answer())
    with patch("custom_components.denonavr_plus.media_player.TURN_ON_SETTLE", 0):
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": main,
                "media_content_type": "channel",
                "media_content_id": "source/CD",
            },
            blocking=True,
        )
    await task
    assert telnet.sent == ["ZMON", "SICD"]

    # A zone that does not report on in time still gets the command.
    await _push(hass, "ZMOFF")
    telnet.sent.clear()
    with patch("custom_components.denonavr_plus.media_player.TURN_ON_WAIT", 0.05):
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": main,
                "media_content_type": "channel",
                "media_content_id": "source/CD",
            },
            blocking=True,
        )
    assert telnet.sent == ["ZMON", "SICD"]


async def test_home_assistant_media_sits_next_to_the_receivers_folders(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.components.media_source import BrowseMediaSource

    child = BrowseMediaSource(
        domain="tts",
        identifier=None,
        media_class="app",
        media_content_type="",
        title="Text to speech",
        can_play=False,
        can_expand=True,
    )
    overview = BrowseMediaSource(
        domain=None,
        identifier=None,
        media_class="directory",
        media_content_type="",
        title="Media",
        can_play=False,
        can_expand=True,
        children=[child],
    )
    entity = _player(hass, entity_id(hass, loaded_entry, "media_player_main"))
    with patch(
        "custom_components.denonavr_plus.media_player.media_source.async_browse_media",
        AsyncMock(return_value=overview),
    ):
        root = await entity.async_browse_media()
    assert [item.title for item in root.children or []][-1] == "Text to speech"


async def test_zone_2_browses_and_plays_its_own_items(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    """Zone 2 has its own quick selects (Z2QUICK), sources and tuner presets; URLs stay on main."""
    from homeassistant.exceptions import ServiceValidationError

    from .common import x2000_entry

    entry = await x2000_entry(hass)
    device = entry.runtime_data.device
    device.discovery.quick_select_names = {1: "Kino", 2: "Radio"}
    zone2 = entity_id(hass, entry, "media_player_zone2")
    player = _player(hass, zone2)
    root = await player.async_browse_media()
    ids = [child.media_content_id for child in root.children or []]
    assert ids[:2] == ["quick_select", "sources"]
    assert not any(content_id.startswith("media-source://") for content_id in ids)
    folder = await player.async_browse_media(None, "quick_select")
    assert [child.title for child in folder.children or []] == [
        "Quick Select 1",
        "Quick Select 2",
    ]

    telnet = FakeTelnet.instances[-1]
    telnet.connected = True
    telnet.sent.clear()
    await hass.services.async_call(
        "media_player",
        "play_media",
        {
            "entity_id": zone2,
            "media_content_type": "playlist",
            "media_content_id": "quick_select/2",
        },
        blocking=True,
    )
    assert telnet.sent == ["Z2QUICK2"]
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": zone2,
                "media_content_type": "playlist",
                "media_content_id": "quick_select/9",
            },
            blocking=True,
        )


async def test_a_url_plays_on_the_main_zone_only(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.exceptions import ServiceValidationError

    zone2 = entity_id(hass, loaded_entry, "media_player_zone2")
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": zone2,
                "media_content_type": "music",
                "media_content_id": "http://example.com/a.mp3",
            },
            blocking=True,
        )
    assert err.value.translation_key == "play_url_main_zone"


async def test_heos_music_and_favorites_on_a_heos_receiver(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """HEOS sources in the browser, favorites in the source menu, enqueue options."""
    from homeassistant.components.media_player import MediaPlayerEntityFeature

    from .fakes import FakeHeos

    heos = FakeHeos.instances[-1]
    heos.connected = True
    heos.favorites = ["Bayern 3", "CD"]
    await _push(hass, "PWON", "ZMON", "SICD")
    main = entity_id(hass, loaded_entry, "media_player_main")
    state = hass.states.get(main)
    assert MediaPlayerEntityFeature(state.attributes["supported_features"]) & (
        MediaPlayerEntityFeature.MEDIA_ENQUEUE
    )
    # A favorite named like an input stays out of the menu.
    assert state.attributes["source_list"][-1] == "Bayern 3"
    assert state.attributes["source_list"].count("CD") == 1

    entity = _player(hass, main)
    with patch(
        "custom_components.denonavr_plus.media_player.media_source.async_browse_media",
        AsyncMock(side_effect=BrowseError),
    ):
        root = await entity.async_browse_media()
    assert "heos" in [child.media_content_id for child in root.children or []]
    sources = await entity.async_browse_media(None, "heos")
    assert [child.title for child in sources.children or []] == ["Favorites", "Queue"]

    await hass.services.async_call(
        "media_player",
        "select_source",
        {"entity_id": main, "source": "Bayern 3"},
        blocking=True,
    )
    await hass.services.async_call(
        "media_player",
        "play_media",
        {
            "entity_id": main,
            "media_content_type": "music",
            "media_content_id": "heos_container/1024/a%261/Album",
            "enqueue": "next",
        },
        blocking=True,
    )
    assert heos.calls[-2:] == [
        ("play_preset", 1),
        ("add_to_queue", (1024, "a&1", 2, None)),
    ]

    # Without the HEOS link there is nothing to browse or play from it.
    heos.connected = False
    with pytest.raises(BrowseError):
        await entity.async_browse_media(None, "heos")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": main,
                "media_content_type": "music",
                "media_content_id": "heos_favorite/1",
            },
            blocking=True,
        )


async def test_search_finds_by_name_for_voice(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Assist's "play Kino on the receiver": search, then the first result plays."""
    from homeassistant.components.media_player import MediaClass, SearchMediaQuery

    from .fakes import FakeHeos

    device = loaded_entry.runtime_data.device
    device.discovery.quick_select_names = {1: "Kino", 2: "Kinoabend Spezial"}
    heos = FakeHeos.instances[-1]
    heos.connected = True
    heos.favorites = ["Radio Kino"]
    entity = _player(hass, entity_id(hass, loaded_entry, "media_player_main"))
    found = await entity.async_search_media(SearchMediaQuery(search_query=" kino "))
    assert [item.media_content_id for item in found.result] == [
        "quick_select/1",
        "quick_select/2",
        "heos_favorite/1",
    ]
    found = await entity.async_search_media(
        SearchMediaQuery(search_query="kino", media_filter_classes=[MediaClass.CHANNEL])
    )
    assert [item.title for item in found.result] == ["Radio Kino"]
    found = await entity.async_search_media(SearchMediaQuery(search_query="cd"))
    assert [item.media_content_id for item in found.result] == ["source/CD"]
    assert (
        await entity.async_search_media(SearchMediaQuery(search_query=""))
    ).result == []


async def test_favorites_and_quick_selects_play_by_name(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """As the HEOS integration takes them: media_content_type favorite or quick_select."""
    from homeassistant.exceptions import ServiceValidationError

    from .fakes import FakeHeos

    device = loaded_entry.runtime_data.device
    device.discovery.quick_select_names = {1: "Kino", 2: "Radio"}
    heos = FakeHeos.instances[-1]
    heos.connected = True
    heos.favorites = ["Bayern 3", "Klassik"]
    main = entity_id(hass, loaded_entry, "media_player_main")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    for media_type, media_id in (
        ("favorite", "Klassik"),
        ("favorite", "1"),
        ("quick_select", "Radio"),
        ("quick_select", "1"),
    ):
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": main,
                "media_content_type": media_type,
                "media_content_id": media_id,
            },
            blocking=True,
        )
    assert heos.calls[-2:] == [("play_preset", 2), ("play_preset", 1)]
    assert telnet.sent == ["MSQUICK2", "MSQUICK1"]
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": main,
                "media_content_type": "favorite",
                "media_content_id": "Nope",
            },
            blocking=True,
        )


async def test_the_heos_queue_and_what_plays_from_where(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Service and station of HEOS, the queue in the browser and as actions, clearing it."""
    from homeassistant.components.media_player import MediaPlayerEntityFeature

    from custom_components.denonavr_plus.const import DOMAIN

    from .fakes import FakeHeos

    heos = FakeHeos.instances[-1]
    heos.connected = True
    await _push(hass, "PWON", "ZMON", "SINET")
    station = _heos_state("play") | {"service": "TuneIn", "station": "Bayern 3"}
    heos.on_update(station)
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()
    main = entity_id(hass, loaded_entry, "media_player_main")
    state = hass.states.get(main)
    assert state.attributes["app_name"] == "TuneIn"
    assert state.attributes["media_channel"] == "Bayern 3"
    assert state.attributes["media_content_type"] == "channel"
    assert MediaPlayerEntityFeature(state.attributes["supported_features"]) & (
        MediaPlayerEntityFeature.CLEAR_PLAYLIST
    )

    entity = _player(hass, main)
    queue = await entity.async_browse_media(None, "heos_queue")
    assert [(c.title, c.media_content_id) for c in queue.children or []] == [
        ("Song – Band", "heos_queue/1"),
        ("Other", "heos_queue/2"),
    ]
    await hass.services.async_call(
        "media_player",
        "play_media",
        {"entity_id": main, "media_content_type": "queue", "media_content_id": "2"},
        blocking=True,
    )
    await hass.services.async_call(
        "media_player", "clear_playlist", {"entity_id": main}, blocking=True
    )
    response = await hass.services.async_call(
        DOMAIN, "get_queue", {"entity_id": main}, blocking=True, return_response=True
    )
    assert [item["queue_id"] for item in response[main]["items"]] == [1, 2]
    await hass.services.async_call(
        DOMAIN,
        "remove_from_queue",
        {"entity_id": main, "queue_ids": [2]},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        "move_queue_item",
        {"entity_id": main, "queue_ids": [1], "destination": 2},
        blocking=True,
    )
    assert heos.calls[-4:] == [
        ("play_queue", 2),
        ("clear_queue", None),
        ("remove_from_queue", [2]),
        ("move_queue_item", ([1], 2)),
    ]

    # A failing HEOS command is reported, and zone 2 has no queue.
    with (
        patch.object(heos, "async_clear_queue", AsyncMock(side_effect=TimeoutError)),
        pytest.raises(HomeAssistantError),
    ):
        await hass.services.async_call(
            "media_player", "clear_playlist", {"entity_id": main}, blocking=True
        )
    zone2 = entity_id(hass, loaded_entry, "media_player_zone2")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            "get_queue",
            {"entity_id": zone2},
            blocking=True,
            return_response=True,
        )


async def test_the_browser_has_the_linked_players_media(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.components.media_player import DATA_COMPONENT

    await _browsing_player(hass)
    # A linked player without a browser gets no folder.
    hass.states.async_set("media_player.streamer", "idle", {"supported_features": 1})
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={
            **loaded_entry.options,
            "linked_players": {
                "DVD": {"player": _APPLE_TV},
                "CD": {"player": "media_player.streamer"},
                # The same player on a second input: one folder.
                "GAME": {"player": _APPLE_TV},
            },
        },
    )
    await hass.async_block_till_done()
    main = entity_id(hass, loaded_entry, "media_player_main")
    player = hass.data[DATA_COMPONENT].get_entity(main)
    assert player is not None
    root = await player.async_browse_media()
    linked = [child for child in root.children or [] if child.media_content_id.startswith("linked:")]
    assert [(child.title, child.media_content_id) for child in linked] == [
        ("Apple TV (DVD)", "linked:DVD|")
    ]
    top = await player.async_browse_media("", "linked:DVD|")
    assert [child.media_content_id for child in top.children or []] == ["linked:DVD|apps"]
    apps = await player.async_browse_media("apps", "linked:DVD|apps")
    app = (apps.children or [])[0]
    assert app.media_content_id == "linked:DVD|com.example.tv"
    assert app.media_content_type == "app" and app.can_play
    assert app.thumbnail.startswith("/api/media_player_proxy/media_player.apple_tv/")


async def test_playing_a_linked_players_media_switches_to_its_input(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    linked = await _browsing_player(hass)
    _link(hass, loaded_entry)
    await _push(hass, "PWON", "ZMON", "SICD")
    main = entity_id(hass, loaded_entry, "media_player_main")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    await hass.services.async_call(
        "media_player",
        "play_media",
        {
            "entity_id": main,
            "media_content_type": "app",
            "media_content_id": "linked:DVD|com.example.tv",
            "enqueue": "add",
        },
        blocking=True,
    )
    assert "SIDVD" in telnet.sent
    assert [played[:2] for played in linked.played] == [("app", "com.example.tv")]
    assert linked.played[0][2]["enqueue"] == "add"


async def test_a_gone_linked_player_is_a_clear_error(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.components.media_player import DATA_COMPONENT, BrowseError

    main = entity_id(hass, loaded_entry, "media_player_main")
    player = hass.data[DATA_COMPONENT].get_entity(main)
    assert player is not None
    with pytest.raises(BrowseError) as raised:
        await player.async_browse_media("", "linked:DVD|")
    assert raised.value.translation_key == "linked_player_gone"
    with pytest.raises(ServiceValidationError) as failed:
        await hass.services.async_call(
            "media_player",
            "play_media",
            {"entity_id": main, "media_content_type": "app", "media_content_id": "linked:DVD|x"},
            blocking=True,
        )
    assert failed.value.translation_key == "linked_player_gone"


async def test_a_linked_player_that_is_gone_is_an_error_before_switching(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    _link(hass, loaded_entry)
    await _push(hass, "PWON", "ZMON", "SICD")
    main = entity_id(hass, loaded_entry, "media_player_main")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    with pytest.raises(ServiceValidationError) as failed:
        await hass.services.async_call(
            "media_player",
            "play_media",
            {"entity_id": main, "media_content_type": "app", "media_content_id": "linked:DVD|x"},
            blocking=True,
        )
    assert failed.value.translation_key == "linked_player_gone"
    assert telnet.sent == []


async def test_a_failing_linked_browser_is_a_browse_error(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.components.media_player import DATA_COMPONENT

    linked = await _browsing_player(hass)
    _link(hass, loaded_entry)
    await hass.async_block_till_done()
    main = entity_id(hass, loaded_entry, "media_player_main")
    player = hass.data[DATA_COMPONENT].get_entity(main)
    assert player is not None
    with patch.object(type(linked), "async_browse_media", side_effect=NotImplementedError):
        with pytest.raises(BrowseError):
            await player.async_browse_media("", "linked:DVD|")
    with patch.object(
        type(linked), "async_browse_media", side_effect=HomeAssistantError("offline")
    ):
        with pytest.raises(BrowseError, match="offline"):
            await player.async_browse_media("", "linked:DVD|")
    # A player without a browser of its own.
    linked._attr_supported_features = MediaPlayerEntityFeature.PLAY
    with pytest.raises(BrowseError) as gone:
        await player.async_browse_media("", "linked:DVD|")
    assert gone.value.translation_key == "linked_player_gone"


async def test_zone_2_gets_no_folder_for_an_input_it_does_not_offer(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.components.media_player import DATA_COMPONENT

    await _browsing_player(hass)
    _link(hass, loaded_entry)
    await hass.async_block_till_done()
    zone2 = hass.data[DATA_COMPONENT].get_entity(entity_id(hass, loaded_entry, "media_player_zone2"))
    assert zone2 is not None
    with patch.object(type(zone2), "source_list", new_callable=PropertyMock, return_value=["CD"]):
        root = await zone2.async_browse_media()
    assert not [c for c in root.children or [] if c.media_content_id.startswith("linked:")]


async def test_voice_finds_music_assistants_library_through_the_receiver(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """"Play Queen on the receiver": the linked library is searched and plays on its input."""
    from homeassistant.components.media_player import DATA_COMPONENT, SearchMediaQuery

    from .fakes import FakeHeos

    mass = _SearchingPlayer(_MASS)
    broken = _SearchingPlayer("media_player.broken_library", fails=True)
    await hass.data[DATA_COMPONENT].async_add_entities([mass, broken])
    device = loaded_entry.runtime_data.device
    device.discovery.quick_select_names = {1: "Queen Night"}
    heos = FakeHeos.instances[-1]
    heos.connected = True
    heos.favorites = ["Best of Queen"]
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={
            **loaded_entry.options,
            "linked_players": {
                "NETWORK": {"player": _MASS, "follow": False, "full_volume": False},
                # A second input with the same player is searched once.
                "GAME": {"player": _MASS, "follow": False, "full_volume": False},
                # A player that fails is left out, not the whole search.
                "DVD": {"player": "media_player.broken_library", "follow": False, "full_volume": False},
            },
        },
    )
    await hass.async_block_till_done()
    await _push(hass, "PWON", "ZMON", "SICD")
    main = entity_id(hass, loaded_entry, "media_player_main")
    player = hass.data[DATA_COMPONENT].get_entity(main)
    assert player is not None
    found = await player.async_search_media(SearchMediaQuery(search_query="queen"))
    assert [item.media_content_id for item in found.result] == [
        "quick_select/1",
        "linked:NETWORK|library://artist/1",
        "heos_favorite/1",
    ]
    assert mass.queries == ["queen"] and broken.queries == ["queen"]
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    await hass.services.async_call(
        "media_player",
        "play_media",
        {
            "entity_id": main,
            "media_content_type": "artist",
            "media_content_id": "linked:NETWORK|library://artist/1",
        },
        blocking=True,
    )
    assert "SINET" in telnet.sent
    assert [played[:2] for played in mass.played] == [("artist", "library://artist/1")]


async def test_a_linked_search_that_breaks_leaves_the_others(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.components.media_player import DATA_COMPONENT, SearchMediaQuery

    class _Odd(_SearchingPlayer):
        async def async_search_media(self, query: Any) -> Any:
            self.queries.append(query.search_query)
            if self.entity_id.endswith("raises"):
                raise ValueError("unexpected")
            return None

    raises = _Odd("media_player.raises")
    nothing = _Odd("media_player.nothing")
    mass = _SearchingPlayer(_MASS)
    await hass.data[DATA_COMPONENT].async_add_entities([raises, nothing, mass])
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={
            **loaded_entry.options,
            "linked_players": {
                "DVD": {"player": "media_player.raises", "follow": False, "full_volume": False},
                "GAME": {"player": "media_player.nothing", "follow": False, "full_volume": False},
                "NETWORK": {"player": _MASS, "follow": False, "full_volume": False},
            },
        },
    )
    await hass.async_block_till_done()
    player = hass.data[DATA_COMPONENT].get_entity(entity_id(hass, loaded_entry, "media_player_main"))
    assert player is not None
    found = await player.async_search_media(SearchMediaQuery(search_query="queen"))
    assert [item.media_content_id for item in found.result] == ["linked:NETWORK|library://artist/1"]
    assert raises.queries == ["queen"] and nothing.queries == ["queen"]




async def test_tuner_presets_carry_their_names_and_are_found_by_them(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """OPTPN ? names the presets (Marantz Cinema 60): browse "01 MNM", say "play MNM"."""
    from homeassistant.components.media_player import SearchMediaQuery

    await _push(hass, "PWON", "ZMON", "SITUNER", "OPTPN01         MNM     ", "OPTPN14         009010")
    main = entity_id(hass, loaded_entry, "media_player_main")
    entity = _player(hass, main)
    folder = await entity.async_browse_media(None, "tuner_presets")
    titles = [child.title for child in folder.children or []]
    assert titles[:3] == ["01 MNM", "02", "03"]
    assert titles[13] == "14 FM 90.10 MHz"
    found = await entity.async_search_media(SearchMediaQuery(search_query="mnm"))
    assert [item.media_content_id for item in found.result] == ["tuner_preset/01"]
