"""Daitsu IR integration: control of Daitsu ACs (Gree protocol) via remote.* blasters."""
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
    """Next local occurrence of HH:MM (if it already passed today, tomorrow).

    Built with datetime.combine on the target date so that the time is a
    wall-clock time also across DST changes (adding a timedelta to an
    aware datetime would shift the time one night per year).
    """
    now = dt_util.now()
    hora = hora.replace(second=0, microsecond=0)
    target = datetime.combine(now.date(), hora, tzinfo=now.tzinfo)
    if target <= now:
        target = datetime.combine(now.date() + timedelta(days=1), hora, tzinfo=now.tzinfo)
    return target


class DaitsuState:
    """State shared between the climate and the switches of a single AC.

    Centralizes the current settings, an asyncio lock to serialize IR
    transmission, and the notification of all registered entities.
    """

    def __init__(self, hass: HomeAssistant, entry: DaitsuConfigEntry) -> None:
        data = {**entry.data, **entry.options}
        self.hass = hass
        self.remote_entity: str = data[CONF_REMOTE_ENTITY]
        self.formato: str = data[CONF_FORMATO]
        self.lock = asyncio.Lock()
        self.settings: dict = dict(DEFAULT_SETTINGS)
        self.last_on_mode: str = "cool"
        # Wall-clock timers (local aware datetime) or None if not armed
        self.timer_on_at: datetime | None = None
        self.timer_off_at: datetime | None = None
        # Time memory as on the physical remote: the last configured time
        # of each timer persists even if the timer is disarmed or cancelled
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
        """Register an entity callback; returns a function to unsubscribe."""
        self._listeners.append(listener)

        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    @callback
    def async_notify_listeners(self) -> None:
        """Notify all entities so they refresh their state."""
        for listener in list(self._listeners):
            listener()

    # --- wall-clock timers --------------------------------------------------

    @callback
    def _clear_timer(self, kind: str) -> None:
        """Cancel the scheduled callback and clear the target ("on"/"off").

        The configured time (timer_*_hora) is NOT erased: as on the
        physical remote, it is remembered for the next arming.
        """
        unsub = self._timer_unsubs[kind]
        if unsub is not None:
            unsub()
            self._timer_unsubs[kind] = None
        setattr(self, f"timer_{kind}_at", None)

    @callback
    def _schedule_timer(self, kind: str, target: datetime) -> None:
        """Arm a timer: store the target/time and schedule the optimistic flip."""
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
        """Discard the arming of a timer that has already expired.

        As on the physical remote: the T-ON is one-shot (it disarms, but
        its time stays remembered) and the T-OFF is recurring (it rearms
        at the same time on the next day until the user cancels it).
        """
        self._clear_timer(kind)
        if kind == "off" and self.timer_off_hora is not None:
            self._schedule_timer("off", proxima_ocurrencia(self.timer_off_hora))

    @callback
    def _handle_timer_fired(self, kind: str, _now: datetime) -> None:
        """The AC runs its timer on its own: reflect it in HA WITHOUT emitting IR."""
        self._timer_unsubs[kind] = None
        setattr(self, f"timer_{kind}_at", None)
        self.settings["power"] = kind == "on"
        self._expire_timer(kind)
        _LOGGER.debug("AC timer %s expired: power=%s (no IR emitted)",
                      kind, self.settings["power"])
        self.async_notify_listeners()

    @callback
    def _expire_due_timers(self) -> None:
        """Apply expired timers whose callback has not fired yet.

        If the event loop was busy, the target may have passed without
        _handle_timer_fired having run yet: the AC already flipped its
        power on its own, so the same effect is reflected here (and the
        pending callback cancelled) before applying changes or emitting;
        otherwise the outgoing frame would carry the old power and
        countermand the AC. If both expired, the latest one wins.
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
                "Timer %s expired without callback: applying power=%s",
                kind, self.settings["power"],
            )

    def _timer_deltas(self) -> tuple[int | None, int | None]:
        """Deltas in minutes until each target, rounded to the minute.

        Expired targets were already handled in _expire_due_timers (only the
        edge case of expiring between the sweep and the emission can remain
        here, which is discarded/rearmed without touching power: an explicit
        user change prevails). The delta is clamped to 1..TIMER_MAX_MINUTOS
        so the frame is not invalidated at the edges (target within the
        current minute or 24 h away, e.g. a T-OFF just rearmed for the
        next day).
        """
        now = dt_util.now()
        deltas: dict[str, int | None] = {}
        for kind in ("on", "off"):
            target: datetime | None = getattr(self, f"timer_{kind}_at")
            if target is not None and target <= now:
                self._expire_timer(kind)  # recurring off: rearms for tomorrow
                target = getattr(self, f"timer_{kind}_at")
            if target is None:
                deltas[kind] = None
            else:
                minutos = round((target - now).total_seconds() / 60)
                if minutos > encoder.TIMER_MAX_MINUTOS + 1:
                    # E.g.: night of the autumn DST change (25 h day); the
                    # protocol cannot reach it and the AC will act early.
                    _LOGGER.warning(
                        "Timer %s for %s is %d min away, above the protocol "
                        "maximum (%d): the AC will run it %d min before the "
                        "requested time",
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
        """Cancel the pending timer callbacks (entry unload)."""
        for kind in ("on", "off"):
            unsub = self._timer_unsubs[kind]
            if unsub is not None:
                unsub()
                self._timer_unsubs[kind] = None

    # --- state management -------------------------------------------------

    def _apply_changes(self, changes: dict) -> None:
        for key, value in changes.items():
            if key in self.settings and value is not None:
                self.settings[key] = value
        if changes.get("mode") in MODE_TO_CODE:
            self.last_on_mode = changes["mode"]
        # Protocol conventions (auto->25C, dry->low fan) are applied ONLY
        # per-frame in encoder.normalize(): the user's state is not
        # mutated, so their temp/fan survive passing through auto/dry
        # and back.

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
        """Restore settings (after a restart) without emitting IR and notify.

        Timers still in effect are rescheduled (optimistic callback) without
        emitting: the AC already has them armed from before the restart. The
        remembered times are restored first; if the timer also comes armed,
        _schedule_timer overwrites them with the target's time (consistent).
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
        """Update the settings and emit ONE IR frame if appropriate.

        SmartIR pattern: with the AC off the internal state is updated but
        nothing is emitted; on power-on the full accumulated state is
        emitted. An explicit power-off order (power=False) ALWAYS emits the
        off frame, even if the internal state was already off (resend in
        case the AC and HA have diverged); the off frame includes the
        current xfan/light bits. force_emit (set_state service) always
        emits.

        Timers: arming or cancelling a timer ALWAYS emits (it is a timer
        operation, as on the remote, even if the AC is off). The T-ON is
        one-shot; the T-OFF is recurring (on expiry it rearms for the next
        day until cancelled) and both times stay remembered even if the
        timer is disarmed, as on the physical remote. While any timer is
        armed, every emitted frame goes out in double form (2 packets)
        with the deltas recalculated: a plain frame would cancel the
        pending timer in the AC. Also, with a timer armed, any settings
        change with the AC off is ALSO emitted (the power=0 frame is
        harmless and prevents the T-ON from turning the AC on with stale
        settings while HA shows the new ones).
        """
        async with self.lock:
            # First of all: expired timers whose callback never got to run
            # (the flip goes before _apply_changes so that an explicit
            # user power in this call prevails).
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
                # Timer armed: also emit the changes with the AC off so
                # that the AC's T-ON does not turn on with stale settings
                or self.timer_on_at is not None
                or self.timer_off_at is not None
            )
            if should_emit:
                await self._async_send()
        self.async_notify_listeners()

    async def _async_send(self) -> None:
        """Encode the current state and send it to the remote.* blaster."""
        code = encoder.encode(self._encoder_settings(), self.formato)
        state = self.hass.states.get(self.remote_entity)
        if state is None:
            _LOGGER.warning(
                "Remote entity %s does not exist in Home Assistant; "
                "attempting to send anyway",
                self.remote_entity,
            )
        elif state.state == STATE_UNAVAILABLE:
            # Core silently filters out unavailable targets in
            # entity_service_call (the service call would return OK without
            # emitting anything), so we call the entity object directly.
            _LOGGER.warning(
                "Remote entity %s appears unavailable; sending the "
                "command directly to the entity",
                self.remote_entity,
            )
            component = self.hass.data.get("entity_components", {}).get("remote")
            entity = component.get_entity(self.remote_entity) if component else None
            if entity is not None:
                try:
                    await entity.async_send_command([code])
                except HomeAssistantError as err:
                    _LOGGER.error(
                        "Error sending IR via %s: %s", self.remote_entity, err
                    )
                return
            _LOGGER.warning(
                "Entity object for %s not found; attempting the service "
                "call anyway",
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
            _LOGGER.error("Error sending IR via %s: %s", self.remote_entity, err)

    def _encoder_settings(self) -> dict:
        # NOTE: _timer_deltas() clears already-expired timers (controlled
        # side effect, always under self.lock via _async_send).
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
    """Set up an entry (one AC)."""
    entry.runtime_data = DaitsuState(hass, entry)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: DaitsuConfigEntry) -> bool:
    """Unload an entry (cancelling the pending timer callbacks)."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        entry.runtime_data.async_shutdown()
    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: DaitsuConfigEntry) -> None:
    """Reload the entry when the options change."""
    await hass.config_entries.async_reload(entry.entry_id)
