"""Options: the audio delay by the picture (delay_rules.py)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
)

from . import choices, delay_rules
from .activities import AUDIO_DELAY_CONTROL
from .number import resolve_bounds
from .options_base import OptionsFlowBase, not_offered


class DelaySteps(OptionsFlowBase):
    """Configure → Audio delay by picture."""

    def _delay_rules_offered(self) -> bool:
        coordinator = getattr(self.config_entry, "runtime_data", None)
        return coordinator is not None and delay_rules.offered(self.hass, coordinator)

    async def async_step_delay_rules(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """A delay per kind of picture, and inputs left out."""

        discovery = self._discovery()
        if discovery is None:
            return self.async_abort(reason="not_connected")
        options = dict(self.config_entry.options)
        codes = choices.source_codes(discovery, options, "main")
        skipped = options.get(delay_rules.OPT_DELAY_RULES_SKIP)
        if user_input is not None:
            values: dict[str, Any] = {
                # Empty is no delay of its own; 0 ms is one.
                delay_rules.option_key(kind): user_input.get(delay_rules.option_key(kind))
                for kind in delay_rules.KINDS
            }
            # One hidden since (under Sources) stays left out.
            values[delay_rules.OPT_DELAY_RULES_SKIP] = list(
                user_input.get(delay_rules.OPT_DELAY_RULES_SKIP, [])
            ) + not_offered(skipped, set(codes))
            return self._save(values)
        device = self.config_entry.runtime_data.device
        control = device.profile.control(AUDIO_DELAY_CONTROL)
        low, high, step = resolve_bounds(device, control)
        milliseconds = NumberSelector(
            NumberSelectorConfig(
                min=float(low if low is not None else 0),
                max=float(high if high is not None else 200),
                step=float(step or 1),
                unit_of_measurement="ms",
                mode=NumberSelectorMode.BOX,
            )
        )
        fields: dict[Any, Any] = {
            vol.Optional(
                delay_rules.option_key(kind),
                description={"suggested_value": options.get(delay_rules.option_key(kind))},
            ): milliseconds
            for kind in delay_rules.KINDS
        }
        inputs = [
            SelectOptionDict(value=code, label=choices.source_display(discovery, options, code))
            for code in codes
        ]
        fields[
            vol.Optional(
                delay_rules.OPT_DELAY_RULES_SKIP,
                default=[code for code in skipped or [] if code in codes],
            )
        ] = SelectSelector(SelectSelectorConfig(options=inputs, multiple=True))
        return self.async_show_form(step_id="delay_rules", data_schema=vol.Schema(fields))
