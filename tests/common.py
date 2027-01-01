"""Helpers shared by the platform tests."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
)

from custom_components.denonavr_plus.avr.transport import GoformClient
from custom_components.denonavr_plus.const import CONFIG_MINOR_VERSION, DOMAIN


def registry_entry(
    hass: HomeAssistant, entry: MockConfigEntry, key: str
) -> er.RegistryEntry:
    """The registry entry whose unique id ends with the given key."""
    registry = er.async_get(hass)
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        if item.unique_id.endswith(f"_{key}"):
            return item
    raise AssertionError(f"no entity for {key}")


def entity_id(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> str:
    return registry_entry(hass, entry, key).entity_id


async def async_enable(hass: HomeAssistant, entry: MockConfigEntry, *keys: str) -> None:
    """Enable entities that start disabled, then reload the entry for them."""
    registry = er.async_get(hass)
    for key in keys:
        registry.async_update_entity(entity_id(hass, entry, key), disabled_by=None)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


async def options_step(hass: HomeAssistant, entry: Any, step: str) -> Any:
    """Open the options and pick a step from the menu."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert step in result["menu_options"], result["menu_options"]
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


def report_notification(hass: HomeAssistant, entry: Any) -> dict[str, Any] | None:
    """The notification pointing to the prefilled GitHub issue, if shown."""
    from homeassistant.components import persistent_notification

    from custom_components.denonavr_plus.const import DOMAIN

    notifications = persistent_notification._async_get_or_create_notifications(hass)
    return notifications.get(f"{DOMAIN}_capability_report_{entry.entry_id}")


async def set_up_and_settle(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    """Set up an entry and wait until its start is settled (the check after it is through).

    What the setup flow left to do (check, test) starts only then.
    """
    from unittest.mock import patch

    from homeassistant.const import CONF_HOST

    from custom_components.denonavr_plus.const import CONFIG_MINOR_VERSION, DOMAIN

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_HOST: "192.0.2.10"},
        options=options,
        minor_version=CONFIG_MINOR_VERSION,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.denonavr_plus.avr.discovery.RESYNC_QUIET", 0.05):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        if hasattr(entry, "runtime_data"):
            async with asyncio.timeout(5):
                await entry.runtime_data.start_settled.wait()
    await hass.async_block_till_done()
    return entry


#: As an AVR-X2000 answered (tests/fixtures/capability_check/AVR-X2000.json).
X2000_ANSWERS = {
    "PSMULTEQ: ?": ["PSMULTEQ:OFF"],
    "PSDYNEQ ?": ["PSDYNEQ ON"],
    "PSDYNVOL ?": ["PSDYNVOL MED"],
    "PSBAS ?": ["PSBAS 50"],
    "PVBR ?": ["PVBR 00"],
    "PW?": ["PWON"],
    "SSFUN ?": ["SSFUNDVD DVD", "SSFUNCD CD"],
    "SSSOD ?": ["SSSODDVD USE", "SSSODCD USE", "SSSODIRADIO USE"],
    "SSHOS ?": ["SSHOSCON ON", "SSHOSALS ON", "SSHOSIPM AUT"],
    "Z2SLP?": ["Z2SLPOFF"],
    "Z2QUICK ?": ["Z2QUICK0"],
    "SSQSNZMA ?": [f"SSQSNZMAQS{n} Quick Select {n}" for n in range(1, 5)],
    "Z2CV?": ["Z2CVFL 50", "Z2CVFR 50"],
    "CV?": ["CVFL 51", "CVFR 50", "CVC 50", "CVSW 38", "CVSBL 50"],
    "SSSPC ?": ["SSSPCFRO SMA", "SSSPCCEN SMA", "SSSPCSWF YES", "SSSPCSBK NON"],
}


X2000_PROBES: list[dict[str, Any]] = []


async def x2000_answering(
    host: str, queries: list[str], on_line: Any, is_complete: Any, **kwargs: Any
) -> None:
    X2000_PROBES.append({**kwargs, "queries": queries})
    for query in queries:
        for line in X2000_ANSWERS.get(query, []):
            on_line(line)


async def x2000_entry(hass: HomeAssistant) -> MockConfigEntry:
    from homeassistant.const import CONF_PORT

    from .conftest import deviceinfo

    with (
        patch("custom_components.denonavr_plus.avr.discovery.async_probe", x2000_answering),
        patch.object(
            GoformClient,
            "async_get_device_info",
            AsyncMock(return_value=deviceinfo("AVR-X2000-Deviceinfo.xml")),
        ),
    ):
        entry = MockConfigEntry(
            domain=DOMAIN,
            data={CONF_HOST: "192.0.2.11", CONF_PORT: 80},
            minor_version=CONFIG_MINOR_VERSION,
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


def item_id(entry: MockConfigEntry) -> str:
    """The identifier the entities of an entry start with."""
    return entry.runtime_data.device.identifier


async def power_on_entry(hass: HomeAssistant, answer: str) -> MockConfigEntry:
    """A receiver that answers its power on level (SSVCTZMAPON), both entities on."""

    async def answering(
        host: str, queries: list[str], on_line: Any, is_complete: Any, **kwargs: Any
    ) -> None:
        if "SSVCTZMA ?" in queries:
            on_line(f"SSVCTZMAPON {answer}")

    with patch("custom_components.denonavr_plus.avr.discovery.async_probe", answering):
        entry = MockConfigEntry(
            domain=DOMAIN, data={CONF_HOST: "192.0.2.10"}, minor_version=CONFIG_MINOR_VERSION
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        await async_enable(hass, entry, "select_power_on_volume", "number_power_on_volume")
    return entry


def setup_interface(answers: dict[tuple[str, int], str]) -> Any:
    """A setup interface that answers these reads, for WebConfigClient.async_get."""

    async def get(section: str, type_id: int, extra: Any = None) -> str | None:
        return answers.get((section, type_id))

    return get


async def x2600h_entry(hass: HomeAssistant) -> MockConfigEntry:
    """The recorded AVR-X2600H: its inputs over telnet, and its setup interface.

    One input's name in the older recording is its owner's; it is replaced as
    in tests/fixtures/AVR-X2600H. Needs the receiver_network fixture, which
    patches WebConfigClient.async_get for the whole test.
    """
    import json
    from pathlib import Path

    from custom_components.denonavr_plus.avr.transport import WebConfigClient

    fixtures = Path(__file__).parent / "fixtures"
    recorded = json.loads(
        (fixtures / "capability_check" / "AVR-X2600H-3.139.175.json").read_text("utf-8")
    )["queries"]

    async def answering(
        host: str, queries: list[str], on_line: Any, is_complete: Any, **kwargs: Any
    ) -> None:
        for query in {"SSFUN ?", "SSSOD ?"} & set(queries):
            for line in recorded[query]["lines"]:
                on_line(line.replace("Wohnen", "Media Player"))

    WebConfigClient.async_get.side_effect = setup_interface(  # type: ignore[attr-defined]
        {
            (section, type_id): (
                fixtures / "AVR-X2600H" / f"ajax_{section}_{type_id}.xml"
            ).read_text("utf-8")
            for section, type_id in (("info", 3), ("general", 12), ("inputs", 2))
        }
        | {
            ("inputs", type_id): (
                fixtures / "AVR-X2600H" / "pages" / f"ajax_inputs_{type_id}.xml"
            ).read_text("utf-8")
            for type_id in (1, 5)
        }
        | {
            ("video", type_id): (
                fixtures / "AVR-X2600H" / "pages" / f"ajax_video_{type_id}.xml"
            ).read_text("utf-8")
            for type_id in (1, 3, 4, 7, 8, 9)
        }
        | {
            (section, type_id): (
                fixtures / "AVR-X2600H" / "pages" / f"ajax_{section}_{type_id}.xml"
            ).read_text("utf-8")
            for section, type_id in (("network", 5), ("globals", 11))
        }
    )
    with patch("custom_components.denonavr_plus.avr.discovery.async_probe", answering):
        entry = MockConfigEntry(
            domain=DOMAIN, data={CONF_HOST: "192.0.2.10"}, minor_version=CONFIG_MINOR_VERSION
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry
