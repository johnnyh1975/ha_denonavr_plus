"""Binary sensor platform for the Denon AVR Plus integration.

Exposes the telnet connectivity as a diagnostic connectivity binary sensor. It
reports the raw link state and therefore stays functional even when the other
entities are unavailable because the link is down.

The problem sensor is on while a repair about the control connection or about
settings the receiver reset is open: an automation can react to it, which it
cannot to a repair.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import layout_repair, setup_report
from .const import DOMAIN
from .coordinator import DenonAvrConfigEntry, DenonAvrCoordinator
from .entity import DenonAvrEntity, add_planned


# Read only; the coordinator pushes every update.
PARALLEL_UPDATES = 0

def planned(coordinator: DenonAvrCoordinator, options: dict[str, Any]) -> list[BinarySensorEntity]:
    """Create the connectivity and problem sensors, and the firmware one on HEOS receivers.

    The plan of this platform (entity_plan.py): what is set up, and what a
    start compares once the receiver has answered everything. Builds the
    entities without side effects.
    """

    entities: list[BinarySensorEntity] = [
        DenonAvrConnectivitySensor(coordinator),
        DenonAvrProblemSensor(coordinator),
    ]
    if coordinator.device.heos_enabled and not coordinator.device.telnet_media:
        entities.append(DenonAvrFirmwareSensor(coordinator))
    return entities


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DenonAvrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the planned entities."""

    coordinator = entry.runtime_data
    async_add_entities(add_planned(coordinator, Platform.BINARY_SENSOR, planned(coordinator, dict(entry.options))))

class DenonAvrConnectivitySensor(DenonAvrEntity, BinarySensorEntity):
    """Reports whether the telnet control link is currently up."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        super().__init__(coordinator, "binary_sensor_connectivity")
        self._attr_translation_key = "connectivity"

    @property
    def available(self) -> bool:
        # This sensor must remain available so it can report a lost connection.
        return self.coordinator.last_update_success

    @property
    def is_on(self) -> bool:
        return self.coordinator.available


class DenonAvrProblemSensor(DenonAvrEntity, BinarySensorEntity):
    """On while the control connection is disturbed, or settings were reset.

    When that is so is decided where the repairs are raised (coordinator.py,
    setup_report.py, layout_repair.py); this sensor only follows them. So it
    goes off with the repair, also when the user ignores it: for the changed
    setup that is the way to say it is fine. A receiver that does not answer
    at all raises none, as it may simply be off.
    """

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        super().__init__(coordinator, "binary_sensor_problem")
        self._attr_translation_key = "problem"
        entry = coordinator.config_entry
        assert entry is not None  # noqa: S101 -- narrows the type for mypy
        #: The repairs that count, by id, with their name in the attribute.
        self._issues = {
            coordinator.telnet_unavailable_issue_id: "telnet_unavailable",
            coordinator.telnet_unstable_issue_id: "telnet_unstable",
            setup_report.issue_id(entry.entry_id): "setup_changed",
            layout_repair.issue_id(entry.entry_id): layout_repair.ISSUE,
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            self.hass.bus.async_listen(
                ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED, self._issues_updated
            )
        )

    @callback
    def _issues_updated(self, event: Event[ir.EventIssueRegistryUpdatedData]) -> None:
        if event.data["domain"] == DOMAIN and event.data["issue_id"] in self._issues:
            self.async_write_ha_state()

    @property
    def available(self) -> bool:
        # A lost connection is what it reports, so it stays available without one.
        return True

    @property
    def _problems(self) -> list[str]:
        registry = ir.async_get(self.hass)
        return [
            name
            for issue_id, name in self._issues.items()
            if (issue := registry.async_get_issue(DOMAIN, issue_id)) is not None
            # Not active: known from before a restart, not raised since.
            and issue.active
            and issue.dismissed_version is None
        ]

    @property
    def is_on(self) -> bool:
        return bool(self._problems)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"problems": self._problems}


class DenonAvrFirmwareSensor(DenonAvrEntity, BinarySensorEntity):
    """Whether HEOS has a firmware update for the receiver (package 31).

    HEOS tells only that there is one (player/check_update), not its
    version; the receiver installs it from its menu or the HEOS app. For
    automations; the update entity (update.py) shows the same under
    Settings → Updates. Asked every 12 hours while HEOS answers. Starts
    disabled: the update entity is where people look for it.
    """

    _attr_device_class = BinarySensorDeviceClass.UPDATE
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: DenonAvrCoordinator) -> None:
        super().__init__(coordinator, "binary_sensor_firmware_update")
        self._attr_translation_key = "firmware_update"

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.device.firmware_update

