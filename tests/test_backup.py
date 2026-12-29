"""Tests for backup.py: the kept backups of an entry."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from custom_components.denonavr_plus import backup as backups
from custom_components.denonavr_plus.coordinator import DenonAvrCoordinator


def _coordinator(receiver: Any) -> DenonAvrCoordinator:
    coordinator: DenonAvrCoordinator = receiver.entry.runtime_data
    return coordinator


async def test_backups_survive_a_restart_and_go_with_the_entry(
    hass: HomeAssistant, settings_receiver: Any, hass_storage: dict[str, Any]
) -> None:
    coordinator = _coordinator(settings_receiver)
    made = await coordinator.backups.async_make(coordinator, "Film night")
    assert await hass.config_entries.async_reload(settings_receiver.entry.entry_id)
    await hass.async_block_till_done()
    assert _coordinator(settings_receiver).backups.backups == [made]
    key = f"denonavr_plus.{settings_receiver.entry.entry_id}.backups"
    assert key in hass_storage
    await hass.config_entries.async_remove(settings_receiver.entry.entry_id)
    assert key not in hass_storage


async def test_a_backup_names_no_address_and_no_receiver(settings_receiver: Any) -> None:
    coordinator = _coordinator(settings_receiver)
    made = await coordinator.backups.async_make(coordinator, "Film night")
    assert "192.0.2" not in str(made)
    assert set(made) == {"id", "name", "kind", "created", "context", "values"}


async def test_the_settings_of_now_are_kept_before_anything_is_written(settings_receiver: Any) -> None:
    coordinator = _coordinator(settings_receiver)
    kept = coordinator.backups
    backup = await kept.async_make(coordinator, "Film night")
    settings_receiver.turn("PSCLV 56")
    changes, where = await kept.async_compare(coordinator, backup)
    seen: list[int] = []
    settings_receiver.on_command = lambda command: command == "PSCLV 50" and seen.append(len(kept.backups))
    assert await kept.async_restore(coordinator, backup, changes, where) == []
    assert seen == [2]
    before = kept.backups[0]
    assert (before["kind"], before["name"]) == (backups.BEFORE_RESTORE, "Film night")
    assert before["values"]["control:dialog_level"] == 6.0
    # And that one is the way back.
    settings_receiver.on_command = None
    back, where = await kept.async_compare(coordinator, before)
    assert await kept.async_restore(coordinator, before, back, where) == []
    assert settings_receiver.device.state.values["dialog_level"] == 6.0


async def test_only_the_last_three_ways_back_are_kept(settings_receiver: Any) -> None:
    coordinator = _coordinator(settings_receiver)
    kept = coordinator.backups
    backup = await kept.async_make(coordinator, "Film night")
    for _ in range(5):
        await kept.async_restore(coordinator, backup, [], backup["context"])
    assert [item["kind"] for item in kept.backups] == [backups.BEFORE_RESTORE] * 3 + [backups.MANUAL]
    await kept.async_delete([backup["id"]])
    assert kept.get(backup["id"]) is None
    assert len(kept.backups) == 3


async def test_a_receiver_that_is_off_or_away_gives_no_backup(settings_receiver: Any) -> None:
    device = settings_receiver.device
    assert backups.obstacle(device) is None
    settings_receiver.telnet.push("PWSTANDBY", "ZMOFF")
    assert backups.obstacle(device) == backups.MAIN_ZONE_OFF
    settings_receiver.telnet.set_available(False)
    assert backups.obstacle(device) == backups.NOT_CONNECTED
