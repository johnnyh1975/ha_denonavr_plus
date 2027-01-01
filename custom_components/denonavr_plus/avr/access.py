"""Whether the receiver stays on the network in standby, and whether its menus are locked.

Both explain a refusal, so they are only read, never set: with network control
off in standby nothing but the remote switches the receiver on again, and a
lock can shut out the owner.

    /ajax/network/get_config?type=5 ->
        <NetworkControl><Control display="3">1</Control></NetworkControl>
        1: always on, 2: off in standby
    /ajax/globals/get_config?type=11 -> <System>…<MenuLock>2</MenuLock>…</System>
        1: on, 2: off; locked, the receiver grays out every menu but Network
        and General

An AVR-X2600H gave 1 and 2 (tests/fixtures/AVR-X2600H/pages). The other values
follow morphx666/Theater (docs/SETUP-API.md, from an AVR-X1700H).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING
from xml.etree import ElementTree as ET

from .signal_info import xml_root

if TYPE_CHECKING:
    from .transport.webconfig import WebConfigClient

ALWAYS_ON = "always_on"
OFF_IN_STANDBY = "off_in_standby"
NETWORK_CONTROL = {"1": ALWAYS_ON, "2": OFF_IN_STANDBY}
_LOCKED = {"1": True, "2": False}


def _text(root: ET.Element | None, tag: str) -> str:
    return (root.findtext(tag) or "").strip() if root is not None else ""


class AccessController:
    """Reads what keeps the receiver from being reached or changed."""

    def __init__(self, webconfig: WebConfigClient, on_update: Callable[[], None]) -> None:
        self._webconfig = webconfig
        self._on_update = on_update
        #: A value of NETWORK_CONTROL; None while not known.
        self.network_control: str | None = None
        self.menu_locked: bool | None = None

    async def refresh(self) -> None:
        """Read both again; what does not answer keeps its value."""

        answer = await self._webconfig.async_get("network", 5)
        if answer is None and self._webconfig.port is None:
            # No port answered: there is no setup interface to ask again.
            return
        network = xml_root(answer, "NetworkControl")
        system = xml_root(await self._webconfig.async_get("globals", 11), "System")
        before = self.network_control, self.menu_locked
        self.network_control = NETWORK_CONTROL.get(_text(network, "Control"), self.network_control)
        self.menu_locked = _LOCKED.get(_text(system, "MenuLock"), self.menu_locked)
        if before != (self.network_control, self.menu_locked):
            self._on_update()
