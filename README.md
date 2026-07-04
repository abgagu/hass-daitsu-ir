# Daitsu IR para Home Assistant

Integración custom para controlar aires acondicionados **Daitsu** (protocolo **Gree**, mandos tipo YK1F) por **infrarrojos**, a través de cualquier blaster IR ya integrado en Home Assistant como entidad `remote` (blasters Tuya vía [localtuya_rc](https://github.com/ClusterM/localtuya_rc), Broadlink RM…).

A diferencia de las soluciones basadas en bases de datos de códigos (SmartIR), esta integración **genera la trama IR paramétricamente**: codifica el estado completo del aire (modo, temperatura, ventilador, deflectores, turbo, x-fan, luz, sleep y temporizadores) bit a bit, con checksum, en cada envío. Cualquier combinación de ajustes es posible sin haberla "aprendido" antes.

> *English: custom integration for Daitsu (Gree-protocol) air conditioners over IR. It synthesizes the full Gree state frame parametrically (no code database needed) and ships a remote-control-style Lovelace card. UI texts are in Spanish and English.*

## Características

- **Entidad `climate`** por AC: off / frío / calor / seco / ventilador / auto, 16–30 °C, ventilador (auto/bajo/medio/alto), deflectores (oscilar + 5 posiciones fijas).
- **4 switches** por AC: Turbo, X-Fan (secado anti-moho), Luz del display y Sleep.
- **Servicio atómico `daitsu_ir.set_state`**: aplica cualquier combinación de ajustes en **una sola trama IR** — ideal para escenas y automatizaciones.
- **Temporizadores nativos del AC a hora concreta** (`timer_on` / `timer_off`): la integración convierte la hora a la cuenta atrás en minutos que entiende el protocolo, la retransmite en cada trama mientras esté armada (como hace el mando físico) y refleja el disparo en Home Assistant sin emitir IR. Semántica de mando físico: el `timer_off` es **recurrente** (se repite cada día a esa hora hasta cancelarlo), el `timer_on` es de un solo uso, y la última hora configurada de cada timer queda **recordada** aunque se desarme (la card la ofrece como valor inicial).
- **Card Lovelace incluida** (`www/daitsu-remote-card.js`): réplica de mando a distancia con display LCD, botonera completa y controles de temporizador.
- Estado optimista con restauración tras reinicios (`RestoreEntity`). Sin nube, sin dependencias.

## Instalación

### HACS (repositorio custom)
1. HACS → Integraciones → ⋮ → *Repositorios personalizados* → añade esta URL (categoría *Integration*).
2. Instala **Daitsu IR** y reinicia Home Assistant.

### Manual
Copia `custom_components/daitsu_ir/` a tu carpeta `config/custom_components/` y reinicia.

### Card (opcional)
1. Copia `www/daitsu-remote-card.js` a `config/www/`.
2. Ajustes → Paneles → Recursos → añade `/local/daitsu-remote-card.js?v=1.1.0` como *módulo JavaScript*.
3. En tu dashboard:
   ```yaml
   type: custom:daitsu-remote-card
   entity: climate.mi_aire
   ```

## Configuración

Ajustes → Dispositivos y servicios → **Añadir integración** → *Daitsu IR*. Por cada AC:

| Campo | Descripción |
|---|---|
| Nombre | Nombre del dispositivo (p. ej. «Aire Dormitorio») |
| Entidad remote | El blaster que ve a ese AC (`remote.*`) |
| Formato | `tuya_raw` (blasters Tuya/localtuya_rc) o `broadlink_b64` (Broadlink RM) |

## Servicio `daitsu_ir.set_state`

Todos los campos son opcionales; los no indicados conservan su valor. Se emite **una única trama** con el estado resultante.

```yaml
action: daitsu_ir.set_state
target:
  entity_id: climate.mi_aire
data:
  power: true
  hvac_mode: cool
  temperature: 24
  fan_mode: bajo
  swing_mode: arriba        # oscilar | arriba | medio-arriba | medio | medio-abajo | abajo
  turbo: false
  xfan: false
  light: false
  sleep: true
  timer_off: "01:30:00"     # el AC se apagará solo a la 1:30, cada día, hasta cancelarlo
  # timer_on: "07:45:00"
  # cancelar_timer_on: true
  # cancelar_timer_off: true
```

## Notas del protocolo

Protocolo Gree de 8 bytes (LSB-first, dos bloques con conector `010` y gap de 20 ms), compatible con el mapeo de [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) (`ir_Gree`). Los temporizadores usan el formato de **doble paquete** (delta en minutos + campo grueso redondeado a 30 min), obtenido por ingeniería inversa sobre un Daitsu real con mando YK1F y verificado byte a byte con capturas (véase `tests/test_encoder.py`). Detalles útiles:

- Una trama sin temporizador **cancela** cualquier temporizador pendiente en el AC; por eso, mientras haya un timer armado, la integración retransmite ambos deltas en cada trama.
- En modo *auto* el protocolo fija 25 °C y en *seco* el ventilador bajo (convención del propio mando).
- X-Fan viaja también en la trama de apagado (su caso de uso: secar la batería al apagar).

## Créditos

Desarrollado con ingeniería inversa sobre hardware real. Mapa de bits contrastado con IRremoteESP8266 (proyecto de referencia para protocolos IR de climatización).

## Licencia

[MIT](LICENSE)
