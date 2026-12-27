"""A short chime before an announcement (138), as Music Assistant's pre-announce.

With *Chime before announcements* on (Configure → Volume, main zone), HEOS
plays a chime first and the announcement once the chime has ended. The
chime is this integration's own (chime.wav, two tones made for it), served
by Home Assistant at CHIME_PATH; a URL of your own can take its place.
Home Assistant needs a URL the receiver can reach (Settings → System →
Network); without one the announcement plays without the chime.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import DenonAvrCoordinator

_LOGGER = logging.getLogger(__name__)

OPT_ANNOUNCE_CHIME = "announce_chime"
OPT_CHIME_URL = "chime_url"
#: Where Home Assistant serves the chime.
CHIME_PATH = f"/{DOMAIN}/chime.wav"
#: The path needs no sign-in, and Home Assistant signs no URL with a query:
#: this keeps the URL short for the receiver (no authSig).
CHIME_QUERY = "?v=1"
CHIME_FILE = Path(__file__).parent / "chime.wav"
#: How long until HEOS reports the chime playing, and the longest it may play.
CHIME_START_WAIT = 5.0
CHIME_MAX_LENGTH = 10.0
CHIME_POLL = 0.2
_REGISTERED = f"{DOMAIN}_chime_registered"


async def async_register(hass: HomeAssistant) -> None:
    """Serve the chime, once."""

    if hass.data.get(_REGISTERED):
        return
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CHIME_PATH, str(CHIME_FILE), cache_headers=True)]
    )
    hass.data[_REGISTERED] = True


def enabled(options: dict[str, Any]) -> bool:
    """Whether a chime plays before an announcement."""

    main = options.get("main")
    return bool(isinstance(main, dict) and main.get(OPT_ANNOUNCE_CHIME))


def url(hass: HomeAssistant, options: dict[str, Any]) -> str | None:
    """The chime to play before an announcement, or None for none."""

    main = options.get("main")
    section = main if isinstance(main, dict) else {}
    if not section.get(OPT_ANNOUNCE_CHIME):
        return None
    own = str(section.get(OPT_CHIME_URL) or "").strip()
    if own:
        return own
    try:
        return get_url(hass, allow_external=False) + CHIME_PATH + CHIME_QUERY
    except NoURLAvailableError:
        _LOGGER.warning("No URL for the receiver to fetch the chime from; announcing without it")
        return None


async def async_wait_played(coordinator: DenonAvrCoordinator, was_playing: bool) -> None:
    """Until HEOS has played the chime (or the longest it may take).

    With HEOS playing before the chime, the first play still is the old
    stream: the chime starts after the stop between the two.
    """

    def state() -> str | None:
        return coordinator.data.now_playing.state

    async def until(condition: Callable[[str | None], bool]) -> None:
        while not condition(state()):
            await asyncio.sleep(CHIME_POLL)

    try:
        async with asyncio.timeout(CHIME_START_WAIT):
            if was_playing:
                await until(lambda now: now != "play")
            await until(lambda now: now == "play")
        async with asyncio.timeout(CHIME_MAX_LENGTH):
            await until(lambda now: now != "play")
    except TimeoutError:
        _LOGGER.debug("The chime gave no clear start or end; announcing now")
