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

from custom_components.denonavr_plus.avr import played_input, refresh, source_level
from custom_components.denonavr_plus.avr.transport import WebConfigClient, webconfig

from .common import async_enable, entity_id, x2600h_entry
from .fakes import FakeTelnet


@pytest.fixture(autouse=True)
def short_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(webconfig, "RETRY_DELAY", 0)
    monkeypatch.setattr(source_level, "WRITE_SETTLE", 0)
    monkeypatch.setattr(refresh, "SIGNAL_SETTLE", 0.1)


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
