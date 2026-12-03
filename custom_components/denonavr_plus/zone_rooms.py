"""Zones in the rooms the receiver names (package 183).

A receiver lets each zone be renamed in its setup ("Kitchen" for Zone 2),
and its setup interface reports those names (avr/discovery.py). When a
Home Assistant area of that name, or with it as an alias, exists, the
zone's device goes into it: the main zone's name places the receiver, Zone
2's name the Zone 2 device. The names are read at each start (after a fast
start once it has read the setup interface), never from the last start.
Only a device without a room, and only once per
zone: a room the user takes away later stays away. No area is created and
no device is named after the receiver's names (device names stay English).
"""

from __future__ import annotations

import unicodedata
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import DenonAvrCoordinator

#: Marker: the zones whose room was looked for once already.
ROOMS_TAKEN = "zone_rooms_taken"


#: German umlauts as a receiver's keyboard, which has none, spells them.
_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def _plain(name: str) -> str:
    """A name as a receiver could spell it: ASCII, one case, single spaces.

    An AVR-X2600H names a zone "Kueche" for the area "Küche"; other accents
    are dropped ("Séjour" -> "sejour").
    """

    text = " ".join(name.split()).casefold().translate(_UMLAUTS)
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _area_named(areas: ar.AreaRegistry, name: str) -> ar.AreaEntry | None:
    """The area with this name or alias, case, spacing and umlauts aside."""

    wanted = _plain(name)
    for area in areas.async_list_areas():
        names = {area.name, *area.aliases}
        if any(_plain(item) == wanted for item in names):
            return area
    return None


@callback
def async_take_receiver_rooms(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: DenonAvrCoordinator
) -> None:
    """Put each zone's device into the area named as the receiver names the zone."""

    names = coordinator.device.discovery.zone_names
    taken = set(coordinator.markers.get(ROOMS_TAKEN, []))
    if not names or set(names) <= taken:
        return
    devices = dr.async_get(hass)
    areas = ar.async_get(hass)
    identifier = coordinator.device.identifier
    for zone_id, name in names.items():
        if zone_id in taken:
            continue
        device_key = identifier if zone_id == "main" else f"{identifier}_{zone_id}"
        device = devices.async_get_device_by_identifier((DOMAIN, device_key), entry.entry_id)
        area = _area_named(areas, name)
        if device is None or area is None:
            continue
        if device.area_id is None:
            devices.async_update_device(device.id, area_id=area.id)
        taken.add(zone_id)
    coordinator.markers.set(ROOMS_TAKEN, sorted(taken))
