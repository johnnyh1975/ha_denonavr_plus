"""The entity base classes per mechanism (setting_entity.py)."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus.const import CONFIG_MINOR_VERSION, DOMAIN
from custom_components.denonavr_plus.button import DenonAvrSpeakerLayoutApply
from custom_components.denonavr_plus.select import DenonAvrSpeakerLayoutSelect
from custom_components.denonavr_plus.setting_entity import (
    ProfileControlEntity,
    SettingEntity,
    SetupItemEntity,
    SetupPageEntity,
)
from custom_components.denonavr_plus.switch import (
    DenonAvrSetupPageSwitch,
    DenonAvrSwitch,
)

from .common import entity_id
from .fakes import HOST, FakeTelnet
from .setup_api import FakeSetupApi, answering_receiver


def test_each_mechanism_answers_for_its_own_settings() -> None:
    # The base has no answer of its own; each mechanism gives one.
    assert SettingEntity.__abstractmethods__ == frozenset({"_writability"})
    for base in (ProfileControlEntity, SetupPageEntity, SetupItemEntity, DenonAvrSpeakerLayoutSelect):
        assert "_writability" not in getattr(base, "__abstractmethods__", frozenset())
    # A refusal names the setting, the layout's entities too.
    assert DenonAvrSpeakerLayoutSelect._setting_id == "speaker_layout"
    assert DenonAvrSpeakerLayoutApply._setting_id == "speaker_layout"
    assert issubclass(DenonAvrSwitch, ProfileControlEntity)
    assert issubclass(DenonAvrSetupPageSwitch, SetupPageEntity)


@pytest.mark.assumed(
    "the SSHOS item lines follow LaserGuruGuy/denon_avr (AVR-X3600H, AVC-X3900H); an "
    "answer to SSHOS ? from one of them with ARC grayed would settle it"
)
async def test_a_grayed_setup_page_item_shows_what_the_receiver_stored(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    api = FakeSetupApi()
    with answering_receiver(api):
        entry = MockConfigEntry(
            domain=DOMAIN, data={CONF_HOST: HOST}, minor_version=CONFIG_MINOR_VERSION
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        arc_id = entity_id(hass, entry, "switch_arc")
        state = hass.states.get(arc_id)
        assert state is not None and state.attributes["settable"] is False
        assert "own_setting" not in state.attributes
        # The receiver keeps ARC on as its own setting while HDMI Control grays it.
        FakeTelnet.instances[-1].push("SSHOSCONARC ON")
        await asyncio.sleep(0.15)
        await hass.async_block_till_done()
        state = hass.states.get(arc_id)
        assert state is not None and state.state == "off"
        assert state.attributes["own_setting"] == "on" and state.attributes["settable"] is False
        with pytest.raises(HomeAssistantError) as err:
            await hass.services.async_call("switch", "turn_on", {"entity_id": arc_id}, blocking=True)
        assert err.value.translation_key == "setting_not_taken_menu_grayed"
    assert api.writes == []
