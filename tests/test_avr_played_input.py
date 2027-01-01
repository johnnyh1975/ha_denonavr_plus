"""Tests for avr/played_input.py: settings of the input played now wait for the input asked for."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus.avr import discovery, played_input, refresh, source_level
from custom_components.denonavr_plus.avr.transport import WebConfigClient, webconfig

from .common import async_enable, entity_id, x2600h_entry
from .fakes import FakeTelnet


@pytest.fixture(autouse=True)
def short_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(webconfig, "RETRY_DELAY", 0)
    monkeypatch.setattr(source_level, "WRITE_SETTLE", 0)
    monkeypatch.setattr(refresh, "SIGNAL_SETTLE", 0.1)
    monkeypatch.setattr(discovery, "RESYNC_QUIET", 0.05)


def _answer(change: Callable[[str, int, str], str]) -> None:
    """Change what the recorded pages say."""
    get = WebConfigClient.async_get
    recorded = get.side_effect  # type: ignore[attr-defined]

    async def other(section: str, type_id: int, extra: Any = None) -> str | None:
        text = await recorded(section, type_id, extra)
        return None if text is None else change(section, type_id, text)

    get.side_effect = other  # type: ignore[attr-defined]


async def _playing(hass: HomeAssistant, *keys: str) -> tuple[MockConfigEntry, FakeTelnet]:
    entry = await x2600h_entry(hass)
    for key in keys:
        await async_enable(hass, entry, key)
    await asyncio.wait_for(entry.runtime_data.start_settled.wait(), 10)
    telnet = FakeTelnet.instances[-1]
    telnet.push("PWON", "ZMON", "SIAUX2")
    await asyncio.sleep(0.3)
    await hass.async_block_till_done()
    return entry, telnet


async def _select_then(hass: HomeAssistant, entry: MockConfigEntry, domain: str, service: str, **data: Any) -> None:
    """As a script: an input, and at once a setting of it."""
    player = entity_id(hass, entry, "media_player_main")
    await hass.services.async_call(
        "media_player", "select_source", {"entity_id": player, "source": "GAME"}, blocking=True
    )
    await hass.services.async_call(domain, service, data, blocking=True)


async def test_a_level_right_after_an_input_goes_to_that_input(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    entry, telnet = await _playing(hass, "number_source_level")
    level = entity_id(hass, entry, "number_source_level")
    played: list[str | None] = []

    async def write(*_args: Any) -> bool:
        played.append(entry.runtime_data.device.zone_source("main"))
        return True

    _answer(
        lambda section, type_id, text: (
            text.replace(">0<", ">5<") if (section, type_id) == ("inputs", 5) and played else text
        )
    )
    with patch.object(WebConfigClient, "async_set", AsyncMock(side_effect=write)) as wrote:
        script = hass.async_create_task(
            _select_then(hass, entry, "number", "set_value", entity_id=level, value=5)
        )
        # The receiver takes a moment to switch, and repeats the old input meanwhile.
        await asyncio.sleep(0.1)
        telnet.push("SIAUX2")
        await asyncio.sleep(0.1)
        assert "SIGAME" in telnet.sent
        assert not wrote.called
        telnet.push("SIGAME")
        await script
    assert played == ["GAME"]


async def test_an_input_the_receiver_does_not_confirm_gets_no_level(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    entry, _telnet = await _playing(hass, "number_source_level")
    level = entity_id(hass, entry, "number_source_level")
    with (
        patch.object(played_input, "CONFIRM_WAIT", 0.1),
        patch.object(WebConfigClient, "async_set", AsyncMock(return_value=True)) as wrote,
        pytest.raises(HomeAssistantError, match="did not accept"),
    ):
        await _select_then(hass, entry, "number", "set_value", entity_id=level, value=5)
    assert not wrote.called


async def test_the_ip_scaler_follows_the_input(hass: HomeAssistant, receiver_network: Any) -> None:
    """The receiver keeps it per input, as its manual says ("stored for each input source")."""
    entry, telnet = await _playing(hass, "select_ip_scaler")
    scaler = entity_id(hass, entry, "select_ip_scaler")
    assert hass.states.get(scaler).state == "off"  # type: ignore[union-attr]
    _answer(
        lambda section, type_id, text: (
            text.replace('group="4">3<', 'group="4">1<') if (section, type_id) == ("video", 4) else text
        )
    )
    with patch.object(refresh, "SIGNAL_SETTLE", 0.3):
        telnet.push("SIGAME")
        await asyncio.sleep(0.2)
        assert hass.states.get(scaler).state == "unknown"  # type: ignore[union-attr]
        await asyncio.sleep(0.4)
        await hass.async_block_till_done()
    assert hass.states.get(scaler).state == "on"  # type: ignore[union-attr]


async def test_a_grayed_ip_scaler_of_the_new_input_is_not_written(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    entry, telnet = await _playing(hass, "select_ip_scaler")
    scaler = entity_id(hass, entry, "select_ip_scaler")
    _answer(
        lambda section, type_id, text: (
            text.replace('<IpScaler display="3"', '<IpScaler display="2"')
            if (section, type_id) == ("video", 4)
            else text
        )
    )
    with (
        patch.object(WebConfigClient, "async_set", AsyncMock(return_value=True)) as wrote,
        pytest.raises(HomeAssistantError, match="grayed out"),
    ):
        script = hass.async_create_task(
            _select_then(hass, entry, "select", "select_option", entity_id=scaler, option="on")
        )
        await asyncio.sleep(0.1)
        telnet.push("SIGAME")
        await script
    assert not wrote.called


async def _set_level(hass: HomeAssistant, entry: MockConfigEntry, value: int) -> None:
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": entity_id(hass, entry, "number_source_level"), "value": value},
        blocking=True,
    )


async def _select(hass: HomeAssistant, entry: MockConfigEntry, source: str) -> None:
    await hass.services.async_call(
        "media_player",
        "select_source",
        {"entity_id": entity_id(hass, entry, "media_player_main"), "source": source},
        blocking=True,
    )


async def test_an_input_refused_long_ago_is_no_reason_to_refuse_a_level(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    entry, _telnet = await _playing(hass, "number_source_level")
    with (
        patch.object(played_input, "CONFIRM_WAIT", 0.1),
        patch.object(WebConfigClient, "async_set", AsyncMock(return_value=True)) as wrote,
    ):
        await _select(hass, entry, "GAME")
        await asyncio.sleep(0.2)
        # The recorded page tells 0 dB.
        await _set_level(hass, entry, 0)
    assert wrote.call_count == 1


async def test_back_to_the_played_input_needs_no_confirmation(
    hass: HomeAssistant, receiver_network: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(played_input, "MAYBE_WAIT", 0.1)
    entry, _telnet = await _playing(hass, "number_source_level")
    with patch.object(WebConfigClient, "async_set", AsyncMock(return_value=True)) as wrote:
        await _select(hass, entry, "GAME")
        await _select(hass, entry, "AUX2")
        await _set_level(hass, entry, 0)
    assert wrote.call_count == 1


async def test_a_level_right_after_a_quick_select_goes_to_its_input(
    hass: HomeAssistant, receiver_network: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(played_input, "MAYBE_WAIT", 0.3)
    entry, telnet = await _playing(hass, "number_source_level")
    device = entry.runtime_data.device
    played: list[str | None] = []

    async def write(*_args: Any) -> bool:
        played.append(device.zone_source("main"))
        return True

    with patch.object(WebConfigClient, "async_set", AsyncMock(side_effect=write)):
        await device.async_select_quick_select(1)
        script = hass.async_create_task(_set_level(hass, entry, 0))
        await asyncio.sleep(0.1)
        telnet.push("SIGAME")
        await script
        # One that keeps the input holds the level up for a moment only.
        await device.async_select_quick_select(1)
        await _set_level(hass, entry, 0)
    assert played == ["GAME", "GAME"]


@pytest.mark.parametrize("once", ["refused", "not for this input"])
async def test_an_ip_scaler_missed_once_comes_back_with_the_next_input(
    hass: HomeAssistant, receiver_network: Any, once: str
) -> None:
    entry, telnet = await _playing(hass, "select_ip_scaler")
    scaler = entity_id(hass, entry, "select_ip_scaler")
    get = WebConfigClient.async_get
    recorded = get.side_effect  # type: ignore[attr-defined]
    asked: list[tuple[str, int]] = []
    missed = True

    async def other(section: str, type_id: int, extra: Any = None) -> str | None:
        asked.append((section, type_id))
        text = await recorded(section, type_id, extra)
        if (section, type_id) == ("video", 4) and missed:
            return None if once == "refused" else str(text).replace('group="4"', 'group="0"')
        return text  # type: ignore[no-any-return]

    get.side_effect = other  # type: ignore[attr-defined]
    telnet.push("SITUNER")
    await asyncio.sleep(0.4)
    await hass.async_block_till_done()
    state = "unknown" if once == "refused" else "unavailable"
    assert hass.states.get(scaler).state == state  # type: ignore[union-attr]
    missed = False
    asked.clear()
    telnet.push("SIAUX2")
    await asyncio.sleep(0.4)
    await hass.async_block_till_done()
    assert hass.states.get(scaler).state == "off"  # type: ignore[union-attr]
    # Of the video setup only the page with the scaler.
    assert [page for page in asked if page[0] == "video"] == [("video", 4)]


async def test_one_refused_page_does_not_refuse_the_scaler(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    entry, _telnet = await _playing(hass, "select_ip_scaler")
    get = WebConfigClient.async_get
    recorded = get.side_effect  # type: ignore[attr-defined]
    answers = iter([None])

    async def other(section: str, type_id: int, extra: Any = None) -> str | None:
        if (section, type_id) == ("video", 4):
            return next(answers, await recorded(section, type_id, extra))
        return await recorded(section, type_id, extra)  # type: ignore[no-any-return]

    get.side_effect = other  # type: ignore[attr-defined]
    with (
        patch.object(WebConfigClient, "port", 11080),
        patch.object(WebConfigClient, "async_set", AsyncMock(return_value=True)) as wrote,
    ):
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": entity_id(hass, entry, "select_ip_scaler"), "option": "on"},
            blocking=True,
        )
    assert wrote.call_count == 1


async def test_a_value_the_receiver_does_not_confirm_is_written(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    """Of the page refused now only the value read before is known; it may have changed."""
    entry, _telnet = await _playing(hass, "select_tv_format")
    select = entity_id(hass, entry, "select_tv_format")
    shown = hass.states.get(select).state  # type: ignore[union-attr]
    get = WebConfigClient.async_get
    recorded = get.side_effect  # type: ignore[attr-defined]

    async def other(section: str, type_id: int, extra: Any = None) -> str | None:
        if (section, type_id) == ("video", 9):
            return None
        return await recorded(section, type_id, extra)  # type: ignore[no-any-return]

    get.side_effect = other  # type: ignore[attr-defined]
    with patch.object(WebConfigClient, "async_set", AsyncMock(return_value=True)) as wrote:
        await hass.services.async_call(
            "select", "select_option", {"entity_id": select, "option": shown}, blocking=True
        )
    assert wrote.call_count == 1
