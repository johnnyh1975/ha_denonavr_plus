"""Tests for avr/connections.py: the sockets of each input, and the TV."""

from __future__ import annotations

from pathlib import Path

import pytest

from custom_components.denonavr_plus.avr import connections

FIXTURES = Path(__file__).parent / "fixtures"


def _inputs(path: str) -> list[connections.InputSockets]:
    inputs = connections.parse_input_sockets((FIXTURES / path).read_text("utf-8"))
    assert inputs is not None
    return inputs


def _audio(inputs: list[connections.InputSockets]) -> dict[str, list[str]]:
    return {item.name: item.audio for item in inputs}


def test_the_sockets_of_an_x2600h() -> None:
    """The codes are not the numbers: the Apple TV's code 8 is HDMI 6, as its page says."""
    inputs = _inputs("AVR-X2600H/ajax_inputs_2.xml")
    assert _audio(inputs) == {
        "CBL/SAT": ["HDMI 1"],
        "DVD": ["HDMI 2"],
        "Blu-Ray": ["HDMI 3"],
        "Game": ["HDMI 4"],
        "Media Player": ["HDMI 5"],
        # Its HDMI code is not in the receiver's list: unknown, not a socket.
        "TV Audio": [],
        "AUX1": ["HDMI Front"],
        "Apple TV": ["HDMI 6"],
        "CD": [],
    }
    television = connections.sockets_of(inputs, "TV Audio")
    assert television is not None
    assert (television.hdmi, television.digital, television.mode) == (None, "-", "arc")
    assert not television.no_audio_socket
    cd = connections.sockets_of(inputs, "CD")
    assert cd is not None and cd.no_audio_socket


@pytest.mark.assumed(
    "the input mode's codes 4 (digital) and 5 (analog) are the labels Varitras/Denon-Control "
    "read from the receiver's page; an input set to one of them settles it"
)
def test_the_input_mode_says_which_socket_has_the_sound() -> None:
    """An AVC-X3800H with digital and analog sockets in use (Varitras/Denon-Control)."""
    path = "denon-control/ajax_inputs_2_x3800h.xml"
    inputs = _inputs(path)
    assert _audio(inputs) == {
        # Auto: any of them.
        "CBL/SAT": ["HDMI 1", "COAX1", "Analog 1"],
        "Media Player": ["HDMI 2", "COAX2", "Analog 2"],
        "Blu-ray": ["HDMI 3"],
        "Game": ["HDMI 4"],
        "AUX1": ["HDMI 5", "Analog 3"],
        "AUX2": ["HDMI 6", "Analog 4"],
        "TV Audio": [],
        "CD": ["OPT2", "Analog 5"],
    }
    assert [item.mode for item in inputs if item.name == "TV Audio"] == ["earc"]
    # This receiver has no video column.
    assert {item.video for item in inputs} == {None}

    text = (FIXTURES / path).read_text("utf-8")
    for code, socket in (("3", "HDMI 1"), ("4", "COAX1"), ("5", "Analog 1")):
        mode = '<InputMode display="3">2</InputMode>'
        fixed = connections.parse_input_sockets(text.replace(mode, mode.replace("2", code), 1))
        assert _audio(fixed or [])["CBL/SAT"] == [socket]


def test_only_one_input_of_a_name_is_that_input() -> None:
    twice = [connections.InputSockets("Game", "1"), connections.InputSockets("Game", "2")]
    assert connections.sockets_of(twice, "Game") is None
    assert connections.sockets_of(twice[:1], "Game") is twice[0]
    for inputs, name in ((None, "Game"), (twice, None), ([], "Game")):
        assert connections.sockets_of(inputs, name) is None


@pytest.mark.parametrize(
    "path",
    [
        "AVR-X2600H/ajax_general_12.xml",
        "AVR-X2600H/ajax_general_12_no_signal.xml",
        "AVR-X2600H/ajax_general_12_tv_audio.xml",
        "denon-control/ajax_general_12_x3600h.xml",
    ],
)
def test_what_the_tv_takes(path: str) -> None:
    """The same with and without a signal, and on TV Audio."""
    monitors = connections.parse_hdmi_monitors((FIXTURES / path).read_text("utf-8"))
    assert monitors is not None
    first, second = monitors
    assert (first.interface, first.hdr) == ("HDMI 3D", "HDR10/HLG")
    assert first.resolutions[-1] == "4K:24/25/30/50/60Hz"
    # Nothing on the second output.
    assert second == connections.HdmiMonitor(None, None, [])


def test_padded_names_are_the_names() -> None:
    """An AVC-A10H pads some names with spaces."""
    inputs = _inputs("rusty-denon-marantz/AVC-A10H-web-inputs-assign.xml")
    assert _audio(inputs) == {
        "Apple TV": ["HDMI 2"],
        "Blu-ray": ["HDMI 3"],
        "Computer": ["HDMI 4"],
        "Handheld Player": ["HDMI 5"],
        "Game Console": ["HDMI 6"],
    }
    assert connections.sockets_of(inputs, "Computer        ") is inputs[2]


def test_an_answer_without_them_is_unknown() -> None:
    # An AVC-X3900H and an AVR-X3600H gave only the firmware in another recording.
    for model in ("AVC-X3900H", "AVR-X3600H"):
        text = (FIXTURES / "recordings" / model / "ajax_general_12.xml").read_text("utf-8")
        assert connections.parse_hdmi_monitors(text) is None
    for other in (None, "", "<InputAssign", "<Video/>"):
        assert connections.parse_input_sockets(other) is None
        assert connections.parse_hdmi_monitors(other) is None
    nameless = "<InputAssign><Source index='1'><HDMI>3</HDMI></Source></InputAssign>"
    assert connections.parse_input_sockets(nameless) == []


@pytest.mark.parametrize("page", ["", "_no_signal", "_tv_audio"])
def test_an_x2600h_limits_nothing_on_hdmi(page: str) -> None:
    """LimitMaxRes is 3 on TV Audio, 1080p, as on an AVC-X3800H without a limit."""
    text = (FIXTURES / "AVR-X2600H" / f"ajax_general_12{page}.xml").read_text("utf-8")
    limits = connections.parse_hdmi_limits(text)
    assert limits == {
        "HDCP": False, "HDR": False, "Deep Color": False, "Dolby Vision": False,
        "DTS:X": False, "Dolby Atmos": False, "PCM 2ch only": False,
    }


def test_a_page_without_hdmi_limits() -> None:
    firmware_only = (FIXTURES / "recordings" / "AVC-X3900H" / "ajax_general_12.xml").read_text("utf-8")
    nothing = "<Information><Zone><MainZone/></Zone></Information>"
    for text in (None, "", "<Video/>", "<Information/>", nothing, firmware_only):
        assert connections.parse_hdmi_limits(text) is None
    odd = "<Information><Zone><MainZone><LimitHDR>7</LimitHDR></MainZone></Zone></Information>"
    assert connections.parse_hdmi_limits(odd) == {"HDR": None}
