"""Switches auxiliares de Daitsu IR: turbo, xfan, luz y sueno."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DaitsuConfigEntry, DaitsuState

# (clave, icono) — sin entity_category para poder exponerlos a Alexa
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
    """Configura los 4 switches del AA."""
    async_add_entities(
        DaitsuSwitch(entry, key, icon) for key, icon in SWITCH_DESCRIPTIONS
    )


class DaitsuSwitch(SwitchEntity):
    """Switch optimista ligado a un bit del estado compartido."""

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
        """Se sincroniza con el estado compartido (incluido el restore del climate)."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._shared.async_add_listener(self._handle_shared_update)
        )
        self._attr_is_on = bool(self._shared.settings[self._key])

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Activa el bit; con el AC apagado solo actualiza el estado interno."""
        await self._shared.async_apply(**{self._key: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Desactiva el bit; con el AC apagado solo actualiza el estado interno."""
        await self._shared.async_apply(**{self._key: False})
