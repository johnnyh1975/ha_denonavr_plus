"""Activities: one choice ("Film", "Music") that sets up a zone.

An activity is kept in the entry options (Configure → Activities) and belongs
to one zone. Starting it switches the zone on and, in this order, selects its
input, its sound mode, its HDMI output, its audio delay, its volume and the
speech clarity, and wakes the player linked to the input and one more device
(the TV). Each part is optional except the input.

Input and sound mode go through the zone's media player, so renamed inputs,
readable sound mode names and refused inputs behave as there. Other
integrations' activities (Logitech Harmony) were the model; the activity
sensor (activity.py) says what plays, this module what was chosen.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er

from . import linked_players
from . import volume as _volume
from .avr.errors import CommandNotSent
from .const import DOMAIN
from .entity import unique_id

if TYPE_CHECKING:
    from .coordinator import DenonAvrCoordinator

#: Options key: the list of activities.
_LOGGER = logging.getLogger(__name__)

OPT_ACTIVITIES = "activities"
#: The activity fields as stored.
KEY_NAME = "name"
KEY_ZONE = "zone"
KEY_SOURCE = "source"
KEY_SOUND_MODE = "sound_mode"
KEY_VOLUME = "volume_db"
KEY_HDMI_OUTPUT = "hdmi_output"
KEY_CLARITY = "clarity"
KEY_WAKE = "wake_player"
KEY_AUDIO_DELAY = "audio_delay"
KEY_WAKE_ENTITY = "wake_entity"
#: The highest volume while the activity runs, in dB (ActivityLimit).
KEY_MAX_VOLUME = "max_volume_db"
#: The control that chooses the HDMI output (VSMONI).
HDMI_OUTPUT_CONTROL = "hdmi_video_output"
#: The audio delay in ms (PSDELAY).
AUDIO_DELAY_CONTROL = "audio_delay"
#: What can be woken besides the linked player: switched on with
#: homeassistant.turn_on.
WAKE_DOMAINS = ("media_player", "remote", "switch")
#: Speech clarity in an activity: leave it, switch it on or off.
CLARITY_KEEP = "keep"
CLARITY_ON = "on"
CLARITY_OFF = "off"
#: Seconds an activity's volume keeps the volume remembered for its input away.
ACTIVITY_VOLUME_HOLD = 15.0
#: Seconds an activity's sound mode keeps the sound by signal away: long
#: enough for the new input's signal to arrive.
ACTIVITY_SOUND_MODE_HOLD = 30.0


@dataclass(frozen=True)
class Activity:
    """One stored activity."""

    name: str
    zone: str
    source: str
    sound_mode: str | None = None
    volume_db: float | None = None
    hdmi_output: str | None = None
    clarity: str = CLARITY_KEEP
    wake_player: bool = False
    audio_delay: int | None = None
    wake_entity: str | None = None
    max_volume_db: float | None = None

    def for_zone(self) -> Activity:
        """The activity without what only the main zone has, outside it."""

        if self.zone == "main":
            return self
        return Activity(
            name=self.name,
            zone=self.zone,
            source=self.source,
            volume_db=self.volume_db,
            wake_player=self.wake_player,
            wake_entity=self.wake_entity,
            max_volume_db=self.max_volume_db,
        )

    def as_dict(self) -> dict[str, Any]:
        """The activity as stored in the options (unset fields left out)."""

        stored: dict[str, Any] = {KEY_NAME: self.name, KEY_ZONE: self.zone, KEY_SOURCE: self.source}
        if self.sound_mode:
            stored[KEY_SOUND_MODE] = self.sound_mode
        if self.volume_db is not None:
            stored[KEY_VOLUME] = self.volume_db
        if self.hdmi_output:
            stored[KEY_HDMI_OUTPUT] = self.hdmi_output
        if self.clarity != CLARITY_KEEP:
            stored[KEY_CLARITY] = self.clarity
        if self.wake_player:
            stored[KEY_WAKE] = True
        if self.audio_delay is not None:
            stored[KEY_AUDIO_DELAY] = self.audio_delay
        if self.wake_entity:
            stored[KEY_WAKE_ENTITY] = self.wake_entity
        if self.max_volume_db is not None:
            stored[KEY_MAX_VOLUME] = self.max_volume_db
        return stored


def parse(raw: Any) -> Activity | None:
    """An activity from the options; None for anything incomplete."""

    if not isinstance(raw, dict):
        return None
    name, zone, source = raw.get(KEY_NAME), raw.get(KEY_ZONE), raw.get(KEY_SOURCE)
    if not (isinstance(name, str) and name and isinstance(zone, str) and isinstance(source, str)):
        return None
    volume = raw.get(KEY_VOLUME)
    clarity = raw.get(KEY_CLARITY, CLARITY_KEEP)
    delay = raw.get(KEY_AUDIO_DELAY)
    wake = raw.get(KEY_WAKE_ENTITY)
    limit = raw.get(KEY_MAX_VOLUME)
    return Activity(
        name=name,
        zone=zone,
        source=source,
        sound_mode=raw.get(KEY_SOUND_MODE) or None,
        volume_db=float(volume) if isinstance(volume, (int, float)) else None,
        hdmi_output=raw.get(KEY_HDMI_OUTPUT) or None,
        clarity=clarity if clarity in (CLARITY_ON, CLARITY_OFF) else CLARITY_KEEP,
        wake_player=bool(raw.get(KEY_WAKE, False)),
        audio_delay=int(delay) if isinstance(delay, (int, float)) and not isinstance(delay, bool) else None,
        wake_entity=wake if isinstance(wake, str) and wake.split(".")[0] in WAKE_DOMAINS else None,
        max_volume_db=float(limit) if isinstance(limit, (int, float)) and not isinstance(limit, bool) else None,
    )


def activities(options: dict[str, Any], zone_id: str | None = None) -> list[Activity]:
    """The stored activities, of one zone or of all, in their order."""

    found = [item for raw in options.get(OPT_ACTIVITIES) or () if (item := parse(raw))]
    return [item for item in found if zone_id is None or item.zone == zone_id]


def zones_with_activities(options: dict[str, Any]) -> frozenset[str]:
    """The zones that have at least one activity (they get the activity select)."""

    return frozenset(item.zone for item in activities(options))


def find(options: dict[str, Any], name: str, zone_id: str | None = None) -> Activity | None:
    """An activity by its name, case and spaces ignored."""

    key = " ".join(name.split()).casefold()
    for item in activities(options, zone_id):
        if " ".join(item.name.split()).casefold() == key:
            return item
    return None


def wire_source(device: Any, code: str) -> str:
    """The code a zone reports for an input (NETWORK plays as NET)."""

    return linked_players.wire_code(device, code)


def zone_entity_id(hass: HomeAssistant, coordinator: DenonAvrCoordinator, domain: str, key: str) -> str | None:
    """The entity id of one of this receiver's entities by its key."""

    return er.async_get(hass).async_get_entity_id(domain, DOMAIN, unique_id(coordinator.device, key))


async def async_start(
    hass: HomeAssistant,
    coordinator: DenonAvrCoordinator,
    activity: Activity,
    context: Context | None = None,
) -> None:
    """Set the zone up as the activity says; raises when its input is refused.

    However it was started (select, action, voice), the zone's select shows
    it from then on (coordinator.started_activities).
    """

    player = zone_entity_id(hass, coordinator, "media_player", f"media_player_{activity.zone}")
    if player is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="activity_zone_missing",
            translation_placeholders={"activity": activity.name},
        )
    # The media player switches the zone on, waits for it and applies its
    # turn-on volume; the activity's own volume comes after, and the volume
    # remembered for the input stays out of its way (input_volume.py).
    if activity.volume_db is not None:
        coordinator.volume_held[activity.zone] = time.monotonic() + ACTIVITY_VOLUME_HOLD
    if activity.sound_mode and activity.zone == "main":
        # The new input's signal comes later: the sound by signal leaves the
        # activity's mode alone meanwhile (sound_rules.py).
        coordinator.sound_mode_held[activity.zone] = time.monotonic() + ACTIVITY_SOUND_MODE_HOLD
    if activity.audio_delay is not None and activity.zone == "main":
        # Likewise the audio delay by picture (delay_rules.py).
        coordinator.audio_delay_held = time.monotonic() + ACTIVITY_SOUND_MODE_HOLD
    if not coordinator.data.zone(activity.zone).power:
        # With "Choose the input in standby" an input alone leaves the zone off.
        await hass.services.async_call(
            "media_player", "turn_on", {ATTR_ENTITY_ID: player}, blocking=True, context=context
        )
    await hass.services.async_call(
        "media_player",
        "select_source",
        {ATTR_ENTITY_ID: player, "source": activity.source},
        blocking=True,
        context=context,
    )
    # Started once the zone took the input; the rest only fine-tunes it.
    coordinator.started_activities[activity.zone] = activity.name
    _limit(coordinator, activity)
    coordinator.async_update_listeners()
    device = coordinator.device
    if activity.sound_mode and activity.zone == "main":
        await hass.services.async_call(
            "media_player",
            "select_sound_mode",
            {ATTR_ENTITY_ID: player, "sound_mode": activity.sound_mode},
            blocking=True,
            context=context,
        )
    if activity.hdmi_output and activity.zone == "main" and device.profile.control(HDMI_OUTPUT_CONTROL):
        await device.async_set_control(HDMI_OUTPUT_CONTROL, activity.hdmi_output)
    if (
        activity.audio_delay is not None
        and activity.zone == "main"
        and device.profile.control(AUDIO_DELAY_CONTROL)
    ):
        await device.async_set_control(AUDIO_DELAY_CONTROL, activity.audio_delay)
    entry = coordinator.config_entry
    options = dict(entry.options) if entry is not None else {}
    if activity.volume_db is not None:
        raw = _volume.clamp_raw(
            device, activity.zone, device.volume_reference + activity.volume_db, options
        )
        await device.async_set_volume_raw(activity.zone, raw)
    if activity.clarity != CLARITY_KEEP and activity.zone == "main":
        clarity = zone_entity_id(hass, coordinator, "switch", "switch_speech_clarity")
        if clarity is not None:
            await hass.services.async_call(
                "switch",
                "turn_on" if activity.clarity == CLARITY_ON else "turn_off",
                {ATTR_ENTITY_ID: clarity},
                blocking=True,
                context=context,
            )
    woken: list[str] = []
    if activity.wake_player:
        link = linked_players.links(options).get(activity.source)
        if link is not None:
            woken.append(link.entity_id)
    if activity.wake_entity and activity.wake_entity not in woken:
        woken.append(activity.wake_entity)
    for entity_id in woken:
        # Not blocking: a TV that takes its time does not hold up the activity.
        if hass.states.get(entity_id) is not None:
            await hass.services.async_call(
                "homeassistant",
                "turn_on",
                {ATTR_ENTITY_ID: entity_id},
                blocking=False,
                context=context,
            )


#: The owner of an activity's temporary limit (volume.set_temporary_ceiling).
LIMIT_OWNER = "activity"


def _limit(coordinator: DenonAvrCoordinator, activity: Activity) -> None:
    """The activity's highest volume, while it runs (ActivityLimit ends it)."""

    device = coordinator.device
    if activity.max_volume_db is None:
        coordinator.activity_limits.pop(activity.zone, None)
        _volume.set_temporary_ceiling(device, activity.zone, None, LIMIT_OWNER)
        return
    _volume.set_temporary_ceiling(
        device, activity.zone, device.volume_reference + activity.max_volume_db, LIMIT_OWNER
    )
    coordinator.activity_limits[activity.zone] = [
        activity.name,
        linked_players.wire_code(device, activity.source),
        False,
    ]


class ActivityLimit:
    """Ends an activity when it ends, and keeps its zone below its highest volume.

    An activity lasts while its zone is on and on the activity's input: it
    ends when the zone turns off, leaves the input (once it had reported
    it), or another activity starts. Announcements, which borrow the zone
    for a while, end nothing. After a restart or a reload the activity the
    select restored gets its limit back once the zone reports its input, and
    a changed highest volume applies to a running activity. While it runs, a
    zone above the limit (the receiver's knob, the remote) is brought down
    to it.
    """

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        self._coordinator = coordinator
        # Per zone, the activity whose input the zone has reported.
        self._seen: dict[str, str] = {}
        # Per zone, the reported volume a bring-down was sent for.
        self._brought_down: dict[str, float] = {}

    @callback
    def async_start(self) -> Callable[[], None]:
        unsub = self._coordinator.async_add_listener(self._updated)

        def stop() -> None:
            unsub()
            for zone_id in list(self._coordinator.activity_limits):
                self._end_limit(zone_id)

        return stop

    def _end_limit(self, zone_id: str) -> None:
        self._coordinator.activity_limits.pop(zone_id, None)
        self._brought_down.pop(zone_id, None)
        _volume.set_temporary_ceiling(self._coordinator.device, zone_id, None, LIMIT_OWNER)

    def _end(self, zone_id: str) -> None:
        self._coordinator.started_activities.pop(zone_id, None)
        self._seen.pop(zone_id, None)
        self._end_limit(zone_id)

    @callback
    def _updated(self) -> None:
        coordinator = self._coordinator
        device = coordinator.device
        entry = coordinator.config_entry
        options = dict(entry.options) if entry is not None else {}
        for zone_id in [zone for zone in coordinator.activity_limits if zone not in coordinator.started_activities]:
            self._end_limit(zone_id)
        for zone_id, name in list(coordinator.started_activities.items()):
            zone = coordinator.data.zone(zone_id)
            if zone_id in coordinator.announcing or zone.power is None:
                # Borrowed for an announcement, or not reported yet.
                continue
            activity = next((item for item in activities(options, zone_id) if item.name == name), None)
            if activity is None:
                # Deleted from the options.
                self._end(zone_id)
                continue
            if zone.power and device.zone_source(zone_id) == wire_source(device, activity.source):
                self._seen[zone_id] = name
            elif not zone.power or self._seen.get(zone_id) == name:
                self._end(zone_id)
                continue
            else:
                # Not on its input yet: it was just started.
                continue
            self._hold(zone_id, activity)

    def _hold(self, zone_id: str, activity: Activity) -> None:
        """The activity's limit as the options say now; brings the zone down to it."""

        coordinator = self._coordinator
        device = coordinator.device
        if activity.max_volume_db is None:
            self._end_limit(zone_id)
            return
        _limit(coordinator, activity)
        coordinator.activity_limits[zone_id][2] = True
        entry = coordinator.config_entry
        ceiling = _volume.ceiling_raw(device, zone_id, dict(entry.options) if entry is not None else {})
        volume = coordinator.data.zone(zone_id).volume_raw
        if volume is None or volume <= ceiling:
            self._brought_down.pop(zone_id, None)
            return
        if self._brought_down.get(zone_id) == volume:
            return
        self._brought_down[zone_id] = volume
        if entry is None:
            return
        entry.async_create_background_task(
            coordinator.hass, self._async_set(zone_id, ceiling), f"denonavr_plus activity limit {zone_id}"
        )

    async def _async_set(self, zone_id: str, raw: float) -> None:
        try:
            await self._coordinator.device.async_set_volume_raw(zone_id, raw)
        except CommandNotSent as err:
            # Tried again with the next report.
            self._brought_down.pop(zone_id, None)
            _LOGGER.debug("The activity's limit could not bring %s down: %s", zone_id, err)
