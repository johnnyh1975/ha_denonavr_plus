"""Tests for services.py: the send_command action."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.denonavr_plus.avr.transport import GoformClient
from custom_components.denonavr_plus.const import DOMAIN
from custom_components.denonavr_plus.services import MAX_COMMAND_LENGTH, valid_command

from .common import entity_id
from .fakes import FakeTelnet


async def _send(
    hass: HomeAssistant, entry: MockConfigEntry, command: str, *, response: bool = False
) -> Any:
    return await hass.services.async_call(
        DOMAIN,
        "send_command",
        {"entity_id": entity_id(hass, entry, "media_player_main"), "command": command},
        blocking=True,
        return_response=response,
    )


async def _drop_telnet(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, http_status: dict[str, Any] | None
) -> None:
    telnet = FakeTelnet.instances[-1]
    telnet.connected = False
    telnet.set_available(False)
    with patch.object(GoformClient, "async_get_status", AsyncMock(return_value=http_status)):
        for _ in range(2):
            freezer.tick(timedelta(seconds=11))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()


async def test_the_action_exists_before_an_entry_loads(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, DOMAIN, {})
    assert hass.services.has_service(DOMAIN, "send_command")
    # The field description names the limit through a placeholder.
    service = hass.services.async_services_for_domain(DOMAIN)["send_command"]
    assert service.description_placeholders == {"max_length": str(MAX_COMMAND_LENGTH)}


async def test_a_command_goes_out_as_given(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    assert await _send(hass, loaded_entry, "PSDYNEQ ON") is None
    assert telnet.sent == ["PSDYNEQ ON"]


async def test_the_replies_come_back_as_the_response(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    telnet = FakeTelnet.instances[-1]

    async def answer(command: str) -> None:
        telnet.sent.append(command)
        # The volume and its maximum, with a push of another kind in between.
        hass.loop.call_soon(telnet.push, "MV50", "PWON", "MVMAX 80")

    with (
        patch.object(telnet, "async_send", answer),
        patch("custom_components.denonavr_plus.avr.device.REPLY_COLLECT_QUIET", 0.05),
    ):
        response = await _send(hass, loaded_entry, "MV?", response=True)
    assert response == {
        entity_id(hass, loaded_entry, "media_player_main"): {"replies": ["MV50", "MVMAX 80"]}
    }


async def test_no_reply_gives_an_empty_list(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    with patch("custom_components.denonavr_plus.avr.device.REPLY_COLLECT_FIRST", 0.05):
        response = await _send(hass, loaded_entry, "PSDYNEQ ON", response=True)
    main = entity_id(hass, loaded_entry, "media_player_main")
    assert response == {main: {"replies": []}}


@pytest.mark.parametrize(
    "command",
    ["", "   ", "MV50\rPWSTANDBY", "MV50\n", "SIÜ", "X" * (MAX_COMMAND_LENGTH + 1)],
)
async def test_an_unusable_command_is_refused(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, command: str
) -> None:
    telnet = FakeTelnet.instances[-1]
    telnet.sent.clear()
    with pytest.raises(ServiceValidationError) as err:
        await _send(hass, loaded_entry, command)
    assert err.value.translation_key == "invalid_command"
    assert telnet.sent == []


@pytest.mark.assumed(
    "whether the 135 bytes per message include the closing carriage return; "
    "sending a 135-character command to a receiver would settle it"
)
def test_the_longest_command_leaves_room_for_the_carriage_return() -> None:
    assert MAX_COMMAND_LENGTH == 134
    assert valid_command("X" * 134)
    assert not valid_command("X" * 135)


async def test_without_telnet_a_command_goes_over_http(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    await _drop_telnet(hass, freezer, {"power": True})
    send = AsyncMock(return_value=True)
    with patch.object(GoformClient, "async_send_command", send):
        assert await _send(hass, loaded_entry, "PSDYNEQ ON", response=True)
    send.assert_awaited_once_with("PSDYNEQ ON")


async def test_without_telnet_a_query_cannot_be_answered(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    await _drop_telnet(hass, freezer, {"power": True})
    send = AsyncMock(return_value=True)
    with (
        patch.object(GoformClient, "async_send_command", send),
        pytest.raises(HomeAssistantError) as err,
    ):
        await _send(hass, loaded_entry, "MV?")
    assert err.value.translation_key == "command_query_needs_telnet"
    send.assert_not_awaited()


async def test_a_refused_http_command_is_reported(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    await _drop_telnet(hass, freezer, {"power": True})
    with (
        patch.object(GoformClient, "async_send_command", AsyncMock(return_value=False)),
        pytest.raises(HomeAssistantError) as err,
    ):
        await _send(hass, loaded_entry, "PSDYNEQ ON")
    assert err.value.translation_key == "command_unreachable"


@pytest.mark.assumed(
    "TPANMEM<nn> stores a preset per the X-series documents; not yet tried on a receiver"
)
async def test_the_station_that_plays_is_stored_as_a_preset(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    import asyncio

    player = entity_id(hass, loaded_entry, "media_player_main")
    telnet = FakeTelnet.instances[-1]
    telnet.push("PWON", "ZMON", "SICD")
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()
    # Off the tuner the receiver would ignore it: say so instead.
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "store_tuner_preset", {"entity_id": player, "preset": 5}, blocking=True
        )
    telnet.push("SITUNER")
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()
    telnet.sent.clear()
    await hass.services.async_call(
        DOMAIN, "store_tuner_preset", {"entity_id": player, "preset": 5}, blocking=True
    )
    assert telnet.sent == ["TPANMEM05"]

    # A receiver without a tuner says so.
    from unittest.mock import PropertyMock

    device = loaded_entry.runtime_data.device
    with (
        patch.object(type(device), "has_tuner", new_callable=PropertyMock, return_value=False),
        pytest.raises(ServiceValidationError),
    ):
        await hass.services.async_call(
            DOMAIN, "store_tuner_preset", {"entity_id": player, "preset": 5}, blocking=True
        )



def _schema_keys(schema: Any) -> set[str] | None:
    """The field names a service schema accepts; None where it cannot tell."""

    import voluptuous as vol

    if isinstance(schema, vol.Schema):
        if isinstance(schema.schema, dict):
            return {str(getattr(key, "schema", key)) for key in schema.schema}
        return _schema_keys(schema.schema)
    if isinstance(schema, dict):
        return {str(getattr(key, "schema", key)) for key in schema}
    for attr in ("validators", "schema"):
        inner = getattr(schema, attr, None)
        if isinstance(inner, (list, tuple)):
            found = [keys for item in inner if (keys := _schema_keys(item)) is not None]
            if found:
                return set().union(*found)
    return None


async def test_every_documented_field_is_accepted_and_every_accepted_one_documented(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """From Roomba+: a field services.yaml offers but the schema refuses is
    refused by Home Assistant before any code runs, on a field we documented."""

    from pathlib import Path

    import yaml

    documented = yaml.safe_load(
        (Path(__file__).parent.parent / "custom_components" / DOMAIN / "services.yaml").read_text(encoding="utf-8")
    )
    registered = hass.services.async_services()[DOMAIN]
    # The target, and what Home Assistant adds to every entity action.
    targets = {"entity_id", "device_id", "area_id", "floor_id", "label_id", "metadata"}
    targets.add("exclude")  # from 2027.1 on: what a target leaves out
    problems: list[str] = []
    assert set(documented) == set(registered)
    for name, spec in documented.items():
        fields = set((spec or {}).get("fields") or {})
        for section in ((spec or {}).get("fields") or {}).values():
            if isinstance(section, dict) and "fields" in section:
                fields |= set(section["fields"])
        keys = _schema_keys(registered[name].schema)
        if keys is None:
            problems.append(f"{name}: schema not readable")
            continue
        keys -= targets
        # A section of the form is a heading, not a field.
        fields = {
            field
            for field in fields - targets
            if "fields" not in (((spec or {}).get("fields") or {}).get(field) or {})
        }
        if missing := fields - keys:
            problems.append(f"{name}: documented, refused by the schema: {sorted(missing)}")
        if undocumented := keys - fields:
            problems.append(f"{name}: accepted, not in services.yaml: {sorted(undocumented)}")
    assert problems == [], "\n".join(problems)
