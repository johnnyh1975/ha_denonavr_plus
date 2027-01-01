"""Tests for avr/transport/webconfig.py: the setup interface on 10443 or 11080."""

from __future__ import annotations

import aiohttp
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.denonavr_plus.avr.transport import webconfig
from custom_components.denonavr_plus.avr.transport.webconfig import WebConfigClient, async_ask_twice

HOST = "192.0.2.10"
HTTPS = f"https://{HOST}:10443/ajax/audio/get_config"
HTTP = f"http://{HOST}:11080/ajax/audio/get_config"
XML = "<listGeq><value>0</value></listGeq>"


def _client(hass: HomeAssistant) -> WebConfigClient:
    return WebConfigClient(async_get_clientsession(hass), HOST)


async def test_reads_on_10443(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(HTTPS, text=XML)
    client = _client(hass)
    assert await client.async_get("audio", 10) == XML
    assert client.port == 10443


async def test_falls_back_to_11080_and_stays_there(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """As on a Marantz AV 20 (3.139.175): its diagnostics name 11080 as the port in use."""
    aioclient_mock.get(HTTPS, exc=aiohttp.ClientConnectionError("refused"))
    aioclient_mock.get(HTTP, text=XML)
    client = _client(hass)
    assert await client.async_get("audio", 10) == XML
    assert client.port == 11080
    # Once found, 11080 is asked directly: one more call, not two.
    calls = aioclient_mock.call_count
    assert await client.async_get("audio", 10) == XML
    assert aioclient_mock.call_count == calls + 1


async def test_an_error_status_keeps_the_port(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A refusal comes from a listening port; 11080 is not tried."""
    aioclient_mock.get(HTTPS, status=400)
    client = _client(hass)
    assert await client.async_get("audio", 10) is None
    assert client.port == 10443
    assert aioclient_mock.call_count == 1


async def test_nothing_answers(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    for path in ("get_config", "set_config"):
        aioclient_mock.get(HTTPS.replace("get_config", path), exc=TimeoutError())
        aioclient_mock.get(
            HTTP.replace("get_config", path), exc=aiohttp.ClientConnectionError("refused")
        )
    client = _client(hass)
    assert await client.async_get("audio", 10) is None
    assert not await client.async_set("audio", 10, XML)
    assert client.port is None


async def test_a_port_that_stops_answering_is_searched_again(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(HTTPS, text=XML)
    client = _client(hass)
    assert await client.async_get("audio", 10) == XML

    aioclient_mock.clear_requests()
    aioclient_mock.get(HTTPS, exc=aiohttp.ClientConnectionError("gone"))
    assert await client.async_get("audio", 10) is None
    assert client.port is None
    aioclient_mock.clear_requests()
    aioclient_mock.get(HTTPS, exc=aiohttp.ClientConnectionError("gone"))
    aioclient_mock.get(HTTP, text=XML)
    assert await client.async_get("audio", 10) == XML
    assert client.port == 11080


async def test_one_refusal_does_not_say_that_a_page_is_missing(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An AVR-X2600H gave HTTP 500 once for a page it had answered three times before."""
    monkeypatch.setattr(webconfig, "RETRY_DELAY", 0)
    codes = [500, 200]

    async def answer(method: str, url: object, data: object) -> AiohttpClientMockResponse:
        return AiohttpClientMockResponse(method, url, status=codes.pop(0), text=XML)

    aioclient_mock.get(HTTPS, side_effect=answer)
    client = _client(hass)
    assert await async_ask_twice(client, "audio", 10) == XML
    codes[:] = [500, 500]
    assert await async_ask_twice(client, "audio", 10) is None
    assert not codes


async def test_without_a_setup_interface_nothing_is_asked_twice(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    for url in (HTTPS, HTTP):
        aioclient_mock.get(url, exc=aiohttp.ClientConnectionError("refused"))
    assert await async_ask_twice(_client(hass), "audio", 10) is None
    assert aioclient_mock.call_count == 2
