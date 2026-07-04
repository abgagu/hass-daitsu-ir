"""Daitsu IR climate entity."""
from __future__ import annotations

import logging
from collections.abc import Mapping
from datetime import datetime, time
from typing import Any

import voluptuous as vol

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from . import DaitsuConfigEntry, DaitsuState, proxima_ocurrencia
from .const import (
    ATTR_LAST_ON_OPERATION,
    ATTR_TIMER_OFF,
    ATTR_TIMER_OFF_HORA,
    ATTR_TIMER_ON,
    ATTR_TIMER_ON_HORA,
    FAN_MODES,
    MAX_TEMP,
    MIN_TEMP,
    MODE_TO_CODE,
    SERVICE_SET_STATE,
    SWING_MODES,
    SWITCH_KEYS,
)

_LOGGER = logging.getLogger(__name__)

HVAC_MODES = [
    HVACMode.OFF,
    HVACMode.COOL,
    HVACMode.DRY,
    HVACMode.FAN_ONLY,
    HVACMode.AUTO,
    HVACMode.HEAT,
]

SET_STATE_SCHEMA = {
    vol.Optional("power"): cv.boolean,
    vol.Optional("hvac_mode"): vol.In([m.value for m in HVAC_MODES]),
    vol.Optional("temperature"): vol.All(
        vol.Coerce(int), vol.Range(min=MIN_TEMP, max=MAX_TEMP)
    ),
    vol.Optional("fan_mode"): vol.In(FAN_MODES),
    vol.Optional("swing_mode"): vol.In(SWING_MODES),
    vol.Optional("turbo"): cv.boolean,
    vol.Optional("xfan"): cv.boolean,
    vol.Optional("light"): cv.boolean,
    vol.Optional("sleep"): cv.boolean,
    # Timers: the time selector delivers "HH:MM:SS"; validated in the
    # handler so a Spanish error message can be given
    vol.Optional("timer_on"): cv.string,
    vol.Optional("timer_off"): cv.string,
    vol.Optional("cancelar_timer_on"): cv.boolean,
    vol.Optional("cancelar_timer_off"): cv.boolean,
}


def _parse_hora_timer(campo: str, valor: str) -> time:
    """Parse "HH:MM[:SS]"; invalid time -> ServiceValidationError in Spanish."""
    texto = str(valor)
    parsed = dt_util.parse_time(texto)
    if parsed is None:
        mensaje = (
            f"Hora invalida en {campo}: «{valor}». Usa el formato HH:MM "
            f"(p. ej. 07:30)."
        )
        if texto.isdigit():
            # Unquoted YAML 1.1 turns 7:30:00 into the sexagesimal
            # integer 27000; the user did not type that number.
            mensaje += (
                " Si escribiste la hora en YAML sin comillas (p. ej. "
                f"{campo}: 7:30:00), YAML la convierte en ese numero: "
                'ponla entre comillas ("07:30:00").'
            )
        raise ServiceValidationError(mensaje)
    return parsed


def _timer_restaurado(attrs: Mapping[str, Any], key: str) -> datetime | None:
    """Parse the restored attribute's ISO8601 (local aware datetime).

    Also returns already-expired ones: the caller decides whether to
    reschedule them (still in effect) or apply their power flip (expired
    during the downtime).
    """
    raw = attrs.get(key)
    if not isinstance(raw, str):
        return None
    parsed = dt_util.parse_datetime(raw)
    if parsed is None:
        return None
    return dt_util.as_local(parsed)


def _hora_restaurada(attrs: Mapping[str, Any], key: str) -> time | None:
    """Parse the remembered time ("HH:MM") from the restored attribute."""
    raw = attrs.get(key)
    if not isinstance(raw, str):
        return None
    return dt_util.parse_time(raw)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DaitsuConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the climate platform and the atomic set_state service."""
    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_SET_STATE, SET_STATE_SCHEMA, "async_handle_set_state"
    )
    async_add_entities([DaitsuClimate(entry)])


class DaitsuClimate(ClimateEntity, RestoreEntity):
    """Optimistic climate that emits Gree frames via remote.send_command."""

    _attr_has_entity_name = True
    _attr_name = None  # inherits the device name
    _attr_assumed_state = True
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = MIN_TEMP
    _attr_max_temp = MAX_TEMP
    _attr_target_temperature_step = 1
    _attr_hvac_modes = HVAC_MODES
    _attr_fan_modes = FAN_MODES
    _attr_swing_modes = SWING_MODES
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.SWING_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, entry: DaitsuConfigEntry) -> None:
        self._shared: DaitsuState = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_climate"
        self._attr_device_info = self._shared.device_info
        self._refresh_from_shared()

    # --- synchronization with the shared state ----------------------------

    @callback
    def _refresh_from_shared(self) -> None:
        s = self._shared.settings
        self._attr_hvac_mode = HVACMode(s["mode"]) if s["power"] else HVACMode.OFF
        self._attr_target_temperature = float(s["temp"])
        self._attr_fan_mode = s["fan"]
        self._attr_swing_mode = s["swing"]
        timer_on_at = self._shared.timer_on_at
        timer_off_at = self._shared.timer_off_at
        timer_on_hora = self._shared.timer_on_hora
        timer_off_hora = self._shared.timer_off_hora
        self._attr_extra_state_attributes = {
            **{key: s[key] for key in SWITCH_KEYS},
            ATTR_LAST_ON_OPERATION: self._shared.last_on_mode,
            ATTR_TIMER_ON: timer_on_at.isoformat() if timer_on_at else None,
            ATTR_TIMER_OFF: timer_off_at.isoformat() if timer_off_at else None,
            # Remembered times (remote's memory): persist while disarmed
            ATTR_TIMER_ON_HORA: (
                timer_on_hora.strftime("%H:%M") if timer_on_hora else None
            ),
            ATTR_TIMER_OFF_HORA: (
                timer_off_hora.strftime("%H:%M") if timer_off_hora else None
            ),
        }

    @callback
    def _handle_shared_update(self) -> None:
        self._refresh_from_shared()
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Restore the last state and hook up the shared listener."""
        await super().async_added_to_hass()

        last = await self.async_get_last_state()
        if last is not None and last.state not in (None, "unknown", "unavailable"):
            restored: dict[str, Any] = {}
            if last.state == HVACMode.OFF:
                restored["power"] = False
            elif last.state in MODE_TO_CODE:
                restored["power"] = True
                restored["mode"] = last.state
            temp = last.attributes.get(ATTR_TEMPERATURE)
            if isinstance(temp, (int, float)) and MIN_TEMP <= temp <= MAX_TEMP:
                restored["temp"] = int(temp)
            fan = last.attributes.get("fan_mode")
            if fan in FAN_MODES:
                restored["fan"] = fan
            swing = last.attributes.get("swing_mode")
            if swing in SWING_MODES:
                restored["swing"] = swing
            for key in SWITCH_KEYS:
                value = last.attributes.get(key)
                if isinstance(value, bool):
                    restored[key] = value
            last_on = last.attributes.get(ATTR_LAST_ON_OPERATION)
            # Timers: those still in effect are rescheduled; those that
            # expired during the downtime were already run by the AC on its
            # own, so their power flip is applied to the restored state (if
            # both expired the latest one wins) instead of silently
            # discarding them. The T-OFF is recurring: if it expired during
            # the downtime it rearms at the same time on the next day. The
            # remembered times are always restored (if missing, they are
            # derived from the armed target: states from prior versions).
            timer_on_at = _timer_restaurado(last.attributes, ATTR_TIMER_ON)
            timer_off_at = _timer_restaurado(last.attributes, ATTR_TIMER_OFF)
            timer_on_hora = _hora_restaurada(last.attributes, ATTR_TIMER_ON_HORA)
            timer_off_hora = _hora_restaurada(last.attributes, ATTR_TIMER_OFF_HORA)
            if timer_on_hora is None and timer_on_at is not None:
                timer_on_hora = timer_on_at.time().replace(second=0, microsecond=0)
            if timer_off_hora is None and timer_off_at is not None:
                timer_off_hora = timer_off_at.time().replace(second=0, microsecond=0)
            now = dt_util.now()
            vencidos: list[tuple[datetime, bool]] = []
            if timer_on_at is not None and timer_on_at <= now:
                vencidos.append((timer_on_at, True))
                timer_on_at = None
            if timer_off_at is not None and timer_off_at <= now:
                vencidos.append((timer_off_at, False))
                # Recurring: rearm at the next occurrence of its time
                timer_off_at = (
                    proxima_ocurrencia(timer_off_hora)
                    if timer_off_hora is not None
                    else None
                )
            if vencidos:
                restored["power"] = max(vencidos)[1]
            # Restore without emitting IR and notify the already-added switches
            await self._shared.async_restore(
                restored,
                last_on,
                timer_on_at=timer_on_at,
                timer_off_at=timer_off_at,
                timer_on_hora=timer_on_hora,
                timer_off_hora=timer_off_hora,
            )

        self.async_on_remove(
            self._shared.async_add_listener(self._handle_shared_update)
        )
        self._refresh_from_shared()

    # --- commands ----------------------------------------------------------

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set the HVAC mode (off = turn off)."""
        if hvac_mode == HVACMode.OFF:
            await self._shared.async_apply(power=False)
        else:
            await self._shared.async_apply(power=True, mode=hvac_mode.value)

    async def async_turn_on(self) -> None:
        """Turn on returning to the last active mode."""
        await self._shared.async_apply(power=True, mode=self._shared.last_on_mode)

    async def async_turn_off(self) -> None:
        """Turn off (the off frame keeps the current xfan/light bits)."""
        await self.async_set_hvac_mode(HVACMode.OFF)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set temperature; ATTR_HVAC_MODE may arrive in the same call."""
        changes: dict[str, Any] = {}
        hvac_mode = kwargs.get(ATTR_HVAC_MODE)
        if hvac_mode is not None:
            if hvac_mode == HVACMode.OFF:
                changes["power"] = False
            else:
                changes["power"] = True
                changes["mode"] = HVACMode(hvac_mode).value
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is not None:
            changes["temp"] = int(round(temperature))
        if changes:
            await self._shared.async_apply(**changes)

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Set the fan mode."""
        await self._shared.async_apply(fan=fan_mode)

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        """Set the vertical swing mode."""
        await self._shared.async_apply(swing=swing_mode)

    # --- atomic service -----------------------------------------------------

    async def async_handle_set_state(
        self,
        power: bool | None = None,
        hvac_mode: str | None = None,
        temperature: int | None = None,
        fan_mode: str | None = None,
        swing_mode: str | None = None,
        turbo: bool | None = None,
        xfan: bool | None = None,
        light: bool | None = None,
        sleep: bool | None = None,
        timer_on: str | None = None,
        timer_off: str | None = None,
        cancelar_timer_on: bool | None = None,
        cancelar_timer_off: bool | None = None,
    ) -> None:
        """Apply all given fields on top of the current state in ONE frame.

        Arming or cancelling a timer ALWAYS emits (even with the AC off and
        no power change): it is a timer operation, as on the remote.
        """
        if timer_on is not None and cancelar_timer_on:
            raise ServiceValidationError(
                "No se puede armar y cancelar el temporizador de encendido "
                "en la misma llamada."
            )
        if timer_off is not None and cancelar_timer_off:
            raise ServiceValidationError(
                "No se puede armar y cancelar el temporizador de apagado "
                "en la misma llamada."
            )
        timer_on_at = (
            proxima_ocurrencia(_parse_hora_timer("timer_on", timer_on))
            if timer_on is not None
            else None
        )
        timer_off_at = (
            proxima_ocurrencia(_parse_hora_timer("timer_off", timer_off))
            if timer_off is not None
            else None
        )
        changes: dict[str, Any] = {}
        if hvac_mode is not None:
            if hvac_mode == HVACMode.OFF:
                changes["power"] = False
            else:
                changes["power"] = True
                changes["mode"] = hvac_mode
        if power is not None:  # explicit power takes precedence over hvac_mode
            changes["power"] = power
        if temperature is not None:
            changes["temp"] = int(temperature)
        if fan_mode is not None:
            changes["fan"] = fan_mode
        if swing_mode is not None:
            changes["swing"] = swing_mode
        for key, value in (
            ("turbo", turbo),
            ("xfan", xfan),
            ("light", light),
            ("sleep", sleep),
        ):
            if value is not None:
                changes[key] = value
        # force_emit: the service always emits, including the off frame
        await self._shared.async_apply(
            force_emit=True,
            timer_on_at=timer_on_at,
            timer_off_at=timer_off_at,
            cancel_timer_on=bool(cancelar_timer_on),
            cancel_timer_off=bool(cancelar_timer_off),
            **changes,
        )
