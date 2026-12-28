// An example card for Denon AVR Plus, to copy and build on.
// It needs no build step and no library. How it works: docs/CARDS.md
//
// type: custom:denonavr-example-card
// entity: media_player.avr_x2600h

// Every enabled entity of the receiver, its sub-devices and zones.
function receiverEntities(hass, playerId) {
  const player = hass.entities[playerId];
  if (!player?.device_id) return [];
  const own = hass.devices[player.device_id];
  const main = own?.via_device_id ?? player.device_id; // a zone's player points to the receiver
  return Object.values(hass.entities).filter(
    (e) =>
      e.platform === "denonavr_plus" &&
      (e.device_id === main || hass.devices[e.device_id]?.via_device_id === main),
  );
}

// One of them by its key, such as ("switch", "dynamic_eq").
const find = (entities, domain, key) =>
  entities.find((e) => e.entity_id.startsWith(`${domain}.`) && e.translation_key === key);

// The bits of supported_features this card asks for.
const VOLUME_SET = 4;
const TURN_ON = 128;
const TURN_OFF = 256;
const SELECT_SOURCE = 2048;
const SELECT_SOUND_MODE = 65536;

// The settings it shows, if the receiver has them.
const SWITCHES = ["dynamic_eq", "speech_clarity", "tone_control"];

const STYLE = `
  .card { padding: 16px; display: grid; gap: 12px; }
  .row { display: flex; align-items: center; gap: 12px; }
  .row > :first-child { flex: 1; min-width: 0; }
  .name { font-size: 1.2em; font-weight: 500; }
  .playing { color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .db { min-width: 5em; text-align: end; font-variant-numeric: tabular-nums; }
  input[type="range"] { width: 100%; accent-color: var(--primary-color); }
  label { display: grid; gap: 4px; color: var(--secondary-text-color); }
  select, button {
    font: inherit; padding: 8px 12px; min-height: 40px; border-radius: 8px;
    border: 1px solid var(--divider-color); color: var(--primary-text-color); background: var(--card-background-color);
  }
  button { cursor: pointer; }
  button[aria-pressed="true"] { background: var(--primary-color); color: var(--text-primary-color); }
  .buttons { display: flex; flex-wrap: wrap; gap: 8px; }
  [hidden] { display: none !important; }
`;

const HTML = `
  <style>${STYLE}</style>
  <ha-card>
    <div class="card">
      <div class="row">
        <div><div class="name"></div><div class="playing"></div></div>
        <button class="power">Power</button>
      </div>
      <div class="row volume"><input type="range" aria-label="Volume in dB"><span class="db"></span></div>
      <label class="source">Source<select></select></label>
      <label class="mode">Sound mode<select></select></label>
      <div class="buttons"></div>
    </div>
  </ha-card>
`;

class DenonAvrExampleCard extends HTMLElement {
  // For the card picker and the visual editor of Home Assistant.
  static getStubConfig(hass) {
    const own = Object.values(hass.entities).filter((e) => e.platform === "denonavr_plus");
    return { entity: own.find((e) => e.entity_id.startsWith("media_player."))?.entity_id ?? "" };
  }

  static getConfigForm() {
    const filter = { domain: "media_player", integration: "denonavr_plus" };
    return { schema: [{ name: "entity", required: true, selector: { entity: { filter } } }] };
  }

  getCardSize() {
    return 5;
  }

  setConfig(config) {
    if (!config.entity) throw new Error("Choose the receiver's media player");
    this._config = config;
    this._registry = undefined;
    if (this._hass) this.hass = this._hass;
  }

  // Home Assistant calls this on every change of any state.
  set hass(hass) {
    this._hass = hass;
    if (!this._config) return;
    if (!this.shadowRoot) this._build();
    if (this._registry !== hass.entities) {
      this._registry = hass.entities;
      const all = receiverEntities(hass, this._config.entity);
      const zone = hass.entities[this._config.entity]?.device_id;
      // Each zone has a volume: take the one on the same device as the player.
      this._volume = find(all.filter((e) => e.device_id === zone), "number", "volume")?.entity_id;
      // These settings are for the main zone, whose device is the receiver itself.
      const main = !hass.devices[zone]?.via_device_id;
      this._switches = main ? SWITCHES.map((key) => find(all, "switch", key)).filter(Boolean) : [];
    }
    this._update();
  }

  _build() {
    this.attachShadow({ mode: "open" }).innerHTML = HTML;
    const $ = (selector) => this.shadowRoot.querySelector(selector);
    this._el = {
      name: $(".name"), playing: $(".playing"), power: $(".power"), volume: $(".volume"), slider: $("input"),
      db: $(".db"), source: $(".source"), mode: $(".mode"), buttons: $(".buttons"),
    };
    const { power, slider, db, source, mode } = this._el;
    power.onclick = () => this._player(this._state(this._config.entity)?.state === "off" ? "turn_on" : "turn_off");
    // Only the number follows while the slider moves. The receiver gets the value once, when it is let go.
    slider.oninput = () => {
      this._dragging = true;
      db.textContent = this._dB(Number(slider.value));
    };
    slider.onchange = () => {
      this._dragging = false;
      this._hass.callService("number", "set_value", { value: Number(slider.value) }, { entity_id: this._volume });
    };
    const choose = (label, service, field) => {
      label.lastElementChild.onchange = ({ target }) => {
        delete target.dataset.key; // shows the receiver's own answer again, also when it refuses
        this._player(service, { [field]: target.value });
      };
    };
    choose(source, "select_source", "source");
    choose(mode, "select_sound_mode", "sound_mode");
  }

  _state(entityId) {
    return entityId && this._hass.states[entityId];
  }

  _player(service, data = {}) {
    this._hass.callService("media_player", service, data, { entity_id: this._config.entity });
  }

  _dB(value) {
    return `${value.toFixed(1)} dB`;
  }

  _update() {
    const el = this._el;
    const player = this._state(this._config.entity);
    const { attributes = {}, state = "unavailable" } = player ?? {};
    const can = (feature) => Boolean((attributes.supported_features ?? 0) & feature);
    const on = !["off", "unavailable", "unknown"].includes(state);

    // textContent and not innerHTML: names and titles come from outside.
    el.name.textContent = attributes.friendly_name ?? this._config.entity;
    const title = [attributes.media_title, attributes.media_artist].filter(Boolean).join(" · ");
    el.playing.textContent = title || (player ? this._hass.formatEntityState(player) : "Not found");
    el.power.hidden = !can(on ? TURN_OFF : TURN_ON);
    el.power.setAttribute("aria-pressed", on);

    const number = this._state(this._volume);
    // Versions without volume_db have the same value in the number.
    const db = attributes.volume_db ?? Number(number?.state);
    el.volume.hidden = !on || !can(VOLUME_SET) || !number || !Number.isFinite(db);
    if (!el.volume.hidden && !this._dragging) {
      el.slider.min = number.attributes.min;
      el.slider.max = attributes.max_volume_db ?? number.attributes.max;
      el.slider.step = number.attributes.step;
      el.slider.value = db;
      el.db.textContent = this._dB(db);
    }

    this._choice(el.source, on && can(SELECT_SOURCE), attributes.source_list, attributes.source);
    this._choice(el.mode, on && can(SELECT_SOUND_MODE), attributes.sound_mode_list, attributes.sound_mode);

    const buttons = on ? this._switches.filter((e) => ["on", "off"].includes(this._state(e.entity_id)?.state)) : [];
    el.buttons.hidden = !buttons.length;
    const key = JSON.stringify(buttons.map((e) => [e, this._state(e.entity_id).state]));
    if (el.buttons.dataset.key === key) return; // so that a button does not go away under the finger
    el.buttons.dataset.key = key;
    el.buttons.replaceChildren(...buttons.map((e) => this._button(e)));
  }

  _choice(label, show, options = [], current) {
    label.hidden = !show || !options.length;
    const select = label.lastElementChild;
    const key = JSON.stringify([options, current]);
    if (select.dataset.key === key) return; // so that an open list stays open
    select.dataset.key = key;
    // What plays can be missing in the list, for example a hidden input.
    const all = current && !options.includes(current) ? [current, ...options] : options;
    select.replaceChildren(...all.map((name) => new Option(name, name, false, name === current)));
    if (!current) select.selectedIndex = -1;
  }

  _button(entity) {
    const state = this._state(entity.entity_id);
    const button = document.createElement("button");
    button.textContent = entity.name ?? state.attributes.friendly_name;
    button.setAttribute("aria-pressed", state.state === "on");
    button.onclick = () => this._hass.callService("switch", "toggle", {}, { entity_id: entity.entity_id });
    return button;
  }
}

customElements.define("denonavr-example-card", DenonAvrExampleCard);
window.customCards = window.customCards ?? [];
window.customCards.push({
  type: "denonavr-example-card",
  name: "Denon AVR Plus example",
  description: "An example to copy and build on",
});
