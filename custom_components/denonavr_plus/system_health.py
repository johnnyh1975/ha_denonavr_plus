"""System information (Settings → System → Repairs → System information, 137).

How each receiver's connection is doing, for a help request without a
diagnostics file: the model and generation, telnet with its response time,
drops in the last day, HEOS and the setup interface (connection.py). No
address, MAC or serial number.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import system_health
from homeassistant.core import HomeAssistant, callback

from . import connection
from .const import DOMAIN


@callback
def async_register(hass: HomeAssistant, register: system_health.SystemHealthRegistration) -> None:
    register.async_register_info(system_health_info)


def _joined(values: list[str]) -> str:
    return "; ".join(values) if values else "-"


async def system_health_info(hass: HomeAssistant) -> dict[str, Any]:
    """One line per item, the receivers' values joined in order."""

    receivers, telnet, drops, heos, setup = [], [], [], [], []
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        device = entry.runtime_data.device
        found = connection.health(device)
        model = device.discovery.device.model_name or "Denon AVR"
        receivers.append(f"{model} ({found.generation})" if found.generation else model)
        if found.telnet:
            telnet.append(f"up, {found.response_ms} ms" if found.response_ms is not None else "up")
        else:
            telnet.append("down")
        drops.append(str(found.drops_24h))
        heos.append("connected" if found.heos else "not connected")
        setup.append(str(found.setup_port) if found.setup_port else "none")
    return {
        "receivers": _joined(receivers),
        "telnet": _joined(telnet),
        "drops_24h": _joined(drops),
        "heos": _joined(heos),
        "setup_port": _joined(setup),
    }
