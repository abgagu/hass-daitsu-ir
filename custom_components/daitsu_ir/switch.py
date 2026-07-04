"""Daitsu IR auxiliary switches: turbo, xfan, light and sleep."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DaitsuConfigEntry, DaitsuState

# (key, icon) — no entity_category so they can be exposed to Alexa
SWITCH_DESCRIPTIONS: tuple[tuple[str, str], ...] = (
    ("turbo", "mdi:rocket-launch-outline"),
    ("xfan", "mdi:weather-windy"),
    ("light", "mdi:lightbulb-on-outline"),
    ("sleep", "mdi:power-sleep"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DaitsuConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the AC's 4 switches."""
    async_add_entities(
        DaitsuSwitch(entry, key, icon) for key, icon in SWITCH_DESCRIPTIONS
    )


class DaitsuSwitch(SwitchEntity):
    """Optimistic switch tied to one bit of the shared state."""

    _attr_has_entity_name = True
    _attr_assumed_state = True

    def __init__(self, entry: DaitsuConfigEntry, key: str, icon: str) -> None:
        self._shared: DaitsuState = entry.runtime_data
        self._key = key
        self._attr_translation_key = key
        self._attr_icon = icon
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = self._shared.device_info
        self._attr_is_on = bool(self._shared.settings[key])

    @callback
    def _handle_shared_update(self) -> None:
        self._attr_is_on = bool(self._shared.settings[self._key])
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Sync with the shared state (including the climate's restore)."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._shared.async_add_listener(self._handle_shared_update)
        )
        self._attr_is_on = bool(self._shared.settings[self._key])

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Set the bit; with the AC off it only updates the internal state."""
        await self._shared.async_apply(**{self._key: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Clear the bit; with the AC off it only updates the internal state."""
        await self._shared.async_apply(**{self._key: False})
