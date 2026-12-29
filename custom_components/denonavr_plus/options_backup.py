"""Back up and restore the receiver's settings: the steps in the options.

backup -> backup_make -> backup_making -> backup_made
       -> backup_restore (which one) -> backup_compare
          -> backup_preview (what changes, by part; what does not, first)
          -> backup_writing -> backup_done or backup_left
       -> backup_delete

Nothing is written before backup_preview is submitted. Closing the window
while it writes does not stop it: half a backup would be the worst result.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState, ConfigFlowResult
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
from homeassistant.util import dt as dt_util

from . import backup as backups
from .avr import backup as receiver_backup
from .avr.backup import Difference
from .avr.errors import CommandNotSent
from .backup_texts import BackupTexts
from .options_base import OptionsFlowBase
from .setting_texts import SettingTexts, async_setting_texts

if TYPE_CHECKING:
    from .coordinator import DenonAvrCoordinator

_LOGGER = logging.getLogger(__name__)

FIELD_NAME = "name"
FIELD_BACKUP = "backup"
FIELD_BACKUPS = "backups"
#: The switch for what stays different, and the changes of each part.
FIELD_ACCEPT = "accept_left"
FIELD_CHANGES = "changes"

type _Run = Callable[
    [DenonAvrCoordinator, Callable[[float], None]], Coroutine[Any, Any, Any]
]


def when(backup: backups.Backup) -> str:
    """The time of a backup, the same in every language."""

    made = dt_util.parse_datetime(backup["created"])
    return dt_util.as_local(made).strftime("%Y-%m-%d %H:%M") if made else "–"


class BackupSteps(OptionsFlowBase):
    """The steps of a backup, mixed into the options flow."""

    _backup_tasks: dict[str, asyncio.Task[Any]]
    _backup_name: str = ""
    _backup: backups.Backup | None = None
    _differences: list[Difference]
    _compared_in: dict[str, Any]
    _to_write: list[Difference]
    _failure: str = "backup_failed"

    def _coordinator(self) -> DenonAvrCoordinator | None:
        if self.config_entry.state is not ConfigEntryState.LOADED:
            return None
        coordinator: DenonAvrCoordinator = self.config_entry.runtime_data
        return coordinator

    def _backup_obstacle(self) -> str | None:
        coordinator = self._coordinator()
        return (
            backups.NOT_CONNECTED
            if coordinator is None
            else backups.obstacle(coordinator.device)
        )

    def _kept(self) -> list[backups.Backup]:
        coordinator = self._coordinator()
        return coordinator.backups.backups if coordinator is not None else []

    async def _backup_options(self) -> list[SelectOptionDict]:
        texts = await self._backup_texts()
        before = texts.text(
            "selector.backup_item.options.before_restore", "Before restoring"
        )
        return [
            SelectOptionDict(
                value=item["id"],
                label=f"{when(item)} · "
                + (
                    f"{before}: {item['name']}"
                    if item["kind"] == backups.BEFORE_RESTORE
                    else item["name"]
                ),
            )
            for item in self._kept()
        ]

    async def _backup_texts(self) -> SettingTexts:
        return await async_setting_texts(
            self.hass, self.config_entry.runtime_data.device
        )

    async def async_step_backup(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        options = ["backup_make"]
        if self._kept():
            options += ["backup_restore", "backup_delete"]
        return self.async_show_menu(step_id="backup", menu_options=options)

    # Making one ------------------------------------------------------------

    async def async_step_backup_make(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if (reason := self._backup_obstacle()) is not None:
            return self.async_abort(reason=reason)
        if user_input is not None and user_input[FIELD_NAME].strip():
            self._backup_name = user_input[FIELD_NAME].strip()
            return await self.async_step_backup_making()
        model = (
            self.config_entry.runtime_data.device.discovery.device.model_name
            or "Denon AVR"
        )
        return self.async_show_form(
            step_id="backup_make",
            data_schema=vol.Schema(
                {vol.Required(FIELD_NAME, default=model): TextSelector()}
            ),
        )

    async def async_step_backup_making(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self._backup_progress(
            "backup_making",
            lambda coordinator, progress: coordinator.backups.async_make(
                coordinator, self._backup_name, progress
            ),
            "backup_made",
        )

    async def async_step_backup_made(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self._save({})
        made = self._backup_tasks["backup_making"].result()
        return self.async_show_form(
            step_id="backup_made",
            description_placeholders={
                "name": made["name"],
                "count": str(len(made["values"])),
            },
        )

    # Deleting --------------------------------------------------------------

    async def async_step_backup_delete(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        coordinator = self._coordinator()
        if coordinator is None:
            return self.async_abort(reason=backups.NOT_CONNECTED)
        if user_input is not None:
            await coordinator.backups.async_delete(user_input.get(FIELD_BACKUPS, []))
            return self._save({})
        selector = SelectSelector(
            SelectSelectorConfig(
                options=await self._backup_options(),
                multiple=True,
                mode=SelectSelectorMode.LIST,
            )
        )
        return self.async_show_form(
            step_id="backup_delete",
            data_schema=vol.Schema({vol.Optional(FIELD_BACKUPS, default=[]): selector}),
        )

    # Restoring -------------------------------------------------------------

    async def async_step_backup_restore(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if (reason := self._backup_obstacle()) is not None:
            return self.async_abort(reason=reason)
        if user_input is not None:
            self._backup = self.config_entry.runtime_data.backups.get(
                user_input[FIELD_BACKUP]
            )
            if self._backup is not None:
                return await self.async_step_backup_compare()
        options = await self._backup_options()
        if not options:
            return self.async_abort(reason="backup_none")
        selector = SelectSelector(
            SelectSelectorConfig(options=options, mode=SelectSelectorMode.LIST)
        )
        return self.async_show_form(
            step_id="backup_restore",
            data_schema=vol.Schema(
                {vol.Required(FIELD_BACKUP, default=options[0]["value"]): selector}
            ),
        )

    async def async_step_backup_compare(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        backup = self._backup
        assert backup is not None  # noqa: S101 -- narrows the type for mypy
        return self._backup_progress(
            "backup_compare",
            lambda coordinator, progress: coordinator.backups.async_compare(
                coordinator, backup, progress
            ),
            "backup_compared",
        )

    async def async_step_backup_compared(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Which page follows: what changes, only what does not, or that all is the same."""

        self._differences, self._compared_in = self._backup_tasks["backup_compare"].result()
        if not self._differences:
            return self.async_abort(reason="backup_same")
        if all(item.reason is not None for item in self._differences):
            return await self.async_step_backup_by_hand()
        return await self.async_step_backup_preview()

    async def async_step_backup_preview(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """What changes, by part, with old and new; what does not comes first."""

        return await self._preview("backup_preview", user_input)

    async def async_step_backup_preview_left(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._preview("backup_preview_left", user_input)

    async def _preview(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        changes = [item for item in self._differences if item.reason is None]
        left = [item for item in self._differences if item.reason is not None]
        parts = {
            area: found
            for area in receiver_backup.AREAS
            if (found := [item for item in changes if item.area == area])
        }
        errors: dict[str, str] = {}
        if user_input is not None:
            self._to_write = [
                item
                for area, found in parts.items()
                for item in found
                if item.key in user_input.get(area, {}).get(FIELD_CHANGES, [])
            ]
            if left and not user_input.get(FIELD_ACCEPT):
                errors[FIELD_ACCEPT] = "backup_accept_left"
            elif not self._to_write:
                errors["base"] = "backup_nothing_chosen"
            elif (reason := self._backup_obstacle()) is not None:
                return self.async_abort(reason=reason)
            else:
                return await self.async_step_backup_writing()
        assert self._backup is not None  # noqa: S101 -- narrows the type for mypy
        texts = BackupTexts(
            self.config_entry.runtime_data.device, await self._backup_texts()
        )
        given = user_input or {}
        fields: dict[Any, Any] = {}
        if left:
            fields[
                vol.Required(FIELD_ACCEPT, default=bool(given.get(FIELD_ACCEPT)))
            ] = BooleanSelector()
        for area, found in parts.items():
            ticked = given.get(area, {}).get(FIELD_CHANGES, [item.key for item in found])
            # A list to tick, one change per line: Home Assistant shows the
            # description of a section as one paragraph.
            selector = SelectSelector(
                SelectSelectorConfig(
                    options=[SelectOptionDict(value=item.key, label=texts.line(item)) for item in found],
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                )
            )
            fields[vol.Required(area)] = section(
                # Suggested, not a default: left out means that nothing is ticked.
                vol.Schema(
                    {vol.Optional(FIELD_CHANGES, description={"suggested_value": ticked}): selector}
                ),
                {"collapsed": True},
            )
        return self.async_show_form(
            step_id="backup_preview_left" if left else "backup_preview",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={
                "name": self._backup["name"],
                "when": when(self._backup),
                "count": str(len(changes)),
                "left_count": str(len(left)),
                "left": texts.left(left, self._backup["context"]),
                **{f"{area}_count": str(len(found)) for area, found in parts.items()},
            },
        )

    async def async_step_backup_by_hand(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Only differences that cannot be written now."""

        if user_input is not None:
            return self._save({})
        assert self._backup is not None  # noqa: S101 -- narrows the type for mypy
        texts = BackupTexts(
            self.config_entry.runtime_data.device, await self._backup_texts()
        )
        return self.async_show_form(
            step_id="backup_by_hand",
            description_placeholders={
                "left_count": str(len(self._differences)),
                "left": texts.left(self._differences, self._backup["context"]),
            },
        )

    async def async_step_backup_writing(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        backup = self._backup
        assert backup is not None  # noqa: S101 -- narrows the type for mypy

        async def write(
            coordinator: DenonAvrCoordinator, progress: Callable[[float], None]
        ) -> list[Difference]:
            # A task of the entry: closing the window cancels only the waiting.
            writing = self.config_entry.async_create_background_task(
                self.hass,
                coordinator.backups.async_restore(
                    coordinator, backup, self._to_write, self._compared_in, progress
                ),
                "denonavr_plus restore backup",
            )
            return await asyncio.shield(writing)

        return self._backup_progress("backup_writing", write, "backup_written")

    async def async_step_backup_written(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        not_taken: list[Difference] = self._backup_tasks["backup_writing"].result()
        return await self._written("backup_left" if not_taken else "backup_done", None)

    async def async_step_backup_done(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._written("backup_done", user_input)

    async def async_step_backup_left(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._written("backup_left", user_input)

    async def _written(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self._save({})
        not_taken: list[Difference] = self._backup_tasks["backup_writing"].result()
        texts = BackupTexts(
            self.config_entry.runtime_data.device, await self._backup_texts()
        )
        return self.async_show_form(
            step_id=step_id,
            description_placeholders={
                "count": str(len({item.key for item in self._to_write} - {item.key for item in not_taken})),
                "left_count": str(len(not_taken)),
                "left": texts.lines(not_taken),
            },
        )

    # Helpers ---------------------------------------------------------------

    async def async_step_backup_failed(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_abort(reason=self._failure)

    def _backup_progress(
        self, step_id: str, run: _Run, next_step: str
    ) -> ConfigFlowResult:
        """Start a part, show its progress, go on when it is done."""

        if not hasattr(self, "_backup_tasks"):
            self._backup_tasks = {}
        task = self._backup_tasks.get(step_id)
        started = task is None
        if task is None:
            coordinator = self._coordinator()
            if coordinator is None:
                return self.async_abort(reason=backups.NOT_CONNECTED)
            task = self.hass.async_create_task(
                run(coordinator, self.async_update_progress), f"denonavr_plus {step_id}"
            )
            self._backup_tasks[step_id] = task
        # Shown at least once: the next step must not receive this step's input.
        if started or not task.done():
            return self.async_show_progress(
                step_id=step_id, progress_action=step_id, progress_task=task
            )
        error = None if task.cancelled() else task.exception()
        if isinstance(error, backups.PlaceChanged | CommandNotSent):
            # Expected, and nothing was written: writing itself takes both.
            self._failure = (
                "backup_place_changed" if isinstance(error, backups.PlaceChanged) else "backup_no_answer"
            )
            return self.async_show_progress_done(next_step_id="backup_failed")
        if task.cancelled() or error is not None:
            self._failure = (
                "backup_broken"
                # Cancelled: the entry was unloaded, and something may be written.
                if isinstance(error, backups.RestoreBroken)
                or (error is None and step_id == "backup_writing")
                else "backup_failed"
            )
            _LOGGER.error(
                "Backup of the receiver's settings: %s failed",
                step_id,
                exc_info=error,
            )
            return self.async_show_progress_done(next_step_id="backup_failed")
        return self.async_show_progress_done(next_step_id=next_step)
