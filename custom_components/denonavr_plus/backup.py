"""Backups of the receiver's settings: kept per entry, made, and written back.

What a backup holds and what can be written back is avr/backup.py; the dialog
is options_backup.py. The backups are in a store of the entry's own, so they
are part of Home Assistant's backup too.

Before anything is written back, the settings of that moment are kept as a
backup of its own kind. That is the way back, so writing does not start
without it.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.ulid import ulid_now

from .avr import backup as receiver_backup
from .avr.backup import Difference
from .const import DOMAIN

if TYPE_CHECKING:
    from .avr.device import DenonAvrDevice
    from .coordinator import DenonAvrCoordinator

STORE_VERSION = 1
#: Made by the user, and made by itself before one was written back.
MANUAL = "manual"
BEFORE_RESTORE = "before_restore"
#: How many of the latter are kept. The user's own stay until deleted.
KEPT_BEFORE_RESTORE = 3

NOT_CONNECTED = "backup_not_connected"
MAIN_ZONE_OFF = "backup_main_zone_off"

type Backup = dict[str, Any]


class PlaceChanged(Exception):
    """Another input or speaker preset is chosen than when the backup was compared."""


class RestoreBroken(Exception):
    """Writing ended with an unexpected error; some settings may be written."""


def obstacle(device: DenonAvrDevice) -> str | None:
    """Why the settings cannot be read or written now (an abort reason), or None.

    In standby a receiver reports only part of its settings and takes none.
    """

    if not device.telnet_connected:
        return NOT_CONNECTED
    return None if device.state.zone("main").power else MAIN_ZONE_OFF


class Backups:
    """The backups of one entry, newest first."""

    def __init__(self, hass: HomeAssistant, entry_id: str, lock: asyncio.Lock) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass, STORE_VERSION, f"{DOMAIN}.{entry_id}.backups"
        )
        self.backups: list[Backup] = []
        # Shared with the receiver test: it changes settings for a moment.
        self._lock = lock

    async def async_load(self) -> None:
        self.backups = list((await self._store.async_load() or {}).get("backups", []))

    async def async_remove(self) -> None:
        await self._store.async_remove()

    def get(self, backup_id: str) -> Backup | None:
        return next((item for item in self.backups if item["id"] == backup_id), None)

    async def _async_keep(self, backups: list[Backup]) -> None:
        own = [item for item in backups if item["kind"] == BEFORE_RESTORE][
            :KEPT_BEFORE_RESTORE
        ]
        backups = [
            item for item in backups if item["kind"] != BEFORE_RESTORE or item in own
        ]
        await self._store.async_save({"backups": backups})
        self.backups = backups

    async def _async_make(
        self,
        coordinator: DenonAvrCoordinator,
        name: str,
        kind: str,
        on_progress: Callable[[float], None] | None = None,
    ) -> Backup:
        device = coordinator.device
        values = await receiver_backup.async_read(device, on_progress)
        made = {
            "id": ulid_now(),
            "name": name,
            "kind": kind,
            "created": dt_util.utcnow().isoformat(),
            "context": receiver_backup.context(device),
            "values": values,
        }
        await self._async_keep([made, *self.backups])
        return made

    async def async_make(
        self,
        coordinator: DenonAvrCoordinator,
        name: str,
        on_progress: Callable[[float], None] | None = None,
    ) -> Backup:
        """Read the settings and keep them under a name."""

        async with self._lock:
            return await self._async_make(coordinator, name, MANUAL, on_progress)

    async def async_delete(self, backup_ids: list[str]) -> None:
        await self._async_keep(
            [item for item in self.backups if item["id"] not in backup_ids]
        )

    async def async_compare(
        self,
        coordinator: DenonAvrCoordinator,
        backup: Backup,
        on_progress: Callable[[float], None] | None = None,
    ) -> tuple[list[Difference], dict[str, Any]]:
        """What is not as in the backup now, and the input and preset this holds for."""

        device = coordinator.device
        async with self._lock:
            now = await receiver_backup.async_read(device, on_progress)
            return receiver_backup.compare(device, backup, now), receiver_backup.context(device)

    async def async_restore(
        self,
        coordinator: DenonAvrCoordinator,
        backup: Backup,
        changes: list[Difference],
        compared_in: dict[str, Any],
        on_progress: Callable[[float], None] | None = None,
    ) -> list[Difference]:
        """Keep the settings of now, then write the changes; returns what is not as in the backup.

        `compared_in` is the context async_compare() gave with the changes. In
        another one nothing is written: PlaceChanged.
        """

        device = coordinator.device
        async with self._lock:
            # Looked at before too, so that a way back is not kept for nothing
            # in the place of an older one.
            if receiver_backup.context(device) != compared_in:
                raise PlaceChanged
            before = await self._async_make(coordinator, backup["name"], BEFORE_RESTORE)
            if before["context"] != compared_in:
                raise PlaceChanged
            try:
                return await receiver_backup.async_write(
                    device, backup, before["values"], changes, on_progress
                )
            except Exception as err:
                raise RestoreBroken from err
