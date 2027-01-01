"""Live video and channel information from the setup interface."""

from __future__ import annotations

from pathlib import Path

import pytest

from custom_components.denonavr_plus.avr import signal_info

FIXTURES = Path(__file__).parent / "fixtures"


def recorded(path: str) -> str:
    return (FIXTURES / path).read_text("utf-8")


#: An AVC-A10H with a 4K 50 Hz HDR10 source, and with Dolby Atmos.
VIDEO = recorded("rusty-denon-marantz/AVC-A10H-web-video-signal-hdr10.xml")
AUDIO = recorded("rusty-denon-marantz/AVC-A10H-web-audio-channels-atmos.xml")


def _both(key: str, value: str | None) -> dict[str, str | None]:
    return {f"video_input_{key}": value, f"video_output_{key}": value}


@pytest.mark.parametrize(
    ("path", "resolution", "hdr", "color_space", "depth"),
    [
        ("AVR-X2600H/ajax_info_3.xml", "4K:60Hz", "HDR10", "BT.2020", "10bits"),
        (
            "rusty-denon-marantz/AVC-A10H-web-video-signal-hdr10.xml",
            "4K50", "HDR10", "YCbCr 4:2:2", "12bits",
        ),
        ("rusty-denon-marantz/AVC-A10H-web-video-no-signal.xml", None, None, None, None),
    ],
)
def test_the_recorded_video_signal(
    path: str,
    resolution: str | None,
    hdr: str | None,
    color_space: str | None,
    depth: str | None,
) -> None:
    assert signal_info.parse_video(recorded(path)) == {
        **_both("resolution", resolution),
        **_both("hdr", hdr),
        **_both("color_space", color_space),
        **_both("pixel_depth", depth),
        # The AVR-X2600H does not send it, the AVC-A10H "---".
        "video_input_frl": None,
    }


@pytest.mark.parametrize(
    ("path", "channels", "speakers", "layout"),
    [
        # A 5.1 signal on speakers without a centre.
        ("denon-control/ajax_info_2_x3800h.xml", "FL FR C LFE SL SR", "FL FR SW SL SR", "4.1"),
        ("rusty-denon-marantz/AVC-A10H-web-audio-channels.xml", "FL FR", "FL FR SW", "2.1"),
        # Dolby Atmos: a name, no channel list.
        (
            "rusty-denon-marantz/AVC-A10H-web-audio-channels-atmos.xml",
            None,
            "FL FR C SW SL SR SBL SBR FHL FHR TML TMR",
            "7.1.4",
        ),
    ],
)
def test_the_recorded_channels(
    path: str, channels: str | None, speakers: str, layout: str
) -> None:
    assert signal_info.parse_audio(recorded(path)) == {
        "audio_input_channels": channels,
        "audio_active_speakers": speakers,
    }
    assert signal_info.layout(speakers.split()) == layout


def test_speakers_it_does_not_know_are_left_out() -> None:
    audio = """<Audio><ActiveSpeaker><List>
        <Speaker index="0">2</Speaker><Speaker index="99">2</Speaker><Speaker index="x">2</Speaker>
    </List></ActiveSpeaker></Audio>"""
    found = signal_info.parse_audio(audio)
    assert found == {"audio_input_channels": None, "audio_active_speakers": "FL"}


@pytest.mark.parametrize(
    ("channels", "layout"),
    [
        ("FL FR", "2.0"),
        ("FL FR C LFE SL SR", "5.1"),
        ("FL FR C LFE SL SR EXT", "5.1"),
        ("FL FR C SW SL SR SBL SBR TFL TFR TRL TRR", "7.1.4"),
        ("FL FR C SL SR FHL FHR", "5.0.2"),
    ],
)
def test_the_channels_as_a_layout(channels: str, layout: str) -> None:
    assert signal_info.layout(channels.split()) == layout


def test_other_answers_are_no_information() -> None:
    for text in (None, "", "<Video", "<Audio/>"):
        assert signal_info.parse_video(text) is None
    assert signal_info.parse_audio("<Video/>") is None
    assert signal_info.parse_video("<Video/>") == dict.fromkeys(signal_info.VIDEO_FIELDS)
    assert signal_info.parse_audio("<Audio/>") == dict.fromkeys(signal_info.AUDIO_FIELDS)


def test_an_x2600h_that_reaches_router_and_internet() -> None:
    access = signal_info.parse_network_access(recorded("AVR-X2600H/pages/ajax_network_7.xml"))
    assert access == {"router": True, "internet": True}


@pytest.mark.assumed(
    "/ajax/network/get_config?type=7 with <RouterAccess> and <InternetAccess> "
    "(2 failed, 1 or 3 reached) as Denon Advanced Audio reads it on an AVR-X3700H; "
    "only 1 for both is recorded, from an AVR-X2600H. A receiver without internet settles the 2"
)
@pytest.mark.parametrize(
    ("text", "access"),
    [
        ("<Diag><RouterAccess>1</RouterAccess><InternetAccess>2</InternetAccess></Diag>",
         {"router": True, "internet": False}),
        ("<Diag><RouterAccess> 2 </RouterAccess><InternetAccess>3</InternetAccess></Diag>",
         {"router": False, "internet": True}),
        ("<Diag><RouterAccess>0</RouterAccess></Diag>", {"router": None, "internet": None}),
        (None, {"router": None, "internet": None}),
    ],
)
def test_the_receivers_network_check(text: str | None, access: dict[str, bool | None]) -> None:
    assert signal_info.parse_network_access(text) == access
