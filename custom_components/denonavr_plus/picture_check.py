"""Picture check: does the picture leave the receiver as it arrives?

Compares the main zone's video input and output (the video sensors: the
setup interface, or the lines the receiver sends over telnet) and says in
plain words when the output is worse: a lower resolution, HDR or Dolby
Vision lost. Where it can tell why, it says so: the receiver's HDMI output
resolution set lower, or the TV reporting it does not take more. The TV's
abilities come from the HDMI diagnosis the receiver sends by itself
(SYHDMIDIAG..., AVR-X2600H); what each line means is read from its name and
not confirmed. Nothing is changed.

Offered as the action denonavr_plus.picture_check and as a button on the
receiver that posts the result as a notification.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant

from . import choices
from .changes import hdr_value
from .const import DOMAIN
from .no_sound import async_texts

if TYPE_CHECKING:
    from .coordinator import DenonAvrCoordinator

#: The HDMI output resolution setting (VSSCH) and the lines per value.
RESOLUTION_CONTROL = "resolution_hdmi"
_SETTING_LINES = {"48P": 480, "10I": 1080, "72P": 720, "10P": 1080, "10P24": 1080, "4K": 2160, "4KF": 2160, "8K": 4320}
_NAMED_LINES = {"8K": 4320, "4K": 2160}


@dataclass(frozen=True)
class Finding:
    """One way the picture comes out worse, or that it does not."""

    key: str
    placeholders: dict[str, str] = field(default_factory=dict)


def lines(text: str | None) -> int | None:
    """The picture's lines from a resolution as the receiver writes it.

    "3840x2160p 60Hz" (setup interface), "4K:60Hz", "4K60", "1080p:50Hz"
    (telnet), "1080P" (HDMI diagnosis).
    """

    if not text:
        return None
    value = text.strip().upper()
    if match := re.search(r"\d{3,4}\s*X\s*(\d{3,4})", value):
        return int(match.group(1))
    for name, count in _NAMED_LINES.items():
        if value.startswith(name):
            return count
    if match := re.match(r"(\d{3,4})[PI]", value):
        return int(match.group(1))
    return None


def _dolby_vision(text: str | None) -> bool:
    value = (text or "").upper()
    return "DOLBY" in value or value.startswith("DV")


def findings(coordinator: DenonAvrCoordinator, options: dict[str, Any]) -> list[Finding]:
    """What makes the picture worse on its way through, most telling first."""

    device = coordinator.device
    if not device.telnet_connected:
        return [Finding("not_connected")]
    data = coordinator.data
    main = data.zone("main")
    source = device.zone_source("main")
    source_name = (choices.source_display(device.discovery, options, source) if source else "") or ""
    if not main.power:
        return [Finding("zone_off")]
    signal = data.signal
    if not signal:
        return [Finding("no_information")]
    inp, out = signal.get("video_input_resolution"), signal.get("video_output_resolution")
    in_lines, out_lines = lines(inp), lines(out)
    if not inp or inp.strip() == "---":
        return [Finding("no_picture", {"input": source_name})]
    if in_lines is None:
        return [Finding("resolution_unknown", {"input": str(inp)})]
    if not out or out.strip() == "---":
        # The TV is off or not connected, or the receiver does not say.
        return [Finding("no_output", {"input": str(inp)})]
    sink = data.hdmi_sink
    tv_lines = lines(sink.get("MAXRES"))
    found: list[Finding] = []
    if out_lines is not None and out_lines < in_lines:
        setting = str(data.values.get(RESOLUTION_CONTROL) or "")
        set_lines = _SETTING_LINES.get(setting)
        words = {"input": str(inp), "output": str(out)}
        if set_lines is not None and set_lines < in_lines:
            found.append(Finding("resolution_setting", words | {"setting": setting}))
        elif tv_lines is not None and tv_lines < in_lines:
            found.append(Finding("resolution_tv", words | {"tv": str(sink.get("MAXRES"))}))
        else:
            found.append(Finding("resolution_lower", words))
    in_hdr, out_hdr = hdr_value(signal.get("video_input_hdr")), hdr_value(signal.get("video_output_hdr"))
    if in_hdr and _dolby_vision(in_hdr) and not _dolby_vision(out_hdr):
        key = "dolby_vision_tv" if sink.get("DVN") == "NO" else "dolby_vision_lost"
        found.append(Finding(key, {"input": in_hdr, "output": out_hdr or "SDR"}))
    elif in_hdr and not out_hdr:
        key = "hdr_tv" if sink.get("HDR") == "NO" else "hdr_lost"
        found.append(Finding(key, {"input": in_hdr}))
    if found:
        return found
    shown = f"{inp} {in_hdr}" if in_hdr else str(inp)
    return [Finding("as_it_arrives", {"input": source_name, "picture": shown})]


def message(texts: dict[str, str], finding: Finding) -> str:
    """The finding told with the given texts (no_sound.async_texts)."""

    key = f"picture_check_{finding.key}"
    text = texts.get(key, key)
    try:
        return text.format(**finding.placeholders)
    except (KeyError, IndexError, ValueError):
        return text


async def async_check(
    hass: HomeAssistant,
    coordinator: DenonAvrCoordinator,
    options: dict[str, Any],
    language: str | None = None,
) -> list[dict[str, Any]]:
    """Check the picture and return the findings as plain data."""

    texts = await async_texts(hass, language)
    return [
        {"check": finding.key, "message": message(texts, finding)}
        for finding in findings(coordinator, options)
    ]


async def async_notify(hass: HomeAssistant, entry_id: str, result: list[dict[str, Any]]) -> None:
    """Post the result as a notification (the button)."""

    texts = await async_texts(hass)
    persistent_notification.async_create(
        hass,
        "\n".join(f"- {item['message']}" for item in result),
        title=texts.get("picture_check_title", "Picture check"),
        notification_id=f"{DOMAIN}_picture_check_{entry_id}",
    )
