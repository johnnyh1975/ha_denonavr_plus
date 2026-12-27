"""Button platform for the Denon AVR Plus integration.

Momentary actions that do not map to a stateful entity: the graphic-EQ
helpers on the EQ sub-device (when the receiver has a graphic EQ this
profile can drive), saving a quick select preset (one per preset the
receiver reports), and the profile's command buttons (channel level reset,
network restart), which start disabled.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import all_zones, choices, layout_repair, no_sound, picture_check
from .avr.models import ZoneDescriptor
from .avr.speaker_layout import LayoutNotSeen
from .avr.transport.heos import HeosCommandError
from .const import DOMAIN
from .coordinator import DenonAvrConfigEntry, DenonAvrCoordinator
from .avr.refusals import Writability
from .setting_entity import SettingEntity
from .entity import DenonAvrEntity, add_planned, receiver_action, zone_device
from .helpers import control_zone_shown


# The graphic EQ buttons write the setup interface one at a time.
PARALLEL_UPDATES = 1


def planned(coordinator: DenonAvrCoordinator, options: dict[str, Any]) -> list[ButtonEntity]:
    """Create the graphic-EQ action buttons when the receiver supports them.

    The plan of this platform (entity_plan.py): what is set up, and what a
    start compares once the receiver has answered everything. Builds the
    entities without side effects.
    """

    entities: list[ButtonEntity] = []
    if coordinator.device.graphic_eq.supported:
        entities.append(DenonAvrEqApply(coordinator))
        entities.append(DenonAvrEqCurveCopy(coordinator))
        entities.append(DenonAvrEqSetDefaults(coordinator))
    device = coordinator.device
    entities.extend(
        DenonAvrQuickSelectSave(coordinator, number)
        for number in sorted(device.discovery.quick_select_names)
    )
    # Recall each quick select: for dashboards, Apple Home and voice, where a
    # select is clumsy. Zone 2 where the receiver answers Z2QUICK ?.
    options = options
    zone2 = device.profile.control("zone2_quick_select")
    for zone in device.discovery.zones:
        if zone.is_main or (
            zone.id == "zone2"
            and zone2 is not None
            and device.discovery.has_control(zone2.scope, zone2.feature, zone2.id)
            and control_zone_shown(zone2, options)
        ):
            entities.extend(
                DenonAvrQuickSelectRecall(coordinator, zone, number)
                for number in sorted(device.discovery.quick_select_names)
            )
    entities.extend(DenonAvrCommandButton(coordinator, name) for name in device.button_commands)
    entities.append(DenonAvrRecoverAudio(coordinator))
    if device.heos_enabled:
        entities.append(DenonAvrAddFavorite(coordinator))
    if device.speaker_layout.supported:
        entities.append(DenonAvrSpeakerLayoutApply(coordinator))
    entities.extend(
        DenonAvrWhyNoSound(coordinator, zone)
        for zone in device.discovery.zones
        if choices.zone_enabled(options, zone.id)
    )
    if device.signal_supported:
        # Only where the receiver reports its video (the video sensors).
        entities.append(DenonAvrPictureCheck(coordinator))
    if len(all_zones.zones_shown(coordinator, options)) > 1:
        entities.append(DenonAvrAllZones(coordinator, "mute"))
        entities.append(DenonAvrAllZones(coordinator, "off"))
    return entities


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DenonAvrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the planned entities."""

    coordinator = entry.runtime_data
    async_add_entities(add_planned(coordinator, Platform.BUTTON, planned(coordinator, dict(entry.options))))

#: How receivers name their presets by default (Marantz: Smart Select).
_PRESET_WORDS = ("quick select", "smart select")


def _quick_select_key(key: str, name: str) -> str:
    """The name without "Quick Select" in front where the receiver's name has it.

    A receiver names its presets "Quick Select 1" until they are renamed;
    the button then read "Quick Select Quick Select 1" (review 1.6, J5).
    """

    return f"{key}_named" if name.casefold().startswith(_PRESET_WORDS) else key


class DenonAvrQuickSelectRecall(DenonAvrEntity, ButtonEntity):
    """Recall one quick select preset of a zone (MSQUICK<n>, Z2QUICK<n>).

    The main zone's start shown, Zone 2's hidden with the zone's other
    settings.
    """

    def __init__(self, coordinator: DenonAvrCoordinator, zone: ZoneDescriptor, number: int) -> None:
        super().__init__(
            coordinator, f"button_quick_select_{zone.id}_{number}", sub_device=zone_device(zone)
        )
        self._zone = zone.id
        self._number = number
        name = coordinator.device.discovery.quick_select_names[number]
        self._attr_translation_key = _quick_select_key("quick_select_recall", name)
        self._attr_translation_placeholders = {"name": name}
        self._attr_entity_registry_enabled_default = zone.is_main

    @receiver_action
    async def async_press(self) -> None:
        await self.coordinator.device.async_select_quick_select(self._number, self._zone)


class DenonAvrQuickSelectSave(DenonAvrEntity, ButtonEntity):
    """Store the current settings in one quick select preset (MSQUICK<n> MEMORY).

    It overwrites the preset, so it is a configuration button and starts
    disabled.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: DenonAvrCoordinator, number: int) -> None:
        super().__init__(coordinator, f"button_quick_select_save_{number}")
        self._number = number
        name = coordinator.device.discovery.quick_select_names[number]
        self._attr_translation_key = _quick_select_key("quick_select_save", name)
        self._attr_translation_placeholders = {"name": name}

    @receiver_action
    async def async_press(self) -> None:
        await self.coordinator.device.async_save_quick_select(self._number)


class DenonAvrCommandButton(DenonAvrEntity, ButtonEntity):
    """A command without state from the profile (channel level reset, network restart)."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: DenonAvrCoordinator, name: str) -> None:
        sub_device = "speakers" if name == "channel_level_reset" else None
        super().__init__(coordinator, f"button_{name}", sub_device=sub_device)
        self._name = name
        self._attr_translation_key = name
        if name == "network_restart":
            self._attr_device_class = ButtonDeviceClass.RESTART

    @receiver_action
    async def async_press(self) -> None:
        await self.coordinator.device.async_press(self._name)


class DenonAvrEqApply(DenonAvrEntity, ButtonEntity):
    """Write the edited band curve to the receiver.

    The band sliders stage their values locally (the receiver accepts only a
    full band block, not a single band); pressing this applies the whole curve.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        super().__init__(coordinator, "button_eq_apply", sub_device="eq")
        self._attr_translation_key = "eq_apply"

    @receiver_action
    async def async_press(self) -> None:
        await self.coordinator.device.graphic_eq.apply()


class DenonAvrEqCurveCopy(DenonAvrEntity, ButtonEntity):
    """Copy the reference curve into the manual graphic EQ as a starting point."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        super().__init__(coordinator, "button_eq_curve_copy", sub_device="eq")
        self._attr_translation_key = "eq_copy_curve"

    @receiver_action
    async def async_press(self) -> None:
        await self.coordinator.device.graphic_eq.curve_copy()


class DenonAvrEqSetDefaults(DenonAvrEntity, ButtonEntity):
    """Reset the manual graphic EQ to its defaults (a flat curve)."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        super().__init__(coordinator, "button_eq_set_defaults", sub_device="eq")
        self._attr_translation_key = "eq_default"

    @receiver_action
    async def async_press(self) -> None:
        await self.coordinator.device.graphic_eq.set_defaults()


class DenonAvrRecoverAudio(DenonAvrEntity, ButtonEntity):
    """Standby and back on with the same input, for a receiver stuck silent.

    As TheFab21/ha-denon-marantz-avr offers it. Starts disabled: rarely
    needed, and it interrupts what plays.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        super().__init__(coordinator, "button_recover_audio")
        self._attr_translation_key = "recover_audio"

    @receiver_action
    async def async_press(self) -> None:
        await self.coordinator.device.async_recover_audio()



class DenonAvrWhyNoSound(DenonAvrEntity, ButtonEntity):
    """Why is there no sound? Fixes what it safely can and posts what it found.

    See no_sound.py: switching the zone on, unmuting and HDMI audio back to
    the receiver are fixed; volume, speakers and inputs are only named.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: DenonAvrCoordinator, zone: ZoneDescriptor) -> None:
        super().__init__(coordinator, f"button_why_no_sound_{zone.id}", sub_device=zone_device(zone))
        self._zone = zone
        self._attr_translation_key = "why_no_sound"

    @receiver_action
    async def async_press(self) -> None:
        result = await no_sound.async_check(
            self.hass, self.coordinator, self._zone.id, self._entry_options, fix=True
        )
        entry = self.coordinator.config_entry
        assert entry is not None  # noqa: S101 -- narrows the type for mypy
        await no_sound.async_notify(self.hass, entry.entry_id, self._zone.id, result)


class DenonAvrAddFavorite(DenonAvrEntity, ButtonEntity):
    """Add the station HEOS plays to the HEOS favorites.

    Starts disabled: only a radio station can be added, and only with a HEOS
    account signed in on the receiver.
    """

    _attr_entity_registry_enabled_default = False
    _attr_translation_key = "add_favorite"

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        super().__init__(coordinator, "button_add_favorite")

    @receiver_action
    async def async_press(self) -> None:
        now = self.coordinator.data.now_playing
        heos = self.coordinator.device.heos
        if heos is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="heos_unavailable",
                translation_placeholders={
                    "model": self.coordinator.device.discovery.device.model_name or "receiver"
                },
            )
        if not now.active or now.media_type != "station":
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_station")
        try:
            await heos.async_add_to_favorites()
        except (HeosCommandError, ConnectionError, TimeoutError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="add_favorite_failed",
                translation_placeholders={"error": str(err)},
            ) from err


class DenonAvrPictureCheck(DenonAvrEntity, ButtonEntity):
    """Picture check: posts whether the picture leaves as it arrives (picture_check.py)."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "picture_check"

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        super().__init__(coordinator, "button_picture_check")

    @receiver_action
    async def async_press(self) -> None:
        result = await picture_check.async_check(self.hass, self.coordinator, self._entry_options)
        entry = self.coordinator.config_entry
        assert entry is not None  # noqa: S101 -- narrows the type for mypy
        await picture_check.async_notify(self.hass, entry.entry_id, result)


class DenonAvrAllZones(DenonAvrEntity, ButtonEntity):
    """All zones muted, or all zones off, at once (all_zones.py)."""

    def __init__(self, coordinator: DenonAvrCoordinator, what: str) -> None:
        super().__init__(coordinator, f"button_all_zones_{what}")
        self._what = what
        self._attr_translation_key = f"all_zones_{what}"

    async def async_press(self) -> None:
        action = all_zones.async_mute_all if self._what == "mute" else all_zones.async_off_all
        await action(self.hass, self.coordinator, self._entry_options, self._context)


class DenonAvrSpeakerLayoutApply(SettingEntity, ButtonEntity):
    """Write the speaker layout prepared in its select (Web Control generation).

    The receiver resets the speaker positions and front speaker A/B with a new
    layout; what it reset becomes a repair that puts it back.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False
    _attr_translation_key = "speaker_layout_apply"
    _setting_id = "speaker_layout"

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        super().__init__(coordinator, "button_speaker_layout_apply", sub_device="speakers")

    def _writability(self) -> Writability:
        return self.coordinator.device.speaker_layout.writability

    @property
    def available(self) -> bool:
        # Not while a layout is written or put back: pressed again, it would wait.
        return super().available and self._writability().settable

    @receiver_action
    async def async_press(self) -> None:
        entry = self.coordinator.config_entry
        assert entry is not None  # noqa: S101 -- narrows the type for mypy
        entry_id = entry.entry_id
        # A repair still open keeps its state before: that is the one to go back to.
        earlier = layout_repair.open_point(self.hass, entry_id)
        try:
            point = await self.coordinator.device.speaker_layout.async_apply(
                earlier["before"] if earlier else None
            )
        except LayoutNotSeen as err:
            # Not seen in time, maybe taken all the same: the way back stays.
            layout_repair.async_report(self.hass, self.coordinator, err.point)
            raise
        finally:
            self.coordinator.async_update_listeners()
        if point is not None:
            layout_repair.async_report(self.hass, self.coordinator, point)
