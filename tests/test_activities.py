"""Tests for activities.py."""

from __future__ import annotations

import asyncio
import time
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import activities
from custom_components.denonavr_plus.choices import OPT_ZONES
from custom_components.denonavr_plus.linked_players import OPT_LINKED_PLAYERS

from .common import entity_id
from .fakes import FakeTelnet

FILM = {"name": "Film", "zone": "main", "source": "DVD"}


async def _push(hass: HomeAssistant, *lines: str) -> None:
    FakeTelnet.instances[-1].push(*lines)
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()


async def _with_activities(
    hass: HomeAssistant, entry: MockConfigEntry, *items: dict[str, Any], **options: Any
) -> None:
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, **options, activities.OPT_ACTIVITIES: list(items)}
    )
    await hass.async_block_till_done()


def test_incomplete_activities_are_left_out() -> None:
    options = {
        activities.OPT_ACTIVITIES: [
            FILM,
            {"name": "", "zone": "main", "source": "CD"},
            {"name": "No input", "zone": "main"},
            "not a dict",
            {**FILM, "name": "Odd", "clarity": "loud", "volume_db": "loud"},
        ]
    }
    found = activities.activities(options)
    assert [item.name for item in found] == ["Film", "Odd"]
    # Values that are not one of the choices fall back to leaving things as they are.
    assert found[1].clarity == activities.CLARITY_KEEP and found[1].volume_db is None


def test_an_activity_is_stored_without_its_unset_parts() -> None:
    full = {
        **FILM,
        "sound_mode": "Dolby Surround",
        "volume_db": -30.0,
        "hdmi_output": "1",
        "clarity": "on",
        "wake_player": True,
        "audio_delay": 40,
        "wake_entity": "media_player.tv",
    }
    assert activities.parse(full).as_dict() == full
    # Something that cannot be switched on is not kept.
    assert activities.parse({**FILM, "wake_entity": "light.lamp"}).wake_entity is None
    assert activities.parse({**FILM, "audio_delay": 40.0}).audio_delay == 40
    assert activities.parse({**FILM, "clarity": "keep", "wake_player": False}).as_dict() == FILM


def test_activities_are_found_by_name_and_zone() -> None:
    options = {activities.OPT_ACTIVITIES: [FILM, {"name": "Music", "zone": "zone2", "source": "NET"}]}
    assert activities.find(options, "  film ") == activities.parse(FILM)
    assert activities.find(options, "Music", "main") is None
    assert activities.zones_with_activities(options) == frozenset({"main", "zone2"})
    assert activities.zones_with_activities({}) == frozenset()


async def test_starting_an_activity_sets_the_zone_up_in_order(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "homeassistant", {})
    hass.states.async_set("media_player.blu_ray", "off")
    hass.states.async_set("media_player.tv", "off")
    woken: list[ServiceCall] = []

    async def _turn_on(call: ServiceCall) -> None:
        woken.append(call)

    await _with_activities(
        hass,
        loaded_entry,
        {
            **FILM,
            "volume_db": -30.0,
            "hdmi_output": "1",
            "audio_delay": 40,
            "wake_player": True,
            "wake_entity": "media_player.tv",
        },
        **{OPT_LINKED_PLAYERS: {"DVD": {"player": "media_player.blu_ray"}}},
    )
    await _push(hass, "PWON", "ZMON", "SICD", "MV40")
    hass.services.async_register("media_player", "turn_on", _turn_on)
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    activity = activities.find(dict(loaded_entry.options), "Film")
    assert activity is not None
    from homeassistant.core import Context

    context = Context()
    await activities.async_start(hass, loaded_entry.runtime_data, activity, context)
    await hass.async_block_till_done()
    # Who started it is kept: the logbook shows the woken devices as caused by it.
    assert all(call.context.id == context.id for call in woken)
    # Input, HDMI output, audio delay, then volume; -30 dB is 50 on the receiver's scale.
    assert telnet.sent == ["SIDVD", "VSMONI1", "PSDELAY 040", "MV50"]
    # The volume remembered for DVD (input_volume.py) keeps out of its way.
    assert loaded_entry.runtime_data.volume_held["main"] > time.monotonic()
    # The linked player and the TV.
    assert {entity for call in woken for entity in call.data["entity_id"]} == {
        "media_player.blu_ray",
        "media_player.tv",
    }


async def test_an_activity_keeps_below_the_zone_limit(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _with_activities(
        hass, loaded_entry, {**FILM, "volume_db": 10.0}, main={"max_volume": -20.0}
    )
    await _push(hass, "PWON", "ZMON", "SIDVD", "MV40")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    activity = activities.find(dict(loaded_entry.options), "Film")
    assert activity is not None
    await activities.async_start(hass, loaded_entry.runtime_data, activity)
    # The input is sent again (the media player does so); -20 dB is 60.
    assert telnet.sent == ["SIDVD", "MV60"]


async def test_sound_mode_hdmi_and_clarity_are_for_the_main_zone_only(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    item = {
        "name": "Kitchen",
        "zone": "zone2",
        "source": "CD",
        "sound_mode": "Stereo",
        "hdmi_output": "1",
        "audio_delay": 40,
        "clarity": "on",
    }
    await _with_activities(hass, loaded_entry, item)
    await _push(hass, "PWON", "Z2ON", "Z2CD")
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    activity = activities.find(dict(loaded_entry.options), "Kitchen")
    assert activity is not None
    await activities.async_start(hass, loaded_entry.runtime_data, activity)
    assert telnet.sent == ["Z2CD"]


async def test_an_activity_of_a_hidden_zone_says_so(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _with_activities(
        hass,
        loaded_entry,
        {"name": "Kitchen", "zone": "zone2", "source": "CD"},
        **{OPT_ZONES: ["main"]},
    )
    activity = activities.find(dict(loaded_entry.options), "Kitchen")
    assert activity is not None
    with pytest.raises(ServiceValidationError) as err:
        await activities.async_start(hass, loaded_entry.runtime_data, activity)
    assert err.value.translation_key == "activity_zone_missing"


async def test_an_activity_switches_speech_clarity(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _with_activities(hass, loaded_entry, {**FILM, "clarity": "on"})
    await _push(hass, "PWON", "ZMON", "SIDVD", "PSCLV 50", "PSDYNVOL OFF")
    clarity = entity_id(hass, loaded_entry, "switch_speech_clarity")
    activity = activities.find(dict(loaded_entry.options), "Film")
    assert activity is not None
    with patch("custom_components.denonavr_plus.avr.device.CONFIRM_WAIT", 0.05):
        await activities.async_start(hass, loaded_entry.runtime_data, activity)
    assert hass.states.get(clarity).state == "on"


async def _start(hass: HomeAssistant, entry: MockConfigEntry, name: str) -> None:
    activity = activities.find(dict(entry.options), name)
    assert activity is not None
    await activities.async_start(hass, entry.runtime_data, activity, None)
    await hass.async_block_till_done()


async def test_an_activitys_limit_holds_while_it_runs(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Film at most -30 dB (raw 50): kept below while on DVD, gone after."""
    await _with_activities(hass, loaded_entry, {**FILM, "max_volume_db": -30.0})
    await _push(hass, "PWON", "ZMON", "SICD", "MV60")
    telnet = FakeTelnet.instances[-1]
    await _start(hass, loaded_entry, "Film")
    await _push(hass, "SIDVD")
    assert telnet.sent[-1] == "MV50"
    # The receiver's knob: brought down again.
    await _push(hass, "MV50")
    await _push(hass, "MV58")
    assert telnet.sent[-1] == "MV50"
    assert "main" in loaded_entry.runtime_data.activity_limits
    # Another input: the activity is over, the limit goes.
    await _push(hass, "MV50", "SICD")
    assert "main" not in loaded_entry.runtime_data.activity_limits
    telnet.sent.clear()
    await _push(hass, "MV60")
    assert telnet.sent == []


async def test_an_activity_from_standby_turns_the_zone_on(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """With "Choose the input in standby" the input alone would leave the zone off."""
    await _with_activities(hass, loaded_entry, {**FILM, "max_volume_db": -30.0}, source_in_standby=True)
    await _push(hass, "PWSTANDBY", "ZMOFF", "SICD", "MV40")
    telnet = FakeTelnet.instances[-1]
    telnet.echo = True
    await _start(hass, loaded_entry, "Film")
    assert telnet.sent.index("ZMON") < telnet.sent.index("SIDVD")
    await _push(hass, "SIDVD")
    assert loaded_entry.runtime_data.started_activities == {"main": "Film"}


async def test_an_announcement_ends_no_activity(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """An announcement borrows the zone's input; Film and its limit stay."""
    await _with_activities(hass, loaded_entry, {**FILM, "max_volume_db": -30.0})
    coordinator = loaded_entry.runtime_data
    await _push(hass, "PWON", "ZMON", "SICD", "MV40")
    await _start(hass, loaded_entry, "Film")
    await _push(hass, "SIDVD")
    coordinator.announcing.add("main")
    await _push(hass, "SINET", "MV45")
    coordinator.announcing.discard("main")
    await _push(hass, "SIDVD", "MV40")
    assert coordinator.started_activities == {"main": "Film"}
    telnet = FakeTelnet.instances[-1]
    await _push(hass, "MV60")
    assert telnet.sent[-1] == "MV50"


async def test_an_activity_ends_for_good(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Back on DVD by hand after another input is no Film any more."""
    await _with_activities(hass, loaded_entry, {**FILM, "max_volume_db": -30.0})
    coordinator = loaded_entry.runtime_data
    await _push(hass, "PWON", "ZMON", "SICD", "MV40")
    await _start(hass, loaded_entry, "Film")
    await _push(hass, "SIDVD")
    await _push(hass, "ZMOFF")
    assert coordinator.started_activities == {}
    await _push(hass, "ZMON", "SIDVD")
    assert coordinator.started_activities == {}
    assert coordinator.activity_limits == {}


async def test_a_restored_activity_gets_its_limit_back(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """After a restart the select restores Film (select.py); its limit holds again."""
    await _with_activities(hass, loaded_entry, {**FILM, "max_volume_db": -30.0})
    coordinator = loaded_entry.runtime_data
    await _push(hass, "PWON", "ZMON", "SIDVD", "MV40")
    assert coordinator.activity_limits == {}
    coordinator.started_activities["main"] = "Film"
    telnet = FakeTelnet.instances[-1]
    await _push(hass, "MV60")
    assert telnet.sent[-1] == "MV50"
    assert coordinator.activity_limits["main"][0] == "Film"


async def test_a_changed_limit_holds_for_the_running_activity(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _with_activities(hass, loaded_entry, {**FILM, "max_volume_db": -30.0})
    await _push(hass, "PWON", "ZMON", "SIDVD", "MV40")
    await _start(hass, loaded_entry, "Film")
    await _with_activities(hass, loaded_entry, {**FILM, "max_volume_db": -40.0})
    telnet = FakeTelnet.instances[-1]
    await _push(hass, "MV45")
    assert telnet.sent[-1] == "MV40"


async def test_a_deleted_activity_ends(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _with_activities(
        hass, loaded_entry, {**FILM, "max_volume_db": -30.0}, {"name": "Music", "zone": "main", "source": "CD"}
    )
    coordinator = loaded_entry.runtime_data
    await _push(hass, "PWON", "ZMON", "SIDVD", "MV40")
    await _start(hass, loaded_entry, "Film")
    await _with_activities(hass, loaded_entry, {"name": "Music", "zone": "main", "source": "CD"})
    await _push(hass, "MV45")
    assert coordinator.started_activities == {}
    assert coordinator.activity_limits == {}


async def test_an_activity_without_a_limit_ends_the_one_before(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _with_activities(
        hass,
        loaded_entry,
        {**FILM, "max_volume_db": -30.0},
        {"name": "Music", "zone": "main", "source": "CD"},
    )
    await _push(hass, "PWON", "ZMON", "SIDVD", "MV40")
    await _start(hass, loaded_entry, "Film")
    assert "main" in loaded_entry.runtime_data.activity_limits
    await _start(hass, loaded_entry, "Music")
    assert "main" not in loaded_entry.runtime_data.activity_limits


async def test_the_limit_is_stored_with_the_activity() -> None:
    found = activities.parse({**FILM, "max_volume_db": -25})
    assert found is not None and found.max_volume_db == -25.0
    assert found.as_dict()["max_volume_db"] == -25.0
    assert activities.parse({**FILM, "max_volume_db": True}).max_volume_db is None


async def test_a_bring_down_that_was_not_sent_is_tried_again(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    from unittest.mock import AsyncMock, patch

    from custom_components.denonavr_plus.avr.errors import CommandNotSent

    await _with_activities(hass, loaded_entry, {**FILM, "max_volume_db": -30.0})
    await _push(hass, "PWON", "ZMON", "SIDVD", "MV40")
    await _start(hass, loaded_entry, "Film")
    telnet = FakeTelnet.instances[-1]
    device = loaded_entry.runtime_data.device
    with patch.object(device, "async_set_volume_raw", AsyncMock(side_effect=CommandNotSent("gone"))):
        await _push(hass, "MV60")
    telnet.sent.clear()
    await _push(hass, "MUOFF")
    assert telnet.sent == ["MV50"]
