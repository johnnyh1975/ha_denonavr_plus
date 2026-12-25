"""Tests for sound_modes.py: readable sound mode names (package 55)."""

from __future__ import annotations

import pytest

from custom_components.denonavr_plus import choices, sound_modes

#: Names an AVR-X2600H reported (OPSML/OPSMLALL in its diagnostics).
X2600H = {
    "Dolby Audio - DD + DSur": "Dolby Surround",
    "Dolby Audio - DD + Neural:X": "DTS Neural:X",
    "Dolby Audio - Dolby Surround": "Dolby Surround",
    "Dolby Audio - Dolby Digital": "Dolby Digital",
    "Multi In + DSur": "Dolby Surround",
    "Multi In + Neural:X": "DTS Neural:X",
    "Multi In + Virtual:X": "DTS Virtual:X",
    "DTS Neural:X": "DTS Neural:X",
    "Multi Ch Stereo": "Multichannel stereo",
    "Multi Ch In": "Multichannel input",
    "Stereo": "Stereo",
    "Pure Direct": "Pure Direct",
    "Rock Arena": "Rock Arena",
}


@pytest.mark.parametrize(("name", "shown"), X2600H.items())
def test_the_receiver_s_names_read_short(name: str, shown: str) -> None:
    assert sound_modes.readable(name) == shown


@pytest.mark.parametrize(
    ("name", "shown"),
    [
        ("Dolby Audio - DD+", "Dolby Digital Plus"),
        ("Dolby Audio - TrueHD", "Dolby TrueHD"),
        ("Dolby Audio - Dolby Atmos", "Dolby Atmos"),
        ("Dolby Audio - Something New", "Dolby Audio - Something New"),
        ("Multi Ch In 7.1", "Multichannel input 7.1"),
        # An AVR-X1700H spells it without the space (issue #23).
        ("MultiCh Stereo", "Multichannel stereo"),
        ("DTS-HD + Unknown", "DTS-HD + Unknown"),
    ],
)
def test_other_names_follow_the_same_rules_or_stay(name: str, shown: str) -> None:
    assert sound_modes.readable(name) == shown


def test_the_words_come_in_the_user_s_language() -> None:
    german = sound_modes.readable_with(
        {"multichannel_stereo": "Mehrkanal-Stereo", "multichannel_input": "Mehrkanal-Eingang"}
    )
    assert german("Multi Ch Stereo") == "Mehrkanal-Stereo"


def test_two_modes_with_the_same_short_name_keep_the_receiver_s_names() -> None:
    modes = ["Dolby Audio - DD + DSur", "Dolby Audio - Dolby Surround", "Stereo"]
    names = choices.sound_mode_names({}, modes, sound_modes.readable)
    assert names == {
        "Dolby Audio - DD + DSur": "Dolby Audio - DD + DSur",
        "Dolby Audio - Dolby Surround": "Dolby Audio - Dolby Surround",
        "Stereo": "Stereo",
    }
    # A name of the user's own always wins.
    options = {"sound_mode_names": {"Dolby Audio - DD + DSur": "Film"}}
    assert choices.sound_mode_names(options, modes, sound_modes.readable)[
        "Dolby Audio - DD + DSur"
    ] == "Film"


def test_a_mode_is_chosen_by_its_short_or_its_receiver_name() -> None:
    known = ["Dolby Audio - DD + DSur", "Multi Ch Stereo"]
    readable = sound_modes.readable
    assert choices.sound_mode_match({}, "dolby surround", known, readable) == known[0]
    assert choices.sound_mode_match({}, "Dolby Audio - DD + DSur", known, readable) == known[0]
    assert choices.sound_mode_match({}, "Multichannel stereo", known, readable) == known[1]
    assert choices.sound_mode_match({}, "Dolby Surround", known) is None


@pytest.mark.parametrize(
    ("name", "shown"),
    [
        ("PURE DIRECT", "Pure Direct"),
        ("DOLBY DIGITAL", "Dolby Digital"),
        ("MCH STEREO", "Multichannel stereo"),
        ("MULTI CH STEREO", "Multichannel stereo"),
        ("MULTI CH IN 7.1", "Multichannel input 7.1"),
        ("DTS SURROUND", "DTS Surround"),
        ("DOLBY TRUEHD", "Dolby TrueHD"),
        ("DTS HD MSTR", "DTS HD MSTR"),
        ("AUDYSSEY DSX", "Audyssey DSX"),
        ("DOLBY D EX", "Dolby D EX"),
        # A sign or a digit: an MS token, left as the receiver writes it.
        ("DTS:X", "DTS:X"),
        ("AURO-3D", "AURO-3D"),
        ("7CH STEREO", "7CH STEREO"),
        ("M CH IN+DOLBY EX", "M CH IN+DOLBY EX"),
        ("DOLBY AUDIO-UNKNOWN+X", "DOLBY AUDIO-UNKNOWN+X"),
        # The Dolby modes as MS reports them (AVR-X1700H, issue #23).
        ("DOLBY AUDIO-DSUR", "Dolby Surround"),
        ("DOLBY AUDIO-DD+DSUR", "Dolby Surround"),
        ("DOLBY AUDIO-DD", "Dolby Digital"),
        ("DOLBY AUDIO-DD+", "Dolby Digital Plus"),
    ],
)
def test_names_in_capitals_are_written_as_words(name: str, shown: str) -> None:
    """Older receivers (AVR-X2000) and the MS tokens give every name in capitals."""
    assert sound_modes.readable(name) == shown


@pytest.mark.parametrize(
    ("token", "shown"),
    [
        ("NEURAL:X", "DTS Neural:X"),
        ("DOLBY D+DS", "Dolby Surround"),
        ("DOLBY AUDIO-DD+ +DSUR", "Dolby Surround"),
        # An AVR-X2300W (home-assistant/core issue 179518).
        ("DOLBY D+NEURAL:X", "DTS Neural:X"),
        # As the denonavr library lists them.
        ("DTS HD+NEURAL:X", "DTS Neural:X"),
        ("DTS + VIRTUAL:X", "DTS Virtual:X"),
        ("DTS VIRTUAL:X", "DTS Virtual:X"),
    ],
)
def test_a_token_with_an_upmixer_reads_as_the_upmixer(token: str, shown: str) -> None:
    assert sound_modes.readable(token) == shown


def test_the_current_token_with_an_upmixer_is_the_listed_mode() -> None:
    """ "DOLBY D+NEURAL:X" is not a second mode beside the one the receiver lists."""
    listed = ["Dolby Audio - DD + Neural:X", "Stereo"]
    assert choices.sound_mode_list({}, listed, "DOLBY D+NEURAL:X", sound_modes.readable) == [
        "DTS Neural:X",
        "Stereo",
    ]


def test_a_current_token_reads_as_the_listed_mode() -> None:
    """Before the receiver names the mode, its token is the listed mode, not a clash."""
    readable = sound_modes.readable_with(sound_modes.WORDS)
    shown = choices.shown_sound_modes({}, ["Multi Ch Stereo", "Stereo"], "MCH STEREO", readable)
    assert shown["MCH STEREO"] == shown["Multi Ch Stereo"] == "Multichannel stereo"
    assert choices.sound_mode_list({}, ["Multi Ch Stereo", "Stereo"], "MCH STEREO", readable) == [
        "Multichannel stereo",
        "Stereo",
    ]
