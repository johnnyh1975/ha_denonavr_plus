"""Tests for avr/source_level.py, from the setup page to the entity and back."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.denonavr_plus.avr import refresh, source_level
from custom_components.denonavr_plus.avr.errors import SettingNotTaken, SetupWriteError
from custom_components.denonavr_plus.avr.transport import WebConfigClient, webconfig

from .common import async_enable, entity_id, x2600h_entry
from .fakes import FakeTelnet

FIXTURES = Path(__file__).parent / "fixtures"


def _page(value: int | str, display: int = 3) -> str:
    """The recorded page of an AVR-X2600H with another level."""
    text = (FIXTURES / "AVR-X2600H" / "pages" / "ajax_inputs_5.xml").read_text("utf-8")
    return text.replace('display="3">0<', f'display="{display}">{value}<')


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    """A refused page is asked again at once."""
    monkeypatch.setattr(webconfig, "RETRY_DELAY", 0)


class _Interface:
    """Stands in for WebConfigClient: the level, the menus, and a receiver that takes what it is sent."""

    port = 10443

    def __init__(self, page: str | None) -> None:
        self.page = page
        self.menus: str | None = (FIXTURES / "AVR-X2600H" / "pages" / "ajax_inputs_1.xml").read_text("utf-8")
        self.keeps = False
        self.reads = 0
        self.writes: list[tuple[str, int, str]] = []

    async def async_get(self, section: str, type_id: int) -> str | None:
        assert section == "inputs"
        if type_id == 1:
            return self.menus
        assert type_id == 5
        self.reads += 1
        return self.page

    async def async_set(self, section: str, type_id: int, xml: str) -> bool:
        self.writes.append((section, type_id, xml))
        if not self.keeps:
            self.page = f'<SourceLevels>{xml.replace("<SourceLevel>", "<SourceLevel display=\'3\'>")}</SourceLevels>'
        return True


def _controller(page: str | None) -> tuple[source_level.SourceLevelController, _Interface, list[None]]:
    interface = _Interface(page)
    updates: list[None] = []
    return (
        source_level.SourceLevelController(interface, lambda: updates.append(None)),  # type: ignore[arg-type]
        interface,
        updates,
    )


async def test_the_recorded_level() -> None:
    level, _interface, updates = _controller(_page(0))
    await level.refresh()
    # 0 dB is a level, not an unknown one.
    assert (level.supported, level.value, level.settable) == (True, 0, True)
    await level.refresh()
    assert len(updates) == 1


async def test_a_receiver_without_it_is_not_asked_again() -> None:
    level, interface, _updates = _controller(None)
    await level.refresh()
    await level.refresh()
    assert level.supported is False
    # A refused page twice, at the start only.
    assert interface.reads == 2


async def test_the_input_played_at_the_start_does_not_decide_whether_there_is_one() -> None:
    """An AVC-A10H starts on an HDMI input, which has the two other levels, then plays the network."""
    level, interface, _updates = _controller(
        (FIXTURES / "rusty-denon-marantz" / "AVC-A10H-web-inputs-source-levels.xml").read_text("utf-8")
    )
    await level.refresh()
    assert (level.supported, level.value, level.settable) == (True, None, False)
    interface.page = _page(2)
    await level.refresh()
    assert (level.value, level.settable) == (2, True)


async def test_a_page_that_answers_without_the_menu_is_no_setting() -> None:
    """As an AVR-X2600H answers for Roon, which its list of menus says it has not."""
    level, interface, _updates = _controller(_page(0))
    assert interface.menus is not None
    interface.menus = interface.menus.replace('<SourceLevel gray="1">3<', "<SourceLevel>1<")
    await level.refresh()
    assert level.supported is False

    level, interface, _updates = _controller(_page(0))
    interface.menus = None
    await level.refresh()
    assert (level.supported, level.value) == (True, 0)


async def test_an_input_without_this_level_cannot_be_set() -> None:
    """An AVC-A10H has it on network sources, and two others on the rest."""
    level, interface, updates = _controller(_page(0))
    await level.refresh()
    for page in (
        (FIXTURES / "rusty-denon-marantz" / "AVC-A10H-web-inputs-source-levels.xml").read_text("utf-8"),
        _page("---"),
    ):
        interface.page = page
        await level.refresh()
        assert (level.supported, level.value, level.settable) == (True, None, False)
    assert len(updates) == 2


async def test_a_failed_read_keeps_the_level() -> None:
    level, interface, _updates = _controller(_page(3))
    await level.refresh()
    interface.page = None
    await level.refresh()
    assert (level.supported, level.value) == (True, 3)


async def test_an_answer_about_the_input_before_is_dropped() -> None:
    level, interface, _updates = _controller(_page(3))
    await level.refresh()
    first = asyncio.create_task(level.async_input_changed(0.02))
    await asyncio.sleep(0)
    assert level.value is None
    interface.page = _page(-4)
    second = asyncio.create_task(level.async_input_changed(0.04))
    await first
    # Only the last change reads.
    assert level.value is None
    await second
    assert (level.value, interface.reads) == (-4, 2)

    async def slow(section: str, type_id: int) -> str:
        level._input += 1
        return _page(9)

    with patch.object(interface, "async_get", slow):
        await level.refresh()
    assert level.value == -4


@pytest.mark.assumed(
    "the write and the range -12 to +12 follow morphx666/Theater (docs/SETUP-API.md, "
    "read from an AVR-X1700H's own page); setting Source Level on an AVR-X2600H settles it"
)
async def test_a_level_is_sent_and_read_back() -> None:
    level, interface, _updates = _controller(_page(0))
    await level.refresh()
    with patch.object(source_level, "WRITE_SETTLE", 0):
        await level.async_set(-2.4)
        assert interface.writes == [("inputs", 5, "<SourceLevel>-2</SourceLevel>")]
        assert level.value == -2
        await level.async_set(40)
        assert level.value == 12
        # The receiver kept it: said, not silently shown as the old value.
        interface.keeps = True
        with pytest.raises(SetupWriteError):
            await level.async_set(0)
        assert level.value == 12


async def test_an_input_without_this_level_is_not_written() -> None:
    """An AVC-A10H goes from the network to an HDMI input; the level is set before it was read."""
    level, interface, _updates = _controller(_page(0))
    await level.refresh()
    interface.page = (
        FIXTURES / "rusty-denon-marantz" / "AVC-A10H-web-inputs-source-levels.xml"
    ).read_text("utf-8")
    change = asyncio.create_task(level.async_input_changed(0.05))
    await asyncio.sleep(0)
    with pytest.raises(SettingNotTaken):
        await level.async_set(5)
    # And nothing either while the receiver does not tell.
    interface.page = None
    with pytest.raises(SetupWriteError):
        await level.async_set(5)
    assert interface.writes == []
    await change


async def test_a_level_taken_but_not_told_back_is_unknown() -> None:
    level, interface, _updates = _controller(_page(0))
    await level.refresh()
    write = interface.async_set

    async def then_silent(*args: Any) -> bool:
        taken = await write(*args)
        interface.page = None
        return taken

    with patch.object(source_level, "WRITE_SETTLE", 0), patch.object(interface, "async_set", then_silent):
        await level.async_set(5)
    assert (level.value, level.settable) == (None, True)


async def test_another_input_during_the_write_is_no_refusal() -> None:
    level, interface, _updates = _controller(_page(0))
    await level.refresh()
    write = interface.async_set
    changes: list[asyncio.Task[None]] = []

    async def then_another(*args: Any) -> bool:
        taken = await write(*args)
        interface.page = _page(-4)
        changes.append(asyncio.create_task(level.async_input_changed(0.05)))
        return taken

    with patch.object(source_level, "WRITE_SETTLE", 0.01), patch.object(interface, "async_set", then_another):
        await level.async_set(5)
    await changes[0]
    assert level.value == -4


async def test_the_entity_follows_the_input(hass: HomeAssistant, receiver_network: Any) -> None:
    """The recorded AVR-X2600H."""
    entry = await x2600h_entry(hass)
    await async_enable(hass, entry, "number_source_level")
    entity = entity_id(hass, entry, "number_source_level")
    telnet = FakeTelnet.instances[-1]
    telnet.push("PWON", "ZMON", "SIAUX2")
    await hass.async_block_till_done()
    get = WebConfigClient.async_get
    recorded = get.side_effect  # type: ignore[attr-defined]
    answer = {"page": _page(-3)}

    async def other(section: str, type_id: int, extra: Any = None) -> str | None:
        if (section, type_id) == ("inputs", 5):
            return answer["page"]
        return await recorded(section, type_id, extra)

    get.side_effect = other  # type: ignore[attr-defined]
    with patch.object(refresh, "SIGNAL_SETTLE", 0.3):
        telnet.push("SIGAME")
        await asyncio.sleep(0.2)
        assert hass.states.get(entity).state == "unknown"  # type: ignore[union-attr]
        await asyncio.sleep(0.3)
        await hass.async_block_till_done()
    assert float(hass.states.get(entity).state) == -3  # type: ignore[union-attr]

    # Grayed on the receiver: not to be set.
    answer["page"] = _page(-3, display=2)
    await entry.runtime_data.device.async_refresh_setup()
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()
    assert hass.states.get(entity).state == "unavailable"  # type: ignore[union-attr]

    answer["page"] = _page(-3)
    await entry.runtime_data.device.async_refresh_setup()
    await asyncio.sleep(0.15)
    with (
        patch.object(source_level, "WRITE_SETTLE", 0),
        patch.object(WebConfigClient, "async_set", AsyncMock(return_value=False)),
        pytest.raises(HomeAssistantError, match="did not accept"),
    ):
        await hass.services.async_call(
            "number", "set_value", {"entity_id": entity, "value": 2}, blocking=True
        )
