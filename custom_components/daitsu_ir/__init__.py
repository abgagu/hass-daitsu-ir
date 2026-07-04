"""Integracion Daitsu IR: control de AA Daitsu (protocolo Gree) via blasters remote.*."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, time, timedelta
from functools import partial

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.util import dt as dt_util

from . import encoder
from .const import (
    CONF_FORMATO,
    CONF_REMOTE_ENTITY,
    DEFAULT_SETTINGS,
    DOMAIN,
    FAN_TO_CODE,
    MODE_TO_CODE,
    SWING_TO_CODE,
)

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.CLIMATE, Platform.SWITCH]

type DaitsuConfigEntry = ConfigEntry[DaitsuState]


def proxima_ocurrencia(hora: time) -> datetime:
    """Proxima ocurrencia local de HH:MM (si ya paso hoy, sera manana).

    Se construye con datetime.combine sobre la fecha destino para que la
    hora sea de reloj de pared tambien en los cambios horarios (sumar
    timedelta a un aware desplazaria la hora una noche al ano).
    """
    now = dt_util.now()
    hora = hora.replace(second=0, microsecond=0)
    target = datetime.combine(now.date(), hora, tzinfo=now.tzinfo)
    if target <= now:
        target = datetime.combine(now.date() + timedelta(days=1), hora, tzinfo=now.tzinfo)
    return target


class DaitsuState:
    """Estado compartido entre el climate y los switches de un mismo AA.

    Centraliza los ajustes actuales, un lock asyncio para serializar el envio
    IR y la notificacion a todas las entidades registradas.
    """

    def __init__(self, hass: HomeAssistant, entry: DaitsuConfigEntry) -> None:
        data = {**entry.data, **entry.options}
        self.hass = hass
        self.remote_entity: str = data[CONF_REMOTE_ENTITY]
        self.formato: str = data[CONF_FORMATO]
        self.lock = asyncio.Lock()
        self.settings: dict = dict(DEFAULT_SETTINGS)
        self.last_on_mode: str = "cool"
        # Timers a hora concreta (datetime local aware) o None si no armados
        self.timer_on_at: datetime | None = None
        self.timer_off_at: datetime | None = None
        # Memoria de horas como en el mando fisico: la ultima hora configurada
        # de cada timer persiste aunque el timer se desarme o se cancele
        self.timer_on_hora: time | None = None
        self.timer_off_hora: time | None = None
        self._timer_unsubs: dict[str, Callable[[], None] | None] = {
            "on": None,
            "off": None,
        }
        self._listeners: list[Callable[[], None]] = []
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Daitsu",
            model=f"AC IR Gree ({self.formato})",
        )

    # --- listeners -----------------------------------------------------

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Registra un callback de entidad; devuelve funcion para darse de baja."""
        self._listeners.append(listener)

        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    @callback
    def async_notify_listeners(self) -> None:
        """Notifica a todas las entidades para que refresquen su estado."""
        for listener in list(self._listeners):
            listener()

    # --- timers a hora concreta -------------------------------------------

    @callback
    def _clear_timer(self, kind: str) -> None:
        """Cancela el callback programado y limpia el target ("on"/"off").

        La hora configurada (timer_*_hora) NO se borra: como en el mando
        fisico, se recuerda para el proximo armado.
        """
        unsub = self._timer_unsubs[kind]
        if unsub is not None:
            unsub()
            self._timer_unsubs[kind] = None
        setattr(self, f"timer_{kind}_at", None)

    @callback
    def _schedule_timer(self, kind: str, target: datetime) -> None:
        """Arma un timer: guarda el target/hora y programa el vuelco optimista."""
        self._clear_timer(kind)
        setattr(self, f"timer_{kind}_at", target)
        setattr(
            self,
            f"timer_{kind}_hora",
            dt_util.as_local(target).time().replace(second=0, microsecond=0),
        )
        self._timer_unsubs[kind] = async_track_point_in_time(
            self.hass, partial(self._handle_timer_fired, kind), target
        )

    @callback
    def _expire_timer(self, kind: str) -> None:
        """Descarta el armado de un timer que ya ha vencido.

        Como en el mando fisico: el T-ON es de un solo uso (se desarma, pero
        su hora queda recordada) y el T-OFF es recurrente (se rearma a la
        misma hora del dia siguiente hasta que el usuario lo cancele).
        """
        self._clear_timer(kind)
        if kind == "off" and self.timer_off_hora is not None:
            self._schedule_timer("off", proxima_ocurrencia(self.timer_off_hora))

    @callback
    def _handle_timer_fired(self, kind: str, _now: datetime) -> None:
        """El AC ejecuta su timer por si solo: se refleja en HA SIN emitir IR."""
        self._timer_unsubs[kind] = None
        setattr(self, f"timer_{kind}_at", None)
        self.settings["power"] = kind == "on"
        self._expire_timer(kind)
        _LOGGER.debug("Timer %s del AC vencido: power=%s (sin emitir IR)",
                      kind, self.settings["power"])
        self.async_notify_listeners()

    @callback
    def _expire_due_timers(self) -> None:
        """Aplica los timers vencidos cuyo callback aun no ha disparado.

        Si el event loop iba ocupado, el target puede haber pasado sin que
        _handle_timer_fired se ejecutara todavia: el AC ya volco su power por
        si solo, asi que se refleja aqui el mismo efecto (y se cancela el
        callback pendiente) antes de aplicar cambios o emitir; de lo
        contrario la trama saliente llevaria el power antiguo y
        contraordenaria al AC. Si vencieron ambos, gana el mas tardio.
        """
        now = dt_util.now()
        vencidos: list[tuple[datetime, str]] = []
        for kind in ("on", "off"):
            target: datetime | None = getattr(self, f"timer_{kind}_at")
            if target is not None and target <= now:
                vencidos.append((target, kind))
                self._expire_timer(kind)
        if vencidos:
            _, kind = max(vencidos)
            self.settings["power"] = kind == "on"
            _LOGGER.debug(
                "Timer %s vencido sin callback: se aplica power=%s",
                kind, self.settings["power"],
            )

    def _timer_deltas(self) -> tuple[int | None, int | None]:
        """Deltas en minutos hasta cada target, redondeados al minuto.

        Los targets vencidos ya se trataron en _expire_due_timers (aqui solo
        puede quedar el caso limite de vencer entre el sweep y la emision, que
        se descarta/rearma sin tocar power: un cambio explicito del usuario
        prevalece). El delta se acota a 1..TIMER_MAX_MINUTOS para no invalidar
        la trama en los bordes (target dentro del minuto en curso o a 24 h,
        p. ej. un T-OFF recien rearmado para el dia siguiente).
        """
        now = dt_util.now()
        deltas: dict[str, int | None] = {}
        for kind in ("on", "off"):
            target: datetime | None = getattr(self, f"timer_{kind}_at")
            if target is not None and target <= now:
                self._expire_timer(kind)  # off recurrente: rearma a manana
                target = getattr(self, f"timer_{kind}_at")
            if target is None:
                deltas[kind] = None
            else:
                minutos = round((target - now).total_seconds() / 60)
                if minutos > encoder.TIMER_MAX_MINUTOS + 1:
                    # Ej.: noche del cambio de hora de otono (dia de 25 h);
                    # el protocolo no llega y el AC actuara antes de la hora.
                    _LOGGER.warning(
                        "El timer %s para las %s queda a %d min, por encima "
                        "del maximo del protocolo (%d): el AC lo ejecutara "
                        "%d min antes de la hora pedida",
                        kind, target, minutos, encoder.TIMER_MAX_MINUTOS,
                        minutos - encoder.TIMER_MAX_MINUTOS,
                    )
                deltas[kind] = max(
                    encoder.TIMER_MIN_MINUTOS,
                    min(minutos, encoder.TIMER_MAX_MINUTOS),
                )
        return deltas["on"], deltas["off"]

    @callback
    def async_shutdown(self) -> None:
        """Cancela los callbacks de timer pendientes (descarga de la entrada)."""
        for kind in ("on", "off"):
            unsub = self._timer_unsubs[kind]
            if unsub is not None:
                unsub()
                self._timer_unsubs[kind] = None

    # --- gestion de estado ----------------------------------------------

    def _apply_changes(self, changes: dict) -> None:
        for key, value in changes.items():
            if key in self.settings and value is not None:
                self.settings[key] = value
        if changes.get("mode") in MODE_TO_CODE:
            self.last_on_mode = changes["mode"]
        # Las convenciones del protocolo (auto->25C, dry->fan bajo) se aplican
        # SOLO por-trama en encoder.normalize(): no se muta el estado del
        # usuario, para que su temp/ventilador sobrevivan al pasar por
        # auto/seco y volver.

    async def async_restore(
        self,
        changes: dict,
        last_on_mode: str | None = None,
        *,
        timer_on_at: datetime | None = None,
        timer_off_at: datetime | None = None,
        timer_on_hora: time | None = None,
        timer_off_hora: time | None = None,
    ) -> None:
        """Restaura ajustes (tras un reinicio) sin emitir IR y notifica.

        Los timers vigentes se reprograman (callback optimista) sin emitir:
        el AC ya los tiene armados de antes del reinicio. Las horas
        recordadas se restauran primero; si el timer viene ademas armado,
        _schedule_timer las sobreescribe con la hora del target (coherente).
        """
        async with self.lock:
            self._apply_changes(changes)
            if last_on_mode in MODE_TO_CODE:
                self.last_on_mode = last_on_mode
            if timer_on_hora is not None:
                self.timer_on_hora = timer_on_hora
            if timer_off_hora is not None:
                self.timer_off_hora = timer_off_hora
            if timer_on_at is not None:
                self._schedule_timer("on", timer_on_at)
            if timer_off_at is not None:
                self._schedule_timer("off", timer_off_at)
        self.async_notify_listeners()

    async def async_apply(
        self,
        *,
        emit: bool = True,
        force_emit: bool = False,
        timer_on_at: datetime | None = None,
        timer_off_at: datetime | None = None,
        cancel_timer_on: bool = False,
        cancel_timer_off: bool = False,
        **changes,
    ) -> None:
        """Actualiza los ajustes y emite UNA trama IR si procede.

        Patron SmartIR: con el AC apagado se actualiza el estado interno pero
        no se emite; al encender se emite el estado completo acumulado. Una
        orden explicita de apagado (power=False) emite SIEMPRE el frame off,
        aunque el estado interno ya fuera off (reenvio si el AC y HA han
        divergido); el frame off incluye los bits actuales de xfan/luz.
        force_emit (servicio set_state) emite siempre.

        Timers: armar o cancelar un timer emite SIEMPRE (es una operacion de
        timer, como en el mando, aunque el AC este apagado). El T-ON es de un
        solo uso; el T-OFF es recurrente (al vencer se rearma para el dia
        siguiente hasta que se cancele) y ambas horas quedan recordadas
        aunque el timer se desarme, como en el mando fisico. Mientras haya
        algun timer armado, toda trama emitida sale en forma doble (2
        paquetes) con los deltas recalculados: una trama plana cancelaria el
        timer pendiente en el AC. Ademas, con timer armado se emite TAMBIEN
        cualquier cambio de ajustes con el AC apagado (la trama con power=0
        es inocua y evita que el T-ON encienda el AC con ajustes viejos
        mientras HA muestra los nuevos).
        """
        async with self.lock:
            # Antes de nada: timers vencidos cuyo callback no llego a correr
            # (el vuelco va antes de _apply_changes para que un power
            # explicito del usuario en esta llamada prevalezca).
            self._expire_due_timers()
            explicit_off = changes.get("power") is False
            self._apply_changes(changes)
            timer_op = (
                cancel_timer_on
                or cancel_timer_off
                or timer_on_at is not None
                or timer_off_at is not None
            )
            if cancel_timer_on:
                self._clear_timer("on")
            if cancel_timer_off:
                self._clear_timer("off")
            if timer_on_at is not None:
                self._schedule_timer("on", timer_on_at)
            if timer_off_at is not None:
                self._schedule_timer("off", timer_off_at)
            new_power = self.settings["power"]
            should_emit = emit and (
                new_power
                or explicit_off
                or force_emit
                or timer_op
                # Timer armado: emitir tambien los cambios con el AC apagado
                # para que el T-ON del AC no encienda con ajustes viejos
                or self.timer_on_at is not None
                or self.timer_off_at is not None
            )
            if should_emit:
                await self._async_send()
        self.async_notify_listeners()

    async def _async_send(self) -> None:
        """Codifica el estado actual y lo envia al blaster remote.*."""
        code = encoder.encode(self._encoder_settings(), self.formato)
        state = self.hass.states.get(self.remote_entity)
        if state is None:
            _LOGGER.warning(
                "La entidad remote %s no existe en Home Assistant; "
                "se intenta enviar de todos modos",
                self.remote_entity,
            )
        elif state.state == STATE_UNAVAILABLE:
            # El core filtra en silencio los objetivos unavailable en
            # entity_service_call (la llamada de servicio retornaria OK sin
            # emitir nada), asi que llamamos al objeto entidad directamente.
            _LOGGER.warning(
                "La entidad remote %s figura unavailable; se envia el "
                "comando directamente a la entidad",
                self.remote_entity,
            )
            component = self.hass.data.get("entity_components", {}).get("remote")
            entity = component.get_entity(self.remote_entity) if component else None
            if entity is not None:
                try:
                    await entity.async_send_command([code])
                except HomeAssistantError as err:
                    _LOGGER.error(
                        "Error enviando IR via %s: %s", self.remote_entity, err
                    )
                return
            _LOGGER.warning(
                "No se encontro el objeto entidad de %s; se intenta la "
                "llamada de servicio de todos modos",
                self.remote_entity,
            )
        try:
            await self.hass.services.async_call(
                "remote",
                "send_command",
                {"entity_id": self.remote_entity, "command": [code]},
                blocking=True,
            )
        except HomeAssistantError as err:
            _LOGGER.error("Error enviando IR via %s: %s", self.remote_entity, err)

    def _encoder_settings(self) -> dict:
        # OJO: _timer_deltas() limpia los timers ya vencidos (efecto lateral
        # controlado, siempre bajo self.lock via _async_send).
        timer_on_min, timer_off_min = self._timer_deltas()
        s = self.settings
        return {
            "mode": MODE_TO_CODE[s["mode"]],
            "power": s["power"],
            "fan": FAN_TO_CODE[s["fan"]],
            "swing": SWING_TO_CODE[s["swing"]],
            "temp": s["temp"],
            "turbo": s["turbo"],
            "xfan": s["xfan"],
            "light": s["light"],
            "sleep": s["sleep"],
            "timer_on_min": timer_on_min,
            "timer_off_min": timer_off_min,
        }


async def async_setup_entry(hass: HomeAssistant, entry: DaitsuConfigEntry) -> bool:
    """Configura una entrada (un AA)."""
    entry.runtime_data = DaitsuState(hass, entry)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: DaitsuConfigEntry) -> bool:
    """Descarga una entrada (cancelando los callbacks de timer pendientes)."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        entry.runtime_data.async_shutdown()
    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: DaitsuConfigEntry) -> None:
    """Recarga la entrada al cambiar las opciones."""
    await hass.config_entries.async_reload(entry.entry_id)
