"""Tests for migrations.py: config entries are brought to the current version."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.denonavr_plus import migrations
from custom_components.denonavr_plus.config_flow import DenonAvrConfigFlow
from custom_components.denonavr_plus.const import (
    CONFIG_MINOR_VERSION,
    CONFIG_VERSION,
    DOMAIN,
)

from .fakes import HOST


async def _set_up(hass: HomeAssistant, version: int, minor: int, **options: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_HOST: HOST},
        options=options,
        version=version,
        minor_version=minor,
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def test_the_flow_creates_the_current_version() -> None:
    assert (DenonAvrConfigFlow.VERSION, DenonAvrConfigFlow.MINOR_VERSION) == (
        CONFIG_VERSION,
        CONFIG_MINOR_VERSION,
    )


def test_every_step_leads_to_the_current_version() -> None:
    # Following the steps from any registered version must end at the current
    # one; a gap would strand entries of that version.
    current = (CONFIG_VERSION, CONFIG_MINOR_VERSION)
    for start in migrations.STEPS:
        assert start < current, start


async def test_a_current_entry_loads_unchanged(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    entry = await _set_up(hass, CONFIG_VERSION, CONFIG_MINOR_VERSION)
    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (CONFIG_VERSION, CONFIG_MINOR_VERSION)


async def test_an_older_entry_runs_its_step(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    async def _add_option(hass: HomeAssistant, entry: Any) -> tuple[int, int]:
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, "new_option": True}
        )
        return (CONFIG_VERSION, CONFIG_MINOR_VERSION + 1)

    newer = CONFIG_MINOR_VERSION + 1
    with (
        patch.object(migrations, "CONFIG_MINOR_VERSION", newer),
        patch.object(DenonAvrConfigFlow, "MINOR_VERSION", newer),
        patch.dict(migrations.STEPS, {(CONFIG_VERSION, CONFIG_MINOR_VERSION): _add_option}),
    ):
        entry = await _set_up(hass, CONFIG_VERSION, CONFIG_MINOR_VERSION)
    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (CONFIG_VERSION, newer)
    assert entry.options["new_option"] is True


async def test_an_entry_without_a_step_is_not_loaded(
    hass: HomeAssistant, receiver_network: Any, caplog: pytest.LogCaptureFixture
) -> None:
    entry = await _set_up(hass, 1, 0)
    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    assert "Cannot migrate" in caplog.text


async def test_an_entry_from_a_newer_minor_version_still_loads(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    # After a downgrade within the same major version.
    entry = await _set_up(hass, CONFIG_VERSION, CONFIG_MINOR_VERSION + 3)
    assert entry.state is ConfigEntryState.LOADED


async def test_an_entry_from_a_newer_major_version_is_refused(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    entry = await _set_up(hass, CONFIG_VERSION + 1, 1)
    assert entry.state is ConfigEntryState.MIGRATION_ERROR


async def test_1_1_removes_the_volume_sensor(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    """0.1.0 had a read-only volume sensor; the volume number replaces it."""
    from homeassistant.helpers import entity_registry as er

    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_HOST: HOST}, version=1, minor_version=1
    )
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "sensor", DOMAIN, "aa:bb:cc:dd:ee:ff_sensor_volume_db",
        config_entry=entry, suggested_object_id="avc_x3700h_volume",
    )
    kept = registry.async_get_or_create(
        "sensor", DOMAIN, "aa:bb:cc:dd:ee:ff_sensor_decoder",
        config_entry=entry, suggested_object_id="avc_x3700h_decoder",
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (CONFIG_VERSION, CONFIG_MINOR_VERSION)
    assert registry.async_get(old.entity_id) is None
    assert registry.async_get(kept.entity_id) is not None


async def test_1_2_stores_the_trims_left_on_as_the_speakers(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    """Before 1.3 the trims of speakers the receiver lacked were disabled once."""
    from homeassistant.helpers import entity_registry as er

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_HOST: HOST},
        options={"channels_initialized": True},
        version=1,
        minor_version=2,
    )
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    for code, disabled in (("FL", None), ("C", None), ("SBL", er.RegistryEntryDisabler.INTEGRATION)):
        registry.async_get_or_create(
            "number", DOMAIN, f"aa:bb:cc:dd:ee:ff_number_channel_trim_{code}",
            config_entry=entry, disabled_by=disabled,
        )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (1, CONFIG_MINOR_VERSION)
    # Stored as an option by 1.2 -> 1.3, in the markers' store since 1.4.
    assert entry.runtime_data.markers.get("channels_configured") == ["C", "FL"]
    assert "channels_configured" not in entry.options


async def test_1_2_without_disabled_trims_stores_nothing(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    """Never applied (the speakers were never known): the first time stays the first."""
    entry = await _set_up(hass, 1, 2)
    assert (entry.version, entry.minor_version) == (1, CONFIG_MINOR_VERSION)
    assert "channels_configured" not in entry.options


async def test_1_3_moves_the_markers_into_their_store(
    hass: HomeAssistant, receiver_network: Any, hass_storage: dict[str, Any]
) -> None:
    """1.7 moved the integration's own markers to a store; 1.8 takes them out of the options."""
    markers = {
        "channels_initialized": True,
        "channels_configured": ["C", "FL", "FR"],
        "entity_groups_enabled": ["aa:bb:cc:dd:ee:ff_number_bass"],
        "zone2_sources_asked": True,
    }
    entry = await _set_up(hass, 1, 3, sources={"zone2": []}, **markers)
    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (1, CONFIG_MINOR_VERSION)
    stored = hass_storage[f"{DOMAIN}.{entry.entry_id}.markers"]["data"]
    assert stored["entity_groups_enabled"] == ["aa:bb:cc:dd:ee:ff_number_bass"]
    assert stored["zone2_sources_asked"] is True
    assert stored["channels_initialized"] is True
    assert not set(markers) & set(entry.options)
    # Read from the store: "every input" for Zone 2 was chosen, it stays.
    assert entry.options["sources"]["zone2"] == []


async def test_1_4_takes_the_markers_out_of_the_options(
    hass: HomeAssistant, receiver_network: Any, hass_storage: dict[str, Any]
) -> None:
    """1.8: the copies 1.7 kept for going back to 1.6 go; one the store lacks is kept there first."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_HOST: HOST},
        options={
            "channels_initialized": True,
            "zone2_sources_asked": True,
            "entity_groups_enabled": ["from 1.6"],
            "sources": {"zone2": []},
        },
        version=1,
        minor_version=4,
    )
    hass_storage[f"{DOMAIN}.{entry.entry_id}.markers"] = {
        "version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}.markers",
        "data": {"channels_initialized": True, "entity_groups_enabled": ["from 1.7"]},
    }
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert (entry.version, entry.minor_version) == (CONFIG_VERSION, CONFIG_MINOR_VERSION)
    assert entry.options == {"sources": {"zone2": []}}
    # The one the store lacked comes from the options before they go.
    assert entry.runtime_data.markers.get("zone2_sources_asked") is True


@pytest.mark.parametrize("macs", [("aa:bb:cc:dd:ee:ff", "00:00:00:00:00:00"), ("00:00:00:00:00:00",)])
async def test_1_5_removes_the_set_created_for_a_zero_mac(
    hass: HomeAssistant, macs: tuple[str, ...]
) -> None:
    """Issue #63: every device and entity existed twice; the only set stays, whatever its MAC."""
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_HOST: HOST}, unique_id=macs[0], version=1, minor_version=5
    )
    entry.add_to_hass(hass)
    devices, entities = dr.async_get(hass), er.async_get(hass)
    for mac in macs:
        for identifier in (mac, f"{mac}_zone2"):
            device = devices.async_get_or_create(
                config_entry_id=entry.entry_id, identifiers={(DOMAIN, identifier)}
            )
            entities.async_get_or_create(
                "switch", DOMAIN, f"{identifier}_power", config_entry=entry, device_id=device.id
            )

    assert await migrations.async_migrate_entry(hass, entry)
    await hass.async_block_till_done()

    kept = {macs[0], f"{macs[0]}_zone2"}
    left = dr.async_entries_for_config_entry(devices, entry.entry_id)
    assert {value for device in left for _, value in device.identifiers} == kept
    assert {item.unique_id for item in er.async_entries_for_config_entry(entities, entry.entry_id)} == {
        f"{identifier}_power" for identifier in kept
    }
