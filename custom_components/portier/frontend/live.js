// Live-Bild der Türkameras mit Gegensprechen.
//
// Das Bild kommt aus dem Element `ha-camera-stream` von Home Assistant: Es wählt selbst WebRTC,
// HLS oder Einzelbilder, verbindet neu und hält an, wenn die App im Hintergrund ist. Die Ansicht
// liegt außerhalb der Teile, die das Panel bei jeder Änderung neu zeichnet; sonst risse das Bild ab.

import { liveKameras, sprechHindernis } from "./logik.js";

const ELEMENT = "ha-camera-stream";
const LADEN_MS = 10000;

// Home Assistant lädt das Element erst, wenn eine Karte mit Live-Bild gebraucht wird
async function elementLaden(entity) {
  if (customElements.get(ELEMENT)) return true;
  const helfer = await window.loadCardHelpers?.();
  helfer?.createCardElement({ type: "picture-entity", entity, camera_view: "live" });
  await Promise.race([customElements.whenDefined(ELEMENT), new Promise((r) => { setTimeout(r, LADEN_MS); })]);
  return !!customElements.get(ELEMENT);
}

export class Live {
  /** ebene: leeres Element im Panel; bedienung(): HTML der Knöpfe darunter; melden(text) */
  constructor(ebene, { huelle, bedienung, melden }) {
    this._ebene = ebene;
    this._huelle = huelle;
    this._bedienung = bedienung;
    this._melden = melden;
    this._stroeme = new Map(); // Entität -> ha-camera-stream
    this._lauf = 0;
    this._zuruecksetzen();
    this._appStopp = (e) => {
      if (e.detail?.session_id !== this._appSitzung) return;
      this._appSitzung = null;
      this.mikro = "off";
      if (e.detail.code !== "interrupted") this._melden("Das Gegensprechen wurde beendet.");
      this.zeichnen();
    };
    this._sichtbar = () => {
      if (document.hidden) this._appMikroAus();
    };
  }

  _zuruecksetzen() {
    this.offen = false;
    this.ton = false;
    this.mikro = "off"; // off, connecting, on, denied
    this._kann = undefined;
    this._strom = undefined;
    this._appSitzung = null;
    this._appAnfrage = 0;
    this._html = null;
  }

  get _extern() {
    return this._hass?.auth?.external;
  }

  // Ohne HTTPS gibt der Browser das Mikrofon nicht her; die App von Home Assistant springt ein
  get _appMikro() {
    return !window.isSecureContext && !!this._extern?.config?.webrtc?.hasCameraMicrophoneStream;
  }

  get hindernis() {
    return sprechHindernis({
      kann: this._kann, strom: this._strom, sicher: window.isSecureContext, appMikro: this._appMikro, mikro: this.mikro,
    });
  }

  set hass(hass) {
    this._hass = hass;
    for (const [id, el] of this._stroeme) {
      el.hass = hass;
      if (el.stateObj !== hass.states[id]) el.stateObj = hass.states[id];
    }
  }

  async oeffnen(hass, stand) {
    const { alle, sprechen } = liveKameras(stand);
    if (this.offen || !alle.length) return;
    this.offen = true;
    this._hass = hass;
    this._sprechen = sprechen;
    const lauf = ++this._lauf;
    this._ebene.innerHTML = this._huelle(alle.map((id) => ({ id, name: hass.states[id]?.attributes?.friendly_name || id })));
    this.zeichnen();
    window.addEventListener("webrtc-stream-stopped", this._appStopp);
    document.addEventListener("visibilitychange", this._sichtbar);
    const da = await elementLaden(alle[0]).catch(() => false);
    if (lauf !== this._lauf) return; // inzwischen geschlossen
    if (!da) {
      for (const f of this._ebene.querySelectorAll("[data-live-text]")) f.textContent = "Das Live-Bild lässt sich in dieser Version von Home Assistant nicht laden.";
      this._kann = false;
      this.zeichnen();
      return;
    }
    for (const rahmen of this._ebene.querySelectorAll("[data-live-kamera]")) this._einhaengen(rahmen);
  }

  _einhaengen(rahmen) {
    const id = rahmen.dataset.liveKamera;
    const text = rahmen.querySelector("[data-live-text]");
    const zustand = this._hass.states[id];
    if (!zustand || zustand.state === "unavailable") {
      text.textContent = "Kamera nicht erreichbar";
      if (id === this._sprechen) this._kann = false;
      this.zeichnen();
      return;
    }
    const el = document.createElement(ELEMENT);
    el.muted = true; // Mit Ton spielt der Browser nicht von selbst; Ton gibt es per Knopf
    el.controls = false;
    el.hass = this._hass;
    el.stateObj = zustand;
    el.addEventListener("load", () => rahmen.classList.add("da"));
    if (id === this._sprechen) {
      el.addEventListener("camera-capabilities-changed", (e) => {
        this._kann = e.detail.capabilities ? !!e.detail.capabilities.two_way_audio : undefined;
        this.zeichnen();
      });
      el.addEventListener("stream-type-changed", (e) => {
        this._strom = e.detail.type;
        this.zeichnen();
      });
      el.addEventListener("microphone-changed", (e) => {
        if (this._appMikro) return;
        this.mikro = e.detail.state;
        this.zeichnen();
      });
      // Home Assistant vor 2026.11 meldet keine Fähigkeiten und hat kein Mikrofon im Element
      if (typeof el.toggleMicrophone !== "function") {
        this._kann = false;
        this.zeichnen();
      }
    }
    this._stroeme.set(id, el);
    rahmen.appendChild(el);
  }

  // Nur schreiben, wenn sich etwas ändert: Sonst verschwände der Knopf unter dem Finger
  zeichnen() {
    if (!this.offen) return;
    const html = this._bedienung(this);
    if (html === this._html) return;
    this._html = html;
    const ziel = this._ebene.querySelector("[data-live-bedienung]");
    if (ziel) ziel.innerHTML = html;
  }

  tonUmschalten(an = !this.ton) {
    this.ton = an;
    const el = this._stroeme.get(this._sprechen);
    if (el) el.muted = !an;
    this.zeichnen();
  }

  async sprechenUmschalten() {
    const el = this._stroeme.get(this._sprechen);
    const laeuft = this.mikro === "on" || this.mikro === "connecting";
    if (!el || (!laeuft && this.hindernis)) return;
    if (!laeuft) this.tonUmschalten(true); // Wer spricht, will auch hören
    if (!this._appMikro) {
      await el.toggleMicrophone();
      return;
    }
    if (laeuft) {
      this._appMikroAus();
      return;
    }
    const anfrage = ++this._appAnfrage;
    this.mikro = "connecting";
    this.zeichnen();
    try {
      const { session_id: sitzung } = await this._extern.sendMessage({
        type: "webrtc/stream/start", payload: { stream_type: "microphone", entity_id: this._sprechen },
      });
      if (anfrage !== this._appAnfrage) {
        this._appStoppen(sitzung);
        return;
      }
      this._appSitzung = sitzung;
      this.mikro = "on";
    } catch (err) {
      if (anfrage !== this._appAnfrage) return;
      this.mikro = err?.code === "microphone_denied" ? "denied" : "off";
      if (this.mikro === "off") this._melden("Das Mikrofon ließ sich nicht verbinden.");
    }
    this.zeichnen();
  }

  _appStoppen(sitzung) {
    this._extern?.fireMessage({ type: "webrtc/stream/stop", payload: { session_id: sitzung } });
  }

  _appMikroAus() {
    this._appAnfrage++;
    if (this._appSitzung) this._appStoppen(this._appSitzung);
    this._appSitzung = null;
    if (this._appMikro && this.mikro !== "denied") this.mikro = "off";
    this.zeichnen();
  }

  schliessen() {
    if (!this.offen) return;
    this._appMikroAus();
    this._lauf++;
    window.removeEventListener("webrtc-stream-stopped", this._appStopp);
    document.removeEventListener("visibilitychange", this._sichtbar);
    this._stroeme.clear();
    this._ebene.innerHTML = ""; // trennt die Verbindungen und gibt das Mikrofon frei
    this._zuruecksetzen();
  }
}
