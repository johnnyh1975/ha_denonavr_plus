"""Tests for avr/act.py."""

from __future__ import annotations

import pytest

from custom_components.denonavr_plus.avr import act

from .fakes import audio_config_answer


_CONFIG = (
    "<AudioConfig><soundMode>MULTI_CH_STEREO</soundMode>"
    "<soundModeDisplay>Multi Ch Stereo</soundModeDisplay>"
    "<availableSoundModes>STEREO, DOLBY_AUDIO_DD,DOLBY_AUDIO_DD_DSUR</availableSoundModes>"
    "</AudioConfig>"
)


@pytest.mark.assumed(
    "the form of the answer is the one the HEOS SDK parses (HandleGetAudioConfig, "
    "claude/apk-analysis.md section 14); no receiver's answer is recorded"
)
def test_the_sound_mode_of_an_audio_config() -> None:
    config = act.parse_audio_config(audio_config_answer(_CONFIG))
    assert config is not None
    assert config.sound_mode == "MULTI_CH_STEREO"
    assert config.display == "Multi Ch Stereo"
    assert config.available == ["STEREO", "DOLBY_AUDIO_DD", "DOLBY_AUDIO_DD_DSUR"]
    assert not config.disabled
    assert "DOLBY_AUDIO_DD_DSUR" in act.summary(200, config)


def test_the_config_may_also_come_unescaped_and_locked() -> None:
    inner = "<AudioConfig><soundMode>STEREO</soundMode><soundModeDisable>1</soundModeDisable></AudioConfig>"
    answer = audio_config_answer("").replace("<AudioConfig></AudioConfig>", f"<AudioConfig>{inner}</AudioConfig>")
    config = act.parse_audio_config(answer)
    assert config is not None
    assert config.sound_mode == "STEREO"
    assert config.disabled
    assert config.available == []


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "not xml",
        "<s:Envelope xmlns:s='x'><s:Body/></s:Envelope>",
        audio_config_answer("<AudioConfig><highpass>80</highpass></AudioConfig>"),
        audio_config_answer("<AudioConfig><soundMode>"),
    ],
)
def test_no_sound_mode_gives_nothing(text: str | None) -> None:
    assert act.parse_audio_config(text) is None
    assert act.summary(500, None) == "HTTP 500: no soundMode"


def test_the_requests_as_the_sdk_builds_them() -> None:
    """SetAudioConfig carries only the sound mode, escaped in its argument."""
    body = act.set_audio_config("DOLBY_AUDIO_DD_DSUR")
    assert "<u:SetAudioConfig" in body
    assert "&lt;AudioConfig&gt;&lt;soundMode&gt;DOLBY_AUDIO_DD_DSUR&lt;/soundMode&gt;&lt;/AudioConfig&gt;" in body
    assert "<u:GetAudioConfig" in act.GET_AUDIO_CONFIG
