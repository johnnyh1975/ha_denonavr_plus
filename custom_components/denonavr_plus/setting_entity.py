"""Base classes of the entities that change a receiver setting, one per mechanism.

A setting reaches the receiver in one of four ways: a telnet control of the
profile, an item of a setup page (avr/setup_page.py), an item of a
collection on such a page (one per input or speaker position), or the
speaker layout. Each mechanism answers the same question, whether the
receiver has the setting and takes a change of it now
(avr/refusals.Writability); the classes here turn that answer into the
entity's availability, its ``settable`` attribute and the refusal of a
change, so the platform classes only map their values.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Any

from homeassistant.helpers.entity import EntityCategory

from .avr import refusals
from .avr.errors import SettingNotTaken
from .avr.profile import ControlSpec
from .avr.refusals import Writability
from .avr.setup_page import SetupPageController
from .coordinator import DenonAvrCoordinator
from .entity import DenonAvrEntity
from .helpers import control_enabled_by_default, control_sub_device


class SettingEntity(DenonAvrEntity):
    """A setting the receiver may not have or may not take now."""

    #: The setting a refusal names (translation of setting_not_taken_<reason>).
    _setting_id: str

    @abstractmethod
    def _writability(self) -> Writability:
        """The receiver's answer for this setting, from its mechanism."""

    @property
    def available(self) -> bool:
        return super().available and self._writability().present

    def _ensure_settable(self) -> None:
        """Refuse a change the receiver would not take now, with the reason."""

        writability = self._writability()
        if not writability.settable:
            raise SettingNotTaken(self._setting_id, writability.reason or refusals.MENU_GRAYED)


class ProfileControlEntity(SettingEntity):
    """A telnet control of the profile (select, switch, number).

    Named and placed by the control: its translation key, its sub-device by
    command group, whether it starts enabled. Stays available over HTTP when
    the receiver gave its value there (DenonAvrEntity.available). The write
    is confirmed where the receiver may keep the old value
    (DenonAvrDevice.async_set_control_confirmed), which also refuses an item
    its Audio menu shows grayed.
    """

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: DenonAvrCoordinator, spec: ControlSpec, platform: str) -> None:
        super().__init__(coordinator, f"{platform}_{spec.id}", sub_device=control_sub_device(spec))
        self._spec = spec
        self._setting_id = spec.id
        self._http_control = spec.id
        self._attr_translation_key = spec.id
        self._attr_entity_registry_enabled_default = control_enabled_by_default(spec)

    def _writability(self) -> Writability:
        return self.coordinator.device.writability(self._spec.id)

    async def _async_write(self, value: object) -> None:
        await self.coordinator.device.async_set_control_confirmed(
            self._spec.id, value, turn_on=self._turn_on_for_settings
        )


class SetupPageEntity(SettingEntity):
    """An item of a setup page: the Video page unless another is given.

    Present while the page shows the item, at least grayed. A grayed item
    (e.g. ARC until HDMI Control is on) shows the value its menu shows and
    refuses a change with the reason; its attributes say whether it can be
    changed now and, for the HDMI setup, what the receiver itself has stored.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(
        self,
        coordinator: DenonAvrCoordinator,
        key: str,
        control_id: str,
        page: SetupPageController | None = None,
        sub_device: str = "video",
    ) -> None:
        super().__init__(coordinator, key, sub_device=sub_device)
        self._id = control_id
        self._setting_id = control_id
        self._attr_translation_key = control_id
        self._page = page or coordinator.device.video_config

    def _writability(self) -> Writability:
        return self._page.writability(self._id)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attributes: dict[str, Any] = {"settable": self._writability().settable}
        if (own := self._device.own_setting(self._id)) is not None:
            attributes["own_setting"] = own
        return attributes

    async def _async_write(self, wire: str) -> None:
        self._ensure_settable()
        await self._page.async_set(self._id, wire)


class SetupItemEntity(SettingEntity):
    """An item of a collection on a setup page, e.g. a setting of one input.

    Present while the page lists the item; a grayed one (TV Audio for the
    input settings) shows its value and refuses a change with the reason.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(
        self,
        coordinator: DenonAvrCoordinator,
        key: str,
        collection_id: str,
        slot: str,
        sub_device: str,
        page: SetupPageController | None = None,
    ) -> None:
        super().__init__(coordinator, key, sub_device=sub_device)
        self._collection = collection_id
        self._slot = slot
        self._setting_id = collection_id
        self._page = page or coordinator.device.video_config

    def _item(self) -> dict[str, Any] | None:
        return self._page.collection(self._collection).get(self._slot)

    def _writability(self) -> Writability:
        return self._page.item_writability(self._collection, self._slot)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"settable": self._writability().settable}

    async def _async_write(self, wire: str) -> None:
        self._ensure_settable()
        await self._page.async_set_item(self._collection, self._slot, wire)
