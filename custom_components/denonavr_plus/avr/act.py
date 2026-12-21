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

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

from .transport.upnp import ACT_SERVICE

# The envelope as libupnp's SoapSendAction writes it: no XML declaration,
# CRLF after the envelope's start tag and after each element, two at the end.
_ENVELOPE_START = (
    '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"'
    ' s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">\r\n<s:Body>'
)
_ENVELOPE_END = "</s:Body>\r\n</s:Envelope>\r\n\r\n"
# ixml escapes quotes too.
_QUOTES = {'"': "&quot;", "'": "&apos;"}


def _action(name: str, arguments: list[tuple[str, str]]) -> str:
    inner = "".join(f"<{key}>{escape(value, _QUOTES)}</{key}>\r\n" for key, value in arguments)
    return f'{_ENVELOPE_START}<u:{name} xmlns:u="{ACT_SERVICE}">\r\n{inner}</u:{name}>\r\n{_ENVELOPE_END}'


GET_AUDIO_CONFIG = _action("GetAudioConfig", [])


def set_audio_config(sound_mode: str) -> str:
    """SetAudioConfig with only the sound mode, as the HEOS SDK builds it."""

    return _action("SetAudioConfig", [("AudioConfig", f"<AudioConfig><soundMode>{sound_mode}</soundMode></AudioConfig>")])


def set_audio_config_document(document: str, sound_mode: str) -> str:
    """SetAudioConfig with the whole configuration the receiver gave, only the mode changed.

    How the open source hellOS app sets the mode on the original Denon HEOS
    AVR (AvrAudioClient.setSoundMode, github.com/D4RK463/hellOS_app); the
    HEOS SDK sends the sound mode alone.
    """

    changed = re.sub(r"<soundMode>[^<]*</soundMode>", f"<soundMode>{sound_mode}</soundMode>", document, count=1)
    return _action("SetAudioConfig", [("AudioConfig", changed)])


def input_arguments(scpd: str | None, action: str) -> list[str] | None:
    """The names of an action's in arguments in the service description.

    The SDK sends every one of them (UPNPActionCtl::performActionAsync); None
    where the description cannot be read or lacks the action.
    """

    if not scpd:
        return None
    try:
        root = ET.fromstring(scpd)  # noqa: S314 -- the receiver's own XML from the home network; ElementTree resolves no external entities
    except ET.ParseError:
        return None
    for element in root.iter():
        if _local(element.tag) != "action" or _child_text(element, "name") != action:
            continue
        names: list[str] = []
        for argument in element.iter():
            if _local(argument.tag) == "argument" and _child_text(argument, "direction") == "in":
                names.append(_child_text(argument, "name") or "")
        return names
    return None


@dataclass
class AudioConfig:
    """The sound mode part of a GetAudioConfig answer."""

    sound_mode: str | None = None
    display: str | None = None
    available: list[str] = field(default_factory=list)
    # The SDK takes the control as locked while the element is there.
    disabled: bool = False
    # The configuration as the receiver wrote it, to send it back whole.
    document: str = ""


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
        root = ET.fromstring(text)  # noqa: S314 -- the receiver's own XML from the home network; ElementTree resolves no external entities
    except ET.ParseError:
        return None
    argument = next((e for e in root.iter() if _local(e.tag) == "AudioConfig"), None)
    if argument is None:
        return None
    config = argument
    embedded = (argument.text or "").strip()
    if embedded.startswith("<"):
        try:
            config = ET.fromstring(embedded)  # noqa: S314 -- the receiver's own XML from the home network; ElementTree resolves no external entities
        except ET.ParseError:
            return None
    inner = next((e for e in config if _local(e.tag) == "AudioConfig"), None)
    if inner is not None:
        config = inner
        embedded = ET.tostring(inner, encoding="unicode")
    sound_mode = _child_text(config, "soundMode")
    if sound_mode is None:
        return None
    available = _child_text(config, "availableSoundModes") or ""
    return AudioConfig(
        sound_mode=sound_mode,
        display=_child_text(config, "soundModeDisplay"),
        available=[value.strip() for value in available.split(",") if value.strip()],
        disabled=any(_local(e.tag) == "soundModeDisable" for e in config),
        document=embedded,
    )


def summary(status: int | None, config: AudioConfig | None, text: str | None = None) -> str:
    """One line for the diagnostics."""

    if config is None:
        return f"HTTP {status}: no soundMode {(text or '')[:200]}".rstrip()
    return (
        f"HTTP {status}: soundMode={config.sound_mode} display={config.display}"
        f" disabled={config.disabled} available={','.join(config.available)}"
    )
