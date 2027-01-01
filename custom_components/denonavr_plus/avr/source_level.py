"""The level of the input played now (Inputs > Source Level on the receiver).

It evens out inputs that play louder or quieter than the others. There is no
telnet command for it; the setup interface has it for the input the main zone
plays, and only for that one:

    /ajax/inputs/get_config?type=5 ->
        <SourceLevels><SourceLevel display="3">0</SourceLevel></SourceLevels>
    /ajax/inputs/set_config?type=5&data=<SourceLevel>-2</SourceLevel>

Whole dB from -12 to +12. Read on an AVR-X2600H; the range and the write
follow the receiver's own page as described by morphx666/Theater
(docs/SETUP-API.md, from an AVR-X1700H), and the write is not confirmed on a
receiver yet. An AVC-A10H has a level each for the analog and digital sockets
of an input (<AnalogInputs>, <DigitalInputs>), and this one on network sources
only. Those two are left alone: nothing is shown or set while it has them.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from .errors import SettingNotTaken, SetupWriteError
from .refusals import MENU_GRAYED
from .signal_info import xml_root
from .transport.webconfig import async_ask_twice

if TYPE_CHECKING:
    from .transport.webconfig import WebConfigClient

SECTION = "inputs"
TYPE = 5
#: The list of menus of the section, one digit each; 1 is not there.
MENU_TYPE = 1
_NO_MENU = "1"
MIN_DB = -12
MAX_DB = 12
#: As the other setup pages show it: 3 can be set, 2 is grayed.
_SETTABLE = "3"
#: The receiver applies a write a moment later (as for the other setup pages).
WRITE_SETTLE = 0.8


async def _no_wait() -> None:
    """Nothing to wait for."""


class SourceLevelController:
    """Reads and writes the level of the input the main zone plays."""

    def __init__(
        self,
        webconfig: WebConfigClient,
        on_update: Callable[[], None],
        input_settled: Callable[[], Awaitable[None]] = _no_wait,
    ) -> None:
        self._webconfig = webconfig
        self._on_update = on_update
        # Waits until the main zone plays the input it was asked for.
        self._input_settled = input_settled
        #: None until the receiver was asked; False: it has no such setting.
        self.supported: bool | None = None
        #: In dB; None while it is not known for the input played now.
        self.value: int | None = None
        self.settable = False
        # Counts the inputs, so an answer about the one before is dropped.
        self._input = 0

    async def refresh(self) -> bool:
        """Read the level again; no-op on a receiver without it.

        Whether the receiver told about the input played now.
        """

        if self.supported is False:
            return False
        asked = self._input
        root = xml_root(await async_ask_twice(self._webconfig, SECTION, TYPE), "SourceLevels")
        level = root.find("SourceLevel") if root is not None else None
        if self.supported is None:
            # Also with the two levels of the sockets only: which ones the page
            # has depends on the input played at this moment.
            self.supported = root is not None and await self._has_menu()
        if not self.supported or root is None or asked != self._input:
            return False
        value, settable = None, False
        if level is not None:
            try:
                value = int((level.text or "").strip())
            except ValueError:
                value = None
            settable = value is not None and level.get("display") == _SETTABLE
        if (self.value, self.settable) != (value, settable):
            self._show(value, settable)
        return True

    def _show(self, value: int | None, settable: bool) -> None:
        self.value, self.settable = value, settable
        self._on_update()

    async def _has_menu(self) -> bool:
        """Whether the receiver lists the setting; a page can answer without it."""

        menus = xml_root(
            await async_ask_twice(self._webconfig, SECTION, MENU_TYPE), "listSetupMenu"
        )
        # A receiver that does not tell its menus has what it answers for.
        return menus is None or (menus.findtext("SourceLevel") or "").strip() != _NO_MENU

    async def async_input_changed(self, settle: float) -> None:
        """Another input plays: its level is unknown until the receiver has settled."""

        self._input += 1
        current = self._input
        if self.value is not None:
            self.value = None
            self._on_update()
        await asyncio.sleep(settle)
        if current == self._input:
            await self.refresh()

    async def async_set(self, value: float) -> None:
        """Set the level of the input played now, and read what the receiver made of it.

        The page names no input. So this waits for an input just asked for,
        and asks first whether the one played now has the level at all.
        """

        wire = min(MAX_DB, max(MIN_DB, round(value)))
        asked = None
        while asked != self._input:
            await self._input_settled()
            asked = self._input
            known = await self.refresh()
        if not known:
            raise SetupWriteError("source level")
        if not self.settable:
            raise SettingNotTaken("source_level", MENU_GRAYED)
        taken = await self._webconfig.async_set(SECTION, TYPE, f"<SourceLevel>{wire}</SourceLevel>")
        if taken:
            await asyncio.sleep(WRITE_SETTLE)
        # Also after an error: it may have taken the value all the same.
        known = await self.refresh()
        if taken and asked != self._input:
            # Another input plays by now, and its level is read on its own.
            return
        if taken and not known:
            self._show(None, True)
            return
        if not known or self.value != wire:
            raise SetupWriteError("source level")
