<div align="center">
  <img width="280" alt="Daitsu logo" src="https://raw.githubusercontent.com/abgagu/hass-daitsu-ir/main/custom_components/daitsu_ir/brand/logo.png">
</div>

# Daitsu IR for Home Assistant

[🇪🇸 Léelo en español](README.es.md)

Custom integration to control **Daitsu** air conditioners (**Gree** protocol, YK1F-style remotes) over **infrared**, through any IR blaster already integrated in Home Assistant as a `remote` entity (Tuya blasters via [localtuya_rc](https://github.com/ClusterM/localtuya_rc), Broadlink RM…).

Unlike solutions based on code databases (SmartIR), this integration **synthesizes the IR frame parametrically**: it encodes the AC's full state (mode, temperature, fan, louvers, turbo, x-fan, light, sleep and timers) bit by bit, checksum included, on every transmission. Any combination of settings is possible without having "learned" it first.

> UI texts are available in English and Spanish.

## Features

- **One `climate` entity** per AC: off / cool / heat / dry / fan / auto, 16–30 °C, fan speed (auto/low/medium/high), louvers (oscillate + 5 fixed positions).
- **4 switches** per AC: Turbo, X-Fan (anti-mold drying), display Light and Sleep.
- **Atomic `daitsu_ir.set_state` service**: applies any combination of settings in **a single IR frame** — ideal for scenes and automations.
- **The AC's native timers at a specific time of day** (`timer_on` / `timer_off`): the integration converts the time to the minute countdown the protocol understands, retransmits it in every frame while armed (just like the physical remote) and reflects the firing in Home Assistant without emitting IR. Physical-remote semantics: `timer_off` is **recurring** (repeats daily at that time until cancelled), `timer_on` is one-shot, and the last configured time of each timer is **remembered** even when disarmed (the card offers it as the initial value).
- **Bundled Lovelace card** (`www/daitsu-remote-card.js`): a remote-control replica with LCD display, full button pad and timer controls.
- Optimistic state with restore across restarts (`RestoreEntity`). No cloud, no dependencies.

## Requirements

- Home Assistant 2026.7 or newer.
- An IR blaster with line of sight to the AC, exposed in Home Assistant as a `remote.*` entity:
  - Tuya WiFi blasters → [localtuya_rc](https://github.com/ClusterM/localtuya_rc)
  - Broadlink RM → official [Broadlink](https://www.home-assistant.io/integrations/broadlink/) integration
- HACS installed (optional but recommended).

## Installation

### HACS (recommended)

Make sure [HACS](https://hacs.xyz/) is installed, then click this button:

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=abgagu&repository=hass-daitsu-ir&category=integration)

1. Click **Add**.
2. Click the **Download** button at the bottom right.
3. Restart Home Assistant.
4. Set up the integration (see [Configuration](#configuration)).

<details>
<summary>Add the repository to HACS manually</summary>

1. Open HACS in Home Assistant.
2. Click the `...` at the top right → **Custom repositories**.
3. Add the URL `https://github.com/abgagu/hass-daitsu-ir`.
4. Category: **Integration**, then click Add.
5. Search for "Daitsu IR" in HACS and click **Download**.
6. Restart Home Assistant.

</details>

<details>
<summary>Fully manual installation (without HACS)</summary>

1. Copy this repository's `custom_components/daitsu_ir/` folder into `<config>/custom_components/` of your Home Assistant installation.
2. Restart Home Assistant.

</details>

### Remote-control card (optional)

HACS only installs the integration; the card is copied once by hand:

1. Copy `www/daitsu-remote-card.js` into the `<config>/www/` folder of your installation.
2. Go to **Settings → Dashboards → ⋮ → Resources → Add resource** and add `/local/daitsu-remote-card.js` as a **JavaScript module** (if you don't see the Resources menu, enable advanced mode in your user profile).
3. Add the card to your dashboard:
   ```yaml
   type: custom:daitsu-remote-card
   entity: climate.my_ac
   ```

## Configuration

With the integration installed and Home Assistant restarted, click this button:

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=daitsu_ir)

(or go to **Settings → Devices & Services → Add Integration → Daitsu IR**). For each AC:

| Field | Description |
|---|---|
| Name | Device name (e.g. "Bedroom AC") |
| Remote entity | The blaster that points at that AC (`remote.*`) |
| Format | `tuya_raw` (Tuya/localtuya_rc blasters) or `broadlink_b64` (Broadlink RM) |

Repeat the setup for each AC (for instance, one per room, each with its own blaster).

## The `daitsu_ir.set_state` service

All fields are optional; omitted ones keep their current value. **A single frame** with the resulting state is transmitted.

```yaml
action: daitsu_ir.set_state
target:
  entity_id: climate.my_ac
data:
  power: true
  hvac_mode: cool
  temperature: 24
  fan_mode: bajo            # auto | bajo (low) | medio (medium) | alto (high)
  swing_mode: arriba        # oscilar | arriba | medio-arriba | medio | medio-abajo | abajo
  turbo: false
  xfan: false
  light: false
  sleep: true
  timer_off: "01:30:00"     # the AC will turn itself off at 1:30, daily, until cancelled
  # timer_on: "07:45:00"
  # cancelar_timer_on: true
  # cancelar_timer_off: true
```

> Note: `fan_mode` / `swing_mode` values (and the `cancelar_timer_*` field names) are Spanish identifiers, kept stable because they are part of the integration's public API.

## Protocol notes

8-byte Gree protocol (LSB-first, two blocks with a `010` connector and a 20 ms gap), compatible with the [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) mapping (`ir_Gree`). Timers use the **double-packet** format (delta in minutes + a coarse field rounded to 30 min), reverse-engineered on a real Daitsu unit with a YK1F remote and verified byte by byte against captures (see `tests/test_encoder.py`). Useful details:

- A frame without timers **cancels** any timer pending in the AC; that's why, while a timer is armed, the integration retransmits both deltas in every frame.
- In *auto* mode the protocol forces 25 °C and in *dry* mode the fan is forced to low (the remote's own convention).
- X-Fan also travels in the power-off frame (its use case: drying the coil after turning off).

## Support

If something doesn't work or you want to request an improvement, open an issue on [GitHub](https://github.com/abgagu/hass-daitsu-ir/issues).

## Credits

Developed by reverse engineering real hardware. Bit map cross-checked against IRremoteESP8266 (the reference project for HVAC IR protocols).

## License

[MIT](LICENSE)
