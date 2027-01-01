"""Tests for avr/setup_pages.py: the pages the receiver test reads along."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant

from custom_components.denonavr_plus.avr import setup_pages
from custom_components.denonavr_plus.avr.models import Discovery, SourceDescriptor
from custom_components.denonavr_plus.avr.transport import webconfig

from .common import x2600h_entry

FIXTURES = Path(__file__).parent / "fixtures"
#: Every page of an AVR-X2600H, with the HTTP status of each in index.txt.
X2600H = FIXTURES / "AVR-X2600H" / "pages"
#: The recorded pages of an AVC-X3800H (Varitras/Denon-Control).
X3800H = {
    page: FIXTURES / "denon-control" / f"ajax_{page[0]}_{page[1]}_x3800h.xml"
    for page in (
        ("info", 2), ("inputs", 2), ("video", 15), ("audio", 15),
        ("speakers", 21), ("inputs", 7), ("general", 24), ("network", 14),
    )
}


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    """A refused page is asked again at once."""
    monkeypatch.setattr(webconfig, "RETRY_DELAY", 0)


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


async def test_the_menus_and_output_settings_are_kept_whole() -> None:
    """They hold no names: what an AVR-X2600H answered stays as it is."""
    recorded = {
        (section, type_id): (X2600H / f"ajax_{section}_{type_id}.xml").read_text("utf-8")
        for section, type_id in (
            ("audio", 1), ("video", 1), ("speakers", 1), ("inputs", 1), ("network", 1), ("video", 4),
            ("network", 7), ("network", 9), ("option", 1),
        )
    }
    found = await setup_pages.async_read(_Interface(recorded), Discovery())  # type: ignore[arg-type]
    for (section, type_id), page in recorded.items():
        assert found[f"{section} {type_id}"] == {
            "result": "answered", "text": page.partition("\n")[2].strip(),
        }


async def test_the_network_page_keeps_only_its_headings() -> None:
    pages = {page: path.read_text("utf-8") for page, path in X3800H.items()}
    found = await setup_pages.async_read(_Interface(pages), Discovery())  # type: ignore[arg-type]
    text = found["network 14"]["text"]
    assert '<Param name="Netzwerk-Steuerung">…</Param>' in text
    assert "Ethernet" not in text and ">Denon AVC-X3800H<" not in text


async def test_an_airplay_name_of_another_model_is_replaced() -> None:
    page = '<AirPlay><Value display="3">1</Value><Device>Annas Receiver</Device></AirPlay>'
    found = await setup_pages.async_read(_Interface({("network", 9): page}), Discovery())  # type: ignore[arg-type]
    assert "Annas" not in found["network 9"]["text"] and ">1</Value>" in found["network 9"]["text"]


async def test_of_a_page_nobody_recorded_only_numbers_are_kept() -> None:
    page = "<QuickSelect><Q1><Title>Annas Film</Title><Volume>-20.5</Volume></Q1></QuickSelect>"
    interface = _Interface({("general", 21): page})
    found = await setup_pages.async_read(interface, Discovery())  # type: ignore[arg-type]
    text = found["general 21"]["text"]
    assert "Annas" not in text and "<Volume>-20.5</Volume>" in text


async def test_a_missing_page_is_noted_and_a_missing_interface_ends_it() -> None:
    interface = _Interface({("general", 12): "<Information/>", ("info", 2): "<Audio"})
    found = await setup_pages.async_read(interface, Discovery())  # type: ignore[arg-type]
    # In order, and a refused page twice.
    assert list(dict.fromkeys(interface.asked)) == list(setup_pages.PAGES)
    assert interface.asked.count(("general", 12)) == 1 and interface.asked.count(("video", 15)) == 2
    assert found["general 12"] == {"result": "answered", "text": "<Information />"}
    assert found["info 2"] == {"result": "not readable", "text": None}
    assert found["video 15"] == {"result": "no reply", "text": None}

    gone = _Interface({}, port=None)
    assert await setup_pages.async_read(gone, Discovery()) == {}  # type: ignore[arg-type]
    assert len(gone.asked) == 1


class _X2600H(_Interface):
    """The whole recorded interface, with what it refused and what it never answered."""

    def __init__(self, hanging: set[str] | None = None) -> None:
        super().__init__({})
        status = dict(
            line.rsplit(" HTTP ", 1) for line in (X2600H / "index.txt").read_text("utf-8").splitlines()
        )
        self.hanging = {page for page, code in status.items() if code == "000"} | (hanging or set())
        self.pages = {
            (page.split()[0], int(page.split()[1])): (
                X2600H / f"ajax_{page.replace(' ', '_')}.xml"
            ).read_text("utf-8")
            for page, code in status.items()
            if code == "200"
        }

    async def async_get(self, section: str, type_id: int) -> str | None:
        if f"{section} {type_id}" in self.hanging:
            await asyncio.sleep(60)
        return await super().async_get(section, type_id)


async def test_a_page_that_never_answers_does_not_end_the_reading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An AVR-X2600H left speakers type=21 unanswered; what comes after it is read."""
    monkeypatch.setattr(setup_pages, "PAGE_TIMEOUT", 0.05)
    found = await setup_pages.async_read(_X2600H(), Discovery())  # type: ignore[arg-type]
    assert found["speakers 21"] == {"result": "timeout", "text": None}
    assert found["video 15"]["result"] == "no reply"
    # Its print view of the inputs is not valid XML: DVD's element has no name.
    levels = found["inputs 7"]["text"]
    assert '<Param name="HEOS Music">0 dB</Param>' in levels and '<Param name="AUX2">0 dB' in levels
    assert found["general 24"]["result"] == "answered"
    everything = json.dumps(found)
    assert not [name for name in ("Input 3", "Input 5", "Input 8", "Room 1", "Room 2") if name in everything]


class _LosesConnections(_X2600H):
    """The recorded interface, where some requests reach no port."""

    def __init__(self, *lost: int) -> None:
        super().__init__()
        self.hanging = set()
        self.lost = lost

    async def async_get(self, section: str, type_id: int) -> str | None:
        text = await super().async_get(section, type_id)
        reached = len(dict.fromkeys(self.asked)) not in self.lost
        self.port = 11080 if reached else None
        return text if reached else None


async def test_one_lost_connection_does_not_end_the_reading() -> None:
    found = await setup_pages.async_read(_LosesConnections(9), Discovery())  # type: ignore[arg-type]
    assert len(found) == len(setup_pages.PAGES)
    assert list(found.values())[8] == {"result": "no reply", "text": None}
    found = await setup_pages.async_read(  # type: ignore[arg-type]
        _LosesConnections(*range(9, 100)), Discovery()
    )
    assert len(found) == 11


async def test_a_receiver_that_is_gone_is_not_waited_for_page_by_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(setup_pages, "PAGE_TIMEOUT", 0.01)
    every = {f"{section} {type_id}" for section, type_id in setup_pages.PAGES}
    found = await setup_pages.async_read(_X2600H(every), Discovery())  # type: ignore[arg-type]
    assert [item["result"] for item in found.values()] == ["timeout"] * 3


def test_what_starts_something_or_names_an_account_is_not_read() -> None:
    sections = {section for section, _type in setup_pages.PAGES}
    assert "advanced" not in sections and "account" not in sections
    assert ("general", 11) not in setup_pages.PAGES


async def test_the_receiver_test_reads_the_pages(
    hass: HomeAssistant, receiver_network: Any
) -> None:
    """From the recorded AVR-X2600H to the result of the test."""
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
