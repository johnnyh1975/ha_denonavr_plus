"""Tests for avr/transport/upnp.py."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from unittest.mock import MagicMock

import pytest
from aiohttp import ClientError
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.denonavr_plus.avr.transport import upnp
from custom_components.denonavr_plus.avr.transport.upnp import UpnpClient

URL = "http://192.0.2.10:60006/upnp/desc/aios_device/aios_device.xml"
SCPD_URL = "http://192.0.2.10:60006/ACT/SCPD.xml"


async def test_the_description_is_returned_as_text(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(URL, text="<root/>")
    client = UpnpClient(async_get_clientsession(hass), "192.0.2.10")
    assert await client.async_get_description() == "<root/>"


async def test_an_error_page_gives_nothing(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(URL, status=404)
    client = UpnpClient(async_get_clientsession(hass), "192.0.2.10")
    assert await client.async_get_description() is None


async def test_an_unreachable_receiver_gives_nothing(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(URL, exc=ClientError())
    client = UpnpClient(async_get_clientsession(hass), "192.0.2.10")
    assert await client.async_get_description() is None


async def test_the_act_description(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(SCPD_URL, text="<scpd/>")
    client = UpnpClient(async_get_clientsession(hass), "192.0.2.10")
    assert await client.async_get_scpd() == "<scpd/>"
    aioclient_mock.clear_requests()
    aioclient_mock.get(SCPD_URL, exc=ClientError())
    assert await client.async_get_scpd() is None


Answer = Callable[[bytes], bytes | None]


@pytest.fixture
async def act_server(socket_enabled: None, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[tuple[list[bytes], list[Answer]]]:
    """An ACT service on the loopback: records what comes in, answers as told."""
    received: list[bytes] = []
    answers: list[Answer] = []

    async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        head = await reader.readuntil(b"\r\n\r\n")
        length = int(next(line for line in head.split(b"\r\n") if line.startswith(b"CONTENT-LENGTH")).split(b":")[1])
        request = head + await reader.readexactly(length)
        received.append(request)
        reply = answers.pop(0)(request) if answers else None
        if reply is None:
            await asyncio.sleep(5)
        else:
            writer.write(reply)
            await writer.drain()
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    monkeypatch.setattr(upnp, "_PORT", server.sockets[0].getsockname()[1])
    yield received, answers
    server.close()
    await server.wait_closed()


async def test_an_act_action_is_sent_as_the_heos_sdk_sends_it(
    act_server: tuple[list[bytes], list[Answer]]
) -> None:
    """libupnp's header names and agent, nothing else (claude/apk-analysis.md
    section 14, "Hülle und Kodierung im SDK")."""
    received, answers = act_server
    answers.append(lambda _: b"HTTP/1.1 200 OK\r\nCONTENT-LENGTH: 4\r\n\r\n<ok>")
    client = UpnpClient(MagicMock(), "127.0.0.1")
    assert await client.async_act("SetAudioConfig", "<x/>") == (200, "<ok>")
    head, _, body = received[0].partition(b"\r\n\r\n")
    lines = head.decode().split("\r\n")
    assert lines[0] == "POST /ACT/control HTTP/1.1"
    assert [line.split(":")[0] for line in lines[1:]] == [
        "HOST", "CONTENT-LENGTH", "CONTENT-TYPE", "SOAPACTION", "USER-AGENT"
    ]
    assert lines[4] == 'SOAPACTION: "urn:schemas-denon-com:service:ACT:1#SetAudioConfig"'
    assert lines[5].startswith("USER-AGENT: LINUX UPnP/1.0 Denon-Heos/")
    assert body == b"<x/>"


async def test_an_act_answer_in_chunks_or_to_the_end(
    act_server: tuple[list[bytes], list[Answer]]
) -> None:
    """A SOAP fault (500) is kept for the diagnostics."""
    _received, answers = act_server
    answers.append(lambda _: b"HTTP/1.1 500 Error\r\nTRANSFER-ENCODING: chunked\r\n\r\n3\r\n<fa\r\n4\r\nult>\r\n0\r\n\r\n")
    answers.append(lambda _: b"HTTP/1.1 200 OK\r\n\r\n<all/>")
    client = UpnpClient(MagicMock(), "127.0.0.1")
    assert await client.async_act("SetAudioConfig", "<x/>") == (500, "<fault>")
    assert await client.async_act("GetAudioConfig", "<x/>") == (200, "<all/>")


async def test_an_act_action_without_answer_names_the_error(
    act_server: tuple[list[bytes], list[Answer]]
) -> None:
    client = UpnpClient(MagicMock(), "127.0.0.1")
    assert await client.async_act("SetAudioConfig", "<x/>", 0.2) == (None, "TimeoutError")
    upnp._PORT = 1  # nothing listens there
    status, text = await client.async_act("GetAudioConfig", "<x/>")
    assert status is None
    assert text and "Error" in text
