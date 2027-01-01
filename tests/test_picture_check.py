"""Tests for picture_check.py: does the picture leave as it arrives?"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import picture_check
from custom_components.denonavr_plus.avr.transport import WebConfigClient

from .common import entity_id, x2600h_entry
from .common_media import _push

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize(
    ("text", "lines"),
    [
        ("3840x2160p 60Hz", 2160),
        ("1920x1080i 50Hz", 1080),
        ("4K:60Hz", 2160),
        ("4K60", 2160),
        ("8K", 4320),
        ("1080p:50Hz", 1080),
        ("1080P", 1080),
        ("720p", 720),
        ("---", None),
        (None, None),
    ],
)
def test_the_lines_of_a_resolution(text: str | None, lines: int | None) -> None:
    assert picture_check.lines(text) == lines


async def _check(
    hass: HomeAssistant, entry: MockConfigEntry, signal: dict[str, str | None], sink: dict[str, str] | None = None
) -> list[str]:
    state = entry.runtime_data.device.state
    state.signal.clear()
    state.signal.update(signal)
    state.hdmi_sink.clear()
    state.hdmi_sink.update(sink or {})
    found = picture_check.findings(entry.runtime_data, dict(entry.options))
    return [finding.key for finding in found]


UHD = "3840x2160p 60Hz"
FHD = "1920x1080p 60Hz"


async def test_what_makes_the_picture_worse(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    await _push(hass, "ZMON", "SIGAME")
    values = loaded_entry.runtime_data.device.state.values
    values.pop(picture_check.RESOLUTION_CONTROL, None)
    full = {"video_input_resolution": UHD, "video_output_resolution": UHD}
    assert await _check(hass, loaded_entry, full) == ["as_it_arrives"]
    lower = {"video_input_resolution": UHD, "video_output_resolution": FHD}
    assert await _check(hass, loaded_entry, lower) == ["resolution_lower"]
    values[picture_check.RESOLUTION_CONTROL] = "10P"
    assert await _check(hass, loaded_entry, lower) == ["resolution_setting"]
    values[picture_check.RESOLUTION_CONTROL] = "AUTO"
    hdr = full | {"video_input_hdr": "HDR10", "video_output_hdr": "SDR"}
    assert await _check(hass, loaded_entry, hdr) == ["hdr_lost"]
    vision = full | {"video_input_hdr": "Dolby Vision", "video_output_hdr": "HDR10"}
    assert await _check(hass, loaded_entry, vision) == ["dolby_vision_lost"]
    both = lower | {"video_input_hdr": "HDR10", "video_output_hdr": "---"}
    assert await _check(hass, loaded_entry, both) == ["resolution_lower", "hdr_lost"]
    assert await _check(hass, loaded_entry, {"video_input_resolution": None}) == ["no_picture"]
    # Without a word about the output (TV off) nothing is compared.
    hdr_in = {"video_input_resolution": UHD, "video_input_hdr": "HDR10"}
    assert await _check(hass, loaded_entry, hdr_in) == ["no_output"]
    odd = {"video_input_resolution": "480/576p", "video_output_resolution": FHD}
    assert await _check(hass, loaded_entry, odd) == ["resolution_unknown"]
    assert await _check(hass, loaded_entry, {}) == ["no_information"]
    await _push(hass, "ZMOFF")
    assert await _check(hass, loaded_entry, full) == ["zone_off"]


async def test_the_receivers_hdmi_diagnosis_blames_no_tv(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Recorded on an AVR-X2600H at a 4K HDR TV: 1080p at most, no HDR, no
    Dolby Vision. The check does not take that for the TV's abilities."""
    await _push(hass, "ZMON", "SIGAME")
    loaded_entry.runtime_data.device.state.values.pop(picture_check.RESOLUTION_CONTROL, None)
    recorded = {"ERR": "NO", "MAXRES": "1080P", "HDCP22": "NO", "HDR": "NO", "DVN": "NO"}
    lower = {"video_input_resolution": UHD, "video_output_resolution": FHD}
    assert await _check(hass, loaded_entry, lower, recorded) == ["resolution_lower"]
    hdr = {"video_input_resolution": UHD, "video_output_resolution": UHD, "video_input_hdr": "HDR10", "video_output_hdr": "SDR"}
    assert await _check(hass, loaded_entry, hdr, recorded) == ["hdr_lost"]
    vision = hdr | {"video_input_hdr": "Dolby Vision", "video_output_hdr": "HDR10"}
    assert await _check(hass, loaded_entry, vision, recorded) == ["dolby_vision_lost"]


async def test_the_button_is_there_where_the_receiver_reports_its_video(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    # The test receiver answers no /ajax/info: no video sensors, no button.
    assert not loaded_entry.runtime_data.device.signal_supported
    device = loaded_entry.runtime_data.device
    unique = f"{device.identifier}_button_picture_check"
    assert er.async_get(hass).async_get_entity_id("button", "denonavr_plus", unique) is None


async def test_the_button_and_the_action_tell_it(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    from homeassistant.const import CONF_HOST

    from custom_components.denonavr_plus.avr.transport import WebConfigClient
    from custom_components.denonavr_plus.const import CONFIG_MINOR_VERSION, DOMAIN

    from .test_avr_signal_info import AUDIO, VIDEO

    async def get(section: str, type_id: int, extra: Any = None) -> str | None:
        return {3: VIDEO, 2: AUDIO}.get(type_id) if section == "info" else None

    with patch.object(WebConfigClient, "async_get", AsyncMock(side_effect=get)):
        loaded_entry = MockConfigEntry(
            domain=DOMAIN, data={CONF_HOST: "192.0.2.10"}, minor_version=CONFIG_MINOR_VERSION
        )
        loaded_entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(loaded_entry.entry_id)
        await hass.async_block_till_done()
    await _push(hass, "ZMON", "SIGAME")
    state = loaded_entry.runtime_data.device.state
    state.values[picture_check.RESOLUTION_CONTROL] = "AUTO"
    state.signal.update(
        video_input_resolution=UHD,
        video_output_resolution=FHD,
        video_input_hdr="HDR10",
        video_output_hdr="SDR",
    )
    response = await hass.services.async_call(
        "denonavr_plus",
        "picture_check",
        {"entity_id": entity_id(hass, loaded_entry, "media_player_main")},
        blocking=True,
        return_response=True,
    )
    findings = next(iter(response.values()))["findings"]  # type: ignore[union-attr]
    assert [item["check"] for item in findings] == ["resolution_lower", "hdr_lost"]
    assert "Check the 4K signal format" in findings[0]["message"]
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": entity_id(hass, loaded_entry, "button_picture_check")},
        blocking=True,
    )
    shown = persistent_notification._async_get_or_create_notifications(hass)
    notice = next(item for key, item in shown.items() if "picture_check" in key)
    assert notice["title"] == "Picture check"
    assert "leaves as 1920x1080p" in notice["message"]
    await hass.config_entries.async_unload(loaded_entry.entry_id)


@pytest.mark.assumed(
    "1 means limited follows morphx666/Theater (docs/SETUP-API.md); every recording has 2. "
    "The Limit Mode of a receiver with something limited settles it"
)
async def test_what_the_receiver_limits_on_hdmi_is_named(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    """From the recorded information page of an AVR-X2600H to the action's answer."""
    entry = await x2600h_entry(hass)
    await _push(hass, "ZMON", "SIMPLAY")
    player = entity_id(hass, entry, "media_player_main")

    async def check() -> dict[str, str]:
        answer = await hass.services.async_call(
            "denonavr_plus", "picture_check", {"entity_id": player}, blocking=True, return_response=True
        )
        assert answer is not None
        return {item["check"]: item["message"] for item in answer[player]["findings"]}  # type: ignore[index, union-attr, call-overload]

    assert list(await check()) == ["as_it_arrives"]

    page = (FIXTURES / "AVR-X2600H" / "ajax_general_12.xml").read_text("utf-8")
    for tag in ("LimitHDR", "LimitAtmos"):
        page = page.replace(f"<{tag}>2<", f"<{tag}>1<")
    with patch.object(WebConfigClient, "async_get", AsyncMock(return_value=page)):
        found = await check()
        assert list(found) == ["as_it_arrives", "limited"]
        assert found["limited"].endswith("Limited there: HDR, Dolby Atmos.")
        await _push(hass, "ZMOFF")
        assert list(await check()) == ["zone_off"]
