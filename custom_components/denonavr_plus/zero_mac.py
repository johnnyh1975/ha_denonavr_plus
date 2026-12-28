"""One set of devices and entities for a receiver that reports a zero MAC (#63).

A receiver can report 00:00:00:00:00:00 as its MAC for a while. Up to 2.2.2
that counted as an address, and every unique id starts with it. Which set of
devices and entities is the original shows the entry's own unique id: the MAC
the receiver reported when it was added.

- Added under its real MAC: the zero set came later and goes (migrations.py).
- Added while it reported zeros: the zero set is the original, with the entity
  ids and the history. It takes over the real MAC as soon as that is known;
  until then the receiver keeps the zeros as its identifier. A set created
  meanwhile under another identifier goes.

An entity taken over from another integration (move.py) is never removed with
its set: it takes the place of its twin in the one that stays.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from . import markers, move
from .avr.parser import is_zero_mac
from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import DenonAvrConfigEntry, DenonAvrCoordinator

_LOGGER = logging.getLogger(__name__)

ZERO_MAC = "00:00:00:00:00:00"


def _is_zero(value: str) -> bool:
    """A unique id or device identifier built from the zero MAC."""

    return value == ZERO_MAC or value.startswith(f"{ZERO_MAC}_")


def _entities(
    hass: HomeAssistant, entry: DenonAvrConfigEntry, *, zero: bool
) -> list[er.RegistryEntry]:
    return [
        item
        for item in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if _is_zero(item.unique_id) is zero
    ]


def _devices(
    hass: HomeAssistant, entry: DenonAvrConfigEntry, *, zero: bool
) -> list[dr.DeviceEntry]:
    return [
        device
        for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
        if any(domain == DOMAIN and _is_zero(value) for domain, value in device.identifiers) is zero
    ]


async def async_remove_set(
    hass: HomeAssistant, entry: DenonAvrConfigEntry, *, zero: bool, kept: str
) -> None:
    """Remove the zero set, or every other one; `kept` is the identifier of the one that stays."""

    taken_over = {
        item["entity_id"]
        for record in await move.async_moved(hass, entry.entry_id)
        for item in record.get("entities", [])
    }
    registry, devices = er.async_get(hass), dr.async_get(hass)
    for item in _entities(hass, entry, zero=zero):
        if item.entity_id not in taken_over:
            registry.async_remove(item.entity_id)
            continue
        unique_id = f"{kept}_{move.entity_key(item.unique_id)}"
        twin_id = registry.async_get_entity_id(item.domain, DOMAIN, unique_id)
        twin = registry.async_get(twin_id) if twin_id is not None else None
        if twin is not None:
            registry.async_remove(twin.entity_id)
        registry.async_update_entity(
            item.entity_id,
            new_unique_id=unique_id,
            device_id=twin.device_id if twin is not None else None,
        )
    for device in _devices(hass, entry, zero=zero):
        devices.async_remove_device(device.id)


async def async_settle(
    hass: HomeAssistant, entry: DenonAvrConfigEntry, coordinator: DenonAvrCoordinator
) -> None:
    """At setup, before anything uses the identifier: go on with the original set."""

    device = coordinator.device
    mac = device.discovery.device.mac_address
    added_as_zero = is_zero_mac(entry.unique_id)
    if _entities(hass, entry, zero=True):
        if added_as_zero:
            await async_remove_set(hass, entry, zero=False, kept=ZERO_MAC)
        elif _entities(hass, entry, zero=False):
            # The entry does not tell which one is the original: both stay.
            return
        if mac is None or _in_use(hass, entry, mac):
            device.keep_identifier(ZERO_MAC)
            return
        _rename(hass, entry, coordinator.markers, mac)
        _LOGGER.info("%s reports its MAC address now; its entities go on under it", entry.title)
    if added_as_zero and mac is not None and not _in_use(hass, entry, mac):
        hass.config_entries.async_update_entry(entry, unique_id=mac)


def _in_use(hass: HomeAssistant, entry: DenonAvrConfigEntry, mac: str) -> bool:
    """Another entry has this receiver under its real MAC."""

    registry = er.async_get(hass)
    return any(
        other.unique_id == mac
        or any(
            item.unique_id.startswith(f"{mac}_")
            for item in er.async_entries_for_config_entry(registry, other.entry_id)
        )
        for other in hass.config_entries.async_entries(DOMAIN)
        if other.entry_id != entry.entry_id
    )


@callback
def _rename(
    hass: HomeAssistant, entry: DenonAvrConfigEntry, kept: markers.Markers, mac: str
) -> None:
    """The zero set under the real MAC: entities, devices and the markers naming them."""

    def renamed(value: str) -> str:
        return mac + value[len(ZERO_MAC) :] if _is_zero(value) else value

    registry, devices = er.async_get(hass), dr.async_get(hass)
    for item in _entities(hass, entry, zero=True):
        registry.async_update_entity(item.entity_id, new_unique_id=renamed(item.unique_id))
    for device in _devices(hass, entry, zero=True):
        devices.async_update_device(
            device.id,
            new_identifiers={
                (domain, renamed(value) if domain == DOMAIN else value)
                for domain, value in device.identifiers
            },
            new_connections={(kind, renamed(value)) for kind, value in device.connections},
        )
    if enabled := kept.get(markers.GROUP_ENABLED):
        kept.set(markers.GROUP_ENABLED, sorted({renamed(value) for value in enabled}))
