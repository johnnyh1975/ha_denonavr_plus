"""Whether the main zone plays the input a setting is meant for.

Some settings of the setup interface belong to the input played now and name
none: the source level and the i/p scaler. An input is chosen with one telnet
command, and the receiver confirms it when it has switched. A setting written
in between, as a script does that selects an input and then sets its level,
would go to the input before. So a write waits until the receiver has
confirmed the input it was asked for and has settled on it.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable

from .errors import SetupWriteError
from .transport.telnet import is_query

#: Seconds a receiver may take to confirm an input it was asked for.
CONFIRM_WAIT = 5.0
_STEP = 0.05


class PlayedInput:
    """Follows the main zone's input from the command to the settled receiver."""

    def __init__(self, source: Callable[[], str | None], prefix: str) -> None:
        #: The main zone's input as the receiver reported it last.
        self._source = source
        #: What its command and its report start with (SI).
        self._prefix = prefix
        # The input played when another one was asked for; None without a wait.
        self._left: str | None = None
        self._asked_at = 0.0
        self._settled_at = 0.0

    def note_sent(self, command: str) -> None:
        """A command goes out: one for another input has to be confirmed."""

        if not self._prefix or not command.startswith(self._prefix) or is_query(command):
            return
        played = self._source()
        # Without a report there is nothing to compare the confirmation with.
        if played is not None and command[len(self._prefix) :].strip() != played:
            self._left, self._asked_at = played, time.monotonic()

    def changed(self, settle: float) -> None:
        """Another input plays; the receiver settles on it for so many seconds."""

        self._left = None
        self._settled_at = time.monotonic() + settle

    async def async_settled(self) -> None:
        """Wait for the input asked for; SetupWriteError when it is not confirmed."""

        while True:
            now = time.monotonic()
            # Any other input counts: a receiver may report it by another name.
            if self._left is not None and self._left == self._source():
                if now >= self._asked_at + CONFIRM_WAIT:
                    self._left = None
                    raise SetupWriteError("input not confirmed")
            elif now >= self._settled_at:
                return
            await asyncio.sleep(_STEP)
