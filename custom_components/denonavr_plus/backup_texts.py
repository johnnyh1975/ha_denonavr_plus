"""What a backup would change, told in lines (options_backup.py shows them)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .avr import backup as receiver_backup, graphic_eq
from .avr.backup import Difference
from .avr.codec import POWER_ON_LAST, POWER_ON_MUTE, power_on_raw
from .entity import SUB_DEVICE_NAMES
from .helpers import humanize, option_key
from .options_summary import NONE, decibels
from .setting_texts import SettingTexts

if TYPE_CHECKING:
    from .avr.device import DenonAvrDevice

#: Platforms whose entity gives a control its name.
_PLATFORMS = ("select", "number", "switch")
#: Kinds named by an entity of a speaker group or a channel: its translation
#: key and what the name says in its place.
_OF_GROUP = {"size": "speaker_size", "crossover": "speaker_crossover"}
_OF_CHANNEL = {"trim": "channel_trim", "distance": "channel_distance"}
#: Kinds with one item, named by a select.
_SINGLE = {
    "crossover_mode": "crossover_speaker_selection",
    "crossover_all": "all_crossover",
    "layout": "speaker_layout",
    "amp_assign": "amp_assign",
}


class BackupTexts:
    """Names and values of a backup's settings, for one receiver."""

    def __init__(self, device: DenonAvrDevice, texts: SettingTexts) -> None:
        self._device = device
        self._texts = texts

    def _own(self, key: str) -> str:
        return self._texts.text(f"selector.backup_item.options.{key}", humanize(key))

    def name(self, key: str) -> str:
        kind, _, item = key.partition(":")
        text = self._texts.text
        discovery = self._device.discovery
        if kind == "size" and item == "SWF":
            return text("entity.select.subwoofer_count.name", item)
        if kind in _OF_GROUP:
            group = self._texts.speaker_group(item)
            return text(f"entity.select.{_OF_GROUP[kind]}.name", "{group}").format(
                group=group
            )
        if kind in _OF_CHANNEL:
            channel = discovery.channel_name(item)
            return text(f"entity.number.{_OF_CHANNEL[kind]}.name", "{channel}").format(
                channel=channel
            )
        if kind in _SINGLE:
            return text(f"entity.select.{_SINGLE[kind]}.name", humanize(kind))
        if kind == "level":
            return f"{self._own(kind)}, {discovery.channel_name(item)}"
        if kind == "eq_mode":
            return f"{SUB_DEVICE_NAMES['eq']}: {text('entity.select.eq_speaker_selection.name', kind)}"
        if kind == "eq":
            return f"{SUB_DEVICE_NAMES['eq']}: {self._eq_channel(item)}"
        if kind == "quick_select":
            return f"{self._own(kind)} {item}"
        if kind in ("input", "input_hidden"):
            return f"{self._own(kind)} {item}"
        name = next(
            (
                found
                for platform in _PLATFORMS
                if (found := text(f"entity.{platform}.{item}.name", ""))
            ),
            humanize(item),
        )
        # The switch of the graphic EQ is called "Enabled", on its own device.
        return f"{SUB_DEVICE_NAMES['eq']}: {name}" if item == "graphic_eq" else name

    def _eq_channel(self, item: str) -> str:
        mode, _, channel = item.partition(":")
        # Every channel counts as selectable: the name is wanted, not the choice.
        grammar = self._device.graphic_eq.grammar
        every = str(grammar.get("channel_enable", "3")) * (int(channel) + 1)
        return dict(graphic_eq.channel_options(grammar, mode, every)).get(
            int(channel), channel
        )

    def value(self, key: str, value: Any) -> str:
        """One value; a dash for what is not known."""

        kind, _, item = key.partition(":")
        if value is None or kind == "eq":
            # A curve says little alone: line() names the bands that change.
            return NONE
        if isinstance(value, bool):
            return self._texts.text(
                f"selector.activity_clarity.options.{'on' if value else 'off'}",
                str(value),
            )
        if kind == "size":
            return self._texts.size(value)
        if kind in ("crossover", "crossover_all"):
            return self._texts.crossover(value)
        if kind == "distance":
            return f"{value:.2f} {self._device.state.distance_unit}"
        if kind in ("trim", "level"):
            return decibels(float(value))
        if kind == "crossover_mode":
            return str(
                self._device.profile.crossover.get("speaker_selection", {}).get(
                    value, value
                )
            )
        if kind == "layout":
            mode = self._device.speaker_layout.key(value)
            return self._texts.text(f"entity.select.speaker_layout.state.{mode}", mode)
        if kind == "amp_assign":
            return self._device.speaker_config.options(kind).get(value, str(value))
        if kind == "eq_mode":
            label = self._device.graphic_eq.grammar.get("speaker_selection", {}).get(
                value, str(value)
            )
            return self._texts.text(
                f"entity.select.eq_speaker_selection.state.{option_key(label)}", label
            )
        if kind == "control":
            return self._control(item, value)
        return str(value)

    def _control(self, item: str, value: Any) -> str:
        spec = self._device.profile.control(item)
        kind = spec.kind if spec is not None else None
        if kind in ("level", "attenuation"):
            return decibels(float(value))
        if kind == "integer" and spec is not None:
            return f"{value:g} {spec.unit or ''}".strip()
        if item == "power_on_volume":
            state = "entity.select.power_on_volume.state"
            if value in (POWER_ON_LAST, POWER_ON_MUTE):
                key = "last" if value == POWER_ON_LAST else "mute"
                return self._texts.text(f"{state}.{key}", key)
            raw = power_on_raw(value)
            return decibels(
                None if raw is None else raw - self._device.volume_reference
            )
        return self._texts.option(item, value)

    def line(self, change: Difference) -> str:
        """ "Bass: 0 dB → 3 dB"; of a curve only the bands that differ."""

        if not (change.key.startswith("eq:") and isinstance(change.old, dict)):
            old, new = (
                self.value(change.key, change.old),
                self.value(change.key, change.new),
            )
            return f"{self.name(change.key)}: {old} → {new}"
        grammar = self._device.graphic_eq.grammar
        bands = [
            f"{label} {decibels(change.old.get(tag))} → {decibels(change.new[tag])}"
            for label in grammar.get("bands", [])
            if (tag := graphic_eq.band_tag(grammar, label)) in change.new
            and change.old.get(tag) != change.new[tag]
        ]
        return f"{self.name(change.key)}: {', '.join(bands)}"

    def lines(self, changes: list[Difference]) -> str:
        return "\n".join(f"- {self.line(change)}" for change in changes)

    def left(self, changes: list[Difference], context: dict[str, Any]) -> str:
        """What stays as it is, by reason: what to do about it, then the settings."""

        parts = []
        for reason in receiver_backup.REASONS:
            of_reason = [change for change in changes if change.reason == reason]
            if not of_reason:
                continue
            advice = self._texts.text(
                f"selector.backup_reason.options.{reason}", reason
            )
            if reason == receiver_backup.OTHER_INPUT:
                source = str(context.get("input") or NONE)
                advice = (
                    f"{advice}: {self._device.discovery.source_name(source) or source}"
                )
            elif reason == receiver_backup.OTHER_PRESET:
                advice = f"{advice}: {context.get('speaker_preset')}"
            parts.append(f"**{advice}**\n{self.lines(of_reason)}")
        return "\n\n".join(parts)
