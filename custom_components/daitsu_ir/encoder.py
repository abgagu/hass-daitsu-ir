"""Codificador IR para AA Daitsu (protocolo Gree, mando YK1F).

Python puro, sin dependencias de Home Assistant: testeable standalone.

Estado = 8 bytes, bits emitidos LSB-first por byte.
Trama IR (microsegundos):
  header [9000, 4500];
  bytes 0-3 (32 bits, cada bit = mark 610 + space 610/1665);
  conector de 3 bits 0,1,0 (como bits normales);
  mark 610 + space 20000;
  bytes 4-7 (32 bits);
  cierre mark 610 + space 30000.

Timers (protocolo descifrado empiricamente con capturas del AC real):
son DELTAS EN MINUTOS (cuenta atras desde la emision, max ~24 h). Sin
timers se emite UNA trama como la de arriba (byte1.7=0); una trama plana
CANCELA cualquier timer pendiente en el AC. Con algun timer armado se
emiten DOS paquetes de 8 bytes seguidos (280 pulsos): el paquete 1
(byte3=0x50) lleva el estado normal mas el campo grueso de horas y cierra
con space 40000; el paquete 2 (byte3=0x60) lleva los deltas finos en
bytes 4-6 y los flags de armado en el nibble bajo de byte7, y cierra con
space 30000.
"""
from __future__ import annotations

import base64

# Tiempos (us)
HDR_MARK = 9000
HDR_SPACE = 4500
BIT_MARK = 610
ZERO_SPACE = 610
ONE_SPACE = 1665
GAP_MID = 20000
GAP_END = 30000
GAP_TIMER = 40000  # cierre del paquete 1 en tramas dobles con timer

# Modos (byte0 bits 0-2)
MODE_AUTO = 0
MODE_COOL = 1
MODE_DRY = 2
MODE_FAN = 3
MODE_HEAT = 4

# Ventilador (byte0 bits 4-5)
FAN_AUTO = 0
FAN_LOW = 1
FAN_MEDIUM = 2
FAN_HIGH = 3

# Swing vertical (byte4 bits 0-3)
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

# Valores de swing que son oscilantes: fuerzan byte0.bit6 = 1
SWING_OSCILLATING = frozenset((SWING_FULL, SWING_OSC_LOW, SWING_OSC_MID, SWING_OSC_HIGH))

MIN_TEMP = 16
MAX_TEMP = 30

# Timers: deltas en minutos (cuenta atras), rango valido del protocolo
TIMER_MIN_MINUTOS = 1
TIMER_MAX_MINUTOS = 1439  # ~24 h

FORMATO_TUYA_RAW = "tuya_raw"
FORMATO_BROADLINK_B64 = "broadlink_b64"


def normalize(mode: int, fan: int, temp: int) -> tuple[int, int, int]:
    """Convenciones del protocolo: auto fuerza 25 C; dry fuerza ventilador low."""
    if mode == MODE_AUTO:
        temp = 25
    if mode == MODE_DRY:
        fan = FAN_LOW
    temp = max(MIN_TEMP, min(MAX_TEMP, int(temp)))
    return mode, fan, temp


def _checksum(b: list[int]) -> int:
    """Checksum estandar Gree (nibble alto de byte7; byte7 NO entra en la suma)."""
    return (
        10
        + (b[0] & 0x0F) + (b[1] & 0x0F) + (b[2] & 0x0F) + (b[3] & 0x0F)
        + (b[4] >> 4) + (b[5] >> 4) + (b[6] >> 4)
    ) & 0x0F


def _round30(minutos: int) -> int:
    """Redondea a la media hora MAS CERCANA (empates hacia arriba)."""
    return ((minutos + 15) // 30) * 30


def _timer_coarse(timer_on_min: int | None, timer_off_min: int | None) -> tuple[int, int]:
    """Campo grueso de timer (comun a los dos paquetes) para byte1/byte2.

    Usa el delta del T-OFF si esta armado; si no, el del T-ON.
    Devuelve (bits extra de byte1, bits extra de byte2).
    """
    delta = timer_off_min if timer_off_min is not None else timer_on_min
    r = _round30(delta)
    horas = r // 60
    extra_b1 = 0x80  # bit7: timer habilitado
    if r % 60 == 30:
        extra_b1 |= 0x10  # bit4: media hora
    extra_b1 |= ((horas // 10) & 0x03) << 5  # bits 5-6: decenas de horas (0-2)
    extra_b2 = horas % 10  # bits 0-3: unidades de hora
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
    """Construye los bytes de estado del protocolo Gree.

    Sin timers devuelve los 8 bytes de siempre (una unica trama, byte1.7=0).
    Con algun timer armado (deltas en minutos, 1..1439) devuelve una lista
    de DOS paquetes de 8 bytes [paquete1, paquete2].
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
    b1 = (temp - MIN_TEMP) & 0x0F  # bits 4-7: campo grueso de timer (0 sin timer)
    b2 = (
        ((1 if turbo else 0) << 4)
        | ((1 if light else 0) << 5)
        | (power_bit << 6)  # ModelA: replica el bit de power
        | ((1 if xfan else 0) << 7)
    )  # bits 0-3: unidades de hora del timer (0 sin timer)

    if timer_on_min is None and timer_off_min is None:
        state = [b0, b1, b2, 0x50, swing & 0x0F, 0x20, 0x00, 0x00]
        state[7] = _checksum(state) << 4  # nibble bajo = 0
        return state

    # --- trama doble con timer(s) ---------------------------------------
    extra_b1, extra_b2 = _timer_coarse(timer_on_min, timer_off_min)
    b1 |= extra_b1
    b2 |= extra_b2
    d_on = timer_on_min or 0
    d_off = timer_off_min or 0

    # Paquete 1 (byte3=0x50): estado normal + campo grueso
    p1 = [b0, b1, b2, 0x50, swing & 0x0F, 0x20, 0x00, 0x00]
    p1[7] = _checksum(p1) << 4

    # Paquete 2 (byte3=0x60): deltas finos + flags de armado
    b5 = ((d_off & 0x0F) << 4) | 0x08 | ((d_on >> 8) & 0x03)
    if d_on & 0x400:
        b5 |= 0x04  # bit10 del delta T-ON (presunto: sin captura >17 h)
    flags = (0x01 if timer_off_min is not None else 0) | (
        0x02 if timer_on_min is not None else 0
    )
    p2 = [b0, b1, b2, 0x60, d_on & 0xFF, b5, (d_off >> 4) & 0xFF, 0x00]
    p2[7] = (_checksum(p2) << 4) | flags  # el nibble bajo NO entra en la suma

    return [p1, p2]


def _byte_bits_lsb(value: int) -> list[int]:
    return [(value >> i) & 1 for i in range(8)]


def bytes_to_pulses(state: list[int], gap_end: int = GAP_END) -> list[int]:
    """Convierte los 8 bytes de estado en la lista de pulsos IR (us)."""
    pulses: list[int] = [HDR_MARK, HDR_SPACE]

    bits: list[int] = []
    for byte in state[:4]:
        bits.extend(_byte_bits_lsb(byte))
    bits.extend((0, 1, 0))  # conector de 3 bits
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
    """Trama doble con timer: 280 pulsos.

    El paquete 1 cierra con space 40000 y el paquete 2 con space 30000.
    """
    pulses = bytes_to_pulses(packets[0], gap_end=GAP_TIMER)
    pulses.extend(bytes_to_pulses(packets[1]))
    return pulses


def pulses_to_tuya_raw(pulses: list[int]) -> str:
    """Formato tuya_raw: 'raw:' + pulsos en us separados por comas."""
    return "raw:" + ",".join(str(p) for p in pulses)


def pulses_to_broadlink_b64(pulses: list[int]) -> str:
    """Formato broadlink_b64: 'b64:' + base64 del paquete Broadlink."""
    payload = bytearray()
    for us in pulses:
        tick = round(us * 269 / 8192)
        if tick > 255:
            payload.append(0x00)
            payload.append((tick >> 8) & 0xFF)
            payload.append(tick & 0xFF)
        else:
            payload.append(tick)
    # El campo de longitud cuenta SOLO los bytes de pulsos; el terminador
    # 0d05 queda fuera (formato canonico de la libreria broadlink: de lo
    # contrario el firmware reproduce 2 pulsos espurios al final).
    length = len(payload)
    payload.append(0x0D)
    payload.append(0x05)
    packet = bytes((0x26, 0x00, length & 0xFF, (length >> 8) & 0xFF)) + bytes(payload)
    return "b64:" + base64.b64encode(packet).decode("ascii")


def encode(settings: dict, formato: str) -> str:
    """Genera el codigo final para remote.send_command.

    settings: mode/fan/swing como enteros del protocolo, power/turbo/xfan/light/sleep
    como bool, temp como entero en C y timer_on_min/timer_off_min como deltas
    opcionales en minutos (None = timer no armado).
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
