"""Waiting for the receiver to report something (a zone on, a new source).

The receiver confirms a command by pushing the new state over telnet; code
that must wait for that (a zone turned on before a setting, the tuner as the
source before a preset) waits here, in one place, instead of each with its
own loop.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable

#: How often the condition is looked at while waiting (seconds).
POLL = 0.1


async def async_wait_for(
    condition: Callable[[], bool], timeout: float, interval: float = POLL
) -> bool:
    """Wait until `condition()` holds; False if `timeout` seconds pass first."""

    try:
        async with asyncio.timeout(timeout):
            while not condition():
                await asyncio.sleep(interval)
    except TimeoutError:
        return False
    return True
