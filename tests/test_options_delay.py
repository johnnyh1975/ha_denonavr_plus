"""Tests for options_delay.py: Configure → Audio delay by picture."""

from __future__ import annotations

import asyncio

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .common import options_step
from .fakes import FakeTelnet
from .test_options_flow import SOUND_MODES


async def test_the_step_stores_the_delays(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    # Without the HDR of the picture the rules could never act.
    result = await hass.config_entries.options.async_init(loaded_entry.entry_id)
    assert "delay_rules" not in result["menu_options"]
    hass.config_entries.options.async_abort(result["flow_id"])
    FakeTelnet.instances[-1].push("SYSDVIN 4K:24Hz", "SSINFSIGHDR IHDR10")
    await asyncio.sleep(0.15)
    result = await options_step(hass, loaded_entry, "delay_rules")
    assert [str(key) for key in result["data_schema"].schema] == [
        "delay_for_sdr",
        "delay_for_hdr",
        "delay_for_dolby_vision",
        "delay_rules_skip",
    ]
    # The range is the one this receiver publishes.
    field = next(iter(result["data_schema"].schema.values()))
    assert (field.config["min"], field.config["max"]) == (0, 500)
    await hass.config_entries.options.async_configure(
        result["flow_id"], {"delay_for_sdr": 0, "delay_for_hdr": 120, "delay_rules_skip": ["GAME"]}
    )
    assert loaded_entry.options["delay_for_sdr"] == 0
    assert loaded_entry.options["delay_for_hdr"] == 120
    assert loaded_entry.options["delay_for_dolby_vision"] is None
    assert loaded_entry.options["delay_rules_skip"] == ["GAME"]


async def test_an_input_left_out_and_hidden_later_stays_left_out(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    FakeTelnet.instances[-1].push("PWON", "ZMON", *SOUND_MODES, "SYSDA PCM", "SYSDVIN 4K:24Hz", "SSINFSIGHDR IHDR10")
    await asyncio.sleep(0.15)
    hass.config_entries.async_update_entry(
        loaded_entry,
        options={
            **loaded_entry.options,
            "delay_rules_skip": ["GAME"],
            "sound_rules_skip": ["GAME"],
            "sources": {"main": ["DVD", "CD"]},
        },
    )
    await hass.async_block_till_done()
    for step in ("delay_rules", "sound_rules"):
        result = await options_step(hass, loaded_entry, step)
        # Saved as the form came, and with another input left out as well.
        await hass.config_entries.options.async_configure(result["flow_id"], {})
        await hass.async_block_till_done()
        assert loaded_entry.options[f"{step}_skip"] == ["GAME"]
        result = await options_step(hass, loaded_entry, step)
        await hass.config_entries.options.async_configure(result["flow_id"], {f"{step}_skip": ["CD"]})
        await hass.async_block_till_done()
        assert loaded_entry.options[f"{step}_skip"] == ["CD", "GAME"]
