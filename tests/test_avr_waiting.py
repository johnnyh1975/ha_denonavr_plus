"""Tests for avr/waiting.py."""

from __future__ import annotations

import asyncio

from custom_components.denonavr_plus.avr.waiting import async_wait_for


async def test_a_condition_that_holds_returns_at_once() -> None:
    assert await async_wait_for(lambda: True, 0) is True


async def test_waits_until_the_condition_holds() -> None:
    """The receiver reports the zone on a moment after the command."""
    state = {"power": False}

    async def report() -> None:
        await asyncio.sleep(0.05)
        state["power"] = True

    task = asyncio.create_task(report())
    assert await async_wait_for(lambda: state["power"], 1.0, 0.01) is True
    await task


async def test_gives_up_after_the_timeout() -> None:
    loop = asyncio.get_running_loop()
    start = loop.time()
    assert await async_wait_for(lambda: False, 0.05, 0.01) is False
    assert loop.time() - start < 0.5
