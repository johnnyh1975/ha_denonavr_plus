"""Tests for system_health.py: the receivers in Home Assistant's system information."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, get_system_health_info

from custom_components.denonavr_plus.const import DOMAIN


async def test_system_information_lists_each_receiver(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    assert await async_setup_component(hass, "system_health", {})
    await hass.async_block_till_done()
    info = await get_system_health_info(hass, DOMAIN)
    assert info["receivers"] == "AVC-X3700H (2016 on)"
    assert info["telnet"].startswith("up")
    assert info["drops_24h"] == "0"
    assert set(info) == {"receivers", "telnet", "drops_24h", "heos", "setup_port"}
    # Nothing that identifies the receiver on the network.
    assert not any("192.0.2" in str(value) for value in info.values())


async def test_without_receivers_the_lines_are_empty(hass: HomeAssistant) -> None:
    from custom_components.denonavr_plus.system_health import system_health_info

    assert (await system_health_info(hass))["receivers"] == "-"
