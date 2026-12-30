"""Tests for avr/backup.py: read the settings, compare them, write them back."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import patch

import pytest

from custom_components.denonavr_plus.avr import backup
from custom_components.denonavr_plus.avr.backup import (
    BY_HAND,
    NOT_NOW,
    OTHER_INPUT,
    OTHER_PRESET,
    Difference,
)
from custom_components.denonavr_plus.avr.errors import CommandNotSent

from .x4100w_receiver import x4100w


async def _saved(receiver: Any) -> dict[str, Any]:
    device = receiver.device
    return {"values": await backup.async_read(device), "context": backup.context(device)}


async def _compared(receiver: Any, saved: dict[str, Any]) -> dict[str, Difference]:
    device = receiver.device
    now = await backup.async_read(device)
    return {item.key: item for item in backup.compare(device, saved, now)}


async def _restored(receiver: Any, saved: dict[str, Any]) -> list[Difference]:
    """Write everything that can be written; returns what was not taken."""

    before = (await _saved(receiver))["values"]
    found = backup.compare(receiver.device, saved, before)
    receiver.telnet.sent.clear()
    changes = [item for item in found if item.reason is None]
    return await backup.async_write(receiver.device, saved, before, changes)


async def test_a_backup_holds_the_settings_and_not_what_the_receiver_does(settings_receiver: Any) -> None:
    values = (await _saved(settings_receiver))["values"]
    # As the AVC-X4700H was recorded.
    assert values["control:multeq"] == "OFF"
    assert values["control:lpf_for_lfe"] == "120"
    assert values["size:FRO"] == "LAR"
    assert values["crossover:SUA"] == 80
    assert values["distance:FL"] == 3.6
    assert values["trim:FL"] == 0.0
    assert values["level:FL"] == 0.0
    assert values["input:SAT/CBL"] == "Cable box"
    assert values["quick_select:1"] == "TV"
    assert values["eq:2:0"]["Eq63Hz"] == 0.0
    for key in ("main_volume", "main_mute", "sound_mode", "sleep_timer", "dimmer"):
        assert f"control:{key}" not in values
    # Reported for every channel it has; this receiver has no height speakers.
    assert "distance:TFL" not in values
    assert "crossover:TFR" not in values


async def test_only_what_changed_is_different_and_it_is_written_back(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    settings_receiver.turn("PSCLV 56", "SSSPCFRO SMA", "SSSDEFL 0400", "CVFL 52", "SSLFL 100")
    found = await _compared(settings_receiver, saved)
    assert {key: (item.area, item.old, item.new, item.reason) for key, item in found.items()} == {
        "control:dialog_level": ("sound", 6.0, 0.0, None),
        "size:FRO": ("speakers", "SMA", "LAR", None),
        "distance:FL": ("speakers", 4.0, 3.6, None),
        "trim:FL": ("speakers", 2.0, 0.0, None),
        "control:lpf_for_lfe": ("speakers", "100", "120", None),
    }
    assert await _restored(settings_receiver, saved) == []
    assert sorted(settings_receiver.written()) == sorted(
        ["PSCLV 50", "SSSPCFRO LAR", "SSSDEFL 0360", "CVFL 50", "SSLFL 120"]
    )
    assert await _compared(settings_receiver, saved) == {}


async def test_nothing_is_written_while_reading_and_comparing(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    settings_receiver.turn("PSCLV 56")
    settings_receiver.telnet.sent.clear()
    await _compared(settings_receiver, saved)
    assert settings_receiver.written() == []
    assert settings_receiver.api.writes == []


async def test_a_change_the_receiver_did_not_report_is_found(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    settings_receiver.state.set("PSCLV 56")
    settings_receiver.state.set("SSLEVFL 53")
    assert set(await _compared(settings_receiver, saved)) == {"control:dialog_level", "level:FL"}


async def test_names_levels_and_missing_speakers_are_left_to_the_user(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    saved["values"] |= {"input:CD": "Record player", "input_hidden:CD": True, "quick_select:1": "Film"}
    settings_receiver.turn("SSLEVFL 53", "SSSPCCEN NON", "SSSPCSWF 2SP")
    found = await _compared(settings_receiver, saved)
    assert {key for key, item in found.items() if item.reason == BY_HAND} == {
        "input:CD", "input_hidden:CD", "quick_select:1", "level:FL", "size:CEN",
    }
    # One subwoofer or two is a command; that there is a center speaker is not.
    assert found["size:SWF"].reason is None


async def test_the_measured_level_that_follows_the_subwoofer_level_is_not_a_second_change(
    settings_receiver: Any,
) -> None:
    # A Marantz AV 20 answers PSSWL 49 with SSLEVSW 49 too.
    saved = await _saved(settings_receiver)
    settings_receiver.turn("PSSWL 49", "SSLEVSW 49")
    assert set(await _compared(settings_receiver, saved)) == {"control:subwoofer_level"}
    # Measured anew, it is one of its own.
    settings_receiver.turn("SSLEVSW 47")
    assert set(await _compared(settings_receiver, saved)) == {"control:subwoofer_level", "level:SW"}


async def test_what_may_belong_to_an_input_waits_for_that_input(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    settings_receiver.turn("SITUNER", "PSCLV 56", "CVFL 52", "SSSDEFL 0400", "SSLFL 100")
    found = await _compared(settings_receiver, saved)
    assert {key: item.reason for key, item in found.items()} == {
        "control:dialog_level": OTHER_INPUT,
        "trim:FL": OTHER_INPUT,
        "distance:FL": None,
        "control:lpf_for_lfe": None,
    }


async def test_another_speaker_preset_gets_nothing_but_shows_the_names(settings_receiver: Any) -> None:
    settings_receiver.turn("SPPR 1")
    saved = await _saved(settings_receiver)
    saved["values"]["input:CD"] = "Record player"
    settings_receiver.turn("SPPR 2", "PSCLV 56", "SSSDEFL 0400", "SSLEVFL 53")
    found = await _compared(settings_receiver, saved)
    assert found.pop("input:CD").reason == BY_HAND
    assert {item.reason for item in found.values()} == {OTHER_PRESET}


async def test_what_the_receiver_does_not_report_now_is_not_written(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    saved["values"]["control:room_size"] = "M"
    assert (await _compared(settings_receiver, saved))["control:room_size"].reason == NOT_NOW


async def test_distances_in_another_unit_are_not_written(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    saved["context"]["distance_unit"] = "ft"
    settings_receiver.turn("SSSDEFL 0400")
    assert (await _compared(settings_receiver, saved))["distance:FL"].reason == NOT_NOW


async def test_a_setting_goes_while_the_receiver_takes_it(settings_receiver: Any) -> None:
    """Bass needs tone control on and Dynamic EQ off, Dynamic EQ needs MultEQ."""

    settings_receiver.turn("PSTONE CTRL ON", "PSBAS 53", "PSMULTEQ:AUDYSSEY", "PSDYNEQ ON")
    saved = await _saved(settings_receiver)
    settings_receiver.turn("PSDYNEQ OFF", "PSMULTEQ:OFF", "PSBAS 50", "PSTONE CTRL OFF")
    assert await _restored(settings_receiver, saved) == []
    written = settings_receiver.written()
    assert set(written) == {"PSTONE CTRL ON", "PSBAS 53", "PSMULTEQ:AUDYSSEY", "PSDYNEQ ON"}
    assert written.index("PSTONE CTRL ON") < written.index("PSBAS 53") < written.index("PSDYNEQ ON")
    assert written.index("PSMULTEQ:AUDYSSEY") < written.index("PSDYNEQ ON")


async def test_what_no_order_makes_possible_is_said_before(settings_receiver: Any) -> None:
    """With tone control off, before and after, the receiver keeps its bass."""

    saved = await _saved(settings_receiver)
    settings_receiver.turn("PSBAS 53")
    assert (await _compared(settings_receiver, saved))["control:bass"].reason == NOT_NOW


async def test_crossovers_of_each_group_and_of_all(settings_receiver: Any) -> None:
    settings_receiver.turn("SSCFR IDV", "SSCFRFRO 060")
    each = await _saved(settings_receiver)
    settings_receiver.turn("SSCFR ALL", "SSCFRALL 100", "SSCFRFRO 100")
    every = await _saved(settings_receiver)
    # To "each group": first the way of choosing, then the group.
    assert await _restored(settings_receiver, each) == []
    assert settings_receiver.written() == ["SSCFR IDV", "SSCFRFRO 060"]
    # And back; the group's own value does nothing then.
    settings_receiver.turn("SSCFRALL 060")
    assert await _restored(settings_receiver, every) == []
    assert settings_receiver.written() == ["SSCFR ALL", "SSCFRALL 100"]


async def test_a_refused_setting_is_named_and_the_others_are_written(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    settings_receiver.turn("PSCLV 56", "SSSDEFL 0400", "SSLFL 100")
    settings_receiver.refused = ("SSSDEFL",)
    left = await _restored(settings_receiver, saved)
    assert [item.key for item in left] == ["distance:FL"]
    assert {"PSCLV 50", "SSLFL 120"} <= set(settings_receiver.written())


async def test_a_command_the_receiver_dropped_is_written_again(settings_receiver: Any) -> None:
    # A Marantz AV 20 dropped PSSWL 48 sent 81 ms after PSDEH OFF, and took it on its own.
    saved = await _saved(settings_receiver)
    level = saved["values"]["control:subwoofer_level"]
    settings_receiver.turn("PSCLV 56", "PSSWL 44", "SSLFL 100")
    dropped: list[str] = []

    def drop_once(command: str) -> None:
        lost = command.startswith("PSSWL ") and not command.endswith("?") and not dropped
        settings_receiver.refused = (command,) if lost else ()
        if lost:
            dropped.append(command)

    settings_receiver.on_command = drop_once
    assert await _restored(settings_receiver, saved) == []
    written = settings_receiver.written()
    assert written.count(dropped[0]) == 2
    assert written.count("PSCLV 50") == 1  # What arrived is not written again.
    assert (await _saved(settings_receiver))["values"]["control:subwoofer_level"] == level


async def test_a_lost_connection_ends_it_and_names_the_rest(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    settings_receiver.turn("SSSDEFL 0400", "SSSDEFR 0400", "SSSDEC 0400")

    def cut(command: str) -> None:
        if command == "SSSDEFR 0360":
            settings_receiver.telnet.set_available(False)

    settings_receiver.on_command = cut
    left = await _restored(settings_receiver, saved)
    assert "distance:FL" not in {item.key for item in left}
    assert {"distance:FR", "distance:C"} == {item.key for item in left}
    assert "SSSDEC 0360" not in settings_receiver.written()


@pytest.mark.parametrize("lines", [("SITUNER",), ("SPPR 2",), ("ZMOFF",)])
async def test_writing_stops_when_the_receiver_is_somewhere_else(
    settings_receiver: Any, lines: tuple[str, ...]
) -> None:
    """Another input or speaker preset has settings of its own; in standby nothing is taken."""

    settings_receiver.turn("SPPR 1")
    saved = await _saved(settings_receiver)
    settings_receiver.turn("SSSDEFL 0400", "SSSDEFR 0400", "SSSDEC 0400")

    def move(command: str) -> None:
        if command == "SSSDEFL 0360":
            settings_receiver.turn(*lines)

    settings_receiver.on_command = move
    left = await _restored(settings_receiver, saved)
    assert settings_receiver.written() == ["SSSDEFL 0360"]
    assert {item.key for item in left} == {"distance:FR", "distance:C"}


async def test_a_curve_is_not_written_into_another_speaker_selection(settings_receiver: Any) -> None:
    settings_receiver.turn("PSGEQ ON")
    saved = await _saved(settings_receiver)
    eq = settings_receiver.device.graphic_eq
    await eq.async_write_curve(2, dict(saved["values"]["eq:2:2"], Eq63Hz=-3.5))
    before = (await _saved(settings_receiver))["values"]
    changes = backup.compare(settings_receiver.device, saved, before)
    api = settings_receiver.api
    # Chosen on the setup page, which telnet does not report.
    api.documents[("audio", 10)] = api.documents[("audio", 10)].replace(
        "<SpeakerSelection>2<", "<SpeakerSelection>3<"
    )
    api.writes.clear()
    left = await backup.async_write(settings_receiver.device, saved, before, changes)
    assert api.writes == []
    # The selection is not as in the backup either.
    assert {item.key for item in left} == {"eq_mode:", "eq:2:2"}


async def test_what_the_way_back_does_not_hold_is_not_written(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    settings_receiver.turn("SSSDEFL 0400", "SSSDEFR 0400")
    changes = list((await _compared(settings_receiver, saved)).values())
    before = (await _saved(settings_receiver))["values"]
    del before["distance:FL"]
    settings_receiver.telnet.sent.clear()
    left = await backup.async_write(settings_receiver.device, saved, before, changes)
    assert settings_receiver.written() == ["SSSDEFR 0360"]
    assert [item.key for item in left] == ["distance:FL"]


@pytest.mark.parametrize("sent", [True, False])
async def test_a_receiver_that_does_not_answer_gives_no_values(settings_receiver: Any, sent: bool) -> None:
    """What it said before may be out of date: changed in its menu, not reported."""

    settings_receiver.state.set("PSCLV 56")
    settings_receiver.refused = ("",)
    if not sent:
        settings_receiver.telnet.queued = 3
    with patch.object(backup, "SEND_WAIT", 0), pytest.raises(CommandNotSent, match="no_answer"):
        await backup.async_read(settings_receiver.device)


async def test_the_power_query_goes_only_after_every_question_is_sent(settings_receiver: Any) -> None:
    """One that waits already is not queued twice, and would be answered too early."""

    telnet = settings_receiver.telnet
    telnet.queued = 3
    reading = asyncio.create_task(backup.async_read(settings_receiver.device))
    await asyncio.sleep(0.1)
    assert "SSLEV ?" in telnet.sent
    assert "PW?" not in telnet.sent
    telnet.queued = 0
    await reading
    assert "PW?" in telnet.sent


@pytest.mark.assumed(
    "whether a receiver switches Dynamic EQ on with MultEQ; made up to have a setting that "
    "changes along. Switch MultEQ on with Dynamic EQ off on a receiver and look at PSDYNEQ"
)
async def test_a_setting_that_changed_along_is_named(settings_receiver: Any) -> None:
    settings_receiver.turn("PSMULTEQ:AUDYSSEY", "PSDYNEQ OFF")
    saved = await _saved(settings_receiver)
    settings_receiver.turn("PSMULTEQ:OFF")

    def along(command: str) -> None:
        if command == "PSMULTEQ:AUDYSSEY":
            settings_receiver.turn("PSDYNEQ ON")

    settings_receiver.on_command = along
    left = await _restored(settings_receiver, saved)
    assert [(item.key, item.old, item.new) for item in left] == [("control:dynamic_eq", True, False)]


@pytest.mark.assumed(
    "that a whole curve written to a channel other than the one being edited is kept; "
    "the setup page only writes the channel it shows. Restore a backup with two changed curves on a receiver"
)
async def test_the_curves_of_the_graphic_eq(settings_receiver: Any) -> None:
    settings_receiver.turn("PSGEQ ON")
    saved = await _saved(settings_receiver)
    changed = dict(saved["values"]["eq:2:2"], Eq63Hz=-3.5)
    await settings_receiver.device.graphic_eq.async_write_curve(2, changed)
    found = await _compared(settings_receiver, saved)
    assert {key: (item.area, item.reason) for key, item in found.items()} == {"eq:2:2": ("eq", None)}
    assert found["eq:2:2"].old["Eq63Hz"] == -3.5
    assert await _restored(settings_receiver, saved) == []
    assert "<Channel>2</Channel><Eq63Hz>0</Eq63Hz>" in settings_receiver.api.writes[-1][2]


async def test_a_curve_waits_until_the_graphic_eq_is_on(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    changed = dict(saved["values"]["eq:2:0"], Eq63Hz=-3.5)
    await settings_receiver.device.graphic_eq.async_write_curve(0, changed)
    assert (await _compared(settings_receiver, saved))["eq:2:0"].reason == NOT_NOW


async def test_progress_ends_below_all_while_the_last_look_is_missing(settings_receiver: Any) -> None:
    saved = await _saved(settings_receiver)
    settings_receiver.turn("PSCLV 56", "SSLFL 100")
    found = [item for item in (await _compared(settings_receiver, saved)).values()]
    shown: list[float] = []
    before = (await _saved(settings_receiver))["values"]
    await backup.async_write(settings_receiver.device, saved, before, found, shown.append)
    assert shown == [pytest.approx(1 / 3), pytest.approx(2 / 3)]


@pytest.mark.parametrize("now", ["OFF", "ON"])
async def test_a_level_comes_back_with_its_adjustment_off(
    hass: HomeAssistant, receiver_network: None, now: str
) -> None:
    """AVR-X4100W: a level is taken only with the adjustment on; the backup has it off."""
    async with x4100w(hass) as receiver:
        saved = await _saved(receiver)
        assert saved["values"]["control:subwoofer_level_adjust"] is False
        device = receiver.device
        await device.async_set_control("subwoofer_level", 4.0)
        await device.async_set_control("subwoofer_level_adjust", now == "ON")
        assert receiver.levels["PSSWL"] == [now, "54"]
        before = (await _saved(receiver))["values"]
        changes = [item for item in backup.compare(device, saved, before) if item.reason is None]
        assert await backup.async_write(device, saved, before, changes) == []
        assert receiver.levels["PSSWL"] == ["OFF", "50"]
