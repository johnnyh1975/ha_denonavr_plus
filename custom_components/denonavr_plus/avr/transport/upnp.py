"""The UPnP/AIOS description transport (port 60006) for the client library.

The receiver's UPnP (AIOS) device description carries the firmware version and
serial number, which the goform Deviceinfo document omits. It is read once at
setup. This module owns its own port and path; it does no parsing (the caller
parses the returned XML), it only fetches.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging

import aiohttp

from ..const import HTTP_TIMEOUT

_LOGGER = logging.getLogger(__name__)

_PORT = 60006
_DESCRIPTION_PATH = "/upnp/desc/aios_device/aios_device.xml"
# Receivers before the AIOS module (AVR-X2000, goform on port 80) describe
# themselves here instead (denonavr library, const.DESCRIPTION_TYPES).
OLDER_PORT = 8080
OLDER_DESCRIPTION_PATH = "/description.xml"
# The ACT service of the HEOS module, which Denon's HEOS app sets the sound
# mode through (claude/apk-analysis.md section 14; path as recorded in the
# descriptions of an AVR-X3600H and an AVC-X3900H).
ACT_CONTROL_PATH = "/ACT/control"
ACT_SERVICE = "urn:schemas-denon-com:service:ACT:1"
ACT_SCPD_PATH = "/ACT/SCPD.xml"
# The agent of the HEOS SDK's UPnP library (get_sdk_info).
SDK_AGENT = "LINUX UPnP/1.0 Denon-Heos/605075d1004d816914658a9701a363d39a7e19f1"


class UpnpClient:
    """Minimal async client for the UPnP/AIOS device description (port 60006)."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int = _PORT,
        path: str = _DESCRIPTION_PATH,
    ) -> None:
        self._session = session
        self._url = f"http://{host}:{port}{path}"
        self._host = host

    async def async_get_description(self) -> str | None:
        """Fetch the UPnP device description XML, or None on failure."""

        try:
            timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)
            async with self._session.get(self._url, timeout=timeout) as response:
                if response.status != 200:
                    _LOGGER.debug(
                        "GET %s returned HTTP %s", self._url, response.status
                    )
                    return None
                return await response.text()
        except (aiohttp.ClientError, TimeoutError, UnicodeDecodeError) as err:
            # A garbled document is no answer.
            _LOGGER.debug("GET %s failed: %s", self._url, err)
            return None

    async def async_get_scpd(self) -> str | None:
        """The ACT service description (its actions and their arguments), or None."""

        url = f"http://{self._host}:{_PORT}{ACT_SCPD_PATH}"
        try:
            timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)
            async with self._session.get(url, timeout=timeout) as response:
                return await response.text() if response.status == 200 else None
        except (aiohttp.ClientError, TimeoutError, UnicodeDecodeError) as err:
            # A garbled document is no answer.
            _LOGGER.debug("GET %s failed: %s", url, err)
            return None

    async def async_act(
        self, action: str, body: str, timeout: float = HTTP_TIMEOUT
    ) -> tuple[int | None, str | None]:
        """Call an action of the ACT service: the HTTP status and the answer.

        Byte for byte as the HEOS SDK sends it (libupnp 1.6.25, SoapSendAction;
        claude/apk-analysis.md section 14, "Hülle und Kodierung im SDK"): its
        header names, its agent and nothing else, over a socket of its own. A
        SOAP fault comes back with status 500 and its text; without an answer
        the status is None and the text names the error.
        """

        data = body.encode()
        head = (
            f"POST {ACT_CONTROL_PATH} HTTP/1.1\r\n"
            f"HOST: {self._host}:{_PORT}\r\n"
            f"CONTENT-LENGTH: {len(data)}\r\n"
            'CONTENT-TYPE: text/xml; charset="utf-8"\r\n'
            f'SOAPACTION: "{ACT_SERVICE}#{action}"\r\n'
            f"USER-AGENT: {SDK_AGENT}\r\n\r\n"
        ).encode()
        writer: asyncio.StreamWriter | None = None
        try:
            async with asyncio.timeout(timeout):
                reader, writer = await asyncio.open_connection(self._host, _PORT)
                writer.write(head + data)
                await writer.drain()
                return await _read_response(reader)
        except (OSError, TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, ValueError) as err:
            _LOGGER.debug("ACT %s on %s failed: %r", action, self._host, err)
            return None, f"{type(err).__name__}: {err}".rstrip(": ")
        finally:
            if writer is not None:
                writer.close()
                with contextlib.suppress(OSError, asyncio.CancelledError):
                    await writer.wait_closed()


async def _read_response(reader: asyncio.StreamReader) -> tuple[int, str]:
    """Status and body of an HTTP/1.1 answer: by length, in chunks, or to the end."""

    head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1")
    lines = head.split("\r\n")
    status = int(lines[0].split(" ", 2)[1])
    fields = {
        name.strip().lower(): value.strip()
        for name, _, value in (line.partition(":") for line in lines[1:] if line)
    }
    if "content-length" in fields:
        body = await reader.readexactly(int(fields["content-length"]))
    elif "chunked" in fields.get("transfer-encoding", "").lower():
        body = b""
        while size := int((await reader.readuntil(b"\r\n")).split(b";")[0], 16):
            body += await reader.readexactly(size)
            await reader.readexactly(2)
    else:
        body = await reader.read()
    return status, body.decode("utf-8", errors="replace")
