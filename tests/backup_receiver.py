"""A receiver to back up and restore: recorded answers that change with what is written.

Telnet is the simulated receiver of tools/simulate_receiver.py with the
capability check of an AVC-X4700H. The setup interface is a recorded
AVC-X3900H's, but its graphic EQ is made up: no recording has a curve.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Any
from unittest.mock import patch

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus.avr import backup, command_test
from custom_components.denonavr_plus.avr.transport.webconfig import WebConfigClient
from custom_components.denonavr_plus.const import CONFIG_MINOR_VERSION, DOMAIN
from tools.simulate_receiver import Receiver, load

from .fakes import HOST, FakeTelnet
from .setup_api import FakeSetupApi, get, recorded, set_

CHECK = Path(__file__).parent / "fixtures" / "capability_check" / "AVC-X4700H-3.139.175.json"


#: Made up, in the form avr/graphic_eq.py documents: each speaker its own
#: curve, front left and center selectable.
GRAPHIC_EQ = (
    "<GraphicEQ><SpeakerSelection>2</SpeakerSelection><SelectableSpeaker><Each>313</Each></SelectableSpeaker>"
    "<AdjustEQ><Channel>0</Channel>"
    + "".join(f"<Eq{band}Hz>0</Eq{band}Hz>" for band in ("63", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"))
    + "</AdjustEQ></GraphicEQ>"
)


class SetupApi(FakeSetupApi):
    """Keeps a graphic EQ curve per channel."""

    def __init__(self) -> None:
        super().__init__(recorded("AVC-X3900H") | {("audio", 10): GRAPHIC_EQ})
        self.curves: dict[str, str] = {}

    async def async_get(
        self, section: str, type_id: int, extra: dict[str, str] | None = None
    ) -> str | None:
        document = await super().async_get(section, type_id, extra)
        if document is None or (section, type_id) != ("audio", 10):
            return document
        channel = (extra or {}).get("opt1", "0")
        document = re.sub(r"<Channel>\d+</Channel>", f"<Channel>{channel}</Channel>", document)
        for tag, value in re.findall(r"<(Eq\w+Hz)>(-?\d+)<", self.curves.get(channel, "")):
            document = re.sub(rf"<{tag}>[^<]*<", f"<{tag}>{value}<", document)
        return document

    def _apply(self, section: str, type_id: int, xml: str) -> None:
        if channel := re.search(r"<Channel>(\d+)</Channel>", xml):
            self.curves[channel.group(1)] = xml
        else:
            super()._apply(section, type_id, xml)


class BackupReceiver:
    """The receiver and its entry; `refused` are commands it does not take."""

    entry: MockConfigEntry

    def __init__(self) -> None:
        self.state = Receiver(load(CHECK))
        self.api = SetupApi()
        self.refused: tuple[str, ...] = ()
        #: Called before each command is answered.
        self.on_command: Any = None

    @property
    def device(self) -> Any:
        return self.entry.runtime_data.device

    @property
    def telnet(self) -> FakeTelnet:
        return FakeTelnet.instances[-1]

    def written(self) -> list[str]:
        """The commands that set something, in the order they came."""

        return [item for item in self.telnet.sent if not item.endswith("?")]

    def turn(self, *lines: str) -> None:
        """Someone changes settings at the receiver, which reports them."""

        for line in lines:
            self.telnet.push(*self.state.set(line))

    async def answer(self, telnet: FakeTelnet, command: str) -> None:
        telnet.sent.append(command)
        if self.on_command is not None:
            self.on_command(command)
        if telnet.connected and not command.startswith(self.refused or ("\0",)):
            telnet.push(*self.state.answer(command))


@contextmanager
def _patched(receiver: BackupReceiver) -> Iterator[None]:
    async def async_send(self: FakeTelnet, command: str) -> None:
        await receiver.answer(self, command)

    with (
        patch.object(FakeTelnet, "async_send", async_send),
        patch.object(WebConfigClient, "async_get", get(receiver.api)),
        patch.object(WebConfigClient, "async_set", set_(receiver.api)),
        patch.object(command_test, "SETTLE", 0.01),
        patch.object(command_test, "SETTLE_WAIT", 0.1),
        patch.object(backup, "READ_BACK_WAIT", 0.05),
        patch("custom_components.denonavr_plus.avr.device.CONFIRM_WAIT", 0.02),
        patch("custom_components.denonavr_plus.avr.device.REPLY_COLLECT_QUIET", 0.01),
    ):
        yield


@asynccontextmanager
async def backup_receiver(hass: HomeAssistant) -> AsyncIterator[BackupReceiver]:
    receiver = BackupReceiver()
    with _patched(receiver):
        entry = MockConfigEntry(domain=DOMAIN, data={CONF_HOST: HOST}, minor_version=CONFIG_MINOR_VERSION)
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        receiver.entry = entry
        receiver.telnet.sent.clear()
        yield receiver
