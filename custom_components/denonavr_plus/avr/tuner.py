"""The tuner part of DenonAvrDevice: presets, frequency, switching to it.

The receiver takes tuner commands only while the tuner is the source of a
zone that is on; these methods switch to it first where needed.
"""

from __future__ import annotations

import asyncio
import logging

from .device_base import DeviceBase

_LOGGER = logging.getLogger(__name__)

#: How long a preset recall waits for the receiver to switch to the tuner.
TUNER_SWITCH_WAIT = 3.0
#: A zone turned on for the tuner: how long it may take to report on, and
#: the pause before the input and the tuner command.
TUNER_POWER_WAIT = 15.0
TUNER_POWER_SETTLE = 1.0


class TunerMixin(DeviceBase):
    """Tuner presets and frequency."""

    def is_tuner(self, source: str | None) -> bool:
        return source is not None and source in self._profile.netaudio.get("tuner_sources", [])

    @property
    def tuner_preset_codes(self) -> list[str]:
        """The tuner's preset codes: 01-56, or A1-G8 on older receivers."""

        presets = self._profile.netaudio.get("tuner_presets", {})
        count = int(presets.get("count", 0))
        if presets.get("format") == "letter":
            return [f"{chr(ord('A') + index // 8)}{index % 8 + 1}" for index in range(count)]
        return [f"{index + 1:02d}" for index in range(count)]

    @property
    def has_tuner(self) -> bool:
        """A tuner among the receiver's sources, with a known preset numbering."""

        return bool(self.tuner_preset_codes) and any(
            self.is_tuner(source.code) for source in self._discovery.sources
        )

    @property
    def tuner_zone(self) -> str | None:
        """A zone that is on and plays the tuner, or None.

        Tuner commands work only while the tuner is the source of a zone.
        """

        for zone_id, zone in self._state.zones.items():
            if zone.power and self.is_tuner(self.zone_source(zone_id)):
                return zone_id
        return None

    async def async_tune(self, frequency: int) -> None:
        """Tune to a frequency in the protocol's unit (FM: MHz x 100).

        With no zone on the tuner, the main zone is switched to it first: the
        receiver takes tuner commands only while the tuner plays.
        """

        if self.tuner_zone is None:
            await self._async_to_tuner("main")
        await self._send(f"TFAN{frequency:06d}")

    async def async_store_tuner_preset(self, code: str) -> None:
        """Store the station that plays as tuner preset `code`."""

        presets = self._profile.netaudio.get("tuner_presets", {})
        if code not in self.tuner_preset_codes:
            raise ValueError(f"no tuner preset {code!r}")
        await self._send(f"{presets['prefix']}MEM{code}")

    async def async_tuner_preset_step(self, up: bool) -> None:
        """The next or the previous tuner preset."""

        presets = self._profile.netaudio.get("tuner_presets", {})
        command = presets.get("up" if up else "down")
        if command:
            await self._send(command)

    async def async_tuner_preset(self, zone_id: str, code: str) -> None:
        """Recall a tuner preset, switching the zone to the tuner first.

        The receiver takes preset commands only while the tuner is the source.
        """

        presets = self._profile.netaudio.get("tuner_presets", {})
        if not presets or code not in self.tuner_preset_codes:
            raise ValueError(f"no tuner preset {code!r}")
        await self._async_to_tuner(zone_id)
        await self._send(f"{presets['prefix']}{code}")

    async def _async_to_tuner(self, zone_id: str) -> None:
        """Turn the zone on and switch it to the tuner, unless it plays it already."""

        tuners = self._profile.netaudio.get("tuner_sources", [])
        if not tuners:
            raise ValueError("no tuner")
        if self.is_tuner(self.zone_source(zone_id)) and self._state.zone(zone_id).power:
            return
        if not self._state.zone(zone_id).power:
            await self.async_set_power(zone_id, True)
            # A receiver waking up drops what it is sent at once.
            try:
                async with asyncio.timeout(TUNER_POWER_WAIT):
                    while not self._state.zone(zone_id).power:
                        await asyncio.sleep(0.1)
            except TimeoutError:
                _LOGGER.debug("%s did not report the zone on in time", self._host)
            await asyncio.sleep(TUNER_POWER_SETTLE)
        await self.async_select_source(zone_id, tuners[0])
        try:
            async with asyncio.timeout(TUNER_SWITCH_WAIT):
                while not self.is_tuner(self.zone_source(zone_id)):
                    await asyncio.sleep(0.1)
        except TimeoutError:
            _LOGGER.debug("%s did not switch to the tuner in time", self._host)
