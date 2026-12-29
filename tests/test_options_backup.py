"""Tests for options_backup.py: back up and restore in the options."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.denonavr_plus import backup as backups
from custom_components.denonavr_plus.avr import backup as receiver_backup

from .common import options_step


async def _next(hass: HomeAssistant, result: Any, given: dict[str, Any] | None = None) -> Any:
    """Submit a page and wait through the progress after it."""

    configure = hass.config_entries.options.async_configure
    result = await configure(result["flow_id"], {} if given is None else given)
    while result["type"] is FlowResultType.SHOW_PROGRESS:
        await hass.async_block_till_done(wait_background_tasks=True)
        result = await configure(result["flow_id"])
    return result


async def _open(hass: HomeAssistant, receiver: Any, step: str) -> Any:
    menu = await options_step(hass, receiver.entry, "backup")
    assert step in menu["menu_options"]
    return await hass.config_entries.options.async_configure(menu["flow_id"], {"next_step_id": step})


def _changes(page: Any) -> dict[str, dict[str, str]]:
    """The lines of each part, by the value that ticks them."""

    return {
        str(part): {
            item["value"]: item["label"] for item in inner.schema.schema["changes"].config["options"]
        }
        for part, inner in page["data_schema"].schema.items()
        if str(part) != "accept_left"
    }


def _all(page: Any) -> dict[str, Any]:
    """Every change ticked, as the page starts."""

    return {part: {"changes": list(lines)} for part, lines in _changes(page).items()}


async def _backed_up(hass: HomeAssistant, receiver: Any, name: str = "Film night") -> None:
    result = await _next(hass, await _open(hass, receiver, "backup_make"), {"name": name})
    assert result["step_id"] == "backup_made"
    receiver.telnet.sent.clear()


async def _preview(hass: HomeAssistant, receiver: Any) -> Any:
    page = await _open(hass, receiver, "backup_restore")
    newest = receiver.entry.runtime_data.backups.backups[0]["id"]
    return await _next(hass, page, {"backup": newest})


async def test_a_backup_is_made_and_changes_nothing(hass: HomeAssistant, settings_receiver: Any) -> None:
    options = dict(settings_receiver.entry.options)
    menu = await options_step(hass, settings_receiver.entry, "backup")
    # Nothing to restore or delete yet.
    assert menu["menu_options"] == ["backup_make"]
    page = await _open(hass, settings_receiver, "backup_make")
    # An empty name asks again.
    page = await _next(hass, page, {"name": "  "})
    assert page["step_id"] == "backup_make"
    settings_receiver.telnet.sent.clear()
    result = await _next(hass, page, {"name": "Film night"})
    assert result["step_id"] == "backup_made"
    assert result["description_placeholders"]["name"] == "Film night"
    assert int(result["description_placeholders"]["count"]) > 50
    assert settings_receiver.written() == []
    assert (await _next(hass, result))["type"] is FlowResultType.CREATE_ENTRY
    assert dict(settings_receiver.entry.options) == options
    menu = await options_step(hass, settings_receiver.entry, "backup")
    assert menu["menu_options"] == ["backup_make", "backup_restore", "backup_delete"]


async def test_the_page_before_shows_every_change_with_old_and_new(
    hass: HomeAssistant, settings_receiver: Any
) -> None:
    await _backed_up(hass, settings_receiver)
    settings_receiver.turn("PSCLV 56", "SSSPCFRO SMA", "SSSDEFL 0400")
    page = await _preview(hass, settings_receiver)
    assert page["step_id"] == "backup_preview"
    shown = page["description_placeholders"]
    assert (shown["name"], shown["count"]) == ("Film night", "3")
    assert (shown["sound_count"], shown["speakers_count"]) == ("1", "2")
    assert _changes(page) == {
        "sound": {"control:dialog_level": "Center Level: 6 dB → 0 dB"},
        "speakers": {
            "size:FRO": "Front Speaker Size: Small → Large",
            "distance:FL": "Front L Distance: 4.00 m → 3.60 m",
        },
    }
    # Each part collapsed, and nothing to accept.
    assert [str(key) for key in page["data_schema"].schema] == ["sound", "speakers"]
    assert all(part.options["collapsed"] for part in page["data_schema"].schema.values())
    assert settings_receiver.written() == []

    # Every change is ticked to begin with.
    ticked = [
        next(iter(part.schema.schema)).description["suggested_value"]
        for part in page["data_schema"].schema.values()
    ]
    assert ticked == [given["changes"] for given in _all(page).values()]
    done = await _next(hass, page, _all(page))
    assert done["step_id"] == "backup_done"
    assert done["description_placeholders"]["count"] == "3"
    assert set(settings_receiver.written()) == {"PSCLV 50", "SSSPCFRO LAR", "SSSDEFL 0360"}
    assert (await _next(hass, done))["type"] is FlowResultType.CREATE_ENTRY
    # The way back is offered by its name.
    page = await _open(hass, settings_receiver, "backup_restore")
    labels = [item["label"] for item in page["data_schema"].schema["backup"].config["options"]]
    assert labels[0].endswith("Before restoring: Film night")
    assert labels[1].endswith("· Film night")


async def test_only_the_ticked_changes_are_written(hass: HomeAssistant, settings_receiver: Any) -> None:
    await _backed_up(hass, settings_receiver)
    settings_receiver.turn("PSCLV 56", "SSSDEFL 0400", "SSSDEFR 0400")
    page = await _preview(hass, settings_receiver)
    # Left out means that nothing is ticked.
    page = await _next(hass, page, {"sound": {}, "speakers": {"changes": []}})
    assert page["errors"] == {"base": "backup_nothing_chosen"}
    given = {"sound": {"changes": []}, "speakers": {"changes": ["distance:FL"]}}
    done = await _next(hass, page, given)
    assert done["step_id"] == "backup_done"
    assert settings_receiver.written() == ["SSSDEFL 0360"]


async def test_what_stays_comes_first_and_wants_a_check_mark(
    hass: HomeAssistant, settings_receiver: Any
) -> None:
    await _backed_up(hass, settings_receiver)
    settings_receiver.turn("SITUNER", "PSCLV 56", "SSSDEFL 0400", "SSLEVFL 53")
    page = await _preview(hass, settings_receiver)
    assert page["step_id"] == "backup_preview_left"
    assert next(iter(page["data_schema"].schema)) == "accept_left"
    shown = page["description_placeholders"]
    assert (shown["count"], shown["left_count"]) == ("1", "2")
    # Why, and what to do about it, with the input by its own name.
    assert "choose the input the backup was made on: Cable box" in shown["left"]
    assert "Set these yourself" in shown["left"]
    given = {"accept_left": False} | _all(page)
    page = await _next(hass, page, given)
    assert page["errors"] == {"accept_left": "backup_accept_left"}
    assert settings_receiver.written() == []
    done = await _next(hass, page, given | {"accept_left": True})
    assert done["step_id"] == "backup_done"
    assert settings_receiver.written() == ["SSSDEFL 0360"]


async def test_only_differences_for_the_user_end_there(hass: HomeAssistant, settings_receiver: Any) -> None:
    await _backed_up(hass, settings_receiver)
    settings_receiver.turn("SSLEVFL 53")
    page = await _preview(hass, settings_receiver)
    assert page["step_id"] == "backup_by_hand"
    assert "3 dB → 0 dB" in page["description_placeholders"]["left"]
    assert (await _next(hass, page))["type"] is FlowResultType.CREATE_ENTRY
    assert settings_receiver.written() == []


async def test_a_backup_equal_to_the_receiver_says_so(hass: HomeAssistant, settings_receiver: Any) -> None:
    await _backed_up(hass, settings_receiver)
    result = await _preview(hass, settings_receiver)
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "backup_same")


async def test_a_setting_not_taken_is_named_at_the_end(hass: HomeAssistant, settings_receiver: Any) -> None:
    await _backed_up(hass, settings_receiver)
    settings_receiver.turn("SSSDEFL 0400", "SSSDEFR 0400")
    settings_receiver.refused = ("SSSDEFL",)
    page = await _preview(hass, settings_receiver)
    result = await _next(hass, page, _all(page))
    assert result["step_id"] == "backup_left"
    shown = result["description_placeholders"]
    assert (shown["count"], shown["left_count"]) == ("1", "1")
    assert "4.00 m → 3.60 m" in shown["left"]
    assert (await _next(hass, result))["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("line", ["SITUNER", "SPPR 2"])
async def test_another_input_or_preset_since_the_comparison_writes_nothing(
    hass: HomeAssistant, settings_receiver: Any, line: str
) -> None:
    settings_receiver.turn("SPPR 1")
    await _backed_up(hass, settings_receiver)
    settings_receiver.turn("PSCLV 56", "SSSDEFL 0400")
    page = await _preview(hass, settings_receiver)
    settings_receiver.turn(line)
    result = await _next(hass, page, _all(page))
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "backup_place_changed")
    assert settings_receiver.written() == []


async def test_a_receiver_that_does_not_answer_gives_no_backup(
    hass: HomeAssistant, settings_receiver: Any
) -> None:
    page = await _open(hass, settings_receiver, "backup_make")
    settings_receiver.refused = ("",)
    result = await _next(hass, page, {"name": "Film night"})
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "backup_no_answer")
    assert settings_receiver.entry.runtime_data.backups.backups == []


async def test_an_error_while_writing_says_how_to_go_back(
    hass: HomeAssistant, settings_receiver: Any
) -> None:
    await _backed_up(hass, settings_receiver)
    settings_receiver.turn("SSSDEFL 0400", "SSSDEFR 0400")
    page = await _preview(hass, settings_receiver)
    write = receiver_backup._write

    async def second_breaks(device: Any, change: Any) -> None:
        if change.key == "distance:FR":
            raise ValueError("broken")
        await write(device, change)

    with patch.object(receiver_backup, "_write", second_breaks):
        result = await _next(hass, page, _all(page))
    assert settings_receiver.written() == ["SSSDEFL 0360"]
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "backup_broken")
    way_back = settings_receiver.entry.runtime_data.backups.backups[0]
    assert way_back["kind"] == backups.BEFORE_RESTORE


async def test_a_reload_while_writing_says_how_to_go_back(
    hass: HomeAssistant, settings_receiver: Any
) -> None:
    await _backed_up(hass, settings_receiver)
    settings_receiver.turn("SSSDEFL 0400", "SSSDEFR 0400")
    page = await _preview(hass, settings_receiver)
    writing = asyncio.Event()

    async def hangs(_device: Any, _change: Any) -> None:
        writing.set()
        await asyncio.Event().wait()

    configure = hass.config_entries.options.async_configure
    with patch.object(receiver_backup, "_write", hangs):
        await configure(page["flow_id"], _all(page))
        async with asyncio.timeout(5):
            await writing.wait()
        assert await hass.config_entries.async_reload(settings_receiver.entry.entry_id)
        await hass.async_block_till_done()
    result = await configure(page["flow_id"])
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "backup_broken")


async def test_closing_the_window_does_not_stop_the_writing(
    hass: HomeAssistant, settings_receiver: Any
) -> None:
    await _backed_up(hass, settings_receiver)
    settings_receiver.turn("SSSDEFL 0400", "SSSDEFR 0400")
    page = await _preview(hass, settings_receiver)
    result = await hass.config_entries.options.async_configure(
        page["flow_id"], _all(page)
    )
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    hass.config_entries.options.async_abort(result["flow_id"])
    await hass.async_block_till_done(wait_background_tasks=True)
    assert settings_receiver.written() == ["SSSDEFL 0360", "SSSDEFR 0360"]


@pytest.mark.parametrize(
    ("lines", "available", "reason"),
    [(("ZMOFF",), True, "backup_main_zone_off"), ((), False, "backup_not_connected")],
)
async def test_a_receiver_that_is_off_or_away_says_what_to_do(
    hass: HomeAssistant, settings_receiver: Any, lines: tuple[str, ...], available: bool, reason: str
) -> None:
    await _backed_up(hass, settings_receiver)
    settings_receiver.turn("SSSDEFL 0400")
    page = await _preview(hass, settings_receiver)
    make = await _open(hass, settings_receiver, "backup_make")
    assert make["step_id"] == "backup_make"
    settings_receiver.telnet.push(*lines)
    settings_receiver.telnet.set_available(available)
    # Also on the page that was open already.
    result = await _next(hass, page, _all(page))
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, reason)
    for step in ("backup_make", "backup_restore"):
        assert (await _open(hass, settings_receiver, step))["reason"] == reason
    assert settings_receiver.written() == []


async def test_backups_are_deleted(hass: HomeAssistant, settings_receiver: Any) -> None:
    await _backed_up(hass, settings_receiver, "One")
    await _backed_up(hass, settings_receiver, "Two")
    kept = settings_receiver.entry.runtime_data.backups
    page = await _open(hass, settings_receiver, "backup_delete")
    open_page = await _open(hass, settings_receiver, "backup_restore")
    await _next(hass, page, {"backups": [kept.backups[0]["id"]]})
    assert [item["name"] for item in kept.backups] == ["One"]
    # A page opened before asks again without it, or ends when none is left.
    await kept.async_delete([kept.backups[0]["id"]])
    chosen = open_page["data_schema"].schema["backup"].config["options"][0]["value"]
    result = await _next(hass, open_page, {"backup": chosen})
    assert result["reason"] == "backup_none"


async def test_an_unexpected_failure_ends_with_advice(
    hass: HomeAssistant, settings_receiver: Any, caplog: pytest.LogCaptureFixture
) -> None:
    page = await _open(hass, settings_receiver, "backup_make")
    with patch.object(backups.receiver_backup, "async_read", side_effect=ValueError("broken")):
        result = await _next(hass, page, {"name": "Film night"})
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "backup_failed")
    assert "backup_making failed" in caplog.text


async def test_an_entry_that_is_not_loaded_offers_no_backup(
    hass: HomeAssistant, settings_receiver: Any
) -> None:
    page = await _open(hass, settings_receiver, "backup_make")
    await _backed_up(hass, settings_receiver)
    delete = await _open(hass, settings_receiver, "backup_delete")
    assert await hass.config_entries.async_unload(settings_receiver.entry.entry_id)
    for opened, given in ((page, {"name": "x"}), (delete, {"backups": []})):
        assert (await _next(hass, opened, given))["reason"] == "backup_not_connected"
    menu = await hass.config_entries.options.async_init(settings_receiver.entry.entry_id)
    assert "backup" not in menu["menu_options"]
