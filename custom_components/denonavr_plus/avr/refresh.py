"""The refresh part of DenonAvrDevice: what comes in, and when to ask again.

Every telnet line goes through _handle_line into the state. Some state the
receiver does not push on every change (the audio format after a mode
change, the channel layout after a source change, the signal dependent
sound mode lists), so a line that may have changed it schedules a debounced
re-query (the profile's refresh groups). A (re)connection asks everything
again (the resync); a burst of lines ends in one update notification.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine
from datetime import UTC, datetime
from typing import Any
from .models import (
    NowPlaying,
)
from .parser import (
    APP_CONTROL_QUERIES,
)
from . import (
    connections,
    signal_info,
)
from .device_base import DeviceBase
from .playing_channels import INPUT_COMMAND
from .transport import async_ask_twice

_LOGGER = logging.getLogger(__name__)

#: The profile variant of receivers on port 80 (AVR-X2000 and its time).
#: Within this many seconds of our own OPSMLALL query its END is its answer:
#: an AVR-X2600H sends a line every 74 ms, 26 lines and more.
SOUND_MODES_ANSWER = 6.0
#: Telnet lines after which the live signal information may have changed:
#: input, power, the input signal, the decoder, and the video resolution and
#: HDR the receiver sends by itself (the rest of the video fields follow them).
SIGNAL_TRIGGERS = ("SI", "PW", "ZM", "SSINFAI", "SYSDA", "SV", "SYSDV", "SSINFSIGHDR")
#: How long after such a line the signal information is read (the receiver
#: settles on a new signal first).
SIGNAL_SETTLE = 3.0
#: Seconds an answer of the setup interface may take that someone waits for
#: ("Why no sound?", the diagnostics).
SETUP_ANSWER_TIMEOUT = 3.0
#: The line that ends a push of the new video signal (after SYSDVIN).
_HDR_LINE = "SSINFSIGHDR"
#: The signal fields the receiver also sends by itself over telnet.
_PUSHED_SIGNAL = (
    "video_input_resolution",
    "video_output_resolution",
    "video_input_hdr",
    "video_output_hdr",
)
# Debounce window for collapsing a burst of telnet lines into one notification.
_UPDATE_DEBOUNCE = 0.1


class RefreshMixin(DeviceBase):
    """Incoming lines, the resync and the re-queries they start."""

    @property
    def signal_supported(self) -> bool:
        """Whether the receiver reports live video and channel information."""

        return self._signal_supported is True

    @property
    def channels_supported(self) -> bool | None:
        """Whether the receiver tells which channels play; None while not known.

        Over the setup interface or AppCommand0300.xml (playing_channels.py).
        """

        return self._channels.supported

    @property
    def signal_current(self) -> bool:
        """Whether the signal is that of the input played now.

        After a change of input the values are those of the input before, until
        the receiver pushes its HDR line or the setup interface was read again.
        A receiver without that interface only pushes, so nothing is awaited.
        Without telnet nothing is pushed, and the signal is not read either.
        """

        return self._signal_due is None and self._telnet.connected

    def _await_signal(self) -> None:
        """The signal may be another one by now: known again once it is read."""

        # The reading starts about SIGNAL_SETTLE later.
        self._signal_due = asyncio.get_running_loop().time() + 0.9 * SIGNAL_SETTLE
        self._schedule_signal_refresh()

    def _signal_told(self) -> None:
        """The receiver told the signal of the input played now."""

        if self._signal_due is not None:
            self._signal_due = None
            self._schedule_update()

    async def async_refresh_signal(self) -> None:
        """Read the live video and channel information again. Never raises.

        Asked at setup, after a change of input, signal or power (a little
        later, once the receiver has settled) and with every poll. A receiver
        that does not answer at setup is not asked again.
        """

        if self._signal_supported is False:
            await self._async_refresh_channels_alone()
            return
        asked_at = asyncio.get_running_loop().time()
        try:
            # Someone waits for the one after a change of input (signal_current).
            ask = self._webconfig.async_get if self._signal_due is None else self._async_get_twice
            video = signal_info.parse_video(await ask("info", signal_info.VIDEO_TYPE))
            if video is None:
                if self._signal_supported is None:
                    self._signal_supported = False
                    await self._async_refresh_channels_alone()
                return
            self._signal_supported = True
            # Without a picture, a refusal may only mean that nothing plays.
            audio = await self._async_read_channels(
                setup_interface=True, counts=video["video_input_resolution"] is not None
            )
        except Exception as err:  # noqa: BLE001 - auxiliary, like the other setup reads
            _LOGGER.debug("Signal information of %s not read: %s", self._host, err)
            return
        self._take_signal({**video, **(audio or dict.fromkeys(signal_info.AUDIO_FIELDS))})
        if self._signal_due is not None and asked_at >= self._signal_due:
            self._signal_told()

    async def _async_refresh_channels_alone(self) -> None:
        """The channels of a receiver without a setup interface. Never raises.

        Asked only where its Deviceinfo.xml names the command (from 2014 on),
        and no more once it has refused it a few times.
        """

        if self._channels.supported is False or not self._discovery.supports(INPUT_COMMAND):
            return
        try:
            audio = await self._async_read_channels(
                setup_interface=False, counts=self._http_reachable
            )
        except Exception as err:  # noqa: BLE001 - auxiliary, like the other setup reads
            _LOGGER.debug("Channels of %s not read: %s", self._host, err)
            return
        if self._channels.supported:
            # The picture's fields come over telnet and stay.
            self._take_signal(
                {**self._state.signal, **(audio or dict.fromkeys(signal_info.AUDIO_FIELDS))}
            )

    async def _async_read_channels(
        self, *, setup_interface: bool, counts: bool
    ) -> dict[str, str | None] | None:
        """One reading of the channels; what it says about the receiver is kept."""

        known = self._channels.supported
        audio = await self._channels.async_read(setup_interface=setup_interface, counts=counts)
        self._state.channels_over_command = self._channels.over_command
        if self._channels.supported is not known:
            # So the next start knows (the snapshot is saved with an update).
            self._schedule_update()
        return audio

    def _take_signal(self, values: dict[str, str | None]) -> None:
        if values != self._state.signal:
            self._state.signal = values
            self._schedule_update()

    async def _async_get_twice(self, section: str, type_id: int) -> str | None:
        return await async_ask_twice(self._webconfig, section, type_id)

    async def async_network_access(self) -> dict[str, bool | None]:
        """Whether the receiver reaches its router and the internet, as it checks.

        Asked when someone asks why there is no sound on a network source;
        all None where the receiver has no setup interface or does not answer.
        """

        return signal_info.parse_network_access(
            await self._async_ask_setup(signal_info.NETWORK_SECTION, signal_info.NETWORK_TYPE)
        )

    async def async_input_sockets(self) -> list[connections.InputSockets] | None:
        """The sockets of each input, asked now; None where the receiver does not tell."""

        return connections.parse_input_sockets(
            await self._async_ask_setup(connections.INPUTS_SECTION, connections.INPUTS_TYPE)
        )

    async def async_hdmi_monitors(self) -> list[connections.HdmiMonitor] | None:
        """What the TV on each HDMI output takes, asked now; None where not told."""

        return connections.parse_hdmi_monitors(
            await self._async_ask_setup(
                connections.INFORMATION_SECTION, connections.INFORMATION_TYPE
            )
        )

    async def async_hdmi_limits(self) -> dict[str, bool | None] | None:
        """What the receiver limits on HDMI, asked now; None where not told."""

        return connections.parse_hdmi_limits(
            await self._async_ask_setup(
                connections.INFORMATION_SECTION, connections.INFORMATION_TYPE
            )
        )

    async def _async_ask_setup(self, section: str, type_id: int) -> str | None:
        """One answer of the setup interface that someone waits for. Never raises.

        None without an answer within SETUP_ANSWER_TIMEOUT.
        """

        try:
            async with asyncio.timeout(SETUP_ANSWER_TIMEOUT):
                return await async_ask_twice(self._webconfig, section, type_id)
        except Exception as err:  # noqa: BLE001 - auxiliary, like the other setup reads
            _LOGGER.debug("%s type %s of %s not read: %s", section, type_id, self._host, err)
            return None

    def _schedule_signal_refresh(self) -> None:
        """Read the signal information shortly after a change that may alter it."""

        if not (self._signal_supported or self._channels.supported):
            return
        if self._signal_handle is not None:
            self._signal_handle.cancel()
        loop = asyncio.get_running_loop()
        self._signal_handle = loop.call_later(
            SIGNAL_SETTLE, lambda: self._create_task(self.async_refresh_signal())
        )

    async def async_refresh_setup(self) -> None:
        """Read the settings kept on the setup interface again.

        The graphic EQ bands, the video setup and the speaker setup (amp
        assign) have no telnet push. They are read when the telnet link comes
        up, after each own write, and when the caller asks (every so many
        minutes, a connection option). Each read is non-disruptive and a no-op
        when the receiver does not offer it; a failed read leaves the values.
        """

        await self._graphic_eq.refresh()
        await self._video_config.refresh()
        await self._speaker_config.refresh()
        await self._source_level.refresh()
        await self._access.refresh()

    def _handle_line(self, line: str) -> None:
        """Feed a received telnet line to the parser and notify on change."""

        for listener in tuple(self._reply_listeners):
            listener(line)
        before = self._signal_context()
        input_before = self._state.zone(self._main_zone_id()).source
        watched = self._watched_values()
        # The first report of a trigger after connecting answers the resync,
        # which asked for everything already.
        first = self._first_report(line)
        # The receiver repeats signal lines (an AVR-X2600H after every OPSML
        # query); only a change is worth reading again, or the re-query that
        # brings the repeat starts the next one.
        changed = False
        if self._parser.feed(line, self._state):
            self._schedule_update()
            changed = self._signal_context() != before and not first
            if changed and line.startswith(SIGNAL_TRIGGERS):
                self._schedule_signal_refresh()
            if self._state.zone(self._main_zone_id()).source != input_before:
                self._input_changed(known=input_before is not None)
        if line.startswith(_HDR_LINE):
            self._signal_told()
        # The receiver pushes OPSMLALL (all groups) when the sound mode context
        # changes, e.g. after a genre group switch, but never pushes OPSML (the
        # current group's selectable modes). When an OPSMLALL push completes,
        # re-query OPSML so the per group Sound Mode list follows the change.
        # The end of the answer to our own OPSMLALL query needs none: whoever
        # asked for it (the resync, a refresh group) asks for OPSML as well.
        if line.startswith("OPSMLALL"):
            remainder = line[len("OPSMLALL") :].strip()
            if remainder.startswith(self._profile.list_terminator) and not self._own_answer_ends():
                self._create_task(self._query_current_sound_modes())
        self._refresh_on_change(watched)
        self._refresh_on_new_line(line)
        # Data driven refresh: any group whose trigger prefix this line matches
        # gets a coalesced re-query. This keeps state the receiver does not
        # re-push on every change in sync - the signal dependent sound mode
        # lists on an audio format change, and the audio information and
        # channel/speaker layout on a sound mode (MS) or source (SI) change.
        if not changed:
            return
        for group_id, group in self._refresh_groups.items():
            on = group.get("on")
            if group.get("only_current_list") and not self._only_current_list():
                continue
            if on and line.startswith(tuple(on)):
                self._schedule_refresh(group_id)

    def _input_changed(self, *, known: bool) -> None:
        """Read the settings kept per input again once the receiver has settled.

        `known`: an input was known before, so the signal is still that one's.
        """

        if known and self._signal_supported:
            self._await_signal()
        self._played_input.changed(SIGNAL_SETTLE)
        if self._source_level.supported:
            self._create_task(self._source_level.async_input_changed(SIGNAL_SETTLE))
        if self._video_config.per_input():
            self._create_task(self._video_config.async_input_changed(SIGNAL_SETTLE))

    def _only_current_list(self) -> bool:
        """Whether the receiver lists the current sound modes (OPSML) but never all of them.

        An AVR-X4100W does, and pushes neither list, so only its mode report
        tells that the list may have changed. The others push OPSMLALL.
        """

        discovery = self._discovery
        return bool(discovery.current_sound_modes) and not discovery.all_sound_modes

    def _watched_values(self) -> dict[str, Any]:
        """The values whose change re-reads a refresh group (its `on_change`)."""

        values = self._state.values
        return {
            group_id: values.get(group["on_change"])
            for group_id, group in self._refresh_groups.items()
            if group.get("on_change")
        }

    def _refresh_on_change(self, before: dict[str, Any]) -> None:
        """Re-read the groups whose watched value this line changed.

        A first report (None before) answers the resync, which asked for
        everything already.
        """

        for group_id, value in self._watched_values().items():
            old = before.get(group_id)
            if old is None or value == old:
                continue
            self._schedule_refresh(group_id)
            if self._refresh_groups[group_id].get("setup_interface"):
                self._create_task(self._refresh_setup_quietly())

    def _refresh_on_new_line(self, line: str) -> None:
        """Re-read the groups whose `on_new_line` line differs from the last one.

        For lines the state keeps nothing of: an AVR-X2600H reports a new
        channel layout only with OPINFINS (the profile's audio_info group).
        The first after connecting answers nothing and changes nothing.
        """

        for group_id, group in self._refresh_groups.items():
            for prefix in group.get("on_new_line", ()):
                if not line.startswith(prefix):
                    continue
                last = self._last_lines.get(prefix)
                self._last_lines[prefix] = line
                if last is not None and last != line:
                    self._schedule_refresh(group_id)
                    self._schedule_signal_refresh()

    def _first_report(self, line: str) -> bool:
        """Whether the line is the first report of its trigger since connecting."""

        prefixes = {prefix for prefix in SIGNAL_TRIGGERS if line.startswith(prefix)}
        for group in self._refresh_groups.values():
            prefixes.update(prefix for prefix in group.get("on", ()) if line.startswith(prefix))
        if not prefixes or prefixes <= self._seen_triggers:
            return False
        self._seen_triggers |= prefixes
        return True

    def _note_sent(self, command: str) -> None:
        """Remember when the full sound mode list was asked for."""

        if command == self._profile.introspection_query("sound_mode_list"):
            if not self._asked_recently():
                self._sound_modes_pending = 0
            self._sound_modes_asked_at = asyncio.get_running_loop().time()
            self._sound_modes_pending += 1

    def _own_answer_ends(self) -> bool:
        """Whether an OPSMLALL END closes the answer to one of our own queries.

        Each own query takes one END, within SOUND_MODES_ANSWER of the last
        one; any other END is a push (a genre switch, say).
        """

        if self._sound_modes_pending and self._asked_recently():
            self._sound_modes_pending -= 1
            return True
        self._sound_modes_pending = 0
        return False

    def _asked_recently(self) -> bool:
        """Whether an OPSMLALL list now ending is the answer to our own query."""

        asked = self._sound_modes_asked_at
        return asked is not None and asyncio.get_running_loop().time() - asked < SOUND_MODES_ANSWER

    def _signal_context(self) -> tuple[Any, ...]:
        """What the signal and the sound mode lists depend on, to spot a change."""

        state = self._state
        return (
            state.system_power,
            tuple((zone_id, zone.power, zone.source) for zone_id, zone in state.zones.items()),
            state.values.get("sound_mode"),
            state.values.get("video_select"),
            tuple(sorted(state.readonly.items())),
            tuple(state.signal.get(key) for key in _PUSHED_SIGNAL),
        )

    def _handle_now_playing(self, snapshot: dict[str, Any]) -> None:
        """Apply a HEOS now-playing snapshot and notify listeners."""

        self._state.now_playing = NowPlaying(**snapshot)
        self._schedule_update()

    def _handle_availability(self, available: bool) -> None:
        """React to the telnet link going up or down."""

        if self._available and not available and not self._stopping:
            self._link_drops.append(datetime.now(UTC))
        self._available = available
        if available:
            # Telnet reports everything again.
            self._http_values.clear()
            if self._connected_before:
                if self._signal_supported:
                    self._await_signal()
                # A firmware update restarts the receiver: the link comes
                # back with a new version.
                self._create_task(self._refresh_versions_quietly())
            self._connected_before = True
        self._schedule_update()

    async def _resynchronise(self) -> None:
        """Query the full state after connecting so nothing is stale."""

        self._seen_triggers.clear()
        self._last_lines.clear()
        for command in self._resync_queries():
            self._note_sent(command)
            await self._telnet.async_send(command)
        # The setup settings may have changed while the link was down.
        self._create_task(self._refresh_setup_quietly())

    async def _refresh_setup_quietly(self) -> None:
        """async_refresh_setup as a background task: report, never raise."""

        try:
            await self.async_refresh_setup()
        except Exception as err:  # noqa: BLE001 - a background task must not raise
            _LOGGER.debug("Reading the setup settings of %s failed: %s", self._host, err)

    def _resync_queries(self) -> list[str]:
        """Build the list of query commands used to resynchronise state."""

        queries: list[str] = []

        def add(query: str | None) -> None:
            if query and query not in queries:
                queries.append(query)

        # Introspection first so the source and channel lists (which entities
        # are built from) arrive as early as possible after connecting.
        for introspection in self._profile.introspection.values():
            add(introspection.get("query"))
        if not self._discovery.quick_select_names:
            # A receiver that names its quick selects only in blocks.
            for query in self._profile.introspection.get("quick_select_blocks", {}).get("queries", ()):
                add(query)
        # Core controls (main zone) are always present.
        for spec in self._profile.controls_by_scope("core"):
            add(spec.query)
        # Additional zones use the 'Z<index>' query, one per discovered zone.
        prefix = self._profile.zones.get("additional_prefix", "Z")
        for zone in self._discovery.zones:
            if not zone.is_main:
                add(f"{prefix}{zone.index}?")
                # Z2? reports power, source and volume, not the mute state.
                add(f"{prefix}{zone.index}MU?")
        # Read only audio information.
        for readonly in self._profile.readonly.values():
            add(readonly.get("query"))
        # Which audio menu items are grayed now, and the HDMI setup as stored
        # (receivers with the setup interface; others do not answer).
        for status in ("audio_menu_status", "hdmi_setup"):
            add(self._profile.grammar.get(status, {}).get("query"))
        # Feature controls, only those the receiver advertises. Some controls
        # have several queries (a list query and a read query, e.g. channel
        # calibration via SSLEV plus live trims via CV); send all of them.
        for control in self._profile.feature_controls():
            if control.feature and (
                self._discovery.supports(control.feature)
                or control.id in self._discovery.answered
            ):
                add(control.query)
                add(control.list_query)
                add(control.read_query)
                for _prefix, query in control.variants:
                    add(query)
        # Controls without a Deviceinfo name that answered at setup.
        for answered in self._profile.controls_by_scope("answered"):
            if answered.id in self._discovery.answered:
                add(answered.query)
        # Whether the receiver allows control by apps (diagnostics, a repair).
        for query in APP_CONTROL_QUERIES:
            add(query)
        return queries

    def _schedule_update(self) -> None:
        """Debounce state notifications so a burst becomes a single update."""

        if self._update_callback is None or self._stopping:
            return
        loop = asyncio.get_running_loop()
        if self._update_handle is not None:
            self._update_handle.cancel()
        self._update_handle = loop.call_later(_UPDATE_DEBOUNCE, self._fire_update)

    def _fire_update(self) -> None:
        self._update_handle = None
        if self._update_callback is not None:
            self._update_callback()

    def _current_sound_modes_query(self) -> str | None:
        """The OPSML query token from the profile, or None if unavailable."""

        return self._profile.introspection_query("current_sound_modes")

    async def _query_current_sound_modes(self) -> None:
        """Send a single OPSML query to refresh the current-context mode list."""

        query = self._current_sound_modes_query()
        if query:
            await self._send(query)

    def _schedule_refresh(self, group_id: str) -> None:
        """Coalesce a refresh group's re-query into one delayed send.

        The receiver emits a burst of events for a single change (several signal
        events for one format change; several MS/SI lines for one mode/source
        switch); a short debounce collapses them into one re-query and lets the
        receiver settle on the new state before querying. A group is scheduled
        at most once until its re-query fires.
        """

        if group_id in self._refresh_scheduled:
            return
        group = self._refresh_groups.get(group_id)
        if not group:
            return
        self._refresh_scheduled.add(group_id)
        queries = list(group.get("queries", []))
        debounce = float(group.get("debounce", 1.0))

        async def _refresh() -> None:
            try:
                await asyncio.sleep(debounce)
                for query in queries:
                    await self._send(query)
            except asyncio.CancelledError:
                pass
            finally:
                self._refresh_scheduled.discard(group_id)

        self._create_task(_refresh())

    async def _refresh_current_sound_modes(self) -> None:
        """Re-query the current-context mode list after a mode/group change.

        The receiver pushes OPSMLALL (not OPSML) on a change, so the OPSML list
        must be pulled. A query sent immediately can race the receiver still
        switching; the OPSMLALL push handler (see _handle_line) re-queries once
        the switch settles, and a delayed query here is a further safety net.
        Both are best effort.
        """

        query = self._current_sound_modes_query()
        if not query:
            return
        await self._send(query)
        self._schedule_delayed_query(query, 0.8)

    def _create_task(self, coro: Coroutine[Any, Any, Any]) -> None:
        """Schedule a fire and forget coroutine, keeping a strong reference.

        asyncio holds only a weak reference to bare tasks, so a task started
        without keeping its reference can be garbage collected before it runs.
        Tracking it here (and discarding on completion) keeps it alive and lets
        async_stop cancel anything still pending.
        """

        task = asyncio.ensure_future(coro)
        self._pending_tasks.add(task)
        task.add_done_callback(self._pending_tasks.discard)

    def _schedule_delayed_query(self, query: str, delay: float) -> None:
        """Fire and forget a telnet query after a short delay."""

        async def _later() -> None:
            try:
                await asyncio.sleep(delay)
                await self._send(query)
            except asyncio.CancelledError:
                pass

        self._create_task(_later())
