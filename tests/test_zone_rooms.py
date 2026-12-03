"""Tests for zone_rooms.py: zones in the rooms the receiver names."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus.avr.transport import WebConfigClient
from custom_components.denonavr_plus.const import CONFIG_MINOR_VERSION, DOMAIN
from custom_components.denonavr_plus.zone_rooms import ROOMS_TAKEN

NAMES = "<ZoneName><MainZone>Living Room</MainZone><Zone2>Kitchen</Zone2></ZoneName>"


async def _setup(hass: HomeAssistant, names: str | None) -> MockConfigEntry:
    async def get(section: str, type_id: int, extra: Any = None) -> str | None:
        return names if (section, type_id) == ("globals", 6) else None

    with patch.object(WebConfigClient, "async_get", AsyncMock(side_effect=get)):
        entry = MockConfigEntry(
            domain=DOMAIN, data={CONF_HOST: "192.0.2.10"}, minor_version=CONFIG_MINOR_VERSION
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


def _device(hass: HomeAssistant, entry: MockConfigEntry, suffix: str = "") -> dr.DeviceEntry:
    identifier = entry.runtime_data.device.identifier + suffix
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, identifier), entry.entry_id)
    assert device is not None
    return device


async def test_a_zone_goes_into_the_room_the_receiver_names(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    areas = ar.async_get(hass)
    kitchen = areas.async_create("Kitchen")
    living = areas.async_create("Wohnzimmer", aliases={"living room"})
    entry = await _setup(hass, NAMES)
    assert _device(hass, entry).area_id == living.id
    assert _device(hass, entry, "_zone2").area_id == kitchen.id
    # The receiver's other devices follow its room.
    assert _device(hass, entry, "_audio").area_id == living.id
    assert entry.runtime_data.markers.get(ROOMS_TAKEN) == ["main", "zone2"]

    # A room taken away stays away.
    dr.async_get(hass).async_update_device(_device(hass, entry, "_zone2").id, area_id=None)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _device(hass, entry, "_zone2").area_id is None


async def test_a_name_without_umlauts_finds_its_room(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    """The receiver's keyboard has no umlauts: an AVR-X2600H names Zone 2
    "Kueche" (diagnostics, 1.8.0b1)."""
    areas = ar.async_get(hass)
    kitchen = areas.async_create("Küche")
    lounge = areas.async_create("Séjour")
    names = "<ZoneName><MainZone>sejour</MainZone><Zone2>Kueche</Zone2></ZoneName>"
    entry = await _setup(hass, names)
    assert _device(hass, entry, "_zone2").area_id == kitchen.id
    assert _device(hass, entry).area_id == lounge.id


async def test_no_area_is_made_and_no_room_is_changed(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    areas = ar.async_get(hass)
    garden = areas.async_create("Garden")
    entry = await _setup(hass, None)
    device = _device(hass, entry)
    dr.async_get(hass).async_update_device(device.id, area_id=garden.id)
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    with patch.object(
        WebConfigClient,
        "async_get",
        AsyncMock(side_effect=lambda section, type_id, extra=None: NAMES if type_id == 6 else None),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    # No Kitchen area made; the user's room for the receiver stays.
    assert areas.async_get_area_by_name("Kitchen") is None
    assert _device(hass, entry).area_id == garden.id
    assert _device(hass, entry, "_zone2").area_id is None
    # Kitchen not looked up yet: an area made later is taken at the next start.
    assert "zone2" not in (entry.runtime_data.markers.get(ROOMS_TAKEN) or [])


async def _restart_fast(
    hass: HomeAssistant, entry: MockConfigEntry, hass_storage: dict[str, Any], names: str
) -> None:
    """Start again from the snapshot (a fast start), the receiver now naming its zones so."""
    from custom_components.denonavr_plus.avr.models import KnownAnswers
    from custom_components.denonavr_plus.coordinator import StartPath

    from .fakes import FakeTelnet

    device = entry.runtime_data.device
    FakeTelnet.instances[-1].push("SSSPCFRO SMA", "SSSPCCEN LAR", "SSSPC END")
    await asyncio.sleep(0.2)
    queries = frozenset(spec.query for spec in device._answer_gated_controls() if spec.query)
    info = device.discovery.device
    device.known_answers = KnownAnswers(info.model_name, info.firmware_version, queries, frozenset())
    snapshot = device.discovery_snapshot()
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass_storage[f"{DOMAIN}.{entry.entry_id}.discovery"]["data"] = snapshot

    async def get(section: str, type_id: int, extra: Any = None) -> str | None:
        if (section, type_id) != ("globals", 6):
            return None
        # The setup interface answers after the entities are set up.
        await asyncio.sleep(0.3)
        return names

    with patch.object(WebConfigClient, "async_get", AsyncMock(side_effect=get)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        coordinator = entry.runtime_data
        assert coordinator.device.discovery.zone_names == {}
        assert coordinator.start_path is StartPath.FAST
        await asyncio.wait_for(coordinator.start_settled.wait(), 10)
        await hass.async_block_till_done()


async def test_a_fast_start_places_the_zones_once_the_names_are_read(
    hass: HomeAssistant, receiver_network: Any, hass_storage: dict[str, Any]
) -> None:
    entry = await _setup(hass, NAMES)
    assert _device(hass, entry, "_zone2").area_id is None  # no Kitchen yet
    kitchen = ar.async_get(hass).async_create("Kitchen")
    await _restart_fast(hass, entry, hass_storage, NAMES)
    assert _device(hass, entry, "_zone2").area_id == kitchen.id


async def test_a_name_reset_on_the_receiver_places_nothing(
    hass: HomeAssistant, receiver_network: Any, hass_storage: dict[str, Any]
) -> None:
    """Review 1.8 (P2-1): the last start's names must not place a zone."""
    entry = await _setup(hass, NAMES)
    ar.async_get(hass).async_create("Kitchen")
    defaults = "<ZoneName><MainZone>MAIN ZONE</MainZone><Zone2>ZONE2</Zone2></ZoneName>"
    await _restart_fast(hass, entry, hass_storage, defaults)
    assert _device(hass, entry, "_zone2").area_id is None
    assert entry.runtime_data.device.discovery.zone_names == {}
