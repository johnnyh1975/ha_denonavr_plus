"""Tests for avr/setup_pages.py: the pages the receiver test reads along."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

from homeassistant.core import HomeAssistant

from custom_components.denonavr_plus.avr import setup_pages
from custom_components.denonavr_plus.avr.models import Discovery, SourceDescriptor

from .common import x2600h_entry

FIXTURES = Path(__file__).parent / "fixtures"
#: The recorded pages of an AVC-X3800H (Varitras/Denon-Control).
X3800H = {
    page: FIXTURES / "denon-control" / f"ajax_{page[0]}_{page[1]}_x3800h.xml"
    for page in (
        ("info", 2), ("inputs", 2), ("video", 15), ("audio", 15),
        ("speakers", 21), ("inputs", 7), ("general", 24), ("network", 14),
    )
}


class _Interface:
    """Stands in for WebConfigClient: recorded pages, nothing for the others."""

    def __init__(self, pages: dict[tuple[str, int], str], port: int | None = 11080) -> None:
        self.pages = pages
        self.port = port
        self.asked: list[tuple[str, int]] = []

    async def async_get(self, section: str, type_id: int) -> str | None:
        self.asked.append((section, type_id))
        return self.pages.get((section, type_id))


def _renamed(**changes: str) -> dict[tuple[str, int], str]:
    """The recorded pages, with an owner's names in place of neutral ones."""
    pages = {page: path.read_text("utf-8") for page, path in X3800H.items()}
    for old, new in changes.items():
        pages = {page: text.replace(old.replace("_", " "), new) for page, text in pages.items()}
    return pages


async def test_what_an_owner_named_is_replaced() -> None:
    discovery = Discovery(
        sources=[SourceDescriptor("MPLAY", "Annas Box"), SourceDescriptor("CD", "CD")],
        zone_names={"zone2": "Annas Zimmer"},
    )
    pages = _renamed(
        Streamer="Annas Box",
        Quick_Select_1="Annas Film",
        Denon_AVC_X3800H="Annas Receiver",
    )
    # As the zone page prints a renamed zone, and a game input renamed since
    # the start, which only the print view tells.
    pages["general", 24] = pages["general", 24].replace(
        '<Param name="ZONE2">ZONE2</Param>', '<Param name="ZONE2">Annas Zimmer</Param>'
    )
    for page in (("inputs", 7), ("video", 15), ("audio", 15)):
        pages[page] = pages[page].replace('<Param name="Game">Game<', '<Param name="Game">Annas Spiel<')
        pages[page] = pages[page].replace('<Param name="Game">A', '<Param name="Annas Spiel">A')
    pages["inputs", 7] = pages["inputs", 7].replace(
        '<Param name="Annas Spiel">Annas Spiel<', '<Param name="Game">Annas Spiel<'
    )
    found = await setup_pages.async_read(_Interface(pages), discovery)  # type: ignore[arg-type]
    everything = json.dumps(found, ensure_ascii=False)
    assert "Annas" not in everything
    assert "SLOT_NAME_REDACTED" not in everything
    # What stands for them, and what the pages say, stays readable.
    assert '<Param name="MPLAY">Erweitert</Param>' in found["video 15"]["text"]
    assert '<Param name="HDMI">2</Param>' in found["inputs 7"]["text"]
    assert '<Param name="Game">Game</Param>' in found["inputs 7"]["text"]
    assert '<HDMI display="3">4</HDMI>' in found["inputs 2"]["text"]


async def test_the_network_page_keeps_only_its_headings() -> None:
    pages = {page: path.read_text("utf-8") for page, path in X3800H.items()}
    found = await setup_pages.async_read(_Interface(pages), Discovery())  # type: ignore[arg-type]
    text = found["network 14"]["text"]
    assert '<Param name="Netzwerk-Steuerung">…</Param>' in text
    assert "Ethernet" not in text and ">Denon AVC-X3800H<" not in text


async def test_of_a_page_nobody_recorded_only_numbers_are_kept() -> None:
    page = "<QuickSelect><Q1><Title>Annas Film</Title><Volume>-20.5</Volume></Q1></QuickSelect>"
    interface = _Interface({("general", 21): page})
    found = await setup_pages.async_read(interface, Discovery())  # type: ignore[arg-type]
    text = found["general 21"]["text"]
    assert "Annas" not in text and "<Volume>-20.5</Volume>" in text


async def test_a_missing_page_is_noted_and_a_missing_interface_ends_it() -> None:
    interface = _Interface({("general", 12): "<Information/>", ("info", 2): "<Audio"})
    found = await setup_pages.async_read(interface, Discovery())  # type: ignore[arg-type]
    assert interface.asked == list(setup_pages.PAGES)
    assert found["general 12"] == {"result": "answered", "text": "<Information />"}
    assert found["info 2"] == {"result": "not readable", "text": None}
    assert found["video 15"] == {"result": "no reply", "text": None}

    gone = _Interface({}, port=None)
    assert await setup_pages.async_read(gone, Discovery()) == {}  # type: ignore[arg-type]
    assert len(gone.asked) == 1


def test_what_starts_something_or_names_an_account_is_not_read() -> None:
    sections = {section for section, _type in setup_pages.PAGES}
    assert "advanced" not in sections and "account" not in sections
    assert ("general", 11) not in setup_pages.PAGES


async def test_the_receiver_test_reads_the_pages(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    """The recorded AVR-X2600H: its pages, and no print views."""
    from custom_components.denonavr_plus.avr import device as device_module
    from custom_components.denonavr_plus.avr.transport import WebConfigClient

    entry = await x2600h_entry(hass)
    with (
        patch.object(device_module.capability_check, "QUERIES", (("PW?", "Power and zones"),)),
        patch.object(device_module, "CHECK_REPLY_FIRST", 0.01),
        patch.object(WebConfigClient, "port", 10443),
    ):
        result = await entry.runtime_data.device.async_check_capabilities()
    pages = result["setup_pages"]
    assert pages["video 15"] == {"result": "no reply", "text": None}
    assert "HDR10/HLG" in pages["general 12"]["text"]
    assert "<Name>AUX2</Name>" in pages["inputs 2"]["text"]
    assert "Apple TV" not in json.dumps(pages)
