"""What is plugged in where: the sockets of each input, and the TV.

The setup interface tells both, and they are only read here:

    /ajax/inputs/get_config?type=2 -> <InputAssign>: per <Source> its name and
        a code for its HDMI, digital, analog and video socket. The codes are
        not the socket numbers: <SelectionList> names each one (HDMI 3 is
        socket "1", 10 is "Front", 1 is "-", none assigned).
    /ajax/general/get_config?type=12 -> <Information>: <HDMIMonitor1> and
        <HDMIMonitor2>, what the TV on each HDMI output says it takes, and
        under <Zone><MainZone> what the receiver limits on HDMI for the input
        played (Limit Mode of its HDMI diagnosis): <LimitHDR> and others, 1
        limited, 2 not. An AVR-X2600H and the Limit Mode page of an AVC-X3800H
        gave 2 only. <LimitMaxRes> counts differently per model and is left out.

The sockets are recorded on an AVR-X2600H, an AVC-X3800H and an AVC-A10H, the
TV on an AVR-X2600H and an AVR-X3600H (tests/fixtures). On the AVR-X2600H it
was right with and without a signal and on TV Audio, where the HDMI diagnosis
it sends over telnet (state.hdmi_sink) was wrong; that most likely tells the
limits instead. The TV Audio input has an HDMI code that the list does not
name, its sound comes over ARC or eARC; such a code is unknown here, never a
guessed socket.
"""

from __future__ import annotations

from dataclasses import dataclass

from .signal_info import clean, xml_root

INPUTS_SECTION = "inputs"
INPUTS_TYPE = 2
INFORMATION_SECTION = "general"
INFORMATION_TYPE = 12

#: The receiver's word for "no socket assigned".
NOT_ASSIGNED = "-"
#: The input mode's codes: with hdmi, digital or analog the receiver takes the
#: sound from that socket only, with auto from any of them. The names are the
#: labels of the receiver's own page (Varitras/Denon-Control); HDMI, ARC and
#: eARC fit the inputs recorded.
_MODES = {"2": "auto", "3": "hdmi", "4": "digital", "5": "analog", "6": "arc", "8": "earc"}
_MONITORS = ("HDMIMonitor1", "HDMIMonitor2")
#: The limits, by the names the receiver's own page gives them.
_LIMITS = {
    "LimitHDCP": "HDCP",
    "LimitHDR": "HDR",
    "LimitDeepColor": "Deep Color",
    "LimitDolbyVision": "Dolby Vision",
    "LimitDTSX": "DTS:X",
    "LimitAtmos": "Dolby Atmos",
    "LimitPCM2ch": "PCM 2ch only",
}
_LIMITED = {"1": True, "2": False}


@dataclass(frozen=True)
class InputSockets:
    """An input's sockets, as the receiver names them.

    "-" when none is assigned, None when the receiver does not say which.
    """

    name: str
    hdmi: str | None = None
    digital: str | None = None
    analog: str | None = None
    video: str | None = None
    mode: str | None = None

    @property
    def audio(self) -> list[str]:
        """The sockets the receiver takes the sound from: HDMI 6, OPT1, Analog 2."""

        named = {
            "hdmi": ("HDMI ", self.hdmi),
            "digital": ("", self.digital),
            "analog": ("Analog ", self.analog),
        }
        return [
            prefix + socket
            for kind, (prefix, socket) in named.items()
            if socket not in (None, NOT_ASSIGNED) and (self.mode not in named or self.mode == kind)
        ]

    @property
    def no_audio_socket(self) -> bool:
        """Whether the receiver says that no socket carries this input's sound."""

        return self.hdmi == self.digital == self.analog == NOT_ASSIGNED


@dataclass(frozen=True)
class HdmiMonitor:
    """What the TV on one HDMI output says it takes; all empty without one."""

    interface: str | None
    hdr: str | None
    resolutions: list[str]


def parse_input_sockets(text: str | None) -> list[InputSockets] | None:
    """The sockets of each input, or None when the answer is no <InputAssign>."""

    root = xml_root(text, "InputAssign")
    if root is None:
        return None

    def sockets(tag: str) -> dict[str, str]:
        return {
            item.get("index", ""): (item.text or "").strip()
            for item in root.findall(f"SelectionList/{tag}/List/Item")
        }

    names = {tag: sockets(tag) for tag in ("HDMI", "Digital", "Analog", "Video")}
    found = []
    for source in root.findall("Source"):
        if not (name := (source.findtext("Name") or "").strip()):
            continue
        socket = {
            tag.lower(): names[tag].get((source.findtext(tag) or "").strip()) or None
            for tag in names
        }
        mode = _MODES.get((source.findtext("InputMode") or "").strip())
        found.append(InputSockets(name, **socket, mode=mode))
    return found


def sockets_of(inputs: list[InputSockets] | None, name: str | None) -> InputSockets | None:
    """The input with this name on the receiver; None when none or several have it."""

    matches = [item for item in inputs or [] if name and item.name == name.strip()]
    return matches[0] if len(matches) == 1 else None


def parse_hdmi_monitors(text: str | None) -> list[HdmiMonitor] | None:
    """What the TV on each HDMI output takes, or None when the answer does not tell."""

    root = xml_root(text, "Information")
    if root is None:
        return None
    monitors = [
        HdmiMonitor(
            interface=clean(monitor.findtext("Interface")),
            hdr=clean(monitor.findtext("HDR")),
            resolutions=[
                value
                for item in monitor.findall("Resolutions/Value")
                if (value := clean(item.text)) is not None
            ],
        )
        for tag in _MONITORS
        if (monitor := root.find(f"Video/{tag}")) is not None
    ]
    return monitors or None


def parse_hdmi_limits(text: str | None) -> dict[str, bool | None] | None:
    """Each HDMI limit of the input played: True limited, False not, None unknown.

    None when the answer names no limits.
    """

    root = xml_root(text, "Information")
    zone = root.find("Zone/MainZone") if root is not None else None
    if zone is None:
        return None
    limits = {
        name: _LIMITED.get((field.text or "").strip())
        for tag, name in _LIMITS.items()
        if (field := zone.find(tag)) is not None
    }
    return limits or None
