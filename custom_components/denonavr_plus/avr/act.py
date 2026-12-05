"""The sound mode over the ACT service of the HEOS module (port 60006).

Denon's HEOS app sets a receiver's sound mode with the ACT action
SetAudioConfig, whose only argument holds <AudioConfig><soundMode>ID
</soundMode></AudioConfig> as text; GetAudioConfig gives the current one and
the receiver's own list (availableSoundModes, comma separated). The IDs are
those of the HEOS SDK (ACP::DAEL::s_sound_mode_list, DOLBY_AUDIO_DD_DSUR and
the like; claude/apk-analysis.md section 14, the full table in
claude/apk-inventar.md section 10). Requests are built and answers parsed
here; the transport is UpnpClient.async_act.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

from .transport.upnp import ACT_SERVICE

_ENVELOPE = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"'
    ' s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
    "<s:Body>{body}</s:Body></s:Envelope>"
)

GET_AUDIO_CONFIG = _ENVELOPE.format(body=f'<u:GetAudioConfig xmlns:u="{ACT_SERVICE}"/>')


def set_audio_config(sound_mode: str) -> str:
    """SetAudioConfig with only the sound mode, as the HEOS SDK builds it."""

    inner = f"<AudioConfig><soundMode>{sound_mode}</soundMode></AudioConfig>"
    return _ENVELOPE.format(
        body=(
            f'<u:SetAudioConfig xmlns:u="{ACT_SERVICE}">'
            f"<AudioConfig>{escape(inner)}</AudioConfig>"
            "</u:SetAudioConfig>"
        )
    )


@dataclass
class AudioConfig:
    """The sound mode part of a GetAudioConfig answer."""

    sound_mode: str | None = None
    display: str | None = None
    available: list[str] = field(default_factory=list)
    # The SDK takes the control as locked while the element is there.
    disabled: bool = False


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(element: ET.Element, name: str) -> str | None:
    for child in element:
        if _local(child.tag) == name:
            return (child.text or "").strip() or None
    return None


def parse_audio_config(text: str | None) -> AudioConfig | None:
    """The sound mode fields of a GetAudioConfig answer; None if it has none."""

    if not text:
        return None
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return None
    argument = next((e for e in root.iter() if _local(e.tag) == "AudioConfig"), None)
    if argument is None:
        return None
    config = argument
    embedded = (argument.text or "").strip()
    if embedded.startswith("<"):
        try:
            config = ET.fromstring(embedded)
        except ET.ParseError:
            return None
    inner = next((e for e in config if _local(e.tag) == "AudioConfig"), None)
    if inner is not None:
        config = inner
    sound_mode = _child_text(config, "soundMode")
    if sound_mode is None:
        return None
    available = _child_text(config, "availableSoundModes") or ""
    return AudioConfig(
        sound_mode=sound_mode,
        display=_child_text(config, "soundModeDisplay"),
        available=[value.strip() for value in available.split(",") if value.strip()],
        disabled=any(_local(e.tag) == "soundModeDisable" for e in config),
    )


def summary(status: int | None, config: AudioConfig | None, text: str | None = None) -> str:
    """One line for the diagnostics."""

    if config is None:
        return f"HTTP {status}: no soundMode {(text or '')[:200]}".rstrip()
    return (
        f"HTTP {status}: soundMode={config.sound_mode} display={config.display}"
        f" disabled={config.disabled} available={','.join(config.available)}"
    )
