"""Tests for backup_texts.py: names and values of a backup's settings."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant

from custom_components.denonavr_plus.avr.backup import BY_HAND, OTHER_PRESET, Difference
from custom_components.denonavr_plus.backup_texts import BackupTexts
from custom_components.denonavr_plus.setting_texts import async_setting_texts


async def _texts(hass: HomeAssistant, receiver: Any) -> BackupTexts:
    return BackupTexts(receiver.device, await async_setting_texts(hass, receiver.device))


@pytest.mark.parametrize(
    ("key", "old", "new", "line"),
    [
        ("control:bass", -1.5, 3.0, "Bass: −1.5 dB → 3 dB"),
        ("control:dynamic_eq", True, False, "Dynamic EQ: On → Off"),
        ("control:graphic_eq", None, True, "Graphic EQ: Enabled: – → On"),
        ("control:lpf_for_lfe", "100", "120", "LPF for LFE: 100 Hz → 120 Hz"),
        ("control:audio_delay", 0, 40, "Audio Delay: 0 ms → 40 ms"),
        ("control:power_on_volume", "LAS", "MUT", "Power On Level: Last → Mute"),
        ("control:power_on_volume", "MUT", "40", "Power On Level: Mute → −40 dB"),
        ("size:FRO", "SMA", "LAR", "Front Speaker Size: Small → Large"),
        ("size:SWF", "1SP", "2SP", "Subwoofers: 1 → 2"),
        ("crossover:FRO", 0, 80, "Front Crossover: Full range → 80 Hz"),
        ("crossover_mode:", "IDV", "ALL", "Crossover Speaker Selection: Individual → All"),
        ("crossover_all:", 80, 100, "All Crossover: 80 Hz → 100 Hz"),
        ("distance:FL", 3.6, 4.0, "Front L Distance: 3.60 m → 4.00 m"),
        ("trim:FL", 0.0, 1.5, "Front L Trim: 0 dB → 1.5 dB"),
        ("level:FL", 0.0, 1.5, "Measured level, Front L: 0 dB → 1.5 dB"),
        ("eq_mode:", "2", "1", "Graphic EQ: Speaker Selection: Each → All"),
        ("eq:2:2", {"Eq63Hz": 0.0, "Eq1kHz": 1.0}, {"Eq63Hz": -3.5, "Eq1kHz": 1.0},
         "Graphic EQ: Center: 63 Hz 0 dB → −3.5 dB"),
        ("eq:2:2", None, {"Eq63Hz": -3.5}, "Graphic EQ: Center: – → –"),
        ("input:CD", "CD", "Record player", "Input name CD: CD → Record player"),
        ("input_hidden:CD", False, True, "Input hidden CD: Off → On"),
        ("quick_select:1", "TV", "Film", "Quick select name 1: TV → Film"),
    ],
)
async def test_a_line_says_what_and_both_values(
    hass: HomeAssistant, settings_receiver: Any, key: str, old: Any, new: Any, line: str
) -> None:
    assert (await _texts(hass, settings_receiver)).line(Difference(key, "sound", old, new)) == line


async def test_in_german(hass: HomeAssistant, settings_receiver: Any) -> None:
    hass.config.language = "de"
    texts = await _texts(hass, settings_receiver)
    assert texts.line(Difference("control:bass", "sound", 0.0, 3.0)) == "Bass: 0 dB → 3 dB"
    assert texts.line(Difference("size:FRO", "speakers", "SMA", "LAR")).endswith("Klein → Groß")


async def test_what_stays_is_grouped_by_what_to_do(hass: HomeAssistant, settings_receiver: Any) -> None:
    texts = await _texts(hass, settings_receiver)
    changes = [
        Difference("level:FL", "speakers", 1.0, 0.0, BY_HAND),
        Difference("distance:FL", "speakers", 4.0, 3.6, OTHER_PRESET),
    ]
    first, second = texts.left(changes, {"speaker_preset": "2"}).split("\n\n")
    assert first.startswith("**To restore these too, first choose the speaker preset of the backup: 2**\n- ")
    assert second.startswith("**Set these yourself")


async def test_every_setting_of_a_backup_has_a_name(hass: HomeAssistant, settings_receiver: Any) -> None:
    from custom_components.denonavr_plus.avr import backup

    texts = await _texts(hass, settings_receiver)
    values = await backup.async_read(settings_receiver.device)
    for key, value in values.items():
        name = texts.name(key)
        assert name
        assert "{" not in name and "_" not in name, name
        assert texts.value(key, value), key
