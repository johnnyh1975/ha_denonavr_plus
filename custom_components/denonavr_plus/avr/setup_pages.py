"""The setup interface's pages the receiver test reads along.

The test asks over telnet what a receiver can do. Much of what it has in its
setup menus is only told here, so the test reads a fixed list of pages and
keeps them for the diagnostics. Only GETs of get_config: nothing is changed. A
page the receiver does not have is noted as not answered. That a page answers
does not say that the receiver has the menu: an AVR-X2600H answers for Roon and
Tidal, which its own list of menus (type=1) says it has not.

Never read, whatever is added: general type=11 with opt1 (opt1=2 starts a
firmware update), the section advanced (hardware tests), and account type=10
(the HEOS account).

The diagnostics are meant for public issues, so the names an owner gave are
replaced here: inputs by their code, zones, quick selects and any other name.
Of the network page only the headings are kept, since network names cannot be
told apart there: the print views are in the receiver's menu language.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any
from xml.etree import ElementTree as ET

from .models import Discovery
from .transport.webconfig import WebConfigClient, async_ask_twice

#: The print views: each shows a whole menu. Recorded on an AVC-X3800H by
#: Varitras/Denon-Control (tests/fixtures/denon-control). An AVR-X2600H has two
#: of them (inputs, general), refuses others, and never answers for speakers.
_PRINT_VIEWS = (
    ("video", 15),
    ("audio", 15),
    ("speakers", 21),
    ("inputs", 7),
    ("general", 24),
    ("network", 14),
)
PAGES: tuple[tuple[str, int], ...] = (
    # Which menus the receiver has: why a page below may not answer.
    ("audio", 1),
    ("video", 1),
    ("speakers", 1),
    ("inputs", 1),
    ("general", 1),
    ("network", 1),
    ("option", 1),
    # What is played and shown now, and what the TV takes.
    ("general", 12),
    ("info", 2),
    ("info", 3),
    # The output settings: their choices differ between models.
    ("video", 4),
    # Sockets, and the level of the input played now.
    ("inputs", 2),
    ("inputs", 5),
    # Locks that gray out menus, and network control in standby.
    ("globals", 9),
    ("globals", 11),
    ("network", 5),
    # Whether router and internet are reached, and AirPlay.
    ("network", 7),
    ("network", 9),
    # What the quick selects hold.
    ("general", 21),
    *_PRINT_VIEWS,
)
#: How long one page may take. An AVR-X2600H left some unanswered for 10 s.
PAGE_TIMEOUT = 5
#: So many in a row without an answer in time: the receiver is gone.
_GONE_AFTER = 3
#: Pages that hold names, or may on other models, and whose layout is not
#: known well enough: only numbers of them are kept.
_LAYOUT_UNKNOWN = frozenset({"general 21", "network 9"})
#: The network print view, of which only the headings are kept.
_NETWORK_PRINT = "network 14"
#: An element without a name, as the AVR-X2600H prints DVD: < layer3=""></>.
_UNNAMED = re.compile(r"<(/?)(?=[\s>])")
_NUMBER = re.compile(r"[-+]?\d+(\.\d+)?")
_REPLACED = "…"
_PRINTED_RENAMES = ("SourceRename", "ZONERename")
_QUICK_SELECT = re.compile(r"(Quick|Smart)Select\d")


def known_names(discovery: Discovery) -> dict[str, str]:
    """What the owner named, and what stands for it: an input's code, a zone's id."""

    zones = {name: zone_id for zone_id, name in discovery.zone_names.items()}
    return zones | {source.name: source.code for source in discovery.sources}


def _printed_names(root: ET.Element) -> dict[str, str]:
    """The names the print views tell: a renamed input or zone beside its own name."""

    names: dict[str, str] = {}
    for tag in _PRINTED_RENAMES:
        for item in root.findall(f".//{tag}/Param"):
            if name := (item.text or "").strip():
                # An AVR-X2600H leaves out a zone's own name.
                names[name] = (item.get("name") or "").strip() or _REPLACED
    return names


def _parsed(text: str) -> ET.Element | None:
    try:
        return ET.fromstring(_UNNAMED.sub(r"<\1Unnamed", text))  # noqa: S314 - the receiver on the local network
    except ET.ParseError:
        return None


def _clean(page: str, root: ET.Element, names: dict[str, str]) -> str:
    """The page without what its owner named."""

    if root.tag == "listSetupMenu" and all(
        (element.text or "").strip().isdigit() for element in root
    ):
        # Which menus there are, one digit each; FriendlyName is a menu here.
        return ET.tostring(root, encoding="unicode")
    network = page == _NETWORK_PRINT
    for element in root.iter():
        for key, value in element.attrib.items():
            element.set(key, names.get(value.strip(), value))
        text = (element.text or "").strip()
        if not text:
            continue
        if network:
            element.text = _REPLACED
        elif text in names:
            element.text = names[text]
        elif element.tag.endswith("Name") or (
            page in _LAYOUT_UNKNOWN and not _NUMBER.fullmatch(text)
        ):
            # A name nobody knows here, such as that of a Dirac Live slot.
            element.text = _REPLACED
    for select in root.iter():
        # A quick select's name is its heading and its first line.
        if _QUICK_SELECT.fullmatch(select.tag):
            if select.get("layer3"):
                select.set("layer3", select.tag)
            if (first := select.find("Param")) is not None:
                first.text = _REPLACED
    return ET.tostring(root, encoding="unicode")


async def async_read(webconfig: WebConfigClient, discovery: Discovery) -> dict[str, dict[str, Any]]:
    """Every page of the list with its text cleaned; empty without a setup interface."""

    answers: dict[str, str | None] = {}
    late: set[str] = set()
    waited = lost = 0
    for section, type_id in PAGES:
        page = f"{section} {type_id}"
        try:
            # Not left to the client: it would take the interface for gone.
            async with asyncio.timeout(PAGE_TIMEOUT):
                text = await async_ask_twice(webconfig, section, type_id)
            waited = 0
        except TimeoutError:
            text = None
            late.add(page)
            waited += 1
        lost = lost + 1 if text is None and webconfig.port is None else 0
        if lost and not any(answers.values()):
            # No setup interface: the other pages wait in vain.
            break
        answers[page] = text
        if lost == _GONE_AFTER:
            # One lost connection is none; so many in a row are.
            break
        if waited == _GONE_AFTER:
            break
    roots = {page: _parsed(text) for page, text in answers.items() if text is not None}
    names: dict[str, str] = {}
    for root in roots.values():
        if root is not None:
            names |= _printed_names(root)
    names |= known_names(discovery)
    pages: dict[str, dict[str, Any]] = {}
    for page, text in answers.items():
        root = roots.get(page)
        if page in late:
            pages[page] = {"result": "timeout", "text": None}
        elif text is None:
            pages[page] = {"result": "no reply", "text": None}
        elif root is None:
            pages[page] = {"result": "not readable", "text": None}
        else:
            pages[page] = {"result": "answered", "text": _clean(page, root, names)}
    return pages
