"""Constants for the Daitsu IR integration."""
from __future__ import annotations

from . import encoder

DOMAIN = "daitsu_ir"

CONF_NAME = "name"
CONF_REMOTE_ENTITY = "remote_entity"
CONF_FORMATO = "formato"

FORMATO_TUYA_RAW = encoder.FORMATO_TUYA_RAW
FORMATO_BROADLINK_B64 = encoder.FORMATO_BROADLINK_B64
FORMATOS = [FORMATO_TUYA_RAW, FORMATO_BROADLINK_B64]

# HVAC modes (HVACMode values as strings) -> protocol code
MODE_TO_CODE = {
    "auto": encoder.MODE_AUTO,
    "cool": encoder.MODE_COOL,
    "dry": encoder.MODE_DRY,
    "fan_only": encoder.MODE_FAN,
    "heat": encoder.MODE_HEAT,
}

# Fan modes (user-facing, in Spanish) -> protocol code
FAN_MODES = ["auto", "bajo", "medio", "alto"]
FAN_TO_CODE = {
    "auto": encoder.FAN_AUTO,
    "bajo": encoder.FAN_LOW,
    "medio": encoder.FAN_MEDIUM,
    "alto": encoder.FAN_HIGH,
}

# Vertical swing modes (user-facing, in Spanish) -> protocol code
SWING_MODES = ["oscilar", "arriba", "medio-arriba", "medio", "medio-abajo", "abajo"]
SWING_TO_CODE = {
    "oscilar": encoder.SWING_FULL,
    "arriba": encoder.SWING_UP,
    "medio-arriba": encoder.SWING_MID_UP,
    "medio": encoder.SWING_MID,
    "medio-abajo": encoder.SWING_MID_DOWN,
    "abajo": encoder.SWING_DOWN,
}

MIN_TEMP = encoder.MIN_TEMP
MAX_TEMP = encoder.MAX_TEMP

# Keys of the auxiliary switches and extra climate attributes
SWITCH_KEYS = ("turbo", "xfan", "light", "sleep")
ATTR_LAST_ON_OPERATION = "last_on_operation"
# Wall-clock timers: ISO8601 with offset of the next firing, or None
ATTR_TIMER_ON = "timer_on"
ATTR_TIMER_OFF = "timer_off"
# Last configured time of each timer (local "HH:MM"): persists even if the
# timer is disarmed, like the physical remote's memory
ATTR_TIMER_ON_HORA = "timer_on_hora"
ATTR_TIMER_OFF_HORA = "timer_off_hora"

SERVICE_SET_STATE = "set_state"

DEFAULT_SETTINGS = {
    "power": False,
    "mode": "cool",
    "temp": 24,
    "fan": "auto",
    "swing": "oscilar",
    "turbo": False,
    "xfan": False,
    "light": True,
    "sleep": False,
}
