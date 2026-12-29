"""Tests for zero_mac.py: one set of entities for a receiver that reports a zero MAC (#63)."""

from __future__ import annotations

import re
from collections.abc import Iterator
from unittest.mock import AsyncMock, PropertyMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import markers, move
from custom_components.denonavr_plus.avr import DenonAvrDevice
from custom_components.denonavr_plus.avr.transport.goform import GoformClient
from custom_components.denonavr_plus.const import DOMAIN

from .fakes import HOST, RECORDING, deviceinfo

ZERO = "00:00:00:00:00:00"
REAL = "01:23:45:67:89:ab"
ZEROS = re.sub(r"<MacAddress>[^<]*<", "<MacAddress>000000000000<", deviceinfo(RECORDING))


def _entry(hass: HomeAssistant, unique_id: str | None, minor: int = 5) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_HOST: HOST}, unique_id=unique_id, version=1, minor_version=minor
    )
    entry.add_to_hass(hass)
    return entry


async def _start(
    hass: HomeAssistant, entry: MockConfigEntry, *, zeros: bool, identifier: str | None = None
) -> None:
    """Start the entry; `identifier` stands for a version that used that one (2.2.2: the zeros)."""

    answer = ZEROS if zeros else deviceinfo(RECORDING)
    with patch.object(GoformClient, "async_get_device_info", AsyncMock(return_value=answer)):
        if identifier is None:
            assert await hass.config_entries.async_setup(entry.entry_id)
        else:
            with (
                patch.object(
                    DenonAvrDevice, "identifier", new_callable=PropertyMock, return_value=identifier
                ),
                patch("custom_components.denonavr_plus.zero_mac.async_settle", AsyncMock()),
            ):
                assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()


def _entities(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, str]:
    """Entity id -> unique id."""

    items = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    return {item.entity_id: item.unique_id for item in items}


def _devices(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, str]:
    """Device id -> identifier."""

    found = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return {device.id: value for device in found for _, value in device.identifiers}


def _under(found: dict[str, str], mac: str) -> dict[str, str]:
    return {key: value.replace(ZERO, mac) for key, value in found.items()}


@pytest.fixture(autouse=True)
def _network(receiver_network: None) -> Iterator[None]:
    yield


async def test_added_under_zeros_it_keeps_its_entities_and_takes_the_real_mac(
    hass: HomeAssistant,
) -> None:
    entry = _entry(hass, ZERO)
    hass.config_entries.async_update_entry(entry, options={"entity_groups": ["audio"]})
    await _start(hass, entry, zeros=True, identifier=ZERO)
    entities, devices = _entities(hass, entry), _devices(hass, entry)
    shown = entry.runtime_data.markers.get(markers.GROUP_ENABLED)
    assert shown and all(unique_id.startswith(ZERO) for unique_id in shown)
    assert await hass.config_entries.async_unload(entry.entry_id)

    # Still zeros: nothing changes.
    await _start(hass, entry, zeros=True)
    assert _entities(hass, entry) == entities and _devices(hass, entry) == devices
    assert entry.runtime_data.device.identifier == ZERO
    assert hass.states.get("media_player.avc_x3700h").state != "unavailable"
    assert await hass.config_entries.async_unload(entry.entry_id)

    # The real MAC is back: the same entities and devices, under it.
    await _start(hass, entry, zeros=False)
    assert _entities(hass, entry) == _under(entities, REAL)
    assert _devices(hass, entry) == _under(devices, REAL)
    main = dr.async_get(hass).async_get(entry.runtime_data.main_device_id)
    assert main is not None and main.connections == {(dr.CONNECTION_NETWORK_MAC, REAL)}
    assert entry.unique_id == REAL
    assert entry.runtime_data.markers.get(markers.GROUP_ENABLED) == [
        unique_id.replace(ZERO, REAL) for unique_id in shown
    ]
    assert await hass.config_entries.async_unload(entry.entry_id)

    # Zeros once more: it goes on under the real one.
    await _start(hass, entry, zeros=True)
    assert _entities(hass, entry) == _under(entities, REAL)


@pytest.mark.parametrize("minor", [5, 6])
@pytest.mark.parametrize(("second", "zeros"), [(REAL, False), (HOST, True)])
async def test_added_under_zeros_a_later_set_goes(
    hass: HomeAssistant, minor: int, second: str, zeros: bool
) -> None:
    """The set made later goes, not the original; also where 2.3.0b2 ran the migration already."""
    entry = _entry(hass, ZERO, 6)
    await _start(hass, entry, zeros=True, identifier=ZERO)
    original, devices = _entities(hass, entry), _devices(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await _start(hass, entry, zeros=zeros, identifier=second)
    assert len(_entities(hass, entry)) == 2 * len(original)
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.config_entries.async_update_entry(entry, minor_version=minor)

    await _start(hass, entry, zeros=zeros)

    now = ZERO if zeros else REAL
    assert _entities(hass, entry) == _under(original, now)
    assert _devices(hass, entry) == _under(devices, now)


@pytest.mark.parametrize(("unique_id", "gone"), [(REAL, ZERO), (ZERO, REAL)])
async def test_an_entity_taken_over_stays_when_its_set_goes(
    hass: HomeAssistant, unique_id: str, gone: str
) -> None:
    """A HEOS player handed over to the set that goes takes its twin's place in the other."""
    entry = _entry(hass, unique_id, 6)
    await _start(hass, entry, zeros=False, identifier=unique_id)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await _start(hass, entry, zeros=False, identifier=gone)
    assert await hass.config_entries.async_unload(entry.entry_id)
    registry = er.async_get(hass)
    twin_id = registry.async_get_entity_id("media_player", DOMAIN, f"{unique_id}_media_player_main")
    mine_id = registry.async_get_entity_id("media_player", DOMAIN, f"{gone}_media_player_main")
    assert twin_id is not None and mine_id is not None
    twin = registry.async_get(twin_id)
    registry.async_update_entity(mine_id, new_entity_id="media_player.heos")
    await move.store(hass, entry.entry_id).async_save(
        {"moves": [{"domain": "heos", "entry_id": "old", "title": "HEOS", "entities": [{"entity_id": "media_player.heos"}]}]}
    )
    hass.config_entries.async_update_entry(entry, minor_version=5)

    await _start(hass, entry, zeros=False)

    kept = registry.async_get("media_player.heos")
    assert kept is not None and twin is not None
    assert (kept.unique_id, kept.device_id) == (f"{REAL}_media_player_main", twin.device_id)
    assert registry.async_get(twin_id) is None
    assert all(value.startswith(REAL) for value in _entities(hass, entry).values())


async def test_two_sets_stay_where_the_entry_does_not_tell_the_original(hass: HomeAssistant) -> None:
    entry = _entry(hass, None, 6)
    await _start(hass, entry, zeros=True, identifier=ZERO)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await _start(hass, entry, zeros=False, identifier=REAL)
    assert await hass.config_entries.async_unload(entry.entry_id)
    before = _entities(hass, entry)
    hass.config_entries.async_update_entry(entry, minor_version=5)
    await _start(hass, entry, zeros=False)
    assert _entities(hass, entry) == before


async def test_the_real_mac_of_another_entry_is_left_to_it(hass: HomeAssistant) -> None:
    """The receiver was added a second time under its real MAC: nothing collides."""
    # Disabled: the first setup of a domain starts all its entries, and _start would give
    # this one the zeros too. Which of the two then got the entities was a matter of timing.
    other = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_HOST: "192.0.2.11"},
        unique_id=REAL,
        version=1,
        minor_version=6,
        disabled_by=ConfigEntryDisabler.USER,
    )
    other.add_to_hass(hass)
    entry = _entry(hass, ZERO, 6)
    registry = er.async_get(hass)
    registry.async_get_or_create("switch", DOMAIN, f"{REAL}_power", config_entry=other)
    await _start(hass, entry, zeros=True, identifier=ZERO)
    before = _entities(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await _start(hass, entry, zeros=False)
    assert _entities(hass, entry) == before
    assert entry.unique_id == ZERO
