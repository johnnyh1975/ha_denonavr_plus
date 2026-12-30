"""The receiver's settings as plain data: read, compare, and written back.

What belongs to a backup: the sound settings, the speaker setup, the graphic
EQ, and the names of inputs and quick selects. Not in it: what the receiver
is doing (power, volume, input, sound mode, timers), the video and HDMI
setup, and the zones.

Not everything can be written back, and compare() says so for each
difference (REASONS). No command is known for the names and the calibrated
levels (SSLEV). The speaker layout and Amp Assign are not written on purpose:
the receiver resets other settings with them, and they decide which terminals
carry sound. The content of a quick select cannot even be read.

Some receivers keep tone, Audyssey and surround settings per input, and which
ones is not documented. So they are written only on the input they were read
on, or they would end up in another input's settings.

No Home Assistant here; a backup is kept by the caller.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from . import command_test
from .errors import CommandNotSent, SettingNotTaken, SetupWriteError

if TYPE_CHECKING:
    from .device import DenonAvrDevice
    from .profile import ControlSpec

SOUND = "sound"
SPEAKERS = "speakers"
EQ = "eq"
NAMES = "names"
#: The parts of a backup, in the order they are shown.
AREAS = (SOUND, SPEAKERS, EQ, NAMES)

#: Why a difference is not written.
BY_HAND = "by_hand"
OTHER_PRESET = "other_preset"
OTHER_INPUT = "other_input"
NOT_NOW = "not_now"
REASONS = (OTHER_INPUT, OTHER_PRESET, NOT_NOW, BY_HAND)

#: Control groups that belong to a backup, and their part of it.
_AREA_OF_GROUP = {
    "tone": SOUND,
    "audio": SOUND,
    "audyssey": SOUND,
    "surround": SOUND,
    "volume": SOUND,
    "speaker": SPEAKERS,
}
#: Of these groups, what the receiver is doing and not how it is set.
_NOT_A_SETTING = frozenset(
    {
        "main_volume",
        "main_mute",
        "sound_mode",
        "all_zone_stereo",
        "speaker_preset",
        "channel_level",
    }
)
#: The value kinds that can be written back; a token only where one is known.
_KINDS = command_test.KINDS - {"minutes"}
_TOKENS = frozenset({"power_on_volume"})
#: Settings some receivers keep per input.
_PER_INPUT_GROUPS = frozenset({"tone", "audio", "audyssey", "surround"})
_PER_INPUT = frozenset(
    {
        "subwoofer_switch",
        "subwoofer_level_adjust",
        "subwoofer_level",
        "subwoofer_2_level",
        "subwoofer_3_level",
        "subwoofer_4_level",
    }
)
#: Kinds of keys without a write (see the module's text).
_NO_WRITE = frozenset(
    {
        "level",
        "layout",
        "amp_assign",
        "eq_mode",
        "input",
        "input_hidden",
        "quick_select",
    }
)
#: A change of these makes the receiver reload its sound path.
_HEAVY = frozenset({"multeq", "dynamic_eq", "graphic_eq", "dirac_filter"})
#: How long to wait until every question is sent, and then for the answers.
SEND_WAIT = 30.0
READ_BACK_WAIT = 3.0

_GRAPHIC_EQ = "graphic_eq"
#: The measured level that follows a control: a Marantz AV 20 answers PSSWL 49
#: with SSLEVSW 49 too. Both changing alike is one change, not two.
_FOLLOWS = {
    "level:SW": "control:subwoofer_level",
    "level:SW2": "control:subwoofer_2_level",
    "level:SW3": "control:subwoofer_3_level",
    "level:SW4": "control:subwoofer_4_level",
}


@dataclass(frozen=True, slots=True)
class Difference:
    """A setting that is not as in the backup.

    `key` is "<kind>:<item>": "control:bass", "size:FRO", "crossover:FRO",
    "distance:FL", "trim:FL", "eq:<speaker selection>:<channel>" ... `reason`
    says why it is not written, None when it is.
    """

    key: str
    area: str
    old: Any
    new: Any
    reason: str | None = None


def _split(key: str) -> tuple[str, str]:
    kind, _, item = key.partition(":")
    return kind, item


def _controls(device: DenonAvrDevice) -> list[ControlSpec]:
    return [
        spec
        for spec in device.profile.controls.values()
        if spec.group in _AREA_OF_GROUP
        and spec.id not in _NOT_A_SETTING
        and (spec.kind in _KINDS or spec.id in _TOKENS)
        and device.discovery.has_control(spec.scope, spec.feature, spec.id)
    ]


def area(device: DenonAvrDevice, key: str) -> str:
    """The part of a backup a key belongs to."""

    kind, item = _split(key)
    if kind in ("input", "input_hidden", "quick_select"):
        return NAMES
    if kind in ("eq", "eq_mode") or key == f"control:{_GRAPHIC_EQ}":
        return EQ
    if kind == "control":
        spec = device.profile.control(item)
        return _AREA_OF_GROUP.get((spec.group if spec else None) or "", SOUND)
    return SPEAKERS


def _per_input(device: DenonAvrDevice, key: str) -> bool:
    kind, item = _split(key)
    if kind == "trim":
        return True
    if kind != "control" or item == _GRAPHIC_EQ:
        return False
    spec = device.profile.control(item)
    return item in _PER_INPUT or (spec is not None and spec.group in _PER_INPUT_GROUPS)


# Reading -----------------------------------------------------------------


def _place(device: DenonAvrDevice) -> tuple[Any, Any]:
    """Where a write lands: in the settings of this input and this speaker preset."""

    return device.state.zone("main").source, device.state.values.get("speaker_preset")


def context(device: DenonAvrDevice) -> dict[str, Any]:
    """What the settings belong to: the input, the speaker preset, the unit of the moment."""

    return {
        **dict(zip(("input", "speaker_preset"), _place(device), strict=True)),
        "distance_unit": device.state.distance_unit,
    }


def _reported(device: DenonAvrDevice) -> dict[str, Any]:
    """Every setting the receiver has reported, without the graphic EQ's curves."""

    state, discovery = device.state, device.discovery
    found: dict[str, Any] = {
        f"control:{spec.id}": state.values.get(spec.id) for spec in _controls(device)
    }
    found |= {f"size:{group}": token for group, token in state.speaker_sizes.items()}
    absent = set(device.profile.speakers.get("absent_tokens", ()))
    found |= {
        f"crossover:{group}": hertz
        for group, hertz in state.crossovers.items()
        # A group without speakers has a crossover too; it sets nothing.
        if state.speaker_sizes.get(group) not in absent
    }
    found["crossover_mode:"] = state.values.get("crossover_speaker_selection")
    found["crossover_all:"] = state.values.get("crossover_all")
    if state.distance_unit != "delay":
        found |= {
            f"distance:{code}": value for code, value in state.channel_distances.items()
        }
    found |= {f"trim:{code}": value for code, value in state.channel_trims.items()}
    found |= {f"level:{code}": value for code, value in state.channel_levels.items()}
    found = {
        key: value
        for key, value in found.items()
        if _split(key)[0] not in ("distance", "trim", "level")
        or discovery.is_set_up(_split(key)[1])
    }
    found["layout:"] = device.speaker_layout.current
    found["amp_assign:"] = device.speaker_config.value("amp_assign")
    if device.graphic_eq.supported:
        found["eq_mode:"] = device.graphic_eq.state.speaker_selection
    for source in discovery.sources:
        found[f"input:{source.code}"] = source.name
        found[f"input_hidden:{source.code}"] = not source.visible
    found |= {
        f"quick_select:{number}": name
        for number, name in discovery.quick_select_names.items()
    }
    return {key: value for key, value in found.items() if value is not None}


def _queries(device: DenonAvrDevice, keys: Iterable[str]) -> list[str]:
    """The questions whose answers hold these settings."""

    introspection = device.profile.introspection_query
    trims = device.profile.control("channel_level")
    of_kind = {
        "size": introspection("speaker_config"),
        "distance": introspection("channel_distances"),
        "level": introspection("channel_levels"),
        "trim": trims.read_query if trims else None,
        **dict.fromkeys(
            ("crossover", "crossover_all", "crossover_mode"), introspection("crossover")
        ),
        "input": introspection("source_names"),
        "input_hidden": introspection("source_visibility"),
        "quick_select": introspection("quick_select_names"),
    }
    queries = []
    for key in keys:
        kind, item = _split(key)
        spec = device.profile.control(item) if kind == "control" else None
        queries.append(device.read_query(spec) if spec else of_kind.get(kind))
    return [query for query in dict.fromkeys(queries) if query]


async def _ask(device: DenonAvrDevice, keys: Iterable[str]) -> None:
    """Have the receiver report these settings again, and wait for it.

    Raises CommandNotSent when it does not answer: what it said before may be
    out of date.
    """

    for query in _queries(device, keys):
        await device.async_send_command(query)
    # The power query last: the receiver always answers it, and in order, so
    # the others are through by then. Only once they are sent, because a power
    # query that waits already would be answered before them.
    sent = await device.async_all_sent(SEND_WAIT)
    if not sent or not await device.async_collect(
        lambda line: line.startswith("PW"),
        lambda: device.async_send_command("PW?"),
        READ_BACK_WAIT,
    ):
        raise CommandNotSent("no_answer")


async def async_read(
    device: DenonAvrDevice, on_progress: Callable[[float], None] | None = None
) -> dict[str, Any]:
    """Every setting of a backup as the receiver has it now, as plain data.

    Asked again before: no document says that a change made in the receiver's
    own menu is always reported. Raises CommandNotSent when it does not answer.
    """

    await _ask(device, _reported(device))
    await device.async_refresh_setup()
    return _reported(device) | await _curves(device, on_progress)


async def _curves(
    device: DenonAvrDevice, on_progress: Callable[[float], None] | None = None
) -> dict[str, Any]:
    """The graphic EQ's curves; the receiver keeps a set per speaker selection."""

    mode = device.graphic_eq.state.speaker_selection
    curves = await device.graphic_eq.async_read_curves(on_progress)
    return {f"eq:{mode}:{channel}": bands for channel, bands in curves.items()}


# Comparing ---------------------------------------------------------------


def _writable(device: DenonAvrDevice, key: str, old: Any, new: Any) -> bool:
    """Whether a command is known for this change."""

    kind, item = _split(key)
    if kind in _NO_WRITE:
        return False
    if kind == "size":
        # Large and Small, and the number of subwoofers. Whether a speaker is
        # there at all is not a size.
        speakers = device.profile.speakers
        families = [speakers.get("sizes", {}).get("options", {})]
        if item == "SWF":
            families = [speakers.get(name, {}) for name in ("subwoofer_count", "subwoofer_presence")]
        return any(old in tokens and new in tokens for tokens in families)
    if kind == "control":
        spec = device.profile.control(item)
        return spec is not None and new not in spec.reported_only
    return True


def _takes(key: str, values: dict[str, Any]) -> bool:
    """Whether the settings a change depends on let the receiver take it."""

    kind, item = _split(key)
    if kind == "crossover":
        return values.get("crossover_speaker_selection") != "ALL"
    if kind == "crossover_all":
        return values.get("crossover_speaker_selection") in (None, "ALL")
    if kind == "eq":
        return (
            command_test.takes(_GRAPHIC_EQ, values)
            and values.get(_GRAPHIC_EQ) is not False
        )
    return kind != "control" or command_test.takes(item, values)


def _with(values: dict[str, Any], change: Difference) -> dict[str, Any]:
    """The control values after a change."""

    kind, item = _split(change.key)
    if kind == "crossover_mode":
        return {**values, "crossover_speaker_selection": change.new}
    return {**values, item: change.new} if kind == "control" else values


def compare(
    device: DenonAvrDevice, saved: dict[str, Any], now: dict[str, Any]
) -> list[Difference]:
    """What differs from a backup, each with whether it can be written now.

    `saved` holds "context" and "values", as context() and async_read() gave
    them. A setting the receiver does not report now is never written: there
    would be no way back.
    """

    before, here = saved.get("context", {}), context(device)
    preset = before.get("speaker_preset")
    other_preset = preset is not None and preset != here["speaker_preset"]
    other_input = before.get("input") != here["input"]

    def reason(key: str, old: Any, new: Any) -> str | None:
        kind, item = _split(key)
        part = area(device, key)
        if old is not None and not _writable(device, key, old, new):
            return OTHER_PRESET if other_preset and part != NAMES else BY_HAND
        if other_preset and part != NAMES:
            return OTHER_PRESET
        if other_input and _per_input(device, key):
            return OTHER_INPUT
        if old is None:
            return NOT_NOW
        if kind == "distance" and before.get("distance_unit") != here["distance_unit"]:
            return NOT_NOW
        if kind == "control" and not device.writability(item).settable:
            return NOT_NOW
        return None

    values = saved.get("values", {})
    # Of the crossovers, only those in use in the backup count: the one for
    # all speakers, or one per group.
    unused = "crossover" if values.get("crossover_mode:") == "ALL" else "crossover_all"
    found = []
    for key, new in values.items():
        old = now.get(key)
        if _split(key)[0] == unused:
            continue
        if old == new or command_test.same(old, new):
            continue
        found.append(
            Difference(key, area(device, key), old, new, reason(key, old, new))
        )
    changed = {item.key: (item.old, item.new) for item in found}
    found = [
        item
        for item in found
        if changed.get(_FOLLOWS.get(item.key, "")) != (item.old, item.new)
    ]
    found.sort(key=lambda item: AREAS.index(item.area))
    return _without_unmet(device, found)


def _without_unmet(device: DenonAvrDevice, found: list[Difference]) -> list[Difference]:
    """Mark what the receiver takes in no order of the changes."""

    _, unmet = _plan([item for item in found if item.reason is None], device.state.values)
    return [replace(item, reason=NOT_NOW) if item in unmet else item for item in found]


# Writing -----------------------------------------------------------------


def _plan(
    changes: list[Difference], values: dict[str, Any]
) -> tuple[list[Difference], list[Difference]]:
    """The changes in an order in which the receiver takes them, and those it takes in none.

    A setting that needs another one goes while that one holds: bass before
    Dynamic EQ is switched on, and after it is switched off.
    """

    left = list(changes)
    order: list[Difference] = []
    while ready := [change for change in left if _takes(change.key, values)]:
        free = [
            change
            for change in ready
            if all(_takes(other.key, _with(values, change)) for other in ready if other is not change)
        ]
        following = (free or ready)[0]
        left.remove(following)
        order.append(following)
        values = _with(values, following)
    return order, left


async def _write_control(device: DenonAvrDevice, control_id: str, value: Any) -> None:
    """Write a control; a level's adjustment, switched on for it, goes off again.

    Whether the adjustment is on is a setting of its own in the backup.
    """

    spec = device.profile.control(control_id)
    adjust = spec.adjust if spec else None
    was_off = adjust is not None and device.state.values.get(adjust) is False
    try:
        await device.async_set_control_confirmed(control_id, value)
    finally:
        if adjust is not None and was_off:
            await device.async_set_control(adjust, False)


async def _write(device: DenonAvrDevice, change: Difference) -> None:
    kind, item = _split(change.key)
    if kind == "control":
        await _write_control(device, item, change.new)
    elif kind == "size":
        await device.async_set_speaker_size(item, str(change.new))
    elif kind == "crossover":
        await device.async_set_crossover(item, int(change.new))
    elif kind == "crossover_all":
        await device.async_set_crossover("ALL", int(change.new))
    elif kind == "crossover_mode":
        await device.async_set_crossover_mode(str(change.new))
    elif kind == "distance":
        await device.async_set_channel_distance(item, float(change.new))
    elif kind == "trim":
        await device.async_set_channel_trim(item, float(change.new))
    elif kind == "eq":
        await device.graphic_eq.async_write_curve(
            int(item.partition(":")[2]), change.new
        )


async def _stays(device: DenonAvrDevice, place: tuple[Any, Any], change: Difference) -> bool:
    """Whether the change still lands where it was compared.

    Another input or speaker preset has settings of its own, and so has
    another speaker selection of the graphic EQ. In standby nothing is taken.
    """

    if change.key.startswith("eq:"):
        await device.graphic_eq.refresh()
        if change.key.split(":")[1] != device.graphic_eq.state.speaker_selection:
            return False
    return (
        device.telnet_connected
        and device.state.zone("main").power is not False
        and _place(device) == place
    )


async def _write_here(device: DenonAvrDevice, place: tuple[Any, Any], change: Difference) -> bool:
    """Write one change; False when it would land somewhere else now."""

    if not await _stays(device, place, change):
        return False
    try:
        await _write(device, change)
    except (SettingNotTaken, SetupWriteError):
        pass  # Found afterwards: the receiver still reports the old value.
    if _split(change.key)[1] in _HEAVY:
        await command_test.async_settled(device)
    return True


def _arrived(change: Difference, now: dict[str, Any]) -> bool:
    value = now.get(change.key)
    return bool(value == change.new) or command_test.same(value, change.new)


async def async_write(
    device: DenonAvrDevice,
    saved: dict[str, Any],
    before: dict[str, Any],
    changes: list[Difference],
    on_progress: Callable[[float], None] | None = None,
) -> list[Difference]:
    """Write changes of the backup `saved`; returns what is not as in it afterwards.

    `before` holds the values just read, the way back: what is not in it is
    not written. A setting the receiver refuses does not stop the others. A
    lost connection, standby, another input or speaker preset does. What did not
    arrive is written once more, each after a pause: a Marantz AV 20 dropped
    PSSWL 48 sent 81 ms after another setting and took it on its own.

    Returned are the changes the receiver does not report, and settings that
    were right and changed along with others.
    """

    place = _place(device)
    writable = {item.key for item in compare(device, saved, before) if item.reason is None}
    order, rest = _plan([item for item in changes if item.key in writable], device.state.values)
    # The rest is tried too: what it needs may be a part the user left out,
    # and the answer afterwards tells.
    todo = order + rest
    now: dict[str, Any] | None = None
    try:
        for index, change in enumerate(todo):
            if not await _write_here(device, place, change):
                break
            if on_progress is not None:
                on_progress((index + 1) / (len(todo) + 1))
        now = await async_read(device)
        if lost := [change for change in todo if not _arrived(change, now)]:
            for change in lost:
                await command_test.async_settled(device)
                if not await _write_here(device, place, change):
                    break
            now = await async_read(device)
    except CommandNotSent:
        pass  # The connection is gone; the values tell how far it came.
    chosen = {item.key for item in changes}
    if now is None:
        now = _reported(device)
    elif _place(device) == place:
        # Everything was read again, so what changed along with it shows.
        found = compare(device, saved, now)
        return [
            item
            for item in found
            if item.key in chosen
            # Not reported any more is not changed.
            or (
                item.old is not None
                and item.key in before
                and not command_test.same(before[item.key], item.old)
            )
        ]
    return [change for change in changes if not _arrived(change, now)]
