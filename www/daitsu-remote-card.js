/*
 * daitsu-remote-card.js — Réplica del mando a distancia Daitsu YK1F
 * para la integración daitsu_ir de Home Assistant (2026.7+).
 *
 * Vanilla JavaScript, un solo fichero, sin dependencias externas (CSP estricta).
 *
 * Config YAML:
 *   type: custom:daitsu-remote-card
 *   entity: climate.aire_salon
 *   name: Salón            # opcional
 */
(() => {
  "use strict";

  const CARD_TAG = "daitsu-remote-card";
  const EDITOR_TAG = "daitsu-remote-card-editor";
  const CARD_VERSION = "1.2.2";

  // translation_key de los switch hermanos que define la integración daitsu_ir
  const SWITCH_KEYS = ["turbo", "xfan", "light", "sleep"];

  // Rutas SVG (Material Design Icons, embebidas — sin CDN)
  const ICON_PATHS = {
    power:
      "M16.56,5.44L15.11,6.89C16.84,7.94 18,9.83 18,12A6,6 0 0,1 12,18A6,6 0 0,1 6,12C6,9.83 7.16,7.94 8.88,6.88L7.44,5.44C5.36,6.88 4,9.28 4,12A8,8 0 0,0 12,20A8,8 0 0,0 20,12C20,9.28 18.64,6.88 16.56,5.44M13,3H11V13H13",
    snowflake:
      "M20.79,13.95L18.46,14.57L16.46,13.44V10.56L18.46,9.43L20.79,10.05L21.31,8.12L19.54,7.65L20,5.88L18.07,5.36L17.45,7.69L15.45,8.82L13,7.38V5.12L14.71,3.41L13.29,2L12,3.29L10.71,2L9.29,3.41L11,5.12V7.38L8.5,8.82L6.5,7.69L5.92,5.36L4,5.88L4.47,7.65L2.7,8.12L3.22,10.05L5.55,9.43L7.55,10.56V13.45L5.55,14.58L3.22,13.96L2.7,15.89L4.47,16.36L4,18.12L5.93,18.64L6.55,16.31L8.55,15.18L11,16.62V18.88L9.29,20.59L10.71,22L12,20.71L13.29,22L14.7,20.59L13,18.88V16.62L15.5,15.17L17.5,16.3L18.12,18.63L20,18.12L19.53,16.35L21.3,15.88L20.79,13.95M9.5,10.56L12,9.11L14.5,10.56V13.44L12,14.89L9.5,13.44V10.56Z",
    fire:
      "M17.66,11.2C17.43,10.9 17.15,10.64 16.89,10.38C16.22,9.78 15.46,9.35 14.82,8.72C13.33,7.26 13,4.85 13.95,3C13,3.23 12.17,3.75 11.46,4.32C8.87,6.4 7.85,10.07 9.07,13.22C9.11,13.32 9.15,13.42 9.15,13.55C9.15,13.77 9,13.97 8.8,14.05C8.57,14.15 8.33,14.09 8.14,13.93C8.08,13.88 8.04,13.83 8,13.76C6.87,12.33 6.69,10.28 7.45,8.64C5.78,10 4.87,12.3 5,14.47C5.06,14.97 5.12,15.47 5.29,15.97C5.43,16.57 5.7,17.17 6,17.7C7.08,19.43 8.95,20.67 10.96,20.92C13.1,21.19 15.39,20.8 17.03,19.32C18.86,17.66 19.5,15 18.56,12.72L18.43,12.46C18.22,12 17.66,11.2 17.66,11.2M14.5,17.5C14.22,17.74 13.76,18 13.4,18.1C12.28,18.5 11.16,17.94 10.5,17.28C11.69,17 12.4,16.12 12.61,15.23C12.78,14.43 12.46,13.77 12.33,13C12.21,12.26 12.23,11.63 12.5,10.94C12.69,11.32 12.89,11.7 13.13,12C13.9,13 15.11,13.44 15.37,14.8C15.41,14.94 15.43,15.08 15.43,15.23C15.46,16.05 15.1,16.95 14.5,17.5H14.5Z",
    water:
      "M12,20A6,6 0 0,1 6,14C6,10 12,3.25 12,3.25C12,3.25 18,10 18,14A6,6 0 0,1 12,20Z",
    fan:
      "M12,11A1,1 0 0,0 11,12A1,1 0 0,0 12,13A1,1 0 0,0 13,12A1,1 0 0,0 12,11M12.5,2C17,2 17.11,5.57 14.75,6.75C13.76,7.24 13.32,8.29 13.13,9.22C13.61,9.42 14.03,9.73 14.35,10.13C18.05,8.13 22.03,8.92 22.03,12.5C22.03,17 18.46,17.1 17.28,14.73C16.78,13.74 15.72,13.3 14.79,13.11C14.59,13.59 14.28,14 13.88,14.34C15.87,18.03 15.08,22 11.5,22C7,22 6.91,18.42 9.27,17.24C10.25,16.75 10.69,15.71 10.89,14.79C10.4,14.59 9.97,14.27 9.65,13.87C5.96,15.85 2,15.07 2,11.5C2,7 5.56,6.89 6.74,9.26C7.24,10.25 8.29,10.68 9.22,10.87C9.41,10.39 9.73,9.97 10.14,9.65C8.15,5.96 8.94,2 12.5,2Z",
    autorenew:
      "M12,6V9L16,5L12,1V4A8,8 0 0,0 4,12C4,13.57 4.46,15.03 5.24,16.26L6.7,14.8C6.25,13.97 6,13 6,12A6,6 0 0,1 12,6M18.76,7.74L17.3,9.2C17.74,10.04 18,11 18,12A6,6 0 0,1 12,18V15L8,19L12,23V20A8,8 0 0,0 20,12C20,10.43 19.54,8.97 18.76,7.74Z",
  };

  // Modo HVAC -> etiqueta en español e icono
  const MODE_LABELS = {
    cool: "FRIO",
    heat: "CALOR",
    dry: "SECO",
    fan_only: "VENT",
    auto: "AUTO",
    heat_cool: "AUTO",
    off: "OFF",
  };
  const MODE_ICONS = {
    cool: "snowflake",
    heat: "fire",
    dry: "water",
    fan_only: "fan",
    auto: "autorenew",
    heat_cool: "autorenew",
    off: "power",
  };

  // fan_mode -> número de barras (1..4); "auto" se trata aparte
  const FAN_LEVELS = {
    // modos reales de daitsu_ir (ventilador de 3 niveles)
    bajo: 1,
    medio: 2,
    alto: 4,
    // fallbacks para otros climates
    quiet: 1,
    silent: 1,
    min: 1,
    low: 1,
    medium_low: 2,
    mediumlow: 2,
    mid: 2,
    medium: 2,
    middle: 2,
    medium_high: 3,
    mediumhigh: 3,
    high: 4,
    max: 4,
    strong: 4,
    turbo: 4,
    full: 4,
  };

  // swing_mode -> etiqueta en español
  const SWING_LABELS = {
    // modos reales de daitsu_ir
    oscilar: "OSCIL",
    arriba: "ARRIBA",
    "medio-arriba": "MED-AR",
    medio: "MEDIO",
    "medio-abajo": "MED-AB",
    abajo: "ABAJO",
    // fallbacks para otros climates
    off: "FIJO",
    on: "OSCIL",
    vertical: "VERT",
    horizontal: "HORIZ",
    both: "AMBOS",
  };

  const EDITOR_SCHEMA = [
    {
      name: "entity",
      selector: { entity: { domain: "climate", integration: "daitsu_ir" } },
    },
  ];

  const fmtTemp = (v) => {
    if (v == null) return "--"; // null/undefined: Number(null)===0, no colar un "0"
    const n = Number(v);
    if (!Number.isFinite(n)) return "--";
    return Number.isInteger(n) ? String(n) : n.toFixed(1);
  };

  // ISO8601 (atributo timer_on/timer_off) -> "HH:MM" en la zona horaria del
  // SERVIDOR HA (tz), o null. El servicio set_state interpreta HH:MM en la
  // zona del servidor: formatear en la del navegador desincronizaría el LCD
  // y el prefill en acceso remoto (reconfirmar re-armaría el timer a otra
  // hora). Sin tz válida cae al formato local del navegador.
  const fmtTimerHHMM = (iso, tz) => {
    if (!iso || typeof iso !== "string") return null;
    const d = new Date(iso);
    if (isNaN(d.getTime())) return null;
    if (tz) {
      try {
        return new Intl.DateTimeFormat("en-GB", {
          hour: "2-digit",
          minute: "2-digit",
          hourCycle: "h23",
          timeZone: tz,
        }).format(d);
      } catch (e) {
        /* tz desconocida por el navegador: fallback local */
      }
    }
    const p = (n) => String(n).padStart(2, "0");
    return p(d.getHours()) + ":" + p(d.getMinutes());
  };

  const STYLE = `
    :host { display: block; }
    * { box-sizing: border-box; }
    ha-card { padding: 18px 16px 12px; }
    .error {
      padding: 16px;
      color: var(--error-color, #b71c1c);
      font-size: 14px;
      line-height: 1.4;
    }
    .remote {
      max-width: 300px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 14px;
      --lcd-bg: #ccdcc2;
      --lcd-fg: #17301c;
      --lcd-dim: rgba(23, 48, 28, 0.16);
    }
    .remote.dark {
      --lcd-bg: #0d1a12;
      --lcd-fg: #9cf0b6;
      --lcd-dim: rgba(156, 240, 182, 0.14);
    }

    /* ---------- Display LCD ---------- */
    .lcd {
      border-radius: 12px;
      padding: 12px 14px 10px;
      background: var(--lcd-bg);
      color: var(--lcd-fg);
      box-shadow: inset 0 2px 10px rgba(0, 0, 0, 0.3),
                  inset 0 0 0 2px rgba(0, 0, 0, 0.12);
      min-height: 136px;
      user-select: none;
      transition: background 0.3s;
    }
    .lcd-inner {
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 8px;
      min-height: 112px;
      transition: opacity 0.3s;
    }
    .lcd.off .lcd-inner { opacity: 0.06; }
    .lcd-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }
    .lcd-mode {
      display: flex;
      align-items: center;
      gap: 6px;
      font-weight: 700;
      font-size: 14px;
      letter-spacing: 1px;
    }
    .lcd-mode svg { width: 18px; height: 18px; fill: currentColor; }
    .lcd-badges { display: flex; gap: 5px; }
    .badge {
      font-size: 9px;
      font-weight: 700;
      letter-spacing: 0.5px;
      padding: 2px 5px;
      border: 1px solid currentColor;
      border-radius: 4px;
      opacity: 0;
      transition: opacity 0.2s;
    }
    .badge.on { opacity: 1; }
    .lcd-temp {
      text-align: center;
      font-family: Consolas, "Roboto Mono", monospace;
      font-size: 52px;
      font-weight: 700;
      line-height: 1;
      letter-spacing: 2px;
      font-variant-numeric: tabular-nums;
    }
    .lcd-temp .deg {
      font-size: 20px;
      font-weight: 600;
      vertical-align: super;
      letter-spacing: 0;
    }
    .lcd-block {
      display: flex;
      flex-direction: column;
      gap: 3px;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 1px;
    }
    .lcd-block.right { align-items: flex-end; text-align: right; }
    .fan-line { display: flex; align-items: flex-end; gap: 6px; height: 16px; }
    .fanbars { display: flex; align-items: flex-end; gap: 3px; height: 16px; }
    .fanbars i {
      width: 6px;
      background: var(--lcd-dim);
      border-radius: 1px;
      transition: background 0.2s;
    }
    .fanbars i:nth-child(1) { height: 6px; }
    .fanbars i:nth-child(2) { height: 9px; }
    .fanbars i:nth-child(3) { height: 12px; }
    .fanbars i:nth-child(4) { height: 16px; }
    .fanbars i.fill { background: currentColor; }
    .fan-auto { font-size: 11px; }
    .swing-val { font-size: 13px; }

    /* Indicadores de timer (segmentos del LCD; visibles con el AC apagado) */
    .lcd-timers {
      display: flex;
      justify-content: center;
      gap: 10px;
      margin-top: 8px;
      font-family: Consolas, "Roboto Mono", monospace;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 1px;
      font-variant-numeric: tabular-nums;
    }
    .lcd-timers[hidden] { display: none; }
    .timer-seg {
      padding: 2px 6px;
      border: 1px solid currentColor;
      border-radius: 4px;
      white-space: nowrap;
    }
    .timer-seg[hidden] { display: none; }

    /* ---------- Botonera ---------- */
    button {
      font: inherit;
      border: none;
      cursor: pointer;
      -webkit-tap-highlight-color: transparent;
    }
    .btn {
      min-height: 48px;
      border-radius: 14px;
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.15));
      color: var(--primary-text-color, #212121);
      font-weight: 600;
      font-size: 13px;
      letter-spacing: 0.5px;
      box-shadow: 0 1px 2px rgba(0, 0, 0, 0.2);
      transition: transform 0.05s, background 0.2s, color 0.2s, box-shadow 0.2s;
    }
    .btn:active:not([disabled]) { transform: scale(0.95); }
    .btn:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); }
    .btn[disabled] { opacity: 0.35; cursor: default; }
    .row { display: grid; gap: 10px; }
    .row.main { grid-template-columns: 1fr auto 1fr; align-items: center; }
    .row.three { grid-template-columns: repeat(3, 1fr); }
    .row.four { grid-template-columns: repeat(2, 1fr); }
    .row.two { grid-template-columns: repeat(2, 1fr); }
    .btn.temp { font-size: 26px; font-weight: 700; min-height: 56px; }
    .btn.power {
      width: 64px;
      height: 64px;
      min-height: 64px;
      border-radius: 50%;
      justify-self: center;
      display: flex;
      align-items: center;
      justify-content: center;
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.2));
      color: var(--error-color, #d32f2f);
      box-shadow: 0 2px 4px rgba(0, 0, 0, 0.25);
    }
    .btn.power svg { width: 28px; height: 28px; fill: currentColor; }
    .btn.power.on {
      background: var(--primary-color, #03a9f4);
      color: var(--text-primary-color, #fff);
      box-shadow: 0 0 14px 1px var(--primary-color, #03a9f4);
    }
    .btn.toggle.on {
      background: var(--primary-color, #03a9f4);
      color: var(--text-primary-color, #fff);
      box-shadow: 0 0 10px 0 var(--primary-color, #03a9f4);
    }

    /* ---------- Fila inline de edición de timer ---------- */
    .timer-edit {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px;
      border-radius: 14px;
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.15));
    }
    .timer-edit[hidden] { display: none; }
    .timer-edit-label {
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.5px;
      color: var(--secondary-text-color, #727272);
      white-space: nowrap;
    }
    .timer-edit input[type="time"] {
      flex: 1;
      min-width: 0;
      min-height: 44px;
      padding: 4px 8px;
      border: 1px solid var(--divider-color, #ccc);
      border-radius: 10px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
      font: inherit;
      font-variant-numeric: tabular-nums;
      color-scheme: light dark;
    }
    .timer-edit input[type="time"]:focus-visible {
      outline: 2px solid var(--primary-color, #03a9f4);
    }
    .btn.small {
      min-height: 44px;
      padding: 0 10px;
      font-size: 12px;
      flex: 0 0 auto;
    }
    .btn.small[hidden] { display: none; }
    .btn.small.danger { color: var(--error-color, #d32f2f); }

    .footer {
      text-align: center;
      font-size: 12px;
      color: var(--secondary-text-color, #727272);
      cursor: pointer;
      padding: 2px 0 0;
    }
  `;

  class DaitsuRemoteCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = null;
      this._hass = null;
      this._switches = null; // { turbo: id, xfan: id, ... } o null
      this._entitiesScanned = null; // referencia a hass.entities ya escaneada
      this._refs = null;
      this._prevStates = {};
      this._prevDark = null;
      this._errorShown = null;
      this._pendingTemp = null;
      this._timerEdit = null; // null | "on" | "off": fila de edición abierta
    }

    // ---------- API de la card ----------

    setConfig(config) {
      if (
        !config ||
        typeof config.entity !== "string" ||
        !config.entity.startsWith("climate.")
      ) {
        throw new Error(
          'daitsu-remote-card: indica una entidad "climate" en "entity" (p. ej. climate.aire_salon).'
        );
      }
      this._config = config;
      this._switches = null;
      this._entitiesScanned = null;
      this._refs = null;
      this._prevStates = {};
      this._errorShown = null;
      this._pendingTemp = null;
      this._timerEdit = null;
      if (this._hass) {
        this._discoverSwitches();
        this._snapshot();
        this._update();
      }
    }

    set hass(hass) {
      this._hass = hass;
      if (!this._config || !hass) return;
      this._discoverSwitches();
      const dark = !!(hass.themes && hass.themes.darkMode);
      let changed = !this._refs || dark !== this._prevDark;
      if (!changed) {
        for (const id of this._trackedIds()) {
          if (hass.states[id] !== this._prevStates[id]) {
            changed = true;
            break;
          }
        }
      }
      if (!changed) return;
      this._prevDark = dark;
      this._snapshot();
      this._update();
    }

    getCardSize() {
      return 7;
    }

    static getConfigElement() {
      return document.createElement(EDITOR_TAG);
    }

    static getStubConfig(hass) {
      let entity = "";
      try {
        const ents = (hass && hass.entities) || {};
        for (const id of Object.keys(ents)) {
          if (id.startsWith("climate.") && ents[id].platform === "daitsu_ir") {
            entity = id;
            break;
          }
        }
        if (!entity && hass && hass.states) {
          entity =
            Object.keys(hass.states).find((id) => id.startsWith("climate.")) ||
            "";
        }
      } catch (e) {
        /* silencioso */
      }
      return { entity };
    }

    // ---------- Descubrimiento de switches hermanos ----------

    _discoverSwitches() {
      const hass = this._hass;
      const ents = hass && hass.entities;
      if (!ents || this._entitiesScanned === ents) return;
      this._entitiesScanned = ents;
      const reg = ents[this._config.entity];
      const deviceId = reg && reg.device_id;
      if (!deviceId) {
        this._switches = null;
        return;
      }
      const found = {};
      for (const id of Object.keys(ents)) {
        if (!id.startsWith("switch.")) continue;
        const e = ents[id];
        if (e.device_id !== deviceId) continue;
        if (SWITCH_KEYS.indexOf(e.translation_key) !== -1) {
          found[e.translation_key] = id;
        }
      }
      this._switches = found;
    }

    _trackedIds() {
      const ids = [this._config.entity];
      if (this._switches) {
        for (const k of SWITCH_KEYS) {
          if (this._switches[k]) ids.push(this._switches[k]);
        }
      }
      return ids;
    }

    _snapshot() {
      this._prevStates = {};
      for (const id of this._trackedIds()) {
        this._prevStates[id] = this._hass.states[id];
      }
    }

    // ---------- Render ----------

    _update() {
      const hass = this._hass;
      const entity = this._config.entity;
      const st = hass.states[entity];

      if (!st) {
        if (this._errorShown !== entity) this._buildError(entity);
        return;
      }
      if (!this._refs) this._build();

      const r = this._refs;
      const a = st.attributes || {};
      const off = st.state === "off";
      const unavailable = st.state === "unavailable" || st.state === "unknown";
      const lock = off || unavailable;

      this._pendingTemp = null;

      r.remote.classList.toggle("dark", !!this._prevDark);
      r.lcd.classList.toggle("off", lock);

      // Temperatura objetivo
      r.tempVal.textContent = fmtTemp(a.temperature);

      // Modo
      const mode = st.state;
      r.modeText.textContent =
        MODE_LABELS[mode] || String(mode).toUpperCase().slice(0, 6);
      r.modeIcon.setAttribute(
        "d",
        ICON_PATHS[MODE_ICONS[mode]] || ICON_PATHS.autorenew
      );

      // Badges de funciones
      r.bTurbo.classList.toggle("on", this._swOn("turbo"));
      r.bXfan.classList.toggle("on", this._swOn("xfan"));
      r.bSleep.classList.toggle("on", this._swOn("sleep"));

      // Ventilador (barras)
      const fm = String(a.fan_mode || "").toLowerCase();
      const isAuto = fm === "auto";
      let level = 0;
      if (!isAuto && fm) {
        if (FAN_LEVELS[fm] != null) {
          level = FAN_LEVELS[fm];
        } else {
          const list = (a.fan_modes || []).filter(
            (m) => String(m).toLowerCase() !== "auto"
          );
          const i = list.findIndex((m) => String(m).toLowerCase() === fm);
          if (i >= 0) {
            level = Math.max(1, Math.round(((i + 1) / list.length) * 4));
          }
        }
      }
      r.fanBars.forEach((bar, i) =>
        bar.classList.toggle("fill", !isAuto && i < level)
      );
      r.fanAuto.style.visibility = isAuto ? "visible" : "hidden";

      // Lamas / swing
      const sm = String(a.swing_mode || "").toLowerCase();
      r.swingVal.textContent =
        SWING_LABELS[sm] || (sm ? sm.toUpperCase().slice(0, 7) : "--");

      // Botón power
      r.power.classList.toggle("on", !lock);
      r.power.disabled = unavailable;

      // Botones que requieren AC encendido
      r.tUp.disabled = lock;
      r.tDown.disabled = lock;
      r.mode.disabled = lock;
      r.fan.disabled = lock || !(a.fan_modes || []).length;
      r.swing.disabled = lock || !(a.swing_modes || []).length;

      // Toggles de switches hermanos (bloqueados con el AC apagado, como
      // el resto de la botonera; solo power y timers operan en off)
      for (const key of SWITCH_KEYS) {
        const btn = r.toggles[key];
        const id = this._switches && this._switches[key];
        const sw = id && hass.states[id];
        btn.disabled = lock || !sw || sw.state === "unavailable";
        btn.classList.toggle("on", !!sw && sw.state === "on");
      }

      // Timers a hora concreta (atributos timer_on/timer_off en ISO8601).
      // Con integración antigua el atributo no existe: segmentos ocultos,
      // pero los botones T.ON/T.OFF siguen operativos (el servicio decide).
      const tOnTxt = fmtTimerHHMM(a.timer_on, this._serverTz());
      const tOffTxt = fmtTimerHHMM(a.timer_off, this._serverTz());
      r.segTOn.hidden = !tOnTxt;
      if (tOnTxt) r.segTOn.textContent = "ON→" + tOnTxt;
      r.segTOff.hidden = !tOffTxt;
      if (tOffTxt) r.segTOff.textContent = "OFF→" + tOffTxt;
      r.lcdTimers.hidden = !tOnTxt && !tOffTxt;
      r.tmrOn.classList.toggle("on", !!tOnTxt);
      r.tmrOff.classList.toggle("on", !!tOffTxt);
      // Los timers funcionan también con el AC apagado (uso principal de T.ON)
      r.tmrOn.disabled = unavailable;
      r.tmrOff.disabled = unavailable;
      this._syncTimerEdit();

      // Pie: nombre del dispositivo
      let name = this._config.name || a.friendly_name || entity;
      if (unavailable) name += " · no disponible";
      r.footer.textContent = name;
    }

    _build() {
      this._errorShown = null;
      this._timerEdit = null; // el panel de timer arranca cerrado
      this.shadowRoot.innerHTML = `
        <style>${STYLE}</style>
        <ha-card>
          <div class="remote" id="remote">
            <div class="lcd" id="lcd">
              <div class="lcd-inner">
                <div class="lcd-row">
                  <div class="lcd-mode">
                    <svg viewBox="0 0 24 24" aria-hidden="true"><path id="modeIcon" d=""></path></svg>
                    <span id="modeText"></span>
                  </div>
                  <div class="lcd-badges">
                    <span class="badge" id="bTurbo">TURBO</span>
                    <span class="badge" id="bXfan">X-FAN</span>
                    <span class="badge" id="bSleep">SLEEP</span>
                  </div>
                </div>
                <div class="lcd-temp"><span id="tempVal">--</span><span class="deg">°C</span></div>
                <div class="lcd-row">
                  <div class="lcd-block">
                    <span>VENT.</span>
                    <div class="fan-line">
                      <div class="fanbars" id="fanBars"><i></i><i></i><i></i><i></i></div>
                      <span class="fan-auto" id="fanAuto">AUTO</span>
                    </div>
                  </div>
                  <div class="lcd-block right">
                    <span>LAMAS</span>
                    <span class="swing-val" id="swingVal">--</span>
                  </div>
                </div>
              </div>
              <div class="lcd-timers" id="lcdTimers" hidden>
                <span class="timer-seg" id="segTOn" hidden></span>
                <span class="timer-seg" id="segTOff" hidden></span>
              </div>
            </div>
            <div class="row main">
              <button class="btn temp" id="tDown" aria-label="Bajar temperatura" title="Bajar temperatura">&#8722;</button>
              <button class="btn power" id="power" aria-label="Encender o apagar" title="Encender o apagar">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ICON_PATHS.power}"></path></svg>
              </button>
              <button class="btn temp" id="tUp" aria-label="Subir temperatura" title="Subir temperatura">+</button>
            </div>
            <div class="row three">
              <button class="btn" id="mode" title="Cambiar modo">MODO</button>
              <button class="btn" id="fan" title="Velocidad del ventilador">VELOC.</button>
              <button class="btn" id="swing" title="Posición de las lamas">LAMAS</button>
            </div>
            <div class="row four">
              <button class="btn toggle" id="swTurbo" title="Turbo">TURBO</button>
              <button class="btn toggle" id="swXfan" title="X-Fan (secado interno)">X-FAN</button>
              <button class="btn toggle" id="swSleep" title="Modo nocturno">SLEEP</button>
              <button class="btn toggle" id="swLight" title="Luz del panel">LUZ</button>
            </div>
            <div class="row two">
              <button class="btn toggle" id="tmrOn" title="Temporizador de encendido: pulsa para programarlo; activo, pulsar lo desactiva">T.ON</button>
              <button class="btn toggle" id="tmrOff" title="Temporizador de apagado (se repite cada día): pulsa para programarlo; activo, pulsar lo desactiva">T.OFF</button>
            </div>
            <div class="timer-edit" id="timerEdit" hidden>
              <span class="timer-edit-label" id="timerEditLabel"></span>
              <input type="time" id="timerInput" aria-label="Hora del temporizador">
              <button class="btn small" id="timerOk" title="Programar el temporizador">OK</button>
              <button class="btn small danger" id="timerQuit" title="Quitar el temporizador" hidden>QUITAR</button>
              <button class="btn small" id="timerClose" title="Cerrar" aria-label="Cerrar">&#10005;</button>
            </div>
            <div class="footer" id="footer" title="Más información"></div>
          </div>
        </ha-card>
      `;

      const $ = (id) => this.shadowRoot.getElementById(id);
      this._refs = {
        remote: $("remote"),
        lcd: $("lcd"),
        tempVal: $("tempVal"),
        modeIcon: $("modeIcon"),
        modeText: $("modeText"),
        bTurbo: $("bTurbo"),
        bXfan: $("bXfan"),
        bSleep: $("bSleep"),
        fanBars: Array.from($("fanBars").children),
        fanAuto: $("fanAuto"),
        swingVal: $("swingVal"),
        power: $("power"),
        tUp: $("tUp"),
        tDown: $("tDown"),
        mode: $("mode"),
        fan: $("fan"),
        swing: $("swing"),
        toggles: {
          turbo: $("swTurbo"),
          xfan: $("swXfan"),
          sleep: $("swSleep"),
          light: $("swLight"),
        },
        lcdTimers: $("lcdTimers"),
        segTOn: $("segTOn"),
        segTOff: $("segTOff"),
        tmrOn: $("tmrOn"),
        tmrOff: $("tmrOff"),
        timerEdit: $("timerEdit"),
        timerEditLabel: $("timerEditLabel"),
        timerInput: $("timerInput"),
        timerOk: $("timerOk"),
        timerQuit: $("timerQuit"),
        timerClose: $("timerClose"),
        footer: $("footer"),
      };

      this._refs.power.addEventListener("click", () => this._togglePower());
      this._refs.tUp.addEventListener("click", () => this._stepTemp(1));
      this._refs.tDown.addEventListener("click", () => this._stepTemp(-1));
      this._refs.mode.addEventListener("click", () => this._cycle("hvac"));
      this._refs.fan.addEventListener("click", () => this._cycle("fan"));
      this._refs.swing.addEventListener("click", () => this._cycle("swing"));
      for (const key of SWITCH_KEYS) {
        this._refs.toggles[key].addEventListener("click", () =>
          this._toggleSwitch(key)
        );
      }
      this._refs.tmrOn.addEventListener("click", () =>
        this._toggleTimerEdit("on")
      );
      this._refs.tmrOff.addEventListener("click", () =>
        this._toggleTimerEdit("off")
      );
      this._refs.timerOk.addEventListener("click", () => this._confirmTimer());
      this._refs.timerQuit.addEventListener("click", () => this._removeTimer());
      this._refs.timerClose.addEventListener("click", () =>
        this._closeTimerEdit()
      );
      this._refs.footer.addEventListener("click", () => this._moreInfo());
    }

    _buildError(entity) {
      this._errorShown = entity;
      this._refs = null;
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>`;
      const card = document.createElement("ha-card");
      const div = document.createElement("div");
      div.className = "error";
      div.textContent =
        "Entidad no encontrada: " +
        entity +
        ". Revisa la opción «entity» de la tarjeta daitsu-remote-card.";
      card.appendChild(div);
      this.shadowRoot.appendChild(card);
    }

    // ---------- Acciones ----------

    _st() {
      return this._hass && this._hass.states[this._config.entity];
    }

    _call(domain, service, data, targetId) {
      const payload = Object.assign(
        { entity_id: targetId || this._config.entity },
        data || {}
      );
      this._hass.callService(domain, service, payload);
      this._haptic();
    }

    _togglePower() {
      const st = this._st();
      if (!st || st.state === "unavailable" || st.state === "unknown") return;
      this._call("climate", st.state === "off" ? "turn_on" : "turn_off");
    }

    _stepTemp(dir) {
      const st = this._st();
      if (!st || st.state === "off" || st.state === "unavailable") return;
      const a = st.attributes || {};
      const step = Number(a.target_temp_step) || 1;
      // null/undefined no debe colarse como 0 (Number(null)===0)
      const cur = a.temperature == null ? NaN : Number(a.temperature);
      const base =
        this._pendingTemp != null
          ? this._pendingTemp
          : Number.isFinite(cur)
          ? cur
          : null;
      if (base == null) return;
      let next = Math.round((base + dir * step) * 2) / 2;
      const min = Number(a.min_temp);
      const max = Number(a.max_temp);
      if (Number.isFinite(min)) next = Math.max(min, next);
      if (Number.isFinite(max)) next = Math.min(max, next);
      if (next === base) return;
      this._pendingTemp = next;
      if (this._refs) this._refs.tempVal.textContent = fmtTemp(next);
      this._call("climate", "set_temperature", { temperature: next });
    }

    _cycle(kind) {
      const st = this._st();
      if (!st || st.state === "unavailable" || st.state === "unknown") return;
      const a = st.attributes || {};
      if (kind === "hvac") {
        if (st.state === "off") return;
        const modes = (a.hvac_modes || []).filter((m) => m !== "off");
        if (!modes.length) return;
        const next = modes[(modes.indexOf(st.state) + 1) % modes.length];
        this._call("climate", "set_hvac_mode", { hvac_mode: next });
      } else if (kind === "fan") {
        if (st.state === "off") return;
        const modes = a.fan_modes || [];
        if (!modes.length) return;
        const next = modes[(modes.indexOf(a.fan_mode) + 1) % modes.length];
        this._call("climate", "set_fan_mode", { fan_mode: next });
      } else if (kind === "swing") {
        if (st.state === "off") return;
        const modes = a.swing_modes || [];
        if (!modes.length) return;
        const next = modes[(modes.indexOf(a.swing_mode) + 1) % modes.length];
        this._call("climate", "set_swing_mode", { swing_mode: next });
      }
    }

    _toggleSwitch(key) {
      const id = this._switches && this._switches[key];
      if (!id) return;
      this._call("switch", "toggle", {}, id);
    }

    _swOn(key) {
      const id = this._switches && this._switches[key];
      const st = id && this._hass.states[id];
      return !!st && st.state === "on";
    }

    // ---------- Timers a hora concreta ----------

    _serverTz() {
      return (
        (this._hass && this._hass.config && this._hass.config.time_zone) ||
        null
      );
    }

    _timerIso(kind) {
      const st = this._st();
      const a = (st && st.attributes) || {};
      return kind === "on" ? a.timer_on : a.timer_off;
    }

    // Hora recordada ("HH:MM" ya en la tz del servidor) aunque el timer
    // esté desarmado: memoria del mando físico para el prefill.
    _timerHora(kind) {
      const st = this._st();
      const a = (st && st.attributes) || {};
      const v = kind === "on" ? a.timer_on_hora : a.timer_off_hora;
      return typeof v === "string" && /^\d{2}:\d{2}$/.test(v) ? v : null;
    }

    _toggleTimerEdit(kind) {
      if (this._timerEdit === kind) {
        this._closeTimerEdit();
        return;
      }
      // Como el mando físico: si el timer está armado, la pulsación lo
      // desactiva directamente; si no, abre el selector de hora.
      if (this._timerIso(kind)) {
        this._removeTimer(kind);
        this._haptic();
        return;
      }
      const r = this._refs;
      this._timerEdit = kind;
      r.timerEditLabel.textContent =
        kind === "on" ? "ENCENDER A LAS" : "APAGAR A LAS";
      // Prefill: hora armada si la hay; si no, la última hora recordada
      // (memoria del mando físico), siempre en la tz del servidor
      r.timerInput.value =
        fmtTimerHHMM(this._timerIso(kind), this._serverTz()) ||
        this._timerHora(kind) ||
        "";
      r.timerEdit.hidden = false;
      this._syncTimerEdit();
      this._haptic();
    }

    _closeTimerEdit() {
      this._timerEdit = null;
      if (this._refs) this._refs.timerEdit.hidden = true;
    }

    _syncTimerEdit() {
      const r = this._refs;
      if (!r) return;
      if (this._timerEdit == null) {
        r.timerEdit.hidden = true;
        return;
      }
      // QUITAR solo si ese timer está armado
      r.timerQuit.hidden = !this._timerIso(this._timerEdit);
    }

    _confirmTimer() {
      const kind = this._timerEdit;
      if (!kind) return;
      const v = this._refs.timerInput.value; // "HH:MM"
      if (!v) return;
      const data = {};
      data[kind === "on" ? "timer_on" : "timer_off"] = v + ":00";
      this._call("daitsu_ir", "set_state", data);
      this._closeTimerEdit();
    }

    _removeTimer(kind = this._timerEdit) {
      if (!kind) return;
      const data = {};
      data[kind === "on" ? "cancelar_timer_on" : "cancelar_timer_off"] = true;
      this._call("daitsu_ir", "set_state", data);
      // Solo cierra el panel si estaba editando este mismo timer
      if (this._timerEdit === kind) this._closeTimerEdit();
    }

    _moreInfo() {
      this.dispatchEvent(
        new CustomEvent("hass-more-info", {
          detail: { entityId: this._config.entity },
          bubbles: true,
          composed: true,
        })
      );
    }

    _haptic() {
      this.dispatchEvent(
        new CustomEvent("haptic", {
          detail: "light",
          bubbles: true,
          composed: true,
        })
      );
    }
  }

  // ---------- Editor visual mínimo ----------

  class DaitsuRemoteCardEditor extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._form = null;
      this._input = null;
    }

    setConfig(config) {
      this._config = config || {};
      this._render();
    }

    set hass(hass) {
      this._hass = hass;
      if (this._form) this._form.hass = hass;
    }

    connectedCallback() {
      this._render();
    }

    _render() {
      if (this._form) {
        this._form.data = this._config;
        return;
      }
      if (this._input) {
        this._input.value = this._config.entity || "";
        return;
      }
      if (customElements.get("ha-form")) {
        const form = document.createElement("ha-form");
        form.schema = EDITOR_SCHEMA;
        form.data = this._config;
        if (this._hass) form.hass = this._hass;
        form.computeLabel = (s) =>
          s.name === "entity" ? "Entidad (climate)" : s.name;
        form.addEventListener("value-changed", (ev) => {
          ev.stopPropagation();
          this._emit(Object.assign({}, this._config, ev.detail.value));
        });
        this.shadowRoot.appendChild(form);
        this._form = form;
      } else {
        // Fallback silencioso si ha-form no está disponible
        const wrap = document.createElement("div");
        wrap.style.cssText =
          "display:flex;flex-direction:column;gap:4px;padding:8px 0;";
        const label = document.createElement("label");
        label.textContent = "Entidad (climate)";
        label.style.cssText =
          "font-size:12px;color:var(--secondary-text-color,#666);";
        const input = document.createElement("input");
        input.type = "text";
        input.placeholder = "climate.aire_salon";
        input.value = this._config.entity || "";
        input.style.cssText =
          "padding:10px;border:1px solid var(--divider-color,#ccc);" +
          "border-radius:6px;background:var(--card-background-color,#fff);" +
          "color:var(--primary-text-color,#000);font:inherit;";
        input.addEventListener("change", () =>
          this._emit(
            Object.assign({}, this._config, { entity: input.value.trim() })
          )
        );
        wrap.appendChild(label);
        wrap.appendChild(input);
        this.shadowRoot.appendChild(wrap);
        this._input = input;
      }
    }

    _emit(config) {
      this._config = config;
      this.dispatchEvent(
        new CustomEvent("config-changed", {
          detail: { config },
          bubbles: true,
          composed: true,
        })
      );
    }
  }

  // ---------- Registro ----------

  if (!customElements.get(CARD_TAG)) {
    customElements.define(CARD_TAG, DaitsuRemoteCard);
  }
  if (!customElements.get(EDITOR_TAG)) {
    customElements.define(EDITOR_TAG, DaitsuRemoteCardEditor);
  }

  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === CARD_TAG)) {
    window.customCards.push({
      type: CARD_TAG,
      name: "Daitsu Remote Card",
      description:
        "Réplica del mando a distancia Daitsu YK1F para la integración daitsu_ir.",
      preview: false,
    });
  }

  console.info(
    "%c DAITSU-REMOTE-CARD %c v" + CARD_VERSION + " ",
    "background:#00695c;color:#fff;font-weight:700;border-radius:3px 0 0 3px;",
    "background:#263238;color:#fff;border-radius:0 3px 3px 0;"
  );
})();
