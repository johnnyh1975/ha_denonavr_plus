"""Tests for binary_sensor.py."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.denonavr_plus import layout_repair, setup_report
from custom_components.denonavr_plus.avr.transport import GoformClient
from custom_components.denonavr_plus.const import DOMAIN

from .common import async_enable, entity_id
from .fakes import FakeHeos, FakeTelnet

HTTP_OK = {"power": True, "volume_db": -40.0}
#: What a layout change reset besides the layout (avr/speaker_layout.py).
LAYOUT_POINT = {
    "before": {"mode": "6", "positions": {"3": "4"}, "front_speaker": "A"},
    "after": {"mode": "17", "positions": {"3": "5"}, "front_speaker": "A"},
}


@pytest.mark.assumed(
    "player/check_update and its update_exist / update_none answer follow the HEOS "
    "CLI specification; an AVR-X2600H with an update pending would settle it"
)
async def test_the_firmware_sensor_asks_heos_twice_a_day(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await async_enable(hass, loaded_entry, "binary_sensor_firmware_update")
    coordinator = loaded_entry.runtime_data
    sensor = entity_id(hass, loaded_entry, "binary_sensor_firmware_update")
    heos = FakeHeos.instances[-1]
    heos.update = True
    check = AsyncMock(wraps=heos.async_check_update)
    with patch.object(heos, "async_check_update", check):
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(sensor).state == "on"
        # Asked again only after 12 hours.
        await coordinator.async_refresh()
    assert check.await_count == 1


def _problem(hass: HomeAssistant, entry: MockConfigEntry) -> State:
    state = hass.states.get(entity_id(hass, entry, "binary_sensor_problem"))
    assert state is not None
    return state


async def _pass(hass: HomeAssistant, freezer: FrozenDateTimeFactory, minutes: int) -> None:
    for _ in range(minutes):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()


async def test_the_problem_sensor_is_on_while_telnet_is_refused(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Off for a short drop, on once it lasts, off when the link is back."""
    assert _problem(hass, loaded_entry).state == "off"
    assert _problem(hass, loaded_entry).attributes["problems"] == []
    with patch.object(GoformClient, "async_get_status", AsyncMock(return_value=HTTP_OK)):
        telnet = FakeTelnet.instances[-1]
        telnet.connected = False
        telnet.set_available(False)
        await _pass(hass, freezer, 3)
        assert _problem(hass, loaded_entry).state == "off"
        await _pass(hass, freezer, 4)
        assert _problem(hass, loaded_entry).state == "on"
        assert _problem(hass, loaded_entry).attributes["problems"] == ["telnet_unavailable"]
        telnet.connected = True
        telnet.set_available(True)
        await _pass(hass, freezer, 1)
    assert _problem(hass, loaded_entry).state == "off"


async def test_the_problem_sensor_is_on_while_the_link_keeps_breaking(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    with patch.object(GoformClient, "async_get_status", AsyncMock(return_value=HTTP_OK)):
        telnet = FakeTelnet.instances[-1]
        for _ in range(5):
            telnet.set_available(False)
            telnet.set_available(True)
            await _pass(hass, freezer, 1)
        assert _problem(hass, loaded_entry).attributes["problems"] == ["telnet_unstable"]
        await _pass(hass, freezer, 11)
    assert _problem(hass, loaded_entry).state == "off"


async def test_a_receiver_that_does_not_answer_at_all_is_no_problem(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Off without network standby: normal, and the sensor stays available to say so."""
    with patch.object(GoformClient, "async_get_status", AsyncMock(return_value=None)):
        telnet = FakeTelnet.instances[-1]
        telnet.connected = False
        telnet.set_available(False)
        await _pass(hass, freezer, 12)
    assert _problem(hass, loaded_entry).state == "off"


async def test_the_problem_sensor_is_on_after_the_setup_changed_until_ignored(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The receiver comes back with Audyssey off, as after a reset."""
    monkeypatch.setattr(setup_report, "SETTLE", 0.2)
    coordinator = loaded_entry.runtime_data
    await asyncio.wait_for(coordinator.start_settled.wait(), 10)
    telnet = FakeTelnet.instances[-1]
    telnet.push("PSMULTEQ:AUDYSSEY")
    await asyncio.sleep(0.3)
    telnet.connected = False
    telnet.set_available(False)
    coordinator.async_update_listeners()
    await hass.async_block_till_done()
    assert _problem(hass, loaded_entry).state == "off"
    telnet.connected = True
    telnet.set_available(True)
    telnet.push("PSMULTEQ:OFF")
    await asyncio.sleep(0.5)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _problem(hass, loaded_entry).state == "on"
    assert _problem(hass, loaded_entry).attributes["problems"] == ["setup_changed"]

    issue_id = setup_report.issue_id(loaded_entry.entry_id)
    ir.async_ignore_issue(hass, DOMAIN, issue_id, True)
    await hass.async_block_till_done()
    assert _problem(hass, loaded_entry).state == "off"
    ir.async_ignore_issue(hass, DOMAIN, issue_id, False)
    await hass.async_block_till_done()
    assert _problem(hass, loaded_entry).state == "on"


async def test_the_problem_sensor_is_on_while_a_layout_change_can_be_put_back(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    layout_repair.async_report(hass, loaded_entry.runtime_data, LAYOUT_POINT)
    # Another repair, open at the same time, does not count.
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"heos_playback_error_{loaded_entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="heos_playback_error",
    )
    await hass.async_block_till_done()
    assert _problem(hass, loaded_entry).attributes["problems"] == ["speaker_layout_changed"]
    ir.async_delete_issue(hass, DOMAIN, layout_repair.issue_id(loaded_entry.entry_id))
    await hass.async_block_till_done()
    assert _problem(hass, loaded_entry).state == "off"


async def test_a_repair_known_only_from_before_a_restart_is_no_problem(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Home Assistant keeps an ignored repair's id over a restart, as not active.

    Un-ignored by then, it is still not raised again.
    """
    registry = ir.async_get(hass)
    issue_id = setup_report.issue_id(loaded_entry.entry_id)
    # Home Assistant 2027.1 also notes the entry a repair belongs to.
    newer = {"config_entry_id", "config_subentry_id"} & set(ir.IssueEntry.__annotations__)
    registry.issues[(DOMAIN, issue_id)] = ir.IssueEntry(
        **dict.fromkeys(newer),
        active=False,
        breaks_in_ha_version=None,
        created=dt_util.utcnow(),
        data=None,
        dismissed_version=None,
        domain=DOMAIN,
        is_fixable=None,
        is_persistent=False,
        issue_domain=None,
        issue_id=issue_id,
        learn_more_url=None,
        severity=None,
        translation_key=None,
        translation_placeholders=None,
    )
    hass.bus.async_fire(
        ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED,
        {"action": "update", "domain": DOMAIN, "issue_id": issue_id},
    )
    await hass.async_block_till_done()
    assert _problem(hass, loaded_entry).state == "off"
