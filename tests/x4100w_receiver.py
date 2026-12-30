"""An AVR-X4100W: its recorded answers, and levels it takes only with their adjustment on.

As dmutsaers recorded it (tests/fixtures/capability_check/AVR-X4100W.json) and
tried it (discussion 91): PSDIL ? and PSSWL ? answer in two lines, the
adjustment and the level. While the adjustment is OFF, a new level is dropped.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus.avr import backup, command_test
from custom_components.denonavr_plus.avr.transport import GoformClient
from custom_components.denonavr_plus.const import CONFIG_MINOR_VERSION, DOMAIN
from tools.simulate_receiver import Receiver, load

from .fakes import HOST, FakeTelnet, deviceinfo

CHECK = Path(__file__).parent / "fixtures" / "capability_check" / "AVR-X4100W.json"
LEVELS = ("PSDIL", "PSSWL")


async def x4100w_entry(hass: HomeAssistant) -> MockConfigEntry:
    """An AVR-X4100W: its recorded device description, on port 80."""
    with patch.object(
        GoformClient,
        "async_get_device_info",
        AsyncMock(return_value=deviceinfo("AVR-X4100W-Deviceinfo.xml")),
    ):
        entry = MockConfigEntry(
            domain=DOMAIN,
            data={CONF_HOST: HOST, CONF_PORT: 80},
            minor_version=CONFIG_MINOR_VERSION,
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


class X4100W:
    """Its telnet side; `sent` are the commands that set something."""

    entry: MockConfigEntry

    def __init__(self) -> None:
        self._other = Receiver(load(CHECK))
        #: PSDIL and PSSWL -> [adjustment, level], as recorded.
        self.levels = {
            name: [line.removeprefix(f"{name} ") for line in self._other.queries[f"{name} ?"]]
            for name in LEVELS
        }
        self.sent: list[str] = []

    @property
    def device(self) -> Any:
        return self.entry.runtime_data.device

    def answer(self, command: str) -> list[str]:
        name, _, value = command.partition(" ")
        if name not in self.levels:
            return self._other.answer(command)
        state = self.levels[name]
        if value == "?":
            return [f"{name} {item}" for item in state]
        if value in ("ON", "OFF"):
            state[0] = value
        elif state[0] == "ON":
            state[1] = value
        else:
            return []
        return [command]

    async def send(self, telnet: FakeTelnet, command: str) -> None:
        if not command.endswith("?"):
            self.sent.append(command)
        telnet.push(*self.answer(command))

    async def probe(
        self, host: str, queries: list[str], feed: Callable[[str], None], *_: Any, **__: Any
    ) -> None:
        for query in queries:
            for line in self.answer(query):
                feed(line)


@asynccontextmanager
async def x4100w(hass: HomeAssistant) -> AsyncIterator[X4100W]:
    receiver = X4100W()

    async def async_send(self: FakeTelnet, command: str) -> None:
        await receiver.send(self, command)

    with (
        patch.object(FakeTelnet, "async_send", async_send),
        patch("custom_components.denonavr_plus.avr.discovery.async_probe", receiver.probe),
        patch("custom_components.denonavr_plus.avr.device.CONFIRM_WAIT", 0.05),
        patch("custom_components.denonavr_plus.avr.device.REPLY_COLLECT_QUIET", 0.01),
        patch.object(command_test, "CONFIRM_WAIT", 0.05),
        patch.object(command_test, "QUERY_WAIT", 0.05),
        patch.object(command_test, "SETTLE", 0.01),
        patch.object(command_test, "SETTLE_WAIT", 0.1),
        patch.object(backup, "READ_BACK_WAIT", 0.05),
    ):
        receiver.entry = await x4100w_entry(hass)
        FakeTelnet.instances[-1].push("PWON", "ZMON")
        receiver.sent.clear()
        yield receiver
