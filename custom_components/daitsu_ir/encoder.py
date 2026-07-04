"""IR encoder for Daitsu ACs (Gree protocol, YK1F remote).

Pure Python, no Home Assistant dependencies: testable standalone.

State = 8 bytes, bits emitted LSB-first per byte.
IR frame (microseconds):
  header [9000, 4500];
  bytes 0-3 (32 bits, each bit = mark 610 + space 610/1665);
  3-bit connector 0,1,0 (like normal bits);
  mark 610 + space 20000;
  bytes 4-7 (32 bits);
  closing mark 610 + space 30000.

Timers (protocol deciphered empirically from captures of the real AC):
they are DELTAS IN MINUTES (countdown from the emission, max ~24 h).
Without timers, ONE frame like the one above is emitted (byte1.7=0); a
plain frame CANCELS any pending timer in the AC. With any timer armed,
TWO back-to-back 8-byte packets are emitted (280 pulses): packet 1
(byte3=0x50) carries the normal state plus the coarse hours field and
closes with space 40000; packet 2 (byte3=0x60) carries the fine deltas
in bytes 4-6 and the armed flags in the low nibble of byte7, and closes
with space 30000.
"""
from __future__ import annotations

import base64

# Timings (us)
HDR_MARK = 9000
HDR_SPACE = 4500
BIT_MARK = 610
ZERO_SPACE = 610
ONE_SPACE = 1665
GAP_MID = 20000
GAP_END = 30000
GAP_TIMER = 40000  # closing of packet 1 in double frames with timer

# Modes (byte0 bits 0-2)
MODE_AUTO = 0
MODE_COOL = 1
MODE_DRY = 2
MODE_FAN = 3
MODE_HEAT = 4

# Fan (byte0 bits 4-5)
FAN_AUTO = 0
FAN_LOW = 1
FAN_MEDIUM = 2
FAN_HIGH = 3

# Vertical swing (byte4 bits 0-3)
SWING_LAST = 0
SWING_FULL = 1
SWING_UP = 2
SWING_MID_UP = 3
SWING_MID = 4
SWING_MID_DOWN = 5
SWING_DOWN = 6
SWING_OSC_LOW = 7
SWING_OSC_MID = 9
SWING_OSC_HIGH = 11

# Swing values that oscillate: they force byte0.bit6 = 1
SWING_OSCILLATING = frozenset((SWING_FULL, SWING_OSC_LOW, SWING_OSC_MID, SWING_OSC_HIGH))

MIN_TEMP = 16
MAX_TEMP = 30

# Timers: deltas in minutes (countdown), valid range of the protocol
TIMER_MIN_MINUTOS = 1
TIMER_MAX_MINUTOS = 1439  # ~24 h

FORMATO_TUYA_RAW = "tuya_raw"
FORMATO_BROADLINK_B64 = "broadlink_b64"


def normalize(mode: int, fan: int, temp: int) -> tuple[int, int, int]:
    """Protocol conventions: auto forces 25 C; dry forces low fan."""
    if mode == MODE_AUTO:
        temp = 25
    if mode == MODE_DRY:
        fan = FAN_LOW
    temp = max(MIN_TEMP, min(MAX_TEMP, int(temp)))
    return mode, fan, temp


def _checksum(b: list[int]) -> int:
    """Standard Gree checksum (high nibble of byte7; byte7 does NOT enter the sum)."""
    return (
        10
        + (b[0] & 0x0F) + (b[1] & 0x0F) + (b[2] & 0x0F) + (b[3] & 0x0F)
        + (b[4] >> 4) + (b[5] >> 4) + (b[6] >> 4)
    ) & 0x0F


def _round30(minutos: int) -> int:
    """Round to the NEAREST half hour (ties round up)."""
    return ((minutos + 15) // 30) * 30


def _timer_coarse(timer_on_min: int | None, timer_off_min: int | None) -> tuple[int, int]:
    """Coarse timer field (common to both packets) for byte1/byte2.

    Uses the T-OFF delta if armed; otherwise the T-ON one.
    Returns (extra bits for byte1, extra bits for byte2).
    """
    delta = timer_off_min if timer_off_min is not None else timer_on_min
    r = _round30(delta)
    horas = r // 60
    extra_b1 = 0x80  # bit7: timer enabled
    if r % 60 == 30:
        extra_b1 |= 0x10  # bit4: half hour
    extra_b1 |= ((horas // 10) & 0x03) << 5  # bits 5-6: tens of hours (0-2)
    extra_b2 = horas % 10  # bits 0-3: hour units
    return extra_b1, extra_b2


def _validar_timer(nombre: str, minutos: int | None) -> None:
    if minutos is None:
        return
    if not isinstance(minutos, int) or isinstance(minutos, bool) or not (
        TIMER_MIN_MINUTOS <= minutos <= TIMER_MAX_MINUTOS
    ):
        raise ValueError(
            f"Timer invalido en {nombre}: debe ser un entero entre "
            f"{TIMER_MIN_MINUTOS} y {TIMER_MAX_MINUTOS} minutos "
            f"(recibido {minutos!r})"
        )


def build_state_bytes(
    mode: int,
    power: bool,
    fan: int,
    swing: int,
    temp: int,
    turbo: bool = False,
    xfan: bool = False,
    light: bool = False,
    sleep: bool = False,
    timer_on_min: int | None = None,
    timer_off_min: int | None = None,
) -> list[int] | list[list[int]]:
    """Build the Gree protocol state bytes.

    Without timers, returns the usual 8 bytes (a single frame, byte1.7=0).
    With any timer armed (deltas in minutes, 1..1439), returns a list of
    TWO 8-byte packets [packet1, packet2].
    """
    _validar_timer("timer_on_min", timer_on_min)
    _validar_timer("timer_off_min", timer_off_min)

    mode, fan, temp = normalize(mode, fan, temp)
    power_bit = 1 if power else 0
    swing_auto = 1 if swing in SWING_OSCILLATING else 0

    b0 = (
        (mode & 0x07)
        | (power_bit << 3)
        | ((fan & 0x03) << 4)
        | (swing_auto << 6)
        | ((1 if sleep else 0) << 7)
    )
    b1 = (temp - MIN_TEMP) & 0x0F  # bits 4-7: coarse timer field (0 without timer)
    b2 = (
        ((1 if turbo else 0) << 4)
        | ((1 if light else 0) << 5)
        | (power_bit << 6)  # ModelA: mirrors the power bit
        | ((1 if xfan else 0) << 7)
    )  # bits 0-3: timer hour units (0 without timer)

    if timer_on_min is None and timer_off_min is None:
        state = [b0, b1, b2, 0x50, swing & 0x0F, 0x20, 0x00, 0x00]
        state[7] = _checksum(state) << 4  # low nibble = 0
        return state

    # --- double frame with timer(s) ---------------------------------------
    extra_b1, extra_b2 = _timer_coarse(timer_on_min, timer_off_min)
    b1 |= extra_b1
    b2 |= extra_b2
    d_on = timer_on_min or 0
    d_off = timer_off_min or 0

    # Packet 1 (byte3=0x50): normal state + coarse field
    p1 = [b0, b1, b2, 0x50, swing & 0x0F, 0x20, 0x00, 0x00]
    p1[7] = _checksum(p1) << 4

    # Packet 2 (byte3=0x60): fine deltas + armed flags
    b5 = ((d_off & 0x0F) << 4) | 0x08 | ((d_on >> 8) & 0x03)
    if d_on & 0x400:
        b5 |= 0x04  # bit10 of the T-ON delta (presumed: no capture >17 h)
    flags = (0x01 if timer_off_min is not None else 0) | (
        0x02 if timer_on_min is not None else 0
    )
    p2 = [b0, b1, b2, 0x60, d_on & 0xFF, b5, (d_off >> 4) & 0xFF, 0x00]
    p2[7] = (_checksum(p2) << 4) | flags  # the low nibble does NOT enter the sum

    return [p1, p2]


def _byte_bits_lsb(value: int) -> list[int]:
    return [(value >> i) & 1 for i in range(8)]


def bytes_to_pulses(state: list[int], gap_end: int = GAP_END) -> list[int]:
    """Convert the 8 state bytes into the list of IR pulses (us)."""
    pulses: list[int] = [HDR_MARK, HDR_SPACE]

    bits: list[int] = []
    for byte in state[:4]:
        bits.extend(_byte_bits_lsb(byte))
    bits.extend((0, 1, 0))  # 3-bit connector
    for bit in bits:
        pulses.append(BIT_MARK)
        pulses.append(ONE_SPACE if bit else ZERO_SPACE)
    pulses.append(BIT_MARK)
    pulses.append(GAP_MID)

    for byte in state[4:8]:
        for bit in _byte_bits_lsb(byte):
            pulses.append(BIT_MARK)
            pulses.append(ONE_SPACE if bit else ZERO_SPACE)
    pulses.append(BIT_MARK)
    pulses.append(gap_end)

    return pulses


def packets_to_pulses(packets: list[list[int]]) -> list[int]:
    """Double frame with timer: 280 pulses.

    Packet 1 closes with space 40000 and packet 2 with space 30000.
    """
    pulses = bytes_to_pulses(packets[0], gap_end=GAP_TIMER)
    pulses.extend(bytes_to_pulses(packets[1]))
    return pulses


def pulses_to_tuya_raw(pulses: list[int]) -> str:
    """tuya_raw format: 'raw:' + comma-separated pulses in us."""
    return "raw:" + ",".join(str(p) for p in pulses)


def pulses_to_broadlink_b64(pulses: list[int]) -> str:
    """broadlink_b64 format: 'b64:' + base64 of the Broadlink packet."""
    payload = bytearray()
    for us in pulses:
        tick = round(us * 269 / 8192)
        if tick > 255:
            payload.append(0x00)
            payload.append((tick >> 8) & 0xFF)
            payload.append(tick & 0xFF)
        else:
            payload.append(tick)
    # The length field counts ONLY the pulse bytes; the 0d05 terminator
    # is left out (canonical format of the broadlink library: otherwise
    # the firmware plays back 2 spurious pulses at the end).
    length = len(payload)
    payload.append(0x0D)
    payload.append(0x05)
    packet = bytes((0x26, 0x00, length & 0xFF, (length >> 8) & 0xFF)) + bytes(payload)
    return "b64:" + base64.b64encode(packet).decode("ascii")


def encode(settings: dict, formato: str) -> str:
    """Generate the final code for remote.send_command.

    settings: mode/fan/swing as protocol integers, power/turbo/xfan/light/sleep
    as bool, temp as an integer in C, and timer_on_min/timer_off_min as optional
    deltas in minutes (None = timer not armed).
    """
    timer_on_min = settings.get("timer_on_min")
    timer_off_min = settings.get("timer_off_min")
    state = build_state_bytes(
        mode=settings["mode"],
        power=settings["power"],
        fan=settings["fan"],
        swing=settings["swing"],
        temp=settings["temp"],
        turbo=settings.get("turbo", False),
        xfan=settings.get("xfan", False),
        light=settings.get("light", False),
        sleep=settings.get("sleep", False),
        timer_on_min=timer_on_min,
        timer_off_min=timer_off_min,
    )
    if timer_on_min is None and timer_off_min is None:
        pulses = bytes_to_pulses(state)
    else:
        pulses = packets_to_pulses(state)
    if formato == FORMATO_TUYA_RAW:
        return pulses_to_tuya_raw(pulses)
    if formato == FORMATO_BROADLINK_B64:
        return pulses_to_broadlink_b64(pulses)
    raise ValueError(f"Formato desconocido: {formato}")
