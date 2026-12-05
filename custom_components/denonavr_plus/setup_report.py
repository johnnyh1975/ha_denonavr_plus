"""The receiver's speaker and room setup as a report, and what changed (104, 114).

`report()` collects what the receiver says about its setup: speaker sizes,
crossovers, distances and levels per channel, and the Audyssey, tone and
subwoofer settings. The action `denonavr_plus.setup_report` returns it with
a readable text; the diagnostics carry it too.

`SetupWatch` keeps the last report in the entry's store. While Home
Assistant watches (telnet connected), changes are taken in quietly: they
come from you, here or at the receiver. What changed while it did not watch
(Home Assistant off, the receiver restarting after a firmware update or a
reset) is compared once the receiver has answered again, and a repair lists
the differences. Only values known before and after are compared, and only
the setup itself: the speakers and COMPARED_SETTINGS. Tone, Dynamic EQ and
the like change with the input on some receivers, and Home Assistant itself
changes some at a start (quiet mode's speech clarity).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later

from .const import DOMAIN

if TYPE_CHECKING:
    from .avr.device import DenonAvrDevice
    from .coordinator import DenonAvrConfigEntry

_LOGGER = logging.getLogger(__name__)

#: The settings the report lists, where the receiver has them.
SETTINGS = (
    "multeq",
    "dynamic_eq",
    "dynamic_volume",
    "reference_level_offset",
    "dirac_filter",
    "graphic_eq",
    "tone_control",
    "bass",
    "treble",
    "subwoofer_level",
    "lfe",
    "lpf_for_lfe",
    "subwoofer_mode",
    "room_size",
)
#: The settings that belong to the setup, compared after a time not watched.
COMPARED_SETTINGS = ("multeq", "dirac_filter", "subwoofer_mode", "lpf_for_lfe", "room_size")
#: The parts of the report and their headings in the text.
PARTS = {
    "speaker_sizes": "Speakers",
    "crossovers_hz": "Crossovers (Hz)",
    "distances": "Distances",
    "levels_db": "Levels (dB)",
    "settings": "Settings",
}
MARKER = "setup_report"
#: Seconds after the receiver is back before comparing: it answers the resync.
SETTLE = 15.0
#: The most differences a repair lists.
MAX_LISTED = 20


def report(device: DenonAvrDevice) -> dict[str, dict[str, Any]]:
    """The setup as the receiver reports it now; parts it did not report are empty."""

    state = device.state
    names = {channel.code: channel.name for channel in device.discovery.channels}
    configured = device.discovery.configured_channels

    def set_up(values: dict[str, float]) -> dict[str, float]:
        """The channels of speakers set up: the receiver reports every channel it has.

        The AVR-X2000 names the surround distances SLA and SRA (speaker set A).
        """

        return {
            names.get(code, code): value
            for code, value in values.items()
            if not configured or code in configured or (code.endswith("A") and code[:-1] in configured)
        }

    # The calibrated levels (SSLEV); the channel adjust (CV) only where the
    # receiver reports no others.
    levels = state.channel_levels or state.channel_trims
    return {
        "speaker_sizes": dict(sorted(state.speaker_sizes.items())),
        "crossovers_hz": dict(sorted(state.crossovers.items())),
        "distances": set_up(state.channel_distances),
        "levels_db": set_up(levels),
        "settings": {key: state.values[key] for key in SETTINGS if state.values.get(key) is not None},
    }


def text(found: dict[str, dict[str, Any]]) -> str:
    """The report as Markdown, a list per part."""

    lines: list[str] = []
    for part, heading in PARTS.items():
        values = found.get(part) or {}
        if not values:
            continue
        lines.append(f"**{heading}**")
        lines.extend(f"- {key}: {value}" for key, value in values.items())
        lines.append("")
    return "\n".join(lines).strip() or "The receiver has not reported its setup yet."


def differences(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """What changed, as 'part / item: old → new', for values known in both."""

    found: list[str] = []
    for part in PARTS:
        old, new = before.get(part) or {}, after.get(part) or {}
        if not isinstance(old, dict) or not isinstance(new, dict):
            continue
        for key in old.keys() & new.keys():
            if part == "settings" and key not in COMPARED_SETTINGS:
                continue
            if old[key] != new[key]:
                found.append(f"{PARTS[part]} / {key}: {old[key]} → {new[key]}")
    return sorted(found)


def issue_id(entry_id: str) -> str:
    return f"setup_changed_{entry_id}"


class SetupWatch:
    """Keeps the last report and names what changed while no one watched."""

    def __init__(self, hass: HomeAssistant, entry: DenonAvrConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self._connected = False
        # A comparison is due (after a start or a reconnect), and its timer.
        self._compare_due = True
        self._settle: CALLBACK_TYPE | None = None

    @callback
    def async_start(self) -> Callable[[], None]:
        unsub = self._entry.runtime_data.async_add_listener(self._updated)

        def stop() -> None:
            unsub()
            self._cancel()

        return stop

    def _cancel(self) -> None:
        if self._settle is not None:
            self._settle()
            self._settle = None

    @callback
    def _updated(self) -> None:
        coordinator = self._entry.runtime_data
        connected = bool(coordinator.device.telnet_connected) and coordinator.start_settled.is_set()
        if connected and not self._connected:
            # Started, or back after a drop: compare once it has answered.
            self._cancel()
            self._settle = async_call_later(self._hass, SETTLE, self._settled)
        elif not connected and self._connected:
            self._cancel()
            self._compare_due = True
        self._connected = connected
        if connected and not self._compare_due and self._settle is None:
            # Watching: what changes now is taken in quietly.
            self._store(report(coordinator.device))

    @callback
    def _settled(self, _now: Any) -> None:
        self._settle = None
        coordinator = self._entry.runtime_data
        now = report(coordinator.device)
        before = coordinator.markers.get(MARKER)
        if self._compare_due and isinstance(before, dict):
            changed = differences(before, now)
            if changed:
                self._raise(changed)
        self._compare_due = False
        self._store(now)

    def _store(self, now: dict[str, dict[str, Any]]) -> None:
        if any(now.values()):
            self._entry.runtime_data.markers.set(MARKER, now)

    def _raise(self, changed: list[str]) -> None:
        coordinator = self._entry.runtime_data
        listed = changed[:MAX_LISTED]
        if len(changed) > MAX_LISTED:
            listed.append(f"… {len(changed) - MAX_LISTED} more")
        _LOGGER.info("The receiver's setup changed while not watched: %s", "; ".join(listed))
        # A new issue: one ignored before would hide these changes.
        ir.async_delete_issue(self._hass, DOMAIN, issue_id(self._entry.entry_id))
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id(self._entry.entry_id),
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="setup_changed",
            translation_placeholders={
                "model": coordinator.device.discovery.device.model_name or "Denon AVR",
                "changes": "\n".join(f"- {line}" for line in listed),
            },
        )
