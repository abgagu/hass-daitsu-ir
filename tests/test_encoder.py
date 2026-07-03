"""Verificador standalone del encoder IR Daitsu/Gree.

Sin pytest: asserts + print. Importa encoder.py via importlib desde su ruta.
Ejecutar: python3 tests/test_encoder.py
"""
import base64
import importlib.util
import os
import random
import sys

ENCODER_PATH = os.path.abspath(
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..", "custom_components", "daitsu_ir", "encoder.py",
    )
)

spec = importlib.util.spec_from_file_location("daitsu_encoder", ENCODER_PATH)
enc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(enc)

FAILS = []


def check(nombre, cond, detalle=""):
    if cond:
        print(f"  OK   {nombre}")
    else:
        print(f"  FAIL {nombre} {detalle}")
        FAILS.append(f"{nombre} {detalle}")


def hexs(state):
    return " ".join(f"{b:02X}" for b in state)


def checksum_ok(state):
    b = state
    esperado = (
        10
        + (b[0] & 0x0F) + (b[1] & 0x0F) + (b[2] & 0x0F) + (b[3] & 0x0F)
        + (b[4] >> 4) + (b[5] >> 4) + (b[6] >> 4)
    ) & 0x0F
    return esperado == (b[7] >> 4)


# ---------------------------------------------------------------------------
print("1. Golden states (bytes exactos)")

# (a) cool/on/fan low/swing arriba/28C/todo off
state_a = enc.build_state_bytes(
    mode=enc.MODE_COOL, power=True, fan=enc.FAN_LOW,
    swing=enc.SWING_UP, temp=28,
)
GOLD_A = [0x19, 0x0C, 0x40, 0x50, 0x02, 0x20, 0x00, 0x10]
check("(a) 28C on", state_a == GOLD_A, f"-> {hexs(state_a)}")

# (b) igual pero power off
state_b = enc.build_state_bytes(
    mode=enc.MODE_COOL, power=False, fan=enc.FAN_LOW,
    swing=enc.SWING_UP, temp=28,
)
GOLD_B = [0x11, 0x0C, 0x00, 0x50, 0x02, 0x20, 0x00, 0x90]
check("(b) 28C off", state_b == GOLD_B, f"-> {hexs(state_b)}")

# (c) cool/on/low/arriba/24C/luz on
state_c = enc.build_state_bytes(
    mode=enc.MODE_COOL, power=True, fan=enc.FAN_LOW,
    swing=enc.SWING_UP, temp=24, light=True,
)
GOLD_C = [0x19, 0x08, 0x60, 0x50, 0x02, 0x20, 0x00, 0xD0]
check("(c) 24C luz", state_c == GOLD_C, f"-> {hexs(state_c)}")

# (d) cool/on/fan auto/abajo/24C/luz on
state_d = enc.build_state_bytes(
    mode=enc.MODE_COOL, power=True, fan=enc.FAN_AUTO,
    swing=enc.SWING_DOWN, temp=24, light=True,
)
GOLD_D = [0x09, 0x08, 0x60, 0x50, 0x06, 0x20, 0x00, 0xD0]
check("(d) fan auto abajo", state_d == GOLD_D, f"-> {hexs(state_d)}")

# ---------------------------------------------------------------------------
print("2. Sleep -> bit7 de byte0")

state_sleep = enc.build_state_bytes(
    mode=enc.MODE_COOL, power=True, fan=enc.FAN_LOW,
    swing=enc.SWING_UP, temp=28, sleep=True,
)
check("sleep byte0", state_sleep[0] == 0x99, f"-> {state_sleep[0]:02X}")
check("sleep resto igual que (a)", state_sleep[1:7] == GOLD_A[1:7],
      f"-> {hexs(state_sleep)}")
check("sleep checksum valido", checksum_ok(state_sleep), f"-> {hexs(state_sleep)}")

# ---------------------------------------------------------------------------
print("3. Turbo (byte2 bit4) y xfan (byte2 bit7)")

state_turbo = enc.build_state_bytes(
    mode=enc.MODE_COOL, power=True, fan=enc.FAN_LOW,
    swing=enc.SWING_UP, temp=28, turbo=True,
)
check("turbo bit4", state_turbo[2] & 0x10 == 0x10, f"-> b2={state_turbo[2]:02X}")
check("turbo resto b2 = (a)|bit4", state_turbo[2] == (GOLD_A[2] | 0x10),
      f"-> b2={state_turbo[2]:02X}")
check("turbo demas bytes = (a)", state_turbo[:2] == GOLD_A[:2]
      and state_turbo[3:7] == GOLD_A[3:7], f"-> {hexs(state_turbo)}")
check("turbo checksum valido", checksum_ok(state_turbo), f"-> {hexs(state_turbo)}")

state_xfan = enc.build_state_bytes(
    mode=enc.MODE_COOL, power=True, fan=enc.FAN_LOW,
    swing=enc.SWING_UP, temp=28, xfan=True,
)
check("xfan bit7", state_xfan[2] & 0x80 == 0x80, f"-> b2={state_xfan[2]:02X}")
check("xfan resto b2 = (a)|bit7", state_xfan[2] == (GOLD_A[2] | 0x80),
      f"-> b2={state_xfan[2]:02X}")
check("xfan demas bytes = (a)", state_xfan[:2] == GOLD_A[:2]
      and state_xfan[3:7] == GOLD_A[3:7], f"-> {hexs(state_xfan)}")
check("xfan checksum valido", checksum_ok(state_xfan), f"-> {hexs(state_xfan)}")

# ---------------------------------------------------------------------------
print("4. Oscilacion vs posicion fija")

state_osc = enc.build_state_bytes(
    mode=enc.MODE_COOL, power=True, fan=enc.FAN_LOW,
    swing=enc.SWING_FULL, temp=28,
)
check("oscilar byte4 nibble bajo = 1", state_osc[4] & 0x0F == 1,
      f"-> b4={state_osc[4]:02X}")
check("oscilar byte0 bit6 = 1", state_osc[0] & 0x40 == 0x40,
      f"-> b0={state_osc[0]:02X}")
check("oscilar checksum valido", checksum_ok(state_osc), f"-> {hexs(state_osc)}")

state_fija = enc.build_state_bytes(
    mode=enc.MODE_COOL, power=True, fan=enc.FAN_LOW,
    swing=enc.SWING_DOWN, temp=28,
)
check("fija abajo byte4 = 06", state_fija[4] == 0x06, f"-> b4={state_fija[4]:02X}")
check("fija abajo byte0 bit6 = 0", state_fija[0] & 0x40 == 0,
      f"-> b0={state_fija[0]:02X}")
check("fija checksum valido", checksum_ok(state_fija), f"-> {hexs(state_fija)}")

# ---------------------------------------------------------------------------
print("5. Checksum en 20 estados aleatorios (semilla fija)")

rng = random.Random(20260703)
MODES = [enc.MODE_AUTO, enc.MODE_COOL, enc.MODE_DRY, enc.MODE_FAN, enc.MODE_HEAT]
FANS = [enc.FAN_AUTO, enc.FAN_LOW, enc.FAN_MEDIUM, enc.FAN_HIGH]
SWINGS = [
    enc.SWING_LAST, enc.SWING_FULL, enc.SWING_UP, enc.SWING_MID_UP,
    enc.SWING_MID, enc.SWING_MID_DOWN, enc.SWING_DOWN,
    enc.SWING_OSC_LOW, enc.SWING_OSC_MID, enc.SWING_OSC_HIGH,
]
todos_ok = True
for i in range(20):
    st = enc.build_state_bytes(
        mode=rng.choice(MODES),
        power=rng.random() < 0.5,
        fan=rng.choice(FANS),
        swing=rng.choice(SWINGS),
        temp=rng.randint(16, 30),
        turbo=rng.random() < 0.5,
        xfan=rng.random() < 0.5,
        light=rng.random() < 0.5,
        sleep=rng.random() < 0.5,
    )
    if not checksum_ok(st):
        todos_ok = False
        print(f"  FAIL checksum aleatorio #{i}: {hexs(st)}")
        FAILS.append(f"checksum aleatorio #{i}: {hexs(st)}")
check("20 checksums aleatorios", todos_ok)

# ---------------------------------------------------------------------------
print("6. Estructura de pulsos para el estado (a)")

pulses = enc.bytes_to_pulses(state_a)
check("header 9000,4500", pulses[:2] == [9000, 4500], f"-> {pulses[:4]}")
check("cierre 30000", pulses[-1] == 30000, f"-> {pulses[-2:]}")

# Longitud: 2 (header) + 35 bits * 2 (32 + conector 010) + 2 (mark+gap 20000)
#           + 32 bits * 2 + 2 (mark+30000) = 140
check("longitud 140", len(pulses) == 140, f"-> {len(pulses)}")

gaps = [p for p in pulses if 19000 <= p <= 21000]
check("un unico gap ~20000", gaps == [20000], f"-> {gaps}")
idx_gap = pulses.index(20000)
check("gap tras bloque 1 (pos 73)", idx_gap == 2 + 35 * 2 + 1, f"-> idx {idx_gap}")
check("mark antes del gap", pulses[idx_gap - 1] == 610,
      f"-> {pulses[idx_gap - 1]}")

# Conector 0,1,0 tras los 32 bits del bloque 1
con = [pulses[2 + 32 * 2 + 1], pulses[2 + 33 * 2 + 1], pulses[2 + 34 * 2 + 1]]
check("conector 010", con == [610, 1665, 610], f"-> {con}")

# ---------------------------------------------------------------------------
print("7. Formatos tuya_raw y broadlink_b64")

tuya = enc.encode(
    {"mode": enc.MODE_COOL, "power": True, "fan": enc.FAN_LOW,
     "swing": enc.SWING_UP, "temp": 28},
    enc.FORMATO_TUYA_RAW,
)
check("tuya_raw prefijo", tuya.startswith("raw:9000,4500"), f"-> {tuya[:24]}")

blk = enc.encode(
    {"mode": enc.MODE_COOL, "power": True, "fan": enc.FAN_LOW,
     "swing": enc.SWING_UP, "temp": 28},
    enc.FORMATO_BROADLINK_B64,
)
# Nota: el 3er caracter base64 codifica los 2 bits altos del byte bajo de la
# longitud (aqui 148 = 0x94 -> 'C'); "JgA" solo ocurre con longitudes cuyo
# byte bajo < 64, no es propiedad del formato Broadlink. Se verifica el
# prefijo real (0x26 0x00) y la coherencia de longitud mas abajo.
check("broadlink prefijo b64:Jg", blk.startswith("b64:Jg"), f"-> {blk[:12]}")

packet = base64.b64decode(blk[len("b64:"):])
check("cabecera 0x26 0x00", packet[0] == 0x26 and packet[1] == 0x00,
      f"-> {packet[:2].hex()}")
longitud = int.from_bytes(packet[2:4], "little")
# El campo len cuenta solo los bytes de pulsos: excluye cabecera (4) y 0d05 (2)
check("longitud little-endian coherente", longitud == len(packet) - 6,
      f"-> campo {longitud}, real {len(packet) - 6}")
check("termina en 0x0d 0x05", packet[-2:] == b"\x0d\x05",
      f"-> {packet[-2:].hex()}")

# ---------------------------------------------------------------------------
print("8. Convenciones: auto->25C, dry->fan low")

state_auto = enc.build_state_bytes(
    mode=enc.MODE_AUTO, power=True, fan=enc.FAN_HIGH,
    swing=enc.SWING_UP, temp=18,
)
check("auto fuerza 25C", state_auto[1] & 0x0F == 25 - 16,
      f"-> b1={state_auto[1]:02X}")

state_dry = enc.build_state_bytes(
    mode=enc.MODE_DRY, power=True, fan=enc.FAN_HIGH,
    swing=enc.SWING_UP, temp=24,
)
check("dry fuerza fan low", (state_dry[0] >> 4) & 0x03 == enc.FAN_LOW,
      f"-> b0={state_dry[0]:02X}")

# ---------------------------------------------------------------------------
print("9. Timers (golden vectors de capturas reales; deltas en minutos)")

# Estado base de las capturas: cool, fan low, swing arriba, 28C, todo off
BASE_TIMER = dict(mode=enc.MODE_COOL, fan=enc.FAN_LOW, swing=enc.SWING_UP, temp=28)

TIMER_VECTORS = [
    # (nombre, extra kwargs, paquete1 esperado, paquete2 esperado)
    ("V1 on  T-OFF=60", dict(power=True, timer_off_min=60),
     [0x19, 0x8C, 0x41, 0x50, 0x02, 0x20, 0x00, 0x20],
     [0x19, 0x8C, 0x41, 0x60, 0x00, 0xC8, 0x03, 0xC1]),
    ("V2 on  T-OFF=240", dict(power=True, timer_off_min=240),
     [0x19, 0x8C, 0x44, 0x50, 0x02, 0x20, 0x00, 0x50],
     [0x19, 0x8C, 0x44, 0x60, 0x00, 0x08, 0x0F, 0x31]),
    ("V3 off T-ON=30 T-OFF=237", dict(power=False, timer_on_min=30, timer_off_min=237),
     [0x11, 0x8C, 0x04, 0x50, 0x02, 0x20, 0x00, 0xD0],
     [0x11, 0x8C, 0x04, 0x60, 0x1E, 0xD8, 0x0E, 0x93]),
    ("V4 off T-ON=120 T-OFF=234", dict(power=False, timer_on_min=120, timer_off_min=234),
     [0x11, 0x8C, 0x04, 0x50, 0x02, 0x20, 0x00, 0xD0],
     [0x11, 0x8C, 0x04, 0x60, 0x78, 0xA8, 0x0E, 0xC3]),
    ("V5 off T-ON=480 T-OFF=233", dict(power=False, timer_on_min=480, timer_off_min=233),
     [0x11, 0x8C, 0x04, 0x50, 0x02, 0x20, 0x00, 0xD0],
     [0x11, 0x8C, 0x04, 0x60, 0xE0, 0x99, 0x0E, 0x23]),
    ("V6 off T-ON=479", dict(power=False, timer_on_min=479),
     [0x11, 0x8C, 0x08, 0x50, 0x02, 0x20, 0x00, 0x10],
     [0x11, 0x8C, 0x08, 0x60, 0xDF, 0x09, 0x00, 0xC2]),
]
for nombre, extra, gold1, gold2 in TIMER_VECTORS:
    p1, p2 = enc.build_state_bytes(**BASE_TIMER, **extra)
    check(f"{nombre} P1", p1 == gold1, f"-> {hexs(p1)} (esperado {hexs(gold1)})")
    check(f"{nombre} P2", p2 == gold2, f"-> {hexs(p2)} (esperado {hexs(gold2)})")

# V7: sin timers, build_state_bytes devuelve UNA trama identica a la de siempre
v7 = enc.build_state_bytes(**BASE_TIMER, power=True)
check("V7 sin timers = golden (a)", v7 == GOLD_A, f"-> {hexs(v7)}")

# Estructura de pulsos de la trama doble: 280 pulsos, gaps 40000/30000
packs = enc.build_state_bytes(**BASE_TIMER, power=True, timer_off_min=60)
pulses2 = enc.packets_to_pulses(packs)
check("doble: 280 pulsos", len(pulses2) == 280, f"-> {len(pulses2)}")
check("doble: header paquete 1", pulses2[:2] == [9000, 4500],
      f"-> {pulses2[:2]}")
check("doble: cierre paquete 1 = 40000", pulses2[139] == 40000,
      f"-> {pulses2[137:141]}")
check("doble: header paquete 2", pulses2[140:142] == [9000, 4500],
      f"-> {pulses2[140:142]}")
check("doble: cierre final 30000", pulses2[-1] == 30000, f"-> {pulses2[-2:]}")
check("doble: dos gaps 20000", pulses2.count(20000) == 2,
      f"-> {pulses2.count(20000)}")
check("doble: un unico gap 40000", pulses2.count(40000) == 1,
      f"-> {pulses2.count(40000)}")

# Sin timer la estructura sigue siendo la de siempre (140 pulsos, 1 header)
pulses_plana = enc.bytes_to_pulses(enc.build_state_bytes(**BASE_TIMER, power=True))
check("sin timer: 140 pulsos", len(pulses_plana) == 140, f"-> {len(pulses_plana)}")
check("sin timer: identica a la del estado (a)", pulses_plana == pulses,
      "-> difiere de la trama de la seccion 6")

# Checksums en ambos paquetes para 10 combinaciones aleatorias estado+timers
rng_t = random.Random(20260704)
timers_ok = True
for i in range(10):
    con_on = rng_t.random() < 0.5
    con_off = rng_t.random() < 0.5
    if not con_on and not con_off:
        con_off = True  # al menos un timer armado para forzar trama doble
    kwargs = dict(
        mode=rng_t.choice(MODES),
        power=rng_t.random() < 0.5,
        fan=rng_t.choice(FANS),
        swing=rng_t.choice(SWINGS),
        temp=rng_t.randint(16, 30),
        turbo=rng_t.random() < 0.5,
        xfan=rng_t.random() < 0.5,
        light=rng_t.random() < 0.5,
        sleep=rng_t.random() < 0.5,
        timer_on_min=rng_t.randint(1, 1439) if con_on else None,
        timer_off_min=rng_t.randint(1, 1439) if con_off else None,
    )
    tp1, tp2 = enc.build_state_bytes(**kwargs)
    for etiqueta, paquete, b3 in (("P1", tp1, 0x50), ("P2", tp2, 0x60)):
        if paquete[3] != b3:
            timers_ok = False
            print(f"  FAIL byte3 {etiqueta} aleatorio #{i}: {hexs(paquete)}")
            FAILS.append(f"byte3 timer aleatorio #{i} {etiqueta}: {hexs(paquete)}")
        if not checksum_ok(paquete):
            timers_ok = False
            print(f"  FAIL checksum {etiqueta} timer aleatorio #{i}: {hexs(paquete)}")
            FAILS.append(f"checksum timer aleatorio #{i} {etiqueta}: {hexs(paquete)}")
check("10 checksums aleatorios con timers (ambos paquetes)", timers_ok)

# encode() con timer produce trama doble en tuya_raw
tuya2 = enc.encode({**{"mode": enc.MODE_COOL, "power": True, "fan": enc.FAN_LOW,
                       "swing": enc.SWING_UP, "temp": 28},
                    "timer_off_min": 60}, enc.FORMATO_TUYA_RAW)
check("encode timer tuya_raw 280 valores",
      len(tuya2[len("raw:"):].split(",")) == 280, f"-> {tuya2[:32]}")

# Validacion de rango 1..1439
rangos_ok = True
for invalido in (0, -1, 1440, 100000):
    try:
        enc.build_state_bytes(**BASE_TIMER, power=True, timer_on_min=invalido)
        rangos_ok = False
        print(f"  FAIL no salto ValueError con timer_on_min={invalido}")
        FAILS.append(f"validacion timer {invalido}")
    except ValueError:
        pass
check("rango timers 1..1439 validado", rangos_ok)

# ---------------------------------------------------------------------------
print()
if FAILS:
    print(f"RESULTADO: FALLOS ({len(FAILS)})")
    for f in FAILS:
        print(f"  - {f}")
    sys.exit(1)
print("RESULTADO: TODO OK")
