"""Config entry migrations, one step per schema version.

Every change to what a config entry stores (its data, its options) or to
what the entity and device registries key on (unique ids, device
identifiers) raises the entry version and adds a step here, so an existing
installation is brought along at its next start instead of breaking. Steps
stay forever: somebody may update from any released version.

Versioning follows Home Assistant:

- a **minor** version for a change an older release can still read (a new
  option with a default, a cleaned-up value). Home Assistant does not stop a
  downgrade across minor versions.
- a **major** version for a change an older release cannot read (a renamed
  key, new unique ids). Home Assistant refuses to load an entry whose major
  version is newer than the installed release.

Version history (the entry version, not the release version):

  1.1 (0.1.0): host, and the goform port once detected; options hold the
               one-time marker for disabling unconfigured channels.
  1.2:         the read-only volume sensor (unique id ..._sensor_volume_db)
               is replaced by a settable volume number per zone; its
               registry entry is removed. Options may hold volume settings
               per zone, absent means none.
  1.3:         options hold the channels the trim defaults were last applied
               for (channels_configured), next to the one-time marker.
  1.4 (1.7.0): the integration's own markers (channels applied, channel
               defaults done, entities a group turned on, Zone 2 inputs
               chosen) live in a store of the entry (markers.py); the
               options keep them for one release, unread.
  1.5 (1.8.0): the markers are out of the options (copied to the store
               again first, where the store lacks one).
  1.6 (2.3.0): the second set of devices and entities, created while the
               receiver reported 00:00:00:00:00:00 as its MAC, is removed.

To add a step: raise CONFIG_VERSION or CONFIG_MINOR_VERSION in const.py,
register a function under the version it starts from in STEPS, and add a
test in tests/test_migrations.py that builds an entry of the old version and
checks the result.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from . import markers
from .const import (
    CHANNEL_TRIM_MARKER,
    CONFIG_MINOR_VERSION,
    CONFIG_VERSION,
    DOMAIN,
    OPT_CHANNELS_APPLIED,
    OPT_CHANNELS_INITIALIZED,
)
from .coordinator import DenonAvrConfigEntry

_LOGGER = logging.getLogger(__name__)

#: How the identifiers and unique ids of a receiver that reported zeros start.
_ZERO_MAC = "00:00:00:00:00:00"

#: A step brings an entry from the version it is registered under to the
#: next one and returns that version as (major, minor). It updates the entry
#: itself, through hass.config_entries.async_update_entry or the registries.
Step = Callable[[HomeAssistant, DenonAvrConfigEntry], Awaitable[tuple[int, int]]]

async def _remove_volume_sensor(
    hass: HomeAssistant, entry: DenonAvrConfigEntry
) -> tuple[int, int]:
    """1.1 -> 1.2: the volume number replaces the read-only volume sensor."""

    registry = er.async_get(hass)
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        if item.domain == "sensor" and item.unique_id.endswith("_sensor_volume_db"):
            registry.async_remove(item.entity_id)
    return (1, 2)


async def _store_trim_channels(
    hass: HomeAssistant, entry: DenonAvrConfigEntry
) -> tuple[int, int]:
    """1.2 -> 1.3: store the channels the trim defaults were applied for.

    Until now the trims of speakers the receiver lacked were disabled once and
    never again. From 1.3 the trims follow the speakers, which needs the
    channels last applied. They were not stored; the trims left on stand for
    them, so a speaker removed on the receiver since loses its trim at the
    next start.
    """

    if entry.options.get(OPT_CHANNELS_INITIALIZED) and OPT_CHANNELS_APPLIED not in entry.options:
        registry = er.async_get(hass)
        channels = sorted(
            item.unique_id.split(CHANNEL_TRIM_MARKER)[-1]
            for item in er.async_entries_for_config_entry(registry, entry.entry_id)
            if CHANNEL_TRIM_MARKER in item.unique_id and item.disabled_by is None
        )
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, OPT_CHANNELS_APPLIED: channels}
        )
    return (1, 3)


async def _markers_out_of_the_options(
    hass: HomeAssistant, entry: DenonAvrConfigEntry
) -> tuple[int, int]:
    """1.3 -> 1.4: the integration's own markers move to a store (markers.py).

    They stay in the options as they are, for one release: going back to 1.6
    finds them there and does not apply the channel defaults or the Zone 2
    preselection again. 1.7 does not read them there.
    """

    await markers.async_copy_from_options(hass, entry)
    return (1, 4)


async def _markers_only_in_the_store(
    hass: HomeAssistant, entry: DenonAvrConfigEntry
) -> tuple[int, int]:
    """1.4 -> 1.5: the markers kept in the options for going back to 1.6 go.

    Copied to the store first where it lacks one (an entry that went back to
    1.6 and came again, a store that was lost), then removed from the
    options. 1.6 reads such an entry still, but without them would apply the
    channel defaults and the Zone 2 preselection once more: go back to 1.7.
    """

    await markers.async_copy_from_options(hass, entry)
    markers.remove_from_options(hass, entry)
    return (1, 5)


async def _remove_the_zero_mac_set(
    hass: HomeAssistant, entry: DenonAvrConfigEntry
) -> tuple[int, int]:
    """1.5 -> 1.6: remove what was created for the MAC 00:00:00:00:00:00.

    A receiver reported zeros for a while (issue #63), and every device and
    entity was created a second time. From now on such an entry keeps its
    MAC, so nothing uses the second set again. It stays where it is the only
    one: a receiver set up while it reported zeros.
    """

    registry = dr.async_get(hass)
    zero, others = [], False
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        if any(
            domain == DOMAIN and value.startswith(_ZERO_MAC) for domain, value in device.identifiers
        ):
            zero.append(device)
        else:
            others = True
    if others:
        # The entity registry removes the entities of a removed device.
        for device in zero:
            registry.async_remove_device(device.id)
    return (1, 6)


#: The steps, by the version they start from.
STEPS: dict[tuple[int, int], Step] = {
    (1, 1): _remove_volume_sensor,
    (1, 2): _store_trim_channels,
    (1, 3): _markers_out_of_the_options,
    (1, 4): _markers_only_in_the_store,
    (1, 5): _remove_the_zero_mac_set,
}


async def async_migrate_entry(hass: HomeAssistant, entry: DenonAvrConfigEntry) -> bool:
    """Bring a config entry to the current version, step by step."""

    current = (CONFIG_VERSION, CONFIG_MINOR_VERSION)
    version = (entry.version, entry.minor_version)
    if version[0] == current[0] and version[1] > current[1]:
        # Written by a newer release of the same major version (a downgrade):
        # minor changes stay readable, so load it as it is.
        return True
    while version < current:
        step = STEPS.get(version)
        if step is None:
            _LOGGER.error(
                "Cannot migrate the Denon AVR Plus entry %s from version %s.%s; "
                "remove it and add the receiver again",
                entry.title,
                *version,
            )
            return False
        new_version = await step(hass, entry)
        hass.config_entries.async_update_entry(
            entry, version=new_version[0], minor_version=new_version[1]
        )
        _LOGGER.info(
            "Migrated the Denon AVR Plus entry %s from version %s.%s to %s.%s",
            entry.title,
            *version,
            *new_version,
        )
        version = new_version
    return True
