"""Which channels arrive and which speakers play: two ways to ask.

The setup interface has a page for it (/ajax/info type 2, signal_info.py). Not
every receiver with a setup interface answers it: an AVR-X2600H gives HTTP 500,
also while sound plays. It tells the same over AppCommand0300.xml
(GetInputSignal and GetActiveSpeaker), by position, as Denon's apps ask for it:

    <param name="inputsigb2" control="2">FL</param>

with 0 for a position without a channel, 1 for one that is possible and silent
and 2 for one that plays (recorded on an AVR-X2600H with stereo and 7.1 sound).
Receivers from 2014 on name both commands in Deviceinfo.xml, so those without a
setup interface are asked, too, when they do.

The page comes first. One refusal proves nothing: the setup interface also
refuses a page it has, now and then.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from .signal_info import (
    AUDIO_FIELDS,
    INPUT_CHANNELS,
    SPEAKER_CHANNELS,
    clean,
    parse_audio,
    xml_root,
)

#: The commands a receiver names in Deviceinfo.xml when it can be asked.
INPUT_COMMAND = "GetInputSignal"
SPEAKER_COMMAND = "GetActiveSpeaker"
#: How often a way has to be refused, and never answered, until the receiver
#: counts as not having it.
REFUSED = 3
#: A position with this value plays.
_PLAYS = "2"


def parse_channels(text: str | None) -> dict[str, str | None] | None:
    """The playing channels from an AppCommand0300 answer, in the page's order.

    None when the answer names no positions, as an empty <rx></rx>. A name that
    is not known here stays, at the end.
    """

    root = xml_root(text, "rx")
    if root is None:
        return None
    values: dict[str, str | None] = dict.fromkeys(AUDIO_FIELDS)
    answered = False
    for field, command, known in (
        ("audio_input_channels", INPUT_COMMAND, INPUT_CHANNELS),
        ("audio_active_speakers", SPEAKER_COMMAND, SPEAKER_CHANNELS),
    ):
        order = list(known.values())
        for cmd in root.findall("cmd"):
            params = cmd.findall("list/param")
            if (cmd.findtext("name") or "").strip() != command or not params:
                continue
            answered = True
            plays = [
                name
                for param in params
                if param.get("control") == _PLAYS and (name := clean(param.text))
            ]
            plays.sort(key=lambda name: order.index(name) if name in order else len(order))
            values[field] = " ".join(plays) or None
    return values if answered else None


class PlayingChannels:
    """Asks for the channels and remembers which way the receiver answers."""

    def __init__(
        self,
        page: Callable[[], Awaitable[str | None]],
        command: Callable[[], Awaitable[str | None]],
    ) -> None:
        self._page = page
        self._command = command
        #: Whether the receiver tells its channels; None while not known.
        self.supported: bool | None = None
        self._refused = 0
        # The page: None while not known, like `supported`.
        self._has_page: bool | None = None
        self._page_refused = 0

    async def async_read(
        self, *, setup_interface: bool, counts: bool
    ) -> dict[str, str | None] | None:
        """The channels now, or None when the receiver does not tell them.

        `counts`: the receiver is awake, so a refusal says something about it.
        """

        values: dict[str, str | None] | None = None
        if setup_interface and self._has_page is not False:
            values = parse_audio(await self._page())
            if values is not None:
                self._has_page = True
        if values is None and not self._has_page:
            values = parse_channels(await self._command())
            if setup_interface and self._has_page is None and (values is not None or counts):
                self._page_refused += 1
                if self._page_refused >= REFUSED:
                    self._has_page = False
        if values is not None:
            self.supported = True
        elif self.supported is None and counts:
            self._refused += 1
            if self._refused >= REFUSED:
                self.supported = False
        return values

    @property
    def over_command(self) -> bool:
        """Whether the channels come over AppCommand0300.xml, not from the page."""

        return bool(self.supported) and not self._has_page
