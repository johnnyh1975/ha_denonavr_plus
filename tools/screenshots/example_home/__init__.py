"""Players and sensors of a made-up home, for the documentation's screenshots.

The action `example_home.add_old` stands in for having used one of the built-in
integrations for the receiver before: its entry, device and media player are
there, so that Denon AVR Plus offers to take over.
"""

from __future__ import annotations

from types import MappingProxyType

import voluptuous as vol

from homeassistant.config_entries import SOURCE_USER, ConfigEntry, ConfigEntryDisabler
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv, device_registry as dr, entity_registry as er
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

DOMAIN = "example_home"
MODEL = "AVC-X3700H"
OFFICIAL = "denonavr"

CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)
ADD_OLD = vol.Schema({vol.Required("domain"): vol.In([OFFICIAL, "heos"]), vol.Required(CONF_HOST): cv.string})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def add_old(call: ServiceCall) -> None:
        domain = call.data["domain"]
        official = domain == OFFICIAL
        # The list of integrations shows its name, though a disabled entry never loads it.
        await async_get_integration(hass, domain)
        entry = ConfigEntry(
            domain=domain,
            title="Living room receiver" if official else "HEOS System",
            data={CONF_HOST: call.data[CONF_HOST]},
            options={},
            unique_id=f"{MODEL}-EXAMPLE" if official else domain,
            source=SOURCE_USER,
            version=1,
            minor_version=1,
            discovery_keys=MappingProxyType({}),
            subentries_data=None,
            # Its own connection to the receiver is not needed for a picture.
            # The offer to move from HEOS asks for an entry that is on.
            disabled_by=ConfigEntryDisabler.USER if official else None,
        )
        await hass.config_entries.async_add(entry)
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={(domain, entry.unique_id or domain)}, name=MODEL
        )
        prefix = f"{entry.unique_id}-"
        players = (
            {f"{prefix}Main": "living_room_receiver", f"{prefix}Zone2": "kitchen_receiver"}
            if official
            else {"1": "living_room_heos"}
        )
        for unique_id, object_id in players.items():
            er.async_get(hass).async_get_or_create(
                "media_player",
                domain,
                unique_id,
                config_entry=entry,
                device_id=device.id,
                suggested_object_id=object_id,
            )

    hass.services.async_register(DOMAIN, "add_old", add_old, ADD_OLD)
    return True
