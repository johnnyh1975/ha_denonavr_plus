"""Device triggers of the Denon AVR Plus integration.

Input, sound mode, audio format and video format changed (changes.py): from
the events the integration fires, optionally only for one input (its code or
name) or a format containing a text.

Turn on requested:

A receiver with network standby off cannot be switched on over the
network: once it is off, it no longer answers. With this trigger in an
automation, a media player of the receiver stays usable while the receiver
is unreachable (shown as off), and turning it on runs the automation, which
can switch the receiver on by infrared or HDMI-CEC. As soon as the receiver
answers again, turning on works over the network as usual.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.device_automation import DEVICE_TRIGGER_BASE_SCHEMA
from homeassistant.const import CONF_DEVICE_ID, CONF_DOMAIN, CONF_PLATFORM, CONF_TYPE
from homeassistant.core import CALLBACK_TYPE, Event, HassJob, HomeAssistant, callback
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.trigger import PluggableAction, TriggerActionType, TriggerInfo
from homeassistant.helpers.typing import ConfigType

from . import changes
from .const import DOMAIN

TRIGGER_TYPE_TURN_ON = "turn_on"
#: A change trigger's type per kind of change (changes.KINDS).
CHANGE_TYPES = {kind: f"{kind}_changed" for kind in changes.KINDS}
CONF_TO = "to"
TRIGGER_SCHEMA = DEVICE_TRIGGER_BASE_SCHEMA.extend(
    {
        vol.Required(CONF_TYPE): vol.In({TRIGGER_TYPE_TURN_ON, *CHANGE_TYPES.values()}),
        vol.Optional(CONF_TO): cv.string,
    }
)


def turn_on_trigger(device_id: str) -> dict[str, str]:
    """The trigger that a media player of this device runs when turned on."""

    return {
        CONF_PLATFORM: "device",
        CONF_DOMAIN: DOMAIN,
        CONF_DEVICE_ID: device_id,
        CONF_TYPE: TRIGGER_TYPE_TURN_ON,
    }


async def async_get_triggers(hass: HomeAssistant, device_id: str) -> list[dict[str, str]]:
    """Devices with a media player offer the trigger: the receiver and each zone.

    Audio, Video and the other setup sub-devices do not.
    """

    entities = er.async_entries_for_device(
        er.async_get(hass), device_id, include_disabled_entities=True
    )
    players = [entity for entity in entities if entity.domain == "media_player"]
    if not players:
        return []
    # The receiver itself is the main zone, with its sound mode and signal; a
    # zone's device (connected via the receiver) has only its input.
    device = dr.async_get(hass).async_get(device_id)
    main = device is not None and device.via_device_id is None
    kinds = [kind for kind in changes.KINDS if main or kind not in changes.MAIN_ONLY]
    return [turn_on_trigger(device_id)] + [
        {
            CONF_PLATFORM: "device",
            CONF_DOMAIN: DOMAIN,
            CONF_DEVICE_ID: device_id,
            CONF_TYPE: CHANGE_TYPES[kind],
        }
        for kind in kinds
    ]


async def async_get_trigger_capabilities(
    hass: HomeAssistant, config: ConfigType
) -> dict[str, vol.Schema]:
    """A change trigger can wait for a value containing a text."""

    if config[CONF_TYPE] == TRIGGER_TYPE_TURN_ON:
        return {}
    return {"extra_fields": vol.Schema({vol.Optional(CONF_TO): cv.string})}


async def async_attach_trigger(
    hass: HomeAssistant,
    config: ConfigType,
    action: TriggerActionType,
    trigger_info: TriggerInfo,
) -> CALLBACK_TYPE:
    """Run the action when a media player of the device is turned on unreachable."""

    device_id: str = config[CONF_DEVICE_ID]
    if config[CONF_TYPE] != TRIGGER_TYPE_TURN_ON:
        return _attach_change(hass, config, action, trigger_info)
    variables = {
        **trigger_info["trigger_data"],
        CONF_PLATFORM: "device",
        CONF_DOMAIN: DOMAIN,
        CONF_DEVICE_ID: device_id,
        CONF_TYPE: TRIGGER_TYPE_TURN_ON,
        "description": "turn on requested while the receiver is unreachable",
    }
    return PluggableAction.async_attach_trigger(
        hass, turn_on_trigger(device_id), action, {"trigger": variables}
    )


def _attach_change(
    hass: HomeAssistant,
    config: ConfigType,
    action: TriggerActionType,
    trigger_info: TriggerInfo,
) -> CALLBACK_TYPE:
    """Run the action on each change of its kind on the device."""

    device_id: str = config[CONF_DEVICE_ID]
    trigger_type: str = config[CONF_TYPE]
    kind = next(kind for kind, name in CHANGE_TYPES.items() if name == trigger_type)
    wanted: str | None = config.get(CONF_TO)
    job = HassJob(action, f"denonavr_plus {trigger_type}")

    @callback
    def changed(event: Event[dict[str, Any]]) -> None:
        data = event.data
        if data.get("device_id") != device_id or data.get("kind") != kind:
            return
        if not changes.matches(wanted, data):
            return
        hass.async_run_hass_job(
            job,
            {
                "trigger": {
                    **trigger_info["trigger_data"],
                    CONF_PLATFORM: "device",
                    CONF_DOMAIN: DOMAIN,
                    CONF_DEVICE_ID: device_id,
                    CONF_TYPE: trigger_type,
                    "zone": data.get("zone"),
                    "from": data.get("from"),
                    "to": data.get("to"),
                    "to_name": data.get("to_name"),
                    "description": f"{kind.replace('_', ' ')} changed to {data.get('to')}",
                }
            },
            event.context,
        )

    return hass.bus.async_listen(changes.EVENT_CHANGED, changed)
