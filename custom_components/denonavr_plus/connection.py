"""How the connection to the receiver is doing (87, 137).

One summary for the *Connection* sensor (diagnostic) and for Home
Assistant's system information (Settings → System → Repairs → System
information), so a help request can say how it goes without a diagnostics
file: telnet up or down and its response time, how often it dropped in the
last day, HEOS, the web interface and the setup interface. No address, MAC
or serial number.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.util import dt as dt_util

from .avr.generation import generation_of

if TYPE_CHECKING:
    from .avr.device import DenonAvrDevice

#: The window the drops are counted in.
DROPS_WINDOW = timedelta(hours=24)


@dataclass(frozen=True)
class Health:
    """The connection of one receiver now."""

    telnet: bool
    #: Telnet response time in ms, rounded to 10 ms (None: not measured yet).
    response_ms: int | None
    drops_24h: int
    heos: bool
    http: bool
    setup_port: int | None
    generation: str | None


def health(device: DenonAvrDevice) -> Health:
    seconds = device.telnet_response_time
    since = dt_util.utcnow() - DROPS_WINDOW
    found = generation_of(device.discovery.device)
    return Health(
        telnet=bool(device.telnet_connected),
        response_ms=None if seconds is None else int(round(seconds * 100)) * 10,
        drops_24h=sum(1 for drop in device.link_drops if drop >= since),
        heos=bool(device.heos_connected),
        http=bool(device.http_reachable),
        setup_port=device.setup_port,
        generation=found.years if found is not None else None,
    )
