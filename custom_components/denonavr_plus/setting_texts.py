"""Settings of the receiver and their values in Home Assistant's language.

For what is told in a sentence or a list instead of an entity: the repair
about a changed setup (setup_report.py) and the backups (backup_texts.py).
The words are those of the entities.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN
from .helpers import FULL_RANGE, enum_options, group_name, option_key

if TYPE_CHECKING:
    from .avr.device import DenonAvrDevice


class SettingTexts:
    """The names of settings, speaker groups and values."""

    def __init__(self, device: DenonAvrDevice, texts: dict[str, str]) -> None:
        self._device = device
        self._texts = texts
        speakers = device.profile.speakers
        self._groups = {
            **speakers.get("groups", {}),
            **{
                group: spec.get("double", [])
                for group, spec in speakers.get("count_groups", {}).items()
                if isinstance(spec, dict)
            },
        }

    def text(self, key: str, fallback: str) -> str:
        return self._texts.get(f"component.{DOMAIN}.{key}") or fallback

    def size(self, token: Any) -> str:
        return self.text(
            f"selector.setup_size.options.{str(token).lower()}", str(token)
        )

    def crossover(self, value: Any) -> str:
        # 0 as the receiver's state has it, the key as the setup report does.
        if value in (0, FULL_RANGE):
            return self.text(
                "entity.select.speaker_crossover.state.full_range", FULL_RANGE
            )
        return f"{value} Hz"

    def option(self, key: str, value: Any) -> str:
        """The value of a setting with a list of options."""

        spec = self._device.profile.control(key)
        if spec is not None and spec.values:
            option = enum_options(spec)[2].get(str(value))
            if option is not None:
                return self.text(f"entity.select.{key}.state.{option}", str(value))
        return self.text(
            f"entity.select.{key}.state.{option_key(str(value))}", str(value)
        )

    def speaker_group(self, code: str) -> str:
        return (
            group_name(self._device.discovery, list(self._groups.get(code) or [code]))
            or code
        )


async def async_setting_texts(
    hass: HomeAssistant, device: DenonAvrDevice
) -> SettingTexts:
    language = hass.config.language
    texts = await async_get_translations(hass, language, "entity", [DOMAIN])
    texts |= await async_get_translations(hass, language, "selector", [DOMAIN])
    return SettingTexts(device, texts)
