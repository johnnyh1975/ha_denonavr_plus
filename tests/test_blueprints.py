"""The example blueprints and dashboard load as Home Assistant reads them."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
from homeassistant.components.automation.config import async_validate_config_item
from homeassistant.components.blueprint import models
from homeassistant.components.blueprint.schemas import BLUEPRINT_SCHEMA
from homeassistant.core import HomeAssistant
from homeassistant.util import yaml

ROOT = Path(__file__).parent.parent
BLUEPRINTS = sorted((ROOT / "blueprints" / "automation" / "denonavr_plus").glob("*.yaml"))

#: Inputs to fill each blueprint with.
_INPUTS = {
    "tv_on.yaml": {
        "tv": "media_player.tv",
        "receiver": "media_player.avr_x2600h",
        "source": "TV AUDIO",
    },
    "night_mode.yaml": {
        "receiver": "media_player.avr_x2600h",
        "dynamic_volume": ["select.avr_x2600h_audio_dynamic_volume"],
        "dynamic_volume_night": "heavy",
        "dynamic_volume_day": "off",
        "speech_clarity": ["switch.avr_x2600h_speech_clarity"],
    },
    "wake_up.yaml": {
        "receiver": "media_player.avr_x2600h",
        "source": "Internet Radio",
    },
    "music_follows.yaml": {
        "presence": "binary_sensor.kitchen",
        "receiver": "media_player.avr_x2600h",
        "zone": "media_player.avr_x2600h_zone_2",
        "volume": 30,
    },
    "call.yaml": {
        "call": "sensor.phone_phone_state",
        "receiver": "media_player.avr_x2600h",
    },
}


async def _automation(hass: HomeAssistant, name: str, **inputs: Any) -> None:
    """Run a blueprint of this repository as an automation."""
    from homeassistant.setup import async_setup_component

    path = ROOT / "blueprints" / "automation" / "denonavr_plus" / name
    blueprint = models.Blueprint(
        yaml.load_yaml(str(path)), expected_domain="automation", schema=BLUEPRINT_SCHEMA
    )
    config = models.BlueprintInputs(
        blueprint, {"use_blueprint": {"path": name, "input": {**_INPUTS[name], **inputs}}}
    ).async_substitute()
    config["id"] = path.stem
    assert await async_setup_component(hass, "automation", {"automation": [config]})
    await hass.async_block_till_done()


def test_every_blueprint_has_inputs_to_test() -> None:
    assert {path.name for path in BLUEPRINTS} == set(_INPUTS)


@pytest.mark.parametrize("path", BLUEPRINTS, ids=lambda path: path.name)
async def test_a_blueprint_makes_a_valid_automation(hass: HomeAssistant, path: Path) -> None:
    blueprint = models.Blueprint(
        yaml.load_yaml(str(path)), expected_domain="automation", schema=BLUEPRINT_SCHEMA
    )
    inputs = models.BlueprintInputs(
        blueprint,
        {"use_blueprint": {"path": path.name, "input": _INPUTS[path.name]}},
    )
    config = inputs.async_substitute()
    config["id"] = path.stem
    validated = await async_validate_config_item(hass, path.stem, config)
    assert validated is not None
    assert validated.validation_error is None, validated.validation_error


def test_the_example_dashboard_is_a_sections_view() -> None:
    view = yaml.load_yaml(str(ROOT / "examples" / "dashboard.yaml"))
    assert view["type"] == "sections"
    entities = [
        card["entity"]
        for section in view["sections"]
        for card in section["cards"]
        if "entity" in card
    ]
    assert entities and all(".avr_x2600h" in entity for entity in entities)


async def test_a_tv_that_drops_off_the_network_leaves_the_receiver_alone(
    hass: HomeAssistant,
) -> None:
    """off -> unavailable is no "TV on", unavailable -> off no "TV off"; off -> on is."""
    from homeassistant.setup import async_setup_component
    from pytest_homeassistant_custom_component.common import async_mock_service

    path = ROOT / "blueprints" / "automation" / "denonavr_plus" / "tv_on.yaml"
    blueprint = models.Blueprint(
        yaml.load_yaml(str(path)), expected_domain="automation", schema=BLUEPRINT_SCHEMA
    )
    config = models.BlueprintInputs(
        blueprint, {"use_blueprint": {"path": path.name, "input": _INPUTS["tv_on.yaml"]}}
    ).async_substitute()
    config["id"] = "tv_on"
    select = async_mock_service(hass, "media_player", "select_source")
    turn_off = async_mock_service(hass, "media_player", "turn_off")
    hass.states.async_set("media_player.tv", "off")
    hass.states.async_set("media_player.avr_x2600h", "on", {"source": "TV AUDIO"})
    assert await async_setup_component(hass, "automation", {"automation": [config]})
    await hass.async_block_till_done()

    for state in ("unavailable", "off"):
        hass.states.async_set("media_player.tv", state)
        await hass.async_block_till_done()
    assert select == [] and turn_off == []

    hass.states.async_set("media_player.tv", "on")
    await hass.async_block_till_done()
    assert len(select) == 1
    hass.states.async_set("media_player.tv", "off")
    await hass.async_block_till_done()
    assert len(turn_off) == 1


def test_the_example_dashboard_uses_entity_ids_a_new_setup_has() -> None:
    """Each entity of the example exists in a new setup (the recorded receiver)."""
    import json

    view = yaml.load_yaml(str(ROOT / "examples" / "dashboard.yaml"))
    snapshot = json.loads(
        (ROOT / "tests" / "fixtures" / "entity_ids" / "AVC-X3700H.json").read_text()
    )
    known = {item["entity_id"] for item in snapshot.values()}
    entities = {
        card["entity"].replace(".avr_x2600h", ".avc_x3700h")
        for section in view["sections"]
        for card in section["cards"]
        if "entity" in card
    }
    # Created only when the receiver reports quick selects; the recording does not.
    # Created only once the main zone has activities (test_select pins its id).
    model_dependent = {"select.avc_x3700h_quick_select", "select.avc_x3700h_activity"}
    assert entities - model_dependent <= known, entities - model_dependent - known


# The automation's next time trigger stays scheduled when the test ends.
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_night_mode_switches_speech_clarity_on_at_night_and_off_by_day(
    hass: HomeAssistant, freezer: Any
) -> None:
    from datetime import timedelta

    from homeassistant.setup import async_setup_component
    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import (
        async_fire_time_changed,
        async_mock_service,
    )

    path = ROOT / "blueprints" / "automation" / "denonavr_plus" / "night_mode.yaml"
    blueprint = models.Blueprint(
        yaml.load_yaml(str(path)), expected_domain="automation", schema=BLUEPRINT_SCHEMA
    )
    inputs = {
        "receiver": "media_player.avr_x2600h",
        "speech_clarity": ["switch.avr_x2600h_speech_clarity"],
        "start": "22:00:00",
        "end": "07:00:00",
    }
    config = models.BlueprintInputs(
        blueprint, {"use_blueprint": {"path": path.name, "input": inputs}}
    ).async_substitute()
    config["id"] = "night_mode"
    turn_on = async_mock_service(hass, "switch", "turn_on")
    turn_off = async_mock_service(hass, "switch", "turn_off")
    hass.states.async_set("media_player.avr_x2600h", "on", {"volume_level": 0.2})
    now = dt_util.now().replace(hour=21, minute=59, second=59, microsecond=0)
    freezer.move_to(now)
    assert await async_setup_component(hass, "automation", {"automation": [config]})
    await hass.async_block_till_done()

    freezer.move_to(now + timedelta(seconds=1))
    async_fire_time_changed(hass, now + timedelta(seconds=1))
    await hass.async_block_till_done()
    assert [call.data["entity_id"] for call in turn_on] == [["switch.avr_x2600h_speech_clarity"]]
    assert turn_off == []

    morning = now.replace(hour=7, minute=0, second=0) + timedelta(days=1)
    freezer.move_to(morning)
    async_fire_time_changed(hass, morning)
    await hass.async_block_till_done()
    assert [call.data["entity_id"] for call in turn_off] == [["switch.avr_x2600h_speech_clarity"]]


# The automation's next time trigger stays scheduled when the test ends.
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_wake_up_rises_on_the_chosen_days_only(hass: HomeAssistant, freezer: Any) -> None:
    from datetime import timedelta

    from homeassistant.setup import async_setup_component
    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import (
        async_fire_time_changed,
        async_mock_service,
    )

    path = ROOT / "blueprints" / "automation" / "denonavr_plus" / "wake_up.yaml"
    blueprint = models.Blueprint(
        yaml.load_yaml(str(path)), expected_domain="automation", schema=BLUEPRINT_SCHEMA
    )
    inputs = {**_INPUTS["wake_up.yaml"], "time": "06:30:00", "weekdays": ["mon"], "volume": 40, "minutes": 5}
    config = models.BlueprintInputs(
        blueprint, {"use_blueprint": {"path": path.name, "input": inputs}}
    ).async_substitute()
    config["id"] = "wake_up"
    wake = async_mock_service(hass, "denonavr_plus", "wake_up")
    # A Sunday, just before the time.
    sunday = dt_util.now().replace(hour=6, minute=29, second=59, microsecond=0)
    sunday += timedelta(days=(6 - sunday.weekday()) % 7)
    freezer.move_to(sunday)
    assert await async_setup_component(hass, "automation", {"automation": [config]})
    await hass.async_block_till_done()

    for day in (sunday, sunday + timedelta(days=1)):
        moment = day + timedelta(seconds=1)
        freezer.move_to(moment)
        async_fire_time_changed(hass, moment)
        await hass.async_block_till_done()
    # Monday only.
    assert len(wake) == 1
    assert wake[0].data == {
        "entity_id": ["media_player.avr_x2600h"],
        "volume_level": 0.4,
        "duration": 300.0,
        "source": "Internet Radio",
    }


async def _set(hass: HomeAssistant, entity: str, state: str, **attributes: Any) -> None:
    hass.states.async_set(entity, state, attributes)
    await hass.async_block_till_done()


async def test_the_music_follows_into_an_occupied_room_and_leaves_with_the_last(
    hass: HomeAssistant, freezer: Any
) -> None:
    from datetime import timedelta

    from pytest_homeassistant_custom_component.common import (
        async_fire_time_changed,
        async_mock_service,
    )

    main, zone, room = (
        "media_player.avr_x2600h",
        "media_player.avr_x2600h_zone_2",
        "binary_sensor.kitchen",
    )
    join = async_mock_service(hass, "media_player", "join")
    volume = async_mock_service(hass, "media_player", "volume_set")
    turn_off = async_mock_service(hass, "media_player", "turn_off")
    await _set(hass, main, "on", source="TV AUDIO")
    await _set(hass, zone, "off")
    await _set(hass, room, "off")
    await _automation(hass, "music_follows.yaml", sources=["HEOS Music"])

    async def leave() -> None:
        await _set(hass, room, "off")
        freezer.tick(timedelta(minutes=5, seconds=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    # Nothing plays, then an input that is no music: the zone stays off.
    await _set(hass, room, "on")
    await _set(hass, main, "playing", source="TV AUDIO")
    assert join == []
    # Music starts while somebody is there.
    await _set(hass, main, "on", source="HEOS Music")
    await _set(hass, main, "playing", source="HEOS Music")
    assert join[0].data == {"entity_id": [main], "group_members": [zone]}
    assert volume[0].data == {"entity_id": [zone], "volume_level": 0.3}
    # The zone went its own way: it stays on.
    await _set(hass, zone, "playing")
    await leave()
    assert turn_off == []
    # It still follows the main zone: off with the last one to leave.
    await _set(hass, room, "on")
    assert len(join) == 1  # already on
    await _set(hass, main, "playing", source="HEOS Music", group_members=[main, zone])
    await leave()
    assert turn_off[0].data == {"entity_id": [zone]}


@pytest.mark.parametrize("paused", [True, False])
async def test_a_call_pauses_or_mutes_and_undoes_it(hass: HomeAssistant, paused: bool) -> None:
    from pytest_homeassistant_custom_component.common import async_mock_service

    async def set_state(entity: str, state: str, **attributes: Any) -> None:
        # Not async_block_till_done: it would wait for the call to end.
        hass.states.async_set(entity, state, attributes)
        await asyncio.sleep(0.05)

    main, phone = "media_player.avr_x2600h", "sensor.phone_phone_state"
    pause = async_mock_service(hass, "media_player", "media_pause")
    play = async_mock_service(hass, "media_player", "media_play")
    mute = async_mock_service(hass, "media_player", "volume_mute")
    playing = {"source": "HEOS Music", "supported_features": 1 if paused else 8, "is_volume_muted": False}
    await set_state(main, "playing", **playing)
    await set_state(phone, "idle")
    await _automation(hass, "call.yaml")

    await set_state(phone, "ringing")
    assert (len(pause), len(mute)) == ((1, 0) if paused else (0, 1))
    await set_state(main, "paused" if paused else "playing", **playing)
    # Answered, then the phone drops off the network: the call goes on.
    for state in ("offhook", "unavailable"):
        await set_state(phone, state)
    assert play == [] and len(mute) == (0 if paused else 1)
    await set_state(phone, "idle")
    if paused:
        assert len(play) == 1 and mute == []
    else:
        assert [call.data["is_volume_muted"] for call in mute] == [True, False] and play == []

    # Another input during the call: it is left as it is.
    await set_state(main, "playing", **playing)
    await set_state(phone, "ringing")
    undone = len(play) + len(mute)
    await set_state(main, "on", **{**playing, "source": "TV AUDIO"})
    await set_state(phone, "idle")
    assert len(play) + len(mute) == undone
