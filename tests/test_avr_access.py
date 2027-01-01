"""Network control and the menu lock (avr/access.py)."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.denonavr_plus.avr.device import DenonAvrDevice
from custom_components.denonavr_plus.avr.errors import CommandNotSent
from custom_components.denonavr_plus.avr.transport import WebConfigClient

from .common import async_enable, entity_id, x2600h_entry

PAGES = Path(__file__).parent / "fixtures" / "AVR-X2600H" / "pages"


def _changed(**changes: tuple[str, str]) -> AsyncMock:
    """The recorded pages with a value the receiver did not have."""

    pages = {
        ("network", 5): (PAGES / "ajax_network_5.xml").read_text("utf-8"),
        ("globals", 11): (PAGES / "ajax_globals_11.xml").read_text("utf-8"),
    }
    for section, (old, new) in changes.items():
        key = next(key for key in pages if key[0] == section)
        assert old in pages[key]
        pages[key] = pages[key].replace(old, new)
    return AsyncMock(side_effect=lambda section, type_id, extra=None: pages.get((section, type_id)))


async def test_the_recorded_receiver_stays_on_the_network(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    entry = await x2600h_entry(hass)
    await async_enable(hass, entry, "sensor_network_control")
    state = hass.states.get(entity_id(hass, entry, "sensor_network_control"))
    assert state is not None and state.state == "always_on"
    device = entry.runtime_data.device
    assert device.access.menu_locked is False
    # A page that does not answer leaves what is known.
    with patch.object(WebConfigClient, "async_get", AsyncMock(return_value=None)):
        await device.access.refresh()
    assert (device.access.network_control, device.access.menu_locked) == ("always_on", False)


@pytest.mark.assumed(
    "2 for off in standby follows morphx666/Theater (docs/SETUP-API.md); reading the page "
    "of a receiver set that way settles it"
)
async def test_an_unreachable_receiver_names_its_network_control(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    entry = await x2600h_entry(hass)
    device = entry.runtime_data.device
    with patch.object(WebConfigClient, "async_get", _changed(network=(">1<", ">2<"))):
        await device.async_refresh_setup()
    with (
        patch.object(DenonAvrDevice, "async_set_power", side_effect=CommandNotSent("unreachable")),
        pytest.raises(HomeAssistantError) as err,
    ):
        await hass.services.async_call(
            "media_player",
            "turn_on",
            {"entity_id": entity_id(hass, entry, "media_player_main")},
            blocking=True,
        )
    assert err.value.translation_key == "receiver_off_network"


@pytest.mark.assumed(
    "1 for a locked menu follows morphx666/Theater (docs/SETUP-API.md); changing a grayed "
    "setting of a receiver with its menus locked settles it"
)
async def test_a_grayed_setting_names_the_menu_lock(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    entry = await x2600h_entry(hass)
    await async_enable(hass, entry, "select_ip_scaler")
    device = entry.runtime_data.device
    locked = _changed(globals=("<MenuLock>2<", "<MenuLock>1<"))
    with patch.object(WebConfigClient, "async_get", locked):
        await device.access.refresh()
    with (
        patch.object(device._video_config, "available", return_value=False),
        pytest.raises(HomeAssistantError) as err,
    ):
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": entity_id(hass, entry, "select_ip_scaler"), "option": "on"},
            blocking=True,
        )
    assert err.value.translation_key == "setting_not_taken_menu_locked"
