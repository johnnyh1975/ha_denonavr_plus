"""Tests for connection.py: how the connection to the receiver is doing."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import connection

from .fakes import FakeTelnet


async def test_the_health_of_a_connected_receiver(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    device = loaded_entry.runtime_data.device
    device._link_drops.append(dt_util.utcnow() - timedelta(hours=2))
    device._link_drops.append(dt_util.utcnow() - timedelta(days=2))
    found = connection.health(device)
    assert found.telnet is True
    assert found.drops_24h == 1
    assert found.generation == "2016 on"


async def test_a_receiver_without_telnet(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    FakeTelnet.instances[-1].set_available(False)
    FakeTelnet.instances[-1].connected = False
    found = connection.health(loaded_entry.runtime_data.device)
    assert found.telnet is False
