// Panel „Portier“: Protokoll, Personen und Finger, Anlernen, Sicherheit.
// Ohne Build-Schritt: ein Web Component, Daten über die Websocket-Befehle `portier/*`.

import {
  FINGER_NAMEN, HAND, anwesenheitText, bandProzent, beschreibung, datumKurz, direktlink, filtern, fotoZeit, geoeffnetNach, geradeGeklingelt, geraeteName,
  grossAnfang, gruppieren, initialen, klingelZahlen, liveKameras, oeffnet, schlossZustand, tagesZahlen, tuerNach, tuerZustand, uhrzeit,
  zahlenText, zusammenfassen,
} from "./logik.js";
import { BRUECKE, TOKENS } from "./design.js";
import { Live } from "./live.js";
import { tuerBild, tuerBildZustand } from "./bilder.js";

const HALTEN_MS = 1200;

const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const ICON = {
  liste: '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1.2"/><circle cx="4.5" cy="12" r="1.2"/><circle cx="4.5" cy="18" r="1.2"/>',
  personen: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5"/><circle cx="17" cy="9" r="2.5"/><path d="M17 14.5c2.2 0 3.9 1.4 4.5 4"/>',
  schild: '<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/>',
  tuer: '<path d="M6 21V3.5h12V21M3.5 21h17"/><circle cx="15" cy="12.5" r=".9" fill="currentColor"/>',
  weiter: '<path d="M9 6l6 6-6 6"/>',
  zurueck: '<path d="M15 6l-6 6 6 6"/>',
  zu: '<path d="M6 6l12 12M18 6L6 18"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  kamera: '<path d="M4 8h3l2-2.5h6L17 8h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
  mikro: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3"/>',
  mikroAus: '<path d="M9 9.5V6a3 3 0 0 1 6 0v5.5M5.5 11.5a6.5 6.5 0 0 0 10.5 5.1M18.5 11.5c0 .9-.2 1.8-.5 2.5M12 18v3M4 4l16 16"/>',
  ton: '<path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>',
  tonAus: '<path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5z"/><path d="M16 9.5l5 5M21 9.5l-5 5"/>',
  muell: '<path d="M4 7h16M10 7V4.5h4V7M6.5 7l1 13h9l1-13"/>',
  sanduhr: '<path d="M7 3.5h10M7 20.5h10M8 3.5c0 5 8 5 8 8.5s-8 3.5-8 8.5M16 3.5c0 5-8 5-8 8.5"/>',
  haken: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  klingel: '<path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
  verriegelt: '<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/><path d="M12 14.5v2"/>',
  entriegelt: '<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V8a4 4 0 0 1 7.6-1.7"/><path d="M12 14.5v2"/>',
};
const icon = (name, groesse = 22) =>
  `<svg width="${groesse}" height="${groesse}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[name]}</svg>`;

const LOGO = '<svg width="30" height="30" viewBox="0 0 256 256" fill="none" aria-hidden="true"><g stroke="var(--ds-gold)" stroke-width="15" stroke-linecap="round"><path d="M112.6 152.4A24 24 0 1 1 143.4 152.4"/><path d="M102.8 171.3A45 45 0 0 1 102.8 96.7"/><path d="M114.1 91.2A45 45 0 0 1 153.2 171.3"/><path d="M95.0 191.2A66 66 0 0 1 66.0 111.4"/><path d="M74.6 95.2A66 66 0 0 1 177.0 89.8"/><path d="M187.3 105.1A66 66 0 0 1 161.0 191.2"/><path d="M87.2 210.8A87 87 0 0 1 41.8 146.1"/><path d="M41.8 121.9A87 87 0 0 1 149.0 49.6"/><path d="M171.5 58.7A87 87 0 0 1 214.2 146.1"/><path d="M207.5 169.4A87 87 0 0 1 168.8 210.8"/><path d="M70.8 225.6A108 108 0 0 1 38.5 73.6"/><path d="M58.6 51.3A108 108 0 0 1 185.2 42.4"/><path d="M208.3 61.7A108 108 0 0 1 185.2 225.6"/></g><circle cx="128" cy="128" r="11" fill="var(--ds-gold)"/><path d="M128 134v14" stroke="var(--ds-gold)" stroke-width="10" stroke-linecap="round"/></svg>';

// Linien des großen Fingerabdrucks, innen nach außen
const RILLEN = [
  ["M106.1 127.7A9.0 10.8 0 1 1 114.4 127.4"], ["M100.6 137.8A17.4 20.9 0 1 1 118.0 138.0"],
  ["M96.1 148.4A25.8 31.0 0 1 1 123.0 147.6"],
  ["M94.0 160.6A34.2 41.0 0 0 1 74.8 130.5", "M74.3 124.8A34.2 41.0 0 1 1 128.1 157.1"],
  ["M86.6 169.4A42.6 51.1 0 0 1 92.3 77.7", "M97.9 75.5A42.6 51.1 0 0 1 146.8 104.1", "M148.9 110.8A42.6 51.1 0 0 1 131.1 168.2"],
  ["M84.0 181.3A51.0 61.2 0 0 1 57.8 140.7", "M56.7 132.3A51.0 61.2 0 0 1 117.5 67.0", "M124.4 69.2A51.0 61.2 0 0 1 135.4 178.2"],
  ["M73.9 188.0A59.4 71.3 0 0 1 48.5 141.4", "M47.6 131.5A59.4 71.3 0 1 1 138.6 189.2"],
  ["M64.8 194.8A67.8 81.4 0 0 1 113.4 49.7", "M122.7 51.6A67.8 81.4 0 0 1 145.5 197.2"],
  ["M62.0 207.1A76.2 91.4 0 0 1 33.8 103.3", "M37.8 91.5A76.2 91.4 0 0 1 120.9 42.7", "M131.1 46.1A76.2 91.4 0 0 1 153.3 204.1"],
  ["M54.7 215.4A84.6 101.5 0 0 1 118.9 34.0", "M130.4 37.2A84.6 101.5 0 0 1 159.4 55.9", "M167.9 65.7A84.6 101.5 0 0 1 156.6 215.1"],
  ["M48.5 224.6A93.0 111.6 0 0 1 42.0 53.9", "M52.2 44.1A93.0 111.6 0 0 1 73.9 30.8", "M86.4 26.6A93.0 111.6 0 0 1 163.5 222.8"],
  ["M42.3 233.9A101.4 121.7 0 0 1 20.7 69.3", "M29.5 56.0A101.4 121.7 0 1 1 168.5 232.2"],
];

function fingerabdruck(anteil, status) {
  const hell = status === "fertig" ? RILLEN.length : Math.round(RILLEN.length * anteil);
  let svg = '<svg class="abdruck" width="220" height="260" viewBox="0 0 220 260" fill="none" stroke-width="2.6" stroke-linecap="round" role="img" aria-label="Fingerabdruck">';
  RILLEN.forEach((teile, i) => {
    const farbe = status === "fehler" ? "var(--ds-error)" : i < hell ? "var(--ds-gold)" : "var(--ds-surface-3)";
    const klasse = i < hell ? "rille an" : i === hell && status === "laeuft" ? "rille naechste" : "rille";
    for (const d of teile) svg += `<path class="${klasse}" pathLength="1" style="--v:${i * 0.07}s" stroke="${farbe}" d="${d}"/>`;
  });
  return svg + "</svg>";
}

function hand(finger, { auswahl = null, waehlbar = false, belegt = {} } = {}) {
  const teile = HAND.map(([name, x, h]) => {
    const an = name in finger;
    const gewaehlt = name === auswahl;
    const fremd = !an && name in belegt;
    const fill = an ? "var(--ds-gold)" : gewaehlt ? "var(--ds-gold-soft)" : "var(--ds-surface-3)";
    const rahmen = gewaehlt ? ' stroke="var(--ds-text)" stroke-width="2"' : "";
    const rect = `<rect x="${x}" y="${32 - h}" width="18" height="${h}" rx="6" fill="${fill}"${rahmen}${gewaehlt && !an ? ' class="puls"' : ""}/>`;
    if (!waehlbar) return rect;
    return `<g class="finger-wahl${fremd ? " fremd" : ""}" data-aktion="finger-waehlen" data-finger="${name}" role="button" tabindex="0" aria-label="${esc(grossAnfang(FINGER_NAMEN[name]))}${an ? ", angelernt" : ""}"><rect x="${x - 5}" y="0" width="28" height="40" fill="transparent"/>${rect}</g>`;
  }).join("");
  const label = Object.keys(finger).map((f) => FINGER_NAMEN[f]).join(", ") || "keine Finger";
  return `<svg class="hand" viewBox="0 0 320 ${waehlbar ? 40 : 32}" role="img" aria-label="Angelernt: ${esc(label)}">${teile}</svg>`;
}

// Stile im Design „Anthrazit & Gold“ (Tokens aus design.js). Schrift von Home Assistant, keine
// eigene Webschrift. Karten flach ohne Rand und Schatten; Schatten und Glas nur für Schwebendes
// (Reiterleiste, Meldung). Gold nur für Gewähltes, Aktives und die eine große Zahl.
const STIL = `${TOKENS}${BRUECKE}
:host{display:block;height:100%;background:var(--ds-bg);font-family:var(--ha-font-family-body,var(--paper-font-body1_-_font-family,Roboto,system-ui,sans-serif));font-size:16px}
*{box-sizing:border-box}
button,input,select{font:inherit;color:inherit}
button{cursor:pointer;-webkit-tap-highlight-color:transparent}
button:focus-visible,input:focus-visible,select:focus-visible,a:focus-visible{outline:2px solid var(--ds-gold);outline-offset:2px}
.app{position:relative;display:flex;flex-direction:column;height:var(--hoehe,100dvh);max-width:640px;margin:0 auto}
.kopf{display:flex;align-items:center;gap:6px;padding:8px 10px 4px 8px;min-height:56px}
.marke{display:flex;align-items:center;gap:10px;flex:1;padding-left:6px}
.marke span{font-size:20px;font-weight:600;letter-spacing:-.01em}
.inhalt{flex:1;overflow-y:auto;padding:0 16px 104px;overscroll-behavior:contain}
.schicht .inhalt{padding-bottom:32px}
.stark{font-weight:600}
.mono{font-variant-numeric:tabular-nums}
.leise{color:var(--ds-text-2)}
h1.titel{margin:12px 4px 0;font-size:26px;font-weight:600;line-height:1.15;letter-spacing:-.01em}
p.unter{margin:6px 4px 0;font-size:13px;color:var(--ds-text-2)}
.karte{background:var(--ds-surface);border-radius:var(--ds-radius-l)}
/* Gerätekopf: Name, Zustand mit Punkt, eine große Zahl, rechts das Bild der Tür */
.geraet{margin-top:4px;padding:20px 16px 16px 20px;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 8px}
.geraet .name{font-size:22px;font-weight:600;line-height:1.2}
.zustand{display:flex;align-items:center;gap:8px;margin-top:6px;font-size:15px;font-weight:600}
.zustand .punkt-z{width:8px;height:8px;border-radius:50%;background:currentColor;flex:none}
.zustand.ok{color:var(--ds-ok)}.zustand.warn{color:var(--ds-warn)}.zustand.fehler{color:var(--ds-error)}
.kennzahl{margin-top:16px;font-size:48px;font-weight:600;line-height:1;font-variant-numeric:tabular-nums;letter-spacing:-.02em}
.kennzahl-text{margin-top:6px;font-size:13px;color:var(--ds-text-2)}
.geraet-bild{grid-row:1/3;grid-column:2;width:124px;align-self:center}
.tuerbild{display:block;width:100%;height:auto}
.geraet .band{grid-column:1/-1}
.geraet .stunden{grid-column:1/-1}
.geraet-unten{grid-column:1/-1;display:flex;align-items:center;gap:12px;margin-top:14px;padding-top:14px;border-top:1px solid var(--ds-line)}
.geraet-unten .neben{flex:1;min-width:0;font-size:13px;color:var(--ds-text-2);line-height:1.4}
.geraet-unten .neben b{color:var(--ds-text);font-weight:600;font-variant-numeric:tabular-nums}
.halten{width:76px;height:76px;flex:none;border:0;border-radius:50%;background:var(--ds-surface-2);position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;touch-action:none;user-select:none;-webkit-user-select:none;transition:background .2s var(--ds-ease),color .2s}
.halten svg.ring{position:absolute;inset:0;width:100%;height:100%}
.halten .fort{stroke-dasharray:245;stroke-dashoffset:245;transition:stroke-dashoffset .25s ease}
.halten.drueckt .fort{stroke-dashoffset:0;transition:stroke-dashoffset ${HALTEN_MS}ms linear}
.halten.offen{background:var(--ds-gold);color:var(--ds-on-gold)}
.halten small{font-size:11px;font-weight:600;color:var(--ds-text-2)}.halten.offen small{color:var(--ds-on-gold)}
.halten:disabled{opacity:.45;cursor:default}
.schloss-knoepfe{grid-column:1/-1;display:flex;justify-content:space-between;gap:8px;margin-top:16px;padding-top:16px;border-top:1px solid var(--ds-line)}
.schloss-knoepfe .halten{width:72px;height:72px}
.schloss-knoepfe .halten small{font-size:10.5px}
.schloss-neben{font-size:13px;color:var(--ds-text-2);margin-top:6px;line-height:1.4}
.band{position:relative;height:30px;margin:18px 0 0}
.band .basis{position:absolute;left:0;right:0;top:13px;height:4px;border-radius:2px;background:var(--ds-surface-3)}
.band .vorbei{position:absolute;left:0;top:13px;height:4px;border-radius:2px;background:var(--ds-gold)}
.band .strich{position:absolute;top:6px;width:4px;height:18px;border-radius:2px;margin-left:-2px;box-shadow:0 0 0 2px var(--ds-surface)}
.band .jetzt{position:absolute;top:2px;width:2px;height:26px;margin-left:-1px;border-radius:1px;background:var(--ds-text);animation:blink 2.4s ease-in-out infinite}
.stunden{display:flex;justify-content:space-between;margin:4px 0 0;font-size:11px;color:var(--ds-text-2);font-variant-numeric:tabular-nums}
.chips{display:flex;gap:8px;margin:18px 0 4px;flex-wrap:wrap}
.chip{min-height:40px;padding:0 16px;border-radius:var(--ds-pill);border:1px solid var(--ds-line);background:var(--ds-surface);font-size:15px;font-weight:600;display:flex;align-items:center;gap:6px;color:var(--ds-text-2);transition:background .2s var(--ds-ease),color .2s}
.chip.an{background:var(--ds-gold);color:var(--ds-on-gold);border-color:var(--ds-gold)}
/* Mehrfachauswahl (Benachrichtigungen, Fotos): gewählt leiser, damit nicht alles gold ist */
.chip.wahl.an{background:var(--ds-gold-soft);color:var(--ds-gold-text);border-color:transparent}
.chips.filter{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;margin-left:-16px;margin-right:-16px;padding:0 16px}
.chips.filter::-webkit-scrollbar{display:none}
.chip{flex:none}
.chip:disabled{opacity:.6;cursor:default}
.gruppe{margin:20px 4px 8px;font-size:18px;font-weight:600}
.liste-karte{padding:6px 12px 6px 8px}
.eintrag{display:flex;gap:10px;min-height:68px;width:100%;text-align:left;background:none;border:0;padding:0 4px;color:inherit}
.eintrag .zeit{width:42px;flex:none;padding-top:6px;font-size:13px;color:var(--ds-text-2);font-variant-numeric:tabular-nums}
.eintrag .schiene{width:10px;flex:none;position:relative}
.eintrag .schiene i{position:absolute;left:4px;top:20px;bottom:0;width:1px;background:var(--ds-surface-3)}
.eintrag:last-child .schiene i{display:none}
.punkt{position:absolute;left:0;top:8px;width:9px;height:9px;border-radius:5px}
.punkt.gut{background:var(--ds-ok)}.punkt.warn{background:var(--ds-error)}.punkt.neutral{border:1.5px solid var(--ds-text-2)}
.bildchen{width:48px;height:48px;flex:none;margin-top:2px;border-radius:var(--ds-radius-s);overflow:hidden;background:var(--ds-surface-2);display:flex;align-items:center;justify-content:center;color:var(--ds-text-2)}
.bildchen.warn{outline:1.5px solid var(--ds-error);outline-offset:-1.5px}
.bildchen img{width:100%;height:100%;object-fit:cover}
.eintrag .text{flex:1;min-width:0;padding-top:4px}
.eintrag .text b{display:block;font-weight:600;font-size:16px;line-height:1.25;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.eintrag .text b.warn{color:var(--ds-error)}
.eintrag .text span{display:block;font-size:13px;color:var(--ds-text-2);margin-top:3px}
.eintrag .pfeil{margin-top:14px;color:var(--ds-text-3);flex:none}
.leer{margin:40px 12px;text-align:center;color:var(--ds-text-2);font-size:14px;line-height:1.5}
.leer .stark{display:block;color:var(--ds-text);font-size:18px;margin-bottom:6px}
/* Reiterleiste: schwebende Glasleiste, der gewählte Reiter als goldene Pille mit Namen */
.nav{position:absolute;z-index:3;left:12px;right:12px;bottom:12px;display:flex;gap:4px;padding:6px;border-radius:var(--ds-pill);background:var(--ds-glass);-webkit-backdrop-filter:var(--ds-blur);backdrop-filter:var(--ds-blur);box-shadow:var(--ds-shadow);border:1px solid var(--ds-line)}
.nav button{flex:1 1 0;min-width:0;min-height:48px;border:0;border-radius:var(--ds-pill);background:none;display:flex;align-items:center;justify-content:center;gap:6px;color:var(--ds-text-2);font-size:14px;font-weight:600;white-space:nowrap;transition:background .25s var(--ds-ease),color .2s,flex-grow .25s var(--ds-ease)}
.nav button span{overflow:hidden;text-overflow:ellipsis}
.nav button:not(.an) span{display:none}
.nav button.an{flex-grow:2.2;background:var(--ds-gold);color:var(--ds-on-gold)}
.liste{display:flex;flex-direction:column;gap:10px;margin-top:18px}
.person{display:block;width:100%;text-align:left;border:0;padding:16px 18px;background:var(--ds-surface);border-radius:var(--ds-radius-l);color:inherit}
.person .oben{display:flex;align-items:center;gap:12px}
.avatar{width:44px;height:44px;flex:none;border-radius:50%;background:var(--ds-surface-2);display:flex;align-items:center;justify-content:center;font-size:17px;font-weight:600}
.avatar.gast{background:none;border:1.5px dashed var(--ds-text-3)}
.person .name{display:block;font-size:18px;font-weight:600;line-height:1.2}
.person .meta{display:flex;align-items:center;gap:5px;font-size:13px;color:var(--ds-text-2);margin-top:2px}
.hand{display:block;width:100%;max-width:320px;margin-top:14px}
.hand-legende{display:flex;justify-content:space-between;max-width:320px;margin:8px 0 0;font-size:12px;color:var(--ds-text-2)}
.finger-wahl{cursor:pointer;outline:none}.finger-wahl:focus-visible rect:last-child{stroke:var(--ds-text);stroke-width:2}
.finger-wahl.fremd rect:last-child{opacity:.35}
.knopf{min-height:52px;border-radius:var(--ds-radius-m);border:1px solid var(--ds-line);background:var(--ds-surface-2);display:flex;align-items:center;justify-content:center;gap:8px;font-size:15px;font-weight:600;width:100%}
.knopf.haupt{background:var(--ds-gold);border-color:var(--ds-gold);color:var(--ds-on-gold)}
.knopf.gefahr{background:transparent;border-color:var(--ds-error);color:var(--ds-error)}
.knopf:disabled{opacity:.5;cursor:default}
.zeilen{padding:4px 18px}
.zeile{min-height:52px;display:flex;align-items:center;justify-content:space-between;gap:12px;border-bottom:1px solid var(--ds-line);font-size:15px}
.zeile:last-child{border-bottom:0}
.zeile.lang{padding:12px 0}
.zeile .wert{font-size:14px;color:var(--ds-text-2);display:flex;align-items:center;gap:8px;text-align:right}
.lampe{width:8px;height:8px;border-radius:50%;background:var(--ds-ok)}.lampe.aus{background:var(--ds-error)}
.schalter{appearance:none;-webkit-appearance:none;width:52px;height:32px;border-radius:16px;background:var(--ds-surface-3);position:relative;margin:0;cursor:pointer;flex:none;transition:background .2s var(--ds-ease)}
.schalter::after{content:"";position:absolute;top:3px;left:3px;width:26px;height:26px;border-radius:13px;background:var(--ds-text);transition:transform .2s var(--ds-ease)}
.schalter:checked{background:var(--ds-gold)}.schalter:checked::after{transform:translateX(20px);background:var(--ds-on-gold)}
.schalter:disabled{opacity:.5;cursor:default}
.segmente{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:4px;margin-top:12px}
.segmente span{height:6px;border-radius:3px;background:var(--ds-surface-3)}.segmente span.an{background:var(--ds-error)}
.abschnitt{margin-top:10px;padding:18px 18px}
.abschnitt h3{margin:0;font-size:18px;font-weight:600}
select{min-height:40px;border-radius:var(--ds-radius-s);border:1px solid var(--ds-line);background:var(--ds-surface-2);padding:0 10px}
.schicht{position:fixed;left:0;right:0;bottom:0;top:var(--oben,0px);z-index:5;background:var(--ds-bg);display:flex;flex-direction:column;animation:rein .22s var(--ds-ease)}
.schicht .app{width:100%;height:100%}
.ikon{width:44px;height:44px;border:0;border-radius:50%;background:var(--ds-surface);display:flex;align-items:center;justify-content:center;flex:none}
.zurueck{min-height:44px;border:0;border-radius:var(--ds-pill);background:var(--ds-surface);display:flex;align-items:center;gap:2px;padding:0 16px 0 8px;font-size:15px;font-weight:600}
.foto{position:relative;height:300px;border-radius:var(--ds-radius-l);overflow:hidden;background:var(--ds-surface);margin-top:4px;display:flex;align-items:center;justify-content:center;color:var(--ds-text-2)}
.foto img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.marke-o{position:absolute;padding:5px 10px;border-radius:var(--ds-pill);background:rgba(21,20,18,.72);color:#f5f2eb;font-size:12px;font-weight:600;font-variant-numeric:tabular-nums;-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px)}
.foto .badge{position:absolute;top:14px;right:14px;padding:6px 12px;border-radius:var(--ds-pill);background:var(--ds-error);color:var(--ds-on-gold);font-size:12px;font-weight:600}
:host([hell]) .foto .badge{color:#fff}
.versuch{min-height:44px;display:flex;align-items:center;gap:14px;border-bottom:1px solid var(--ds-line);font-size:14px}.versuch:last-child{border-bottom:0}
label.feld{display:block;margin-top:16px;font-size:13px;color:var(--ds-text-2)}
label.feld input{display:block;width:100%;margin-top:6px;height:52px;border-radius:var(--ds-radius-m);border:1px solid var(--ds-line);background:var(--ds-surface);padding:0 14px;font-size:16px;color:var(--ds-text)}
.mitte{text-align:center}
.abdruck{display:block;margin:28px auto 0;max-width:60vw;height:auto}
.rille{stroke-dasharray:1;stroke-dashoffset:0}
.rille.an{animation:zeichnen .9s var(--ds-ease) both;animation-delay:var(--v)}
.rille.naechste{animation:puls 1.8s ease-in-out infinite;stroke:var(--ds-gold)}
.puls{animation:puls 1.8s ease-in-out infinite}
.hinweis{padding:14px 16px;border-radius:var(--ds-radius-m);background:var(--ds-surface);font-size:13px;line-height:1.45;color:var(--ds-text-2);margin:0}
.meldung{position:fixed;left:50%;bottom:92px;transform:translateX(-50%);background:var(--ds-surface-3);color:var(--ds-text);box-shadow:var(--ds-shadow);padding:12px 18px;border-radius:var(--ds-radius-m);font-size:14px;z-index:9;max-width:90vw}
.galerie{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:14px 10px}
.besuch{border:0;padding:0;background:none;text-align:left;color:inherit;display:block}
.besuch-bild{position:relative;display:flex;align-items:center;justify-content:center;aspect-ratio:4/5;border-radius:var(--ds-radius-l);overflow:hidden;background:var(--ds-surface);color:var(--ds-text-3)}
.besuch-bild img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.besuch .anzahl{position:absolute;top:10px;right:10px;padding:4px 9px;border-radius:var(--ds-pill);background:rgba(21,20,18,.72);color:#f5f2eb;font-size:11px;font-weight:600}
.besuch-text{display:block;font-size:13px;color:var(--ds-text-2);margin:8px 4px 0}.besuch-text.warn{color:var(--ds-error);font-weight:600}
.serie{display:flex;gap:8px;margin-top:10px}
.serie button{width:64px;height:64px;border-radius:var(--ds-radius-s);overflow:hidden;border:2px solid transparent;padding:0;background:var(--ds-surface);position:relative}
.serie button.an{border-color:var(--ds-gold)}.serie img{width:100%;height:100%;object-fit:cover}
.live-start{display:flex;align-items:center;gap:14px;width:100%;margin-top:16px;padding:16px 18px;border:0;text-align:left;color:inherit}
.live-start .rund{width:48px;height:48px;flex:none;border-radius:50%;background:var(--ds-gold);color:var(--ds-on-gold);display:flex;align-items:center;justify-content:center}
.live-bild{position:relative;border-radius:var(--ds-radius-l);overflow:hidden;background:var(--ds-surface);aspect-ratio:16/9;color:var(--ds-text-2);--video-max-height:62vh}
.live-bild+.live-bild{margin-top:10px}
.live-bild.da{aspect-ratio:auto}
.live-bild>[data-live-text]{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding:0 24px;text-align:center;font-size:14px}
.live-bild.da>[data-live-text]{display:none}
.live-bild ha-camera-stream{display:block;position:relative;width:100%}
.live-bild .marke-o{left:12px;top:12px;z-index:1}
.live-knoepfe{display:flex;align-items:center;justify-content:center;gap:14px;margin-top:18px}
.live-knopf{width:76px;height:76px;flex:none;border:0;border-radius:50%;background:var(--ds-surface-2);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;transition:background .2s var(--ds-ease),color .2s}
.live-knopf small{font-size:11px;font-weight:600}
.live-knopf.gross{width:92px;height:92px}
.live-knopf.an{background:var(--ds-gold);color:var(--ds-on-gold)}
.live-knopf.verbindet{animation:puls 1.2s ease-in-out infinite}
.live-knopf:disabled{opacity:.45;cursor:default}
.detail-oeffnen{display:flex;align-items:center;gap:16px;margin-top:18px;padding:14px 16px}
@keyframes blink{0%,100%{opacity:1}50%{opacity:.35}}
@keyframes puls{0%,100%{opacity:.3}50%{opacity:1}}
@keyframes zeichnen{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes rein{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
`;

// Übersteht, dass Home Assistant das Panel beim Zurückkehren in die App abhängt oder neu baut:
// `bis` = so lange kommt das Live-Bild dann wieder, `erledigt` = dieses Klingeln wurde geschlossen
const liveMerker = { bis: 0, erledigt: null };
const LIVE_MERKEN_MS = 60 * 1000;

class PortierPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._ansicht = "protokoll";
    this._filter = "alle";
    this._leise = localStorage.getItem("portier-leise") === "1"; // je Gerät gemerkt
    this._stand = null;
    this._schicht = null; // {typ, ...}
    this._urls = new Map();
    this._signatur = "";
  }

  set hass(hass) {
    const erstes = !this._hass;
    this._hass = hass;
    this.toggleAttribute("hell", hass.themes?.darkMode === false);
    if (erstes) this._starten();
    else if (this._stand && this._statusSignatur() !== this._signatur) this._zeichnen();
    if (this._menue) this._menue.hass = hass;
    if (this._live?.offen) {
      this._live.hass = hass;
      this._live.zeichnen();
    }
  }

  set narrow(n) {
    this._narrow = n;
    if (this._menue) this._menue.narrow = n;
  }

  get _admin() {
    return !!this._hass?.user?.is_admin;
  }

  async _starten() {
    this.shadowRoot.innerHTML = `<style>${STIL}</style><div class="app"><div class="kopf"><span class="menue"></span><div class="marke">${LOGO}<span>Portier</span></div></div><main class="inhalt" aria-live="polite"></main><nav class="nav" aria-label="Hauptnavigation"></nav></div><div class="ebene"></div><div class="live-ebene"></div>`;
    this._liveAnlegen();
    this._menue = document.createElement("ha-menu-button");
    this._menue.hass = this._hass;
    this._menue.narrow = this._narrow;
    this.shadowRoot.querySelector(".menue").appendChild(this._menue);
    // Home Assistant hängt das Panel beim Wechsel der Seite ab und wieder an; dann läuft
    // _starten erneut. Die Hörer am shadowRoot bleiben dabei bestehen und dürfen nur einmal
    // angemeldet werden, sonst kommt jede Rückfrage doppelt und jede Person entsteht zweimal.
    if (!this._hoererDa) this._hoererAnmelden();
    this._hoehe = () => this._hoeheAnpassen();
    window.addEventListener("resize", this._hoehe);
    window.visualViewport?.addEventListener("resize", this._hoehe);
    requestAnimationFrame(this._hoehe);
    try {
      this._abo = await this._hass.connection.subscribeMessage(() => this._laden(), { type: "portier/abonnieren" });
    } catch (err) {
      this._fehler(err);
    }
    await this._laden();
    this._adresse = () => {
      if (!location.pathname.startsWith("/portier") || !location.search) return;
      // Kommt die App aus dem Hintergrund, antwortet Home Assistant oft erst nach Sekunden.
      // Das Live-Bild braucht das Protokoll nicht und öffnet deshalb sofort.
      if (new URLSearchParams(location.search).get("ansicht") === "live") this._direktlink();
      this._laden().then(() => this._direktlink());
    };
    window.addEventListener("location-changed", this._adresse);
    window.addEventListener("popstate", this._adresse);
    this._direktlink();
    this._liveVonSelbst();
  }

  // Ohne Direktlink: Das Panel wurde gerade neu gebaut, oder jemand öffnet Portier kurz nach
  // dem Klingeln (die App vergisst den Link manchmal, wenn sie erst starten muss).
  _liveVonSelbst() {
    if (!this._stand || !this._hass || !this.isConnected || this._live.offen || this._schicht) return;
    const id = geradeGeklingelt(this._stand.ereignisse);
    if (Date.now() > liveMerker.bis && (!id || id === liveMerker.erledigt)) return;
    this._ansicht = "klingel";
    this._zeichnen();
    this._live.oeffnen(this._hass, this._stand);
  }

  _hoererAnmelden() {
    this._hoererDa = true;
    this.shadowRoot.addEventListener("click", (e) => this._klick(e));
    this.shadowRoot.addEventListener("keydown", (e) => {
      if ((e.key === "Enter" || e.key === " ") && e.target.closest?.("[data-aktion][role=button]")) {
        e.preventDefault();
        this._klick(e);
      }
    });
    this.shadowRoot.addEventListener("change", (e) => this._aenderung(e));
    const halten = (e) => this._halten(e);
    for (const t of ["pointerdown", "pointerup", "pointerleave", "pointercancel"]) this.shadowRoot.addEventListener(t, halten);
  }

  // Direktlinks, etwa aus Benachrichtigungen: ?ansicht=klingel&ereignis=<id>.
  // Auch wenn das Panel schon offen ist: Ein Klick auf die Benachrichtigung ändert dann
  // nur die Adresse (location-changed), das Panel wird nicht neu aufgebaut.
  _direktlink() {
    // Beim Wechsel von einer anderen Seite meldet sich das alte, gerade abgehängte Panel
    // noch: Es darf die Adresse nicht anfassen, das neue Panel liest sie selbst.
    if (!this._stand || !this._hass || !this.isConnected) return;
    const ziel = direktlink(location.search, this._stand.ereignisse);
    if (!ziel) return;
    this._ansicht = ziel.ansicht;
    if (ziel.ereignis) {
      this._schicht = { typ: "detail", id: ziel.ereignis, zurueckText: ziel.ansicht === "klingel" ? "Klingel" : "Protokoll" };
    }
    // Parameter entfernen, damit Neuladen oder Zurück das Ereignis nicht erneut öffnet
    history.replaceState(history.state, "", location.pathname);
    this._zeichnen();
    if (ziel.live) {
      liveMerker.bis = Date.now() + LIVE_MERKEN_MS;
      this._live.oeffnen(this._hass, this._stand);
    }
    else this._live.schliessen();
  }

  // Sichtbare Höhe ab der Oberkante des Panels. In der iPhone-App beginnt das Panel unter
  // der Statusleiste; 100vh/100dvh wäre dort um deren Höhe zu groß.
  _hoeheAnpassen() {
    const oben = Math.max(0, this.getBoundingClientRect().top);
    const sicht = window.visualViewport?.height || window.innerHeight;
    this.style.setProperty("--hoehe", `${Math.round(sicht - oben)}px`);
    this.style.setProperty("--oben", `${Math.round(oben)}px`);
  }

  disconnectedCallback() {
    this._live?.schliessen();
    if (this._hoehe) {
      window.removeEventListener("resize", this._hoehe);
      window.visualViewport?.removeEventListener("resize", this._hoehe);
    }
    if (this._adresse) {
      window.removeEventListener("location-changed", this._adresse);
      window.removeEventListener("popstate", this._adresse);
      this._adresse = null;
    }
    if (this._abo) this._abo();
    this._abo = null;
    this._hass = null;
  }

  connectedCallback() {
    if (this._hass && !this._abo && this.shadowRoot.innerHTML) {
      const h = this._hass;
      this._hass = null;
      this.hass = h;
    }
  }

  async _laden() {
    try {
      this._stand = await this._hass.callWS({ type: "portier/stand" });
    } catch (err) {
      this._fehler(err);
      return;
    }
    this._zeichnen();
  }

  _ws(nachricht) {
    return this._hass.callWS(nachricht).catch((err) => {
      this._fehler(err);
      throw err;
    });
  }

  _fehler(err) {
    const texte = {
      nicht_eingerichtet: "Portier ist nicht eingerichtet.",
      sensor_voll: "Im Sensor ist kein Platz mehr frei.",
      finger_belegt: "Dieser Finger ist bei der Person schon angelernt.",
      finger_unbekannt: "Dieser Finger gehört keiner Person mehr.",
      name_fehlt: "Bitte einen Namen eingeben.",
      nicht_erlaubt: "Du darfst die Tür nicht über Portier öffnen.",
      unauthorized: "Dafür sind Administratorrechte nötig.",
    };
    this._melden(texte[err?.code] || err?.message || "Das hat nicht geklappt.");
  }

  _melden(text) {
    const alt = this.shadowRoot.querySelector(".meldung");
    if (alt) alt.remove();
    const m = document.createElement("div");
    m.className = "meldung";
    m.setAttribute("role", "status");
    m.textContent = text;
    this.shadowRoot.appendChild(m);
    setTimeout(() => m.remove(), 3500);
  }

  // --- Zustand der ESP-Entitäten ---------------------------------------------------

  _zustand(rolle) {
    const id = this._stand?.entitaeten?.[rolle];
    return id ? this._hass.states[id] : undefined;
  }

  _status() {
    const an = (r) => {
      const s = this._zustand(r);
      return s ? s.state === "on" : undefined;
    };
    const zahl = (r) => {
      const s = this._zustand(r);
      const n = s ? parseFloat(s.state) : NaN;
      return Number.isFinite(n) ? n : null;
    };
    const sch = this._stand.schloss;
    const zustandVon = (id) => (id ? this._hass.states[id]?.state : undefined);
    return {
      online: an("online"), aktiv: an("aktiv"), gesperrt: an("gesperrt"),
      anzahl: zahl("anzahl"), kapazitaet: zahl("kapazitaet") ?? this._stand.kapazitaet, stufe: zahl("stufe"),
      schloss: sch ? (sch.demo_zustand || zustandVon(sch.entitaet)) : undefined,
      tuer: zustandVon(this._stand.tuerkontakt),
      summerDauer: zustandVon(this._stand.entitaeten?.summer_dauer),
      schlossBatterie: sch ? zustandVon(sch.batterie) : undefined,
    };
  }

  _statusSignatur() {
    return JSON.stringify(this._status());
  }

  // --- Zeichnen --------------------------------------------------------------------

  _zeichnen() {
    if (!this._stand) return;
    this._hoeheAnpassen();
    this._signatur = this._statusSignatur();
    const nav = [["protokoll", "liste", "Protokoll"], ["klingel", "klingel", "Klingel"], ["personen", "personen", "Personen"], ["sicherheit", "schild", "Sicherheit"]];
    this.shadowRoot.querySelector(".nav").innerHTML = nav.map(([id, ic, name]) =>
      `<button data-aktion="ansicht" data-wert="${id}" class="${this._ansicht === id ? "an" : ""}" aria-label="${name}"${this._ansicht === id ? ' aria-current="page"' : ""}>${icon(ic)}<span>${name}</span></button>`).join("");
    const inhalt = this.shadowRoot.querySelector(".inhalt");
    const ansichten = { personen: () => this._personen(), sicherheit: () => this._sicherheit(), klingel: () => this._klingel() };
    inhalt.innerHTML = (ansichten[this._ansicht] || (() => this._protokoll()))();
    this._schichtZeichnen();
    this._bilderLaden();
    this._live.zeichnen();
  }

  // --- Live-Bild und Gegensprechen (live.js) ----------------------------------------

  _liveAnlegen() {
    this._live = new Live(this.shadowRoot.querySelector(".live-ebene"), {
      huelle: (kameras) => `<div class="schicht" role="dialog" aria-modal="true" aria-label="Live an der Haustür"><div class="app">
        <div class="kopf"><button class="zurueck" data-aktion="live-zu">${icon("zurueck")}Klingel</button></div>
        <div class="inhalt">${kameras.map((k) => `<div class="live-bild" data-live-kamera="${esc(k.id)}"><span data-live-text>Bild wird geladen …</span><span class="marke-o">${esc(k.name)}</span></div>`).join("")}
        <div data-live-bedienung></div></div></div></div>`,
      bedienung: (live) => this._liveBedienung(live),
      melden: (text) => this._melden(text),
    });
  }

  _liveBedienung(live) {
    const s = this._stand;
    const an = live.mikro === "on";
    const verbindet = live.mikro === "connecting";
    const grund = an || verbindet ? null : live.hindernis;
    const summer = s.demo || s.entitaeten.tueroeffner;
    const text = grund || (verbindet ? "Mikrofon wird verbunden …" : an ? "Man hört dich an der Tür. Zum Beenden noch einmal tippen." : "Zum Sprechen tippen.");
    return `<div class="live-knoepfe">
      <button class="live-knopf ${live.ton ? "an" : ""}" data-aktion="live-ton" aria-pressed="${live.ton}">${icon(live.ton ? "ton" : "tonAus")}<small>${live.ton ? "Ton an" : "Ton aus"}</small></button>
      <button class="live-knopf gross ${an || verbindet ? "an" : ""} ${verbindet ? "verbindet" : ""}" data-aktion="live-sprechen" aria-pressed="${an}" ${grund ? "disabled" : ""}>${icon(an || verbindet ? "mikro" : "mikroAus", 28)}<small>${an ? "Beenden" : "Sprechen"}</small></button>
      ${summer ? this._haltenKnopf() : ""}</div>
      <p class="leise mitte" role="status" style="margin:14px 12px 0;font-size:13px;line-height:1.45">${text}</p>`;
  }

  _protokoll() {
    const s = this._stand;
    const st = this._status();
    const zustand = tuerZustand(st);
    const bildZustand = tuerBildZustand(st);
    const ton = { bereit: "ok", aus: "warn", gesperrt: "fehler", offline: "fehler" }[bildZustand];
    const letzter = s.ereignisse.find((e) => e.art === "zugang");
    const tuerOffen = st.tuer === "on" ? "<b>Tür offen</b> · " : "";
    const unter = tuerOffen + (zustand.unter || (letzter ? `Zuletzt <b>${uhrzeit(letzter.zeit)}</b> · ${esc(letzter.person || letzter.wer || "Finger " + letzter.finger_id)}` : "Noch kein Zugang"));
    const zahlen = tagesZahlen(s.ereignisse);
    const heute = s.ereignisse.filter((e) => new Date(e.zeit).toDateString() === new Date().toDateString() &&
      (e.art !== "schloss" || oeffnet(e) || e.aktion === "blockiert") && (e.art !== "tuer" || e.bewertung === "einbruch"));
    const farbe = { zugang: "var(--ds-ok)", unbekannt: "var(--ds-error)", abgelehnt: "var(--ds-error)", sperre: "var(--ds-error)", schloss: "var(--ds-gold)", tuer: "var(--ds-error)" };
    const jetzt = bandProzent(new Date().toISOString());
    let html = `<section class="karte geraet" aria-label="Haustür">
      <div><div class="name">Haustür</div><div class="zustand ${ton}"><span class="punkt-z"></span>${zustand.titel}</div>
        <div class="kennzahl">${zahlen.zugaenge}</div><div class="kennzahl-text">${zahlen.zugaenge === 1 ? "Zugang" : "Zugänge"} heute${zahlen.unbekannt ? ` · ${zahlen.unbekannt} unbekannt` : ""}${zahlen.klingeln ? ` · ${zahlen.klingeln}× geklingelt` : ""}${zahlen.post ? ` · Post ${uhrzeit(zahlen.post)}` : ""}</div></div>
      <div class="geraet-bild">${tuerBild(bildZustand)}</div>
      <div class="band" role="img" aria-label="Tagesverlauf 6 bis 22 Uhr: ${zahlenText(zahlen)}"><div class="basis"></div><div class="vorbei" style="width:${jetzt}%"></div>
      ${heute.map((e) => e.art === "klingel"
        ? `<div class="strich" style="left:${bandProzent(e.zeit)}%;top:9px;height:12px;background:var(--ds-surface);border:1.5px solid var(--ds-text)"></div>`
        : `<div class="strich" style="left:${bandProzent(e.zeit)}%;background:${farbe[e.art]}"></div>`).join("")}
      <div class="jetzt" style="left:${jetzt}%"></div></div>
      <div class="stunden"><span>06</span><span>10</span><span>14</span><span>18</span><span>22</span></div>
      <div class="geraet-unten"><div class="neben">${unter}${s.leise_moeglich ? `<button class="chip wahl ${this._leise ? "an" : ""}" style="margin-top:10px;min-height:34px;padding:0 12px;font-size:13px" aria-pressed="${this._leise}" data-aktion="leise">${this._leise ? icon("haken", 14) : ""}Leise öffnen</button>` : ""}</div>${this._haltenKnopf()}</div></section>`;
    html += this._schlossKarte();
    const filter = [["alle", "Alle"], ["zugang", "Zugänge"], ["unbekannt", "Unbekannt"], ["klingel", "Klingel"]];
    if (s.schloss || s.ereignisse.some((e) => e.art === "schloss")) filter.push(["schloss", "Schloss"]);
    if (s.tuerkontakt || s.ereignisse.some((e) => e.art === "tuer")) filter.push(["tuer", "Tür"]);
    if (s.briefkasten || s.ereignisse.some((e) => e.art === "post")) filter.push(["post", "Post"]);
    html += `<div class="chips filter" role="group" aria-label="Filter">${filter.map(([id, n]) =>
      `<button class="chip ${this._filter === id ? "an" : ""}" aria-pressed="${this._filter === id}" data-aktion="filter" data-wert="${id}">${n}</button>`).join("")}</div>`;
    const liste = zusammenfassen(filtern(s.ereignisse, this._filter));
    if (!liste.length) {
      html += `<div class="leer"><span class="stark">Noch ruhig hier</span>Sobald jemand einen Finger auflegt oder klingelt, steht es in diesem Protokoll.</div>`;
      return html;
    }
    for (const g of gruppieren(liste.slice(0, 120))) {
      html += `<h2 class="gruppe">${g.name}</h2><div class="karte liste-karte">`;
      for (const e of g.eintraege) html += this._eintrag(e);
      html += "</div>";
    }
    return html;
  }

  // Türschloss (Nuki): Zustand, Türkontakt, Batterie und Bedienung. Verriegeln mit einem
  // Tipp, Entriegeln und Falle ziehen nur mit Gedrückthalten, wie der Türsummer.
  _schlossKarte() {
    const s = this._stand;
    const sch = s.schloss;
    if (!sch) return "";
    const st = this._status();
    const z = schlossZustand(st.schloss, st.tuer);
    const name = sch.entitaet ? this._hass.states[sch.entitaet]?.attributes?.friendly_name : null;
    const batterie = st.schlossBatterie == null ? null
      : st.schlossBatterie === "on" ? "Batterie schwach" : st.schlossBatterie === "off" ? null
      : Number.isFinite(parseFloat(st.schlossBatterie)) ? `Batterie ${Math.round(parseFloat(st.schlossBatterie))} %` : null;
    const neben = [z.tuer, batterie, sch.demo_zustand ? "Demo" : null].filter(Boolean).join(" · ");
    const kann = z.erreichbar;
    const darf = s.darf_oeffnen !== false;
    const rund = (wert, ic, text) => `<button class="halten" data-halten="${wert}" data-text="${text}" ${kann && darf ? "" : "disabled"} aria-label="Gedrückt halten: ${text}">
        <svg class="ring" viewBox="0 0 84 84" fill="none" aria-hidden="true"><circle cx="42" cy="42" r="39" stroke="var(--ds-surface-3)" stroke-width="3"/><circle class="fort" cx="42" cy="42" r="39" stroke="var(--ds-gold)" stroke-width="3" stroke-linecap="round" transform="rotate(-90 42 42)"/></svg>
        ${icon(ic)}<small>${text}</small></button>`;
    return `<section class="karte geraet" style="margin-top:10px" aria-label="Türschloss">
      <div style="grid-column:1/-1"><div class="name">${esc(name || "Türschloss")}</div><div class="zustand ${z.ton}"><span class="punkt-z"></span>${z.titel}</div>
        ${neben ? `<div class="schloss-neben">${esc(neben)}</div>` : ""}</div>
      <div class="schloss-knoepfe">
        <button class="halten" data-aktion="schloss-verriegeln" ${kann && st.schloss !== "locked" ? "" : "disabled"} aria-label="Verriegeln">${icon("verriegelt")}<small>Verriegeln</small></button>
        ${rund("entriegeln", "entriegelt", "Entriegeln")}
        ${sch.kann_oeffnen ? rund("oeffnen", "tuer", "Öffnen") : ""}
      </div></section>`;
  }

  _haltenKnopf() {
    const s = this._stand;
    const kann = s.darf_oeffnen !== false && (s.demo || s.entitaeten.tueroeffner && this._status().online !== false);
    return `<button class="halten" data-halten ${kann ? "" : "disabled"} aria-label="Gedrückt halten zum Öffnen">
        <svg class="ring" viewBox="0 0 84 84" fill="none" aria-hidden="true"><circle cx="42" cy="42" r="39" stroke="var(--ds-surface-3)" stroke-width="3"/><circle class="fort" cx="42" cy="42" r="39" stroke="var(--ds-gold)" stroke-width="3" stroke-linecap="round" transform="rotate(-90 42 42)"/></svg>
        ${icon("tuer")}<small>${s.darf_oeffnen === false ? "Gesperrt" : "Halten"}</small></button>`;
  }

  _klingel() {
    const s = this._stand;
    const k = klingelZahlen(s.ereignisse);
    let html = `<h1 class="titel">Klingel</h1><p class="unter">Heute ${k.heute}× · in 7 Tagen ${k.woche}×${k.verpasst ? ` · ${k.verpasst} nicht geöffnet` : ""}</p>`;
    if (!s.entitaeten.klingel && !s.demo) {
      html += '<p class="hinweis" style="margin-top:16px">Am ESP gibt es kein Event „Klingel“. Mit der ESPHome-Konfiguration aus dem Repo landet jedes Klingeln hier.</p>';
    } else if (!s.kamera) {
      html += '<p class="hinweis" style="margin-top:16px">Noch keine Kamera gewählt. Unter Einstellungen → Geräte &amp; Dienste → Portier → Neu konfigurieren eine Kamera wählen, dann gibt es zu jedem Klingeln Fotos.</p>';
    }
    if (liveKameras(s).alle.length) {
      html += `<button class="karte live-start" data-aktion="live"><span class="rund">${icon("kamera")}</span><span style="flex:1"><span style="display:block;font-size:16px;font-weight:600">Live ansehen</span><span class="leise" style="font-size:13px">Bild der Haustür, sprechen und öffnen</span></span><span class="leise">${icon("weiter", 18)}</span></button>`;
    }
    const liste = s.ereignisse.filter((e) => e.art === "klingel");
    if (!liste.length) {
      return html + '<div class="leer"><span class="stark">Noch hat niemand geklingelt</span>Jedes Klingeln landet hier, mit einer kurzen Fotoserie der Türkamera.</div>';
    }
    for (const g of gruppieren(liste.slice(0, 120))) {
      html += `<h2 class="gruppe">${g.name}</h2><div class="galerie">`;
      for (const e of g.eintraege) {
        const offen = geoeffnetNach(e, s.ereignisse) || tuerNach(e, s.ereignisse);
        const text = offen ? esc(beschreibung(e, s.ereignisse).unter) : "Nicht geöffnet";
        html += `<button class="besuch" data-aktion="detail" data-wert="${e.id}" aria-label="Klingeln um ${uhrzeit(e.zeit)}, ${text}">
          <span class="besuch-bild">${e.bild ? `<img data-bild="${e.id}" alt="">` : icon("klingel", 28)}
          <span class="marke-o" style="left:10px;bottom:10px">${uhrzeit(e.zeit)}</span>${e.bilder > 1 ? `<span class="anzahl">${e.bilder} Fotos</span>` : ""}</span>
          <span class="besuch-text ${offen ? "" : "warn"}">${text}</span></button>`;
      }
      html += "</div>";
    }
    return html;
  }

  _eintrag(e) {
    const b = beschreibung(e, this._stand.ereignisse);
    const bildId = e.bild_id || (e.bild ? e.id : null);
    const bild = bildId
      ? `<img data-bild="${bildId}" alt="">`
      : `<svg width="48" height="48" viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="19" r="7.5" fill="var(--ds-surface-3)"/><path d="M8 48c1.5-11 8-16 16-16s14.5 5 16 16z" fill="var(--ds-surface-3)"/></svg>`;
    return `<button class="eintrag" data-aktion="detail" data-wert="${e.id}">
      <span class="zeit">${uhrzeit(e.zeit)}</span><span class="schiene"><i></i><span class="punkt ${b.ton}"></span></span>
      <span class="bildchen ${b.ton === "warn" ? "warn" : ""}">${bild}</span>
      <span class="text"><b class="${b.ton === "warn" ? "warn" : ""}">${esc(b.titel)}</b><span>${esc(b.unter)}</span></span>
      <span class="pfeil">${icon("weiter", 18)}</span></button>`;
  }

  _personen() {
    const s = this._stand;
    const belegt = s.personen.reduce((n, p) => n + Object.keys(p.finger).length, 0);
    let html = `<h1 class="titel">Personen</h1><p class="unter">${belegt} Finger angelernt · ${Math.max(0, s.kapazitaet - belegt - s.ohne_namen.length)} Plätze frei im Sensor</p><div class="liste">`;
    for (const p of s.personen) {
      const meta = p.gueltig_bis
        ? `${icon("sanduhr", 14)}${p.abgelaufen ? "Abgelaufen am" : "Gültig bis"} ${datumKurz(p.gueltig_bis)}`
        : Object.keys(p.finger).length ? `${Object.keys(p.finger).length} ${Object.keys(p.finger).length === 1 ? "Finger" : "Finger"}` : "Noch kein Finger";
      html += `<button class="person" data-aktion="person" data-wert="${p.id}"><span class="oben">
        <span class="avatar ${p.gueltig_bis ? "gast" : ""}">${esc(initialen(p.name))}</span>
        <span style="flex:1;min-width:0"><span class="name">${esc(p.name)}</span><span class="meta">${meta}</span></span>
        <span class="leise">${icon("weiter", 18)}</span></span>${hand(p.finger)}</button>`;
    }
    for (const id of s.ohne_namen) {
      html += `<button class="person" data-aktion="zuordnen" data-wert="${id}"><span class="oben">
        <span class="avatar gast">?</span><span style="flex:1;min-width:0"><span class="name">Finger ${id}</span><span class="meta">Im Sensor, aber ohne Namen – zuordnen</span></span>
        <span class="leise">${icon("weiter", 18)}</span></span></button>`;
    }
    html += "</div>";
    if (!s.personen.length && !s.ohne_namen.length) {
      html += `<div class="leer"><span class="stark">Wer gehört dazu?</span>Lege Personen an und lerne ihre Finger direkt hier an. Schon vorhandene Finger tauchen auf, sobald sie einmal erkannt wurden.</div>`;
    } else if (s.personen.length) {
      html += `<div class="hand-legende"><span>linke Hand</span><span>rechte Hand</span></div>`;
    }
    if (this._admin) html += `<button class="knopf haupt" style="margin-top:18px" data-aktion="neue-person">${icon("plus", 18)}Person hinzufügen</button>`;
    return html;
  }

  _sicherheit() {
    const s = this._stand;
    const st = this._status();
    const zeigen = (rolle) => !!s.entitaeten[rolle];
    let html = `<h1 class="titel">Sicherheit</h1><p class="unter">${s.demo ? "Demo ohne ESP" : esc(s.geraet)}</p>`;
    if (s.alarm_ohne_empfaenger) {
      html += `<p class="hinweis" role="alert" style="margin-top:16px;color:var(--ds-error)">Kein Handy für den Alarm gewählt. Geht die Tür ohne Zugang auf, erfährt es niemand. ${this._admin ? "Unten bei Benachrichtigungen mindestens ein Handy wählen." : "Ein Administrator kann hier ein Handy wählen."}</p>`;
    }
    if (zeigen("aktiv")) {
      html += `<label class="karte abschnitt" style="display:flex;align-items:center;gap:14px;margin-top:16px"><span style="flex:1"><h3>Fingerabdruck aktiv</h3><span class="leise" style="display:block;margin-top:4px;font-size:13px;line-height:1.35">Ausgeschaltet öffnet die Tür nur noch über Home Assistant.</span></span>
        <input type="checkbox" role="switch" class="schalter" data-aktion="aktiv" ${st.aktiv ? "checked" : ""} ${this._admin ? "" : "disabled"}></label>`;
    }
    const grenze = s.einstellungen.sperre_ab;
    html += `<section class="karte abschnitt"><div style="display:flex;justify-content:space-between;align-items:baseline"><h3>Fehlversuche</h3><span class="mono">${Math.min(s.fehlversuche, grenze)} / ${grenze}</span></div>
      <div class="segmente" role="img" aria-label="${s.fehlversuche} von ${grenze}">${Array.from({ length: grenze }, (_, i) => `<span class="${i < s.fehlversuche ? "an" : ""}"></span>`).join("")}</div>
      <p class="leise" style="margin:10px 0 0;font-size:13px">${st.gesperrt ? "Der Sensor ist gerade gesperrt." : `Bei ${grenze} sperrt der ESP den Sensor für 5 Minuten.`}</p>
      ${st.gesperrt && zeigen("sperre_aufheben") && this._admin ? '<button class="knopf gefahr" style="margin-top:12px" data-aktion="entsperren">Sperre aufheben</button>' : ""}</section>`;
    const zeile = (name, wert) => `<div class="zeile"><span>${name}</span><span class="wert">${wert}</span></div>`;
    html += `<section class="karte zeilen" style="margin-top:10px" aria-label="Sensor">
      ${zeile("Sensor", s.demo ? "Demo" : st.online === false ? '<span class="lampe aus"></span>Offline' : '<span class="lampe"></span>Verbunden')}
      ${zeile("Belegung", `<span class="mono">${st.anzahl ?? "–"} / ${st.kapazitaet ?? "–"}</span>`)}
      ${zeile("Erkennungsstufe", st.stufe != null ? `${st.stufe} von 5` : "–")}
      ${zeile("Klingel", s.entitaeten.klingel ? "Verbunden" : "Nicht gefunden")}
      ${s.schloss ? zeile("Türschloss", st.schloss && schlossZustand(st.schloss).erreichbar ? '<span class="lampe"></span>Verbunden' : '<span class="lampe aus"></span>Nicht erreichbar') : ""}
      ${s.schloss || s.tuerkontakt ? zeile("Türkontakt", !s.tuerkontakt ? "Keiner" : s.schloss?.tuer === s.tuerkontakt ? "Vom Schloss"
        : esc(this._hass.states[s.tuerkontakt]?.attributes?.friendly_name || s.tuerkontakt)) : ""}
      ${s.briefkasten ? zeile("Briefkasten", esc(this._hass.states[s.briefkasten]?.attributes?.friendly_name || s.briefkasten)) : ""}
      ${s.schloss ? zeile("Bewegungsmelder", s.schloss.bewegung ? esc(this._hass.states[s.schloss.bewegung]?.attributes?.friendly_name || s.schloss.bewegung) : "Keiner") : ""}</section>`;
    const kamera = s.kamera ? this._hass.states[s.kamera] : null;
    const fotos = [["zugang", "Zugang"], ["unbekannt", "Unbekannt"]];
    if (s.tuerkontakt) fotos.push(["tuer", "Tür geöffnet"]);
    const tage = [7, 14, 30, 90];
    html += `<section class="karte zeilen" style="margin-top:10px" aria-label="Kamera">
      ${zeile("Kamera", s.kamera ? esc(kamera?.attributes?.friendly_name || s.kamera) : "Keine gewählt")}
      ${s.sprechkamera ? zeile("Kamera zum Sprechen", esc(this._hass.states[s.sprechkamera]?.attributes?.friendly_name || s.sprechkamera)) : ""}
      ${s.kamera ? `<div style="padding:12px 0;border-bottom:1px solid var(--ds-surface-3)"><div class="leise" style="font-size:13px">Foto aufnehmen bei</div>
        <div class="chips" style="margin:8px 0 0;gap:6px">${fotos.map(([id, n]) => {
          const an = s.einstellungen.fotos_bei.includes(id);
          return `<button class="chip wahl ${an ? "an" : ""}" aria-pressed="${an}" data-aktion="foto-bei" data-wert="${id}" ${this._admin ? "" : "disabled"}>${an ? icon("haken", 14) : ""}${n}</button>`;
        }).join("")}</div><p class="leise" style="margin:8px 0 0;font-size:12px">Beim Klingeln immer, als Serie aus drei Fotos.${s.briefkasten ? " Wenn Post kommt, zwei Fotos." : ""}${s.tuerkontakt ? " Öffnet sich die Tür ohne Zugang davor, auch immer." : ""}</p></div>
        ${s.schloss ? this._schlossFoto() : ""}
        <div class="zeile" style="min-height:56px"><span><span style="display:block">Fotos aufbewahren</span><span class="leise" style="font-size:12px">Nur lokal in Home Assistant</span></span>
        <select data-aktion="aufbewahrung" aria-label="Aufbewahrung" ${this._admin ? "" : "disabled"}>${tage.map((t) => `<option value="${t}" ${s.einstellungen.aufbewahrung_tage === t ? "selected" : ""}>${t} Tage</option>`).join("")}</select></div>` : ""}
    </section>`;
    html += this._summer();
    html += this._oeffnenDuerfen();
    html += this._nachrichten();
    html += this._nachlauf();
    return html;
  }

  // Haltedauer des Türsummers: normal am ESP („Summer Dauer“), leise in Portier
  _summer() {
    const s = this._stand;
    if (!s.demo && !s.entitaeten.tueroeffner) return "";
    const dauer = s.entitaeten.summer_dauer ? this._hass.states[s.entitaeten.summer_dauer] : null;
    const jetzt = dauer ? parseFloat(dauer.state) : null;
    const normal = [0.5, 1, 1.5, 2, 3, 4, 5];
    if (jetzt != null && Number.isFinite(jetzt) && !normal.includes(jetzt)) normal.push(jetzt);
    normal.sort((a, b) => a - b);
    const leise = [200, 300, 500, 800, 1000, 1500];
    const lms = s.einstellungen.leise_ms;
    if (!leise.includes(lms)) leise.push(lms);
    leise.sort((a, b) => a - b);
    const sek = (x) => `${String(x).replace(".", ",")} s`;
    const aus = this._admin ? "" : "disabled";
    let html = `<section class="karte zeilen" style="margin-top:10px" aria-label="Türsummer">`;
    html += dauer
      ? `<div class="zeile"><span>Summer hält</span><select data-aktion="summer-dauer" aria-label="Haltedauer des Summers" ${aus}>${normal.map((x) => `<option value="${x}" ${x === jetzt ? "selected" : ""}>${sek(x)}</option>`).join("")}</select></div>`
      : `<div class="zeile"><span>Summer hält</span><span class="wert">${s.demo ? "Demo" : "Fest im ESP"}</span></div>`;
    html += s.leise_moeglich
      ? `<div class="zeile"><span><span style="display:block">Leise öffnen</span><span class="leise" style="font-size:12px">Kurzer Summer, wenn „Leise öffnen“ gewählt ist</span></span><select data-aktion="leise-dauer" aria-label="Haltedauer beim leisen Öffnen" ${aus}>${leise.map((x) => `<option value="${x}" ${x === lms ? "selected" : ""}>${sek(x / 1000)}</option>`).join("")}</select></div>`
      : "";
    if (!s.demo && (!dauer || !s.leise_moeglich)) {
      html += '<p class="leise" style="margin:0;padding:12px 0;font-size:12px;line-height:1.4">Für einstellbare Haltedauer und leises Öffnen die ESPHome-Konfiguration aus dem Repo neu flashen (Zahl „Summer Dauer“, Aktion „oeffnen“).</p>';
    }
    return html + "</section>";
  }

  // Wer über Portier öffnen und entriegeln darf (nur für Administratoren sichtbar)
  _oeffnenDuerfen() {
    const s = this._stand;
    if (!this._admin || !s.benutzer) return "";
    const nur = s.einstellungen.oeffnen_nur;
    const chip = (aktion, wert, name, an, fest) => `<button class="chip wahl ${an ? "an" : ""}" aria-pressed="${an}" data-aktion="${aktion}" data-wert="${esc(wert)}" ${fest ? "disabled" : ""}>${an ? icon("haken", 14) : ""}${esc(name)}</button>`;
    return `<section class="karte abschnitt" aria-label="Öffnen dürfen"><h3>Öffnen dürfen</h3>
      <p class="leise" style="margin:4px 0 0;font-size:13px;line-height:1.4">Gilt für Öffnen und Entriegeln im Panel und in Benachrichtigungen. Verriegeln dürfen alle, Finger sind nicht betroffen.</p>
      <div class="chips" style="margin-top:12px;gap:6px">${chip("oeffnen-alle", "", "Alle Benutzer", nur == null)}${chip("oeffnen-auswahl", "", "Nur ausgewählte", nur != null)}</div>
      ${nur == null ? "" : `<div class="chips" style="margin-top:12px;gap:6px">${s.benutzer.map((b) => chip("oeffnen-benutzer", b.id, b.admin ? `${b.name} (Admin)` : b.name, b.admin || nur.includes(b.id), b.admin)).join("")}</div>
      <p class="leise" style="margin:12px 0 0;font-size:12px;line-height:1.4">Administratoren dürfen immer. Portier kann nicht verhindern, dass jemand Summer oder Schloss außerhalb von Portier schaltet, etwa auf einem Dashboard.</p>`}</section>`;
  }

  // Wie lange die Meldung von Finger oder Schloss nach dem Öffnen der Tür noch zählt
  _nachlauf() {
    const s = this._stand;
    if (!s.tuerkontakt) return "";
    const jetzt = s.einstellungen.tuer_nachlauf;
    const werte = [...new Set([5, 10, 20, 30, 45, 60, 90, 120, jetzt])].sort((a, b) => a - b);
    return `<section class="karte zeilen" style="margin-top:10px" aria-label="Türkontakt"><div class="zeile lang"><span><span style="display:block">Auf das Schloss warten</span><span class="leise" style="font-size:12px;line-height:1.4">So lange nach dem Öffnen darf die Meldung von Finger oder Schloss noch kommen.${s.alarm_moeglich ? " Bei Fehlalarmen erhöhen; der Alarm kommt dann entsprechend später." : ""}</span></span>
      <select data-aktion="tuer-nachlauf" aria-label="Auf das Schloss warten" ${this._admin ? "" : "disabled"}>${werte.map((x) => `<option value="${x}" ${x === jetzt ? "selected" : ""}>${x} s</option>`).join("")}</select></div>
      ${this._schalterZeile("alarm-leer", "Alarm, wenn niemand zu Hause ist", `Geht die Tür dann ohne Zugang auf, kommt der laute Alarm, auch wenn sie nur zugezogen war. ${esc(anwesenheitText(s.anwesenheit))}`, s.einstellungen.alarm_leer)}
      ${s.einstellungen.alarm_leer && (s.kamera || s.sprechkamera) ? this._schalterZeile("vorher-fotos", "Bilder von vor dem Öffnen", "Ist niemand zu Hause, merkt sich Portier etwa alle 5 Sekunden ein Bild im Arbeitsspeicher. Gespeichert werden sie nur bei einem Alarm. Bei Akku-Kameras besser ausschalten.", s.einstellungen.vorher_fotos) : ""}</section>`;
  }

  _schalterZeile(aktion, name, text, an) {
    return `<label class="zeile lang"><span><span style="display:block">${name}</span><span class="leise" style="display:block;font-size:12px;line-height:1.4">${text}</span></span>
      <input type="checkbox" role="switch" class="schalter" style="flex:none" data-aktion="${aktion}" ${an ? "checked" : ""} ${this._admin ? "" : "disabled"}></label>`;
  }

  _schlossFoto() {
    const s = this._stand;
    const modus = s.einstellungen.schloss_foto;
    const wahl = [["bewegung", "Wenn jemand da ist"], ["sofort", "Sofort"], ["aus", "Nie"]];
    const ausloeser = [s.schloss.bewegung && "Bewegungsmelder", s.schloss.tuer && "Türkontakt"].filter(Boolean).join(" oder ");
    const hinweis = {
      bewegung: ausloeser ? `Foto erst, wenn ${ausloeser} anspricht, höchstens 3 Minuten nach dem Entriegeln. So gibt es bei Auto-Unlock kein Foto von der leeren Einfahrt.`
        : "Ohne Bewegungsmelder und Türkontakt gibt es das Foto sofort. Einen Bewegungsmelder unter Neu konfigurieren wählen.",
      sofort: "Foto gleich beim Entriegeln oder Öffnen.",
      aus: "Kein Foto, wenn das Schloss öffnet.",
    }[modus];
    return `<div style="padding:12px 0;border-bottom:1px solid var(--ds-surface-3)"><div class="leise" style="font-size:13px">Foto, wenn das Schloss öffnet</div>
      <div class="chips" style="margin:8px 0 0;gap:6px">${wahl.map(([id, n]) =>
        `<button class="chip ${modus === id ? "an" : ""}" aria-pressed="${modus === id}" data-aktion="schloss-foto" data-wert="${id}" ${this._admin ? "" : "disabled"}>${n}</button>`).join("")}</div>
      <p class="leise" style="margin:8px 0 0;font-size:12px;line-height:1.4">${hinweis}</p></div>`;
  }

  _nachrichten() {
    const s = this._stand;
    const e = s.einstellungen;
    const chip = (aktion, id, name, an) => `<button class="chip wahl ${an ? "an" : ""}" aria-pressed="${an}" data-aktion="${aktion}" data-wert="${id}" ${this._admin ? "" : "disabled"}>${an ? icon("haken", 14) : ""}${esc(name)}</button>`;
    const bei = [["klingel", "Klingel"], ["unbekannt", "Unbekannter Finger"], ["sperre", "Sperre"], ["abgelehnt", "Abgelehnt"], ["zugang", "Jeder Zugang"]];
    if (s.schloss) bei.push(["schloss", "Schloss öffnet"]);
    if (s.tuerkontakt) bei.push(["tuer", "Tür geöffnet"]);
    let html = `<section class="karte abschnitt" aria-label="Benachrichtigungen"><h3>Benachrichtigungen</h3>
      <p class="leise" style="margin:4px 0 0;font-size:13px;line-height:1.4">Mit Foto. Beim Klingeln mit Knopf „Tür öffnen“ – auf dem iPhone erst nach Face ID, und nur 10 Minuten lang.${s.alarm_moeglich ? " Der Alarm „Tür ohne Zugang geöffnet“ kommt immer, als kritische Mitteilung." : ""}</p>`;
    if (!s.notify_dienste.length) {
      return html + '<p class="leise" style="margin:12px 0 0;font-size:13px">Kein Handy gefunden. Dafür muss die Home-Assistant-App auf dem Handy angemeldet sein.</p></section>';
    }
    html += `<div class="leise" style="margin-top:14px;font-size:13px">An</div><div class="chips" style="margin-top:8px;gap:6px">${s.notify_dienste.map((d) => chip("nachricht-an", d, geraeteName(d), e.benachrichtigen.includes(d))).join("")}</div>
      <div class="leise" style="margin-top:14px;font-size:13px">Bei</div><div class="chips" style="margin-top:8px;gap:6px">${bei.map(([id, n]) => chip("nachricht-bei", id, n, e.benachrichtigen_bei.includes(id))).join("")}${s.briefkasten ? chip("post-melden", "", "Post ist da", e.post_melden) : ""}</div>
      <div class="leise" style="margin-top:14px;font-size:13px">Beim Klingeln</div><div class="chips" style="margin-top:8px;gap:6px">${chip("klingel-laut", "", "Laut, auch wenn stumm", e.klingel_laut)}</div>
      <p class="leise" style="margin:8px 0 0;font-size:12px;line-height:1.4">Mit voller Lautstärke, auch bei stummem Handy und „Nicht stören“, also auch nachts. Auf dem iPhone müssen dafür in den Mitteilungen der Home-Assistant-App kritische Hinweise erlaubt sein.</p>`;
    return html + "</section>";
  }

  // --- Schichten (Detail, Person, Anlernen, Zuordnen) -------------------------------

  _schichtZeichnen() {
    const ebene = this.shadowRoot.querySelector(".ebene");
    const s = this._schicht;
    if (!s) {
      ebene.innerHTML = "";
      return;
    }
    // Eingabefelder beim Aktualisieren nicht überschreiben
    if (s.typ === "person-bearbeiten" && ebene.querySelector("input")) return;
    let html = "";
    if (s.typ === "detail") html = this._detail(s);
    else if (s.typ === "person") html = this._person(s);
    else if (s.typ === "person-bearbeiten") html = this._personBearbeiten(s);
    else if (s.typ === "anlernen") html = this._anlernen(s);
    else if (s.typ === "zuordnen") html = this._zuordnen(s);
    ebene.innerHTML = `<div class="schicht" role="dialog" aria-modal="true"><div class="app">${html}</div></div>`;
    this._bilderLaden();
  }

  _detail(s) {
    const liste = zusammenfassen(this._stand.ereignisse);
    const e = liste.find((x) => x.id === s.id || x.versuche.some((v) => v.id === s.id));
    if (!e) return this._kopfZurueck("Protokoll") + '<div class="leer">Dieser Eintrag ist nicht mehr da.</div>';
    const b = beschreibung(e, this._stand.ereignisse);
    const bildId = e.bild_id || (e.bild ? e.id : null);
    const n = Math.min(s.bild || 0, Math.max(0, (e.bilder || 1) - 1));
    const hauptbild = bildId && n ? `${bildId}_${n}` : bildId;
    let html = `<div class="kopf">${this._zurueckKnopf(s.zurueckText || "Protokoll")}<span style="flex:1"></span>${this._admin ? `<button class="ikon" data-aktion="eintrag-loeschen" data-wert="${e.id}" aria-label="Eintrag löschen">${icon("muell", 20)}</button>` : ""}</div>
      <div class="inhalt"><div class="foto">${hauptbild ? `<img data-bild="${hauptbild}" alt="Foto der Kamera">` : `<span>${this._stand.kamera ? "Kein Foto" : "Keine Kamera eingerichtet"}</span>`}
        <span class="marke-o" style="left:14px;bottom:14px">${datumKurz(e.zeit)} · ${uhrzeit(e.zeit)}${fotoZeit(e.foto_zeiten, n) ? ` · ${fotoZeit(e.foto_zeiten, n)}` : ""}</span>${b.ton === "warn" ? `<span class="badge">${{ unbekannt: "Unbekannt", schloss: "Blockiert", sperre: "Gesperrt", tuer: "Ohne Zugang" }[e.art] || "Abgelehnt"}</span>` : ""}</div>
      ${e.bilder > 1 ? `<div class="serie" role="group" aria-label="Fotoserie">${Array.from({ length: e.bilder }, (_, i) =>
        `<button class="${i === n ? "an" : ""}" data-aktion="serie" data-wert="${i}" aria-label="Foto ${i + 1}${fotoZeit(e.foto_zeiten, i) ? `, ${fotoZeit(e.foto_zeiten, i)}` : ""}" aria-pressed="${i === n}"><img data-bild="${bildId}${i ? `_${i}` : ""}" alt=""></button>`).join("")}</div>` : ""}
      <h1 class="titel" style="margin-top:20px;font-size:24px${b.ton === "warn" ? ";color:var(--ds-error)" : ""}">${esc(b.titel)}</h1><p class="unter" style="font-size:14px">${esc(b.unter)}${e.konfidenz ? ` · Übereinstimmung ${e.konfidenz}` : ""}</p>`;
    if (e.art === "klingel" && this._stand.darf_oeffnen !== false && !geoeffnetNach(e, this._stand.ereignisse) && Date.now() - new Date(e.zeit) < 10 * 60 * 1000) {
      html += `<section class="karte detail-oeffnen">${this._haltenKnopf()}<span><span style="display:block;font-size:16px;font-weight:500">Noch jemand da?</span><span class="leise" style="font-size:13px">Gedrückt halten öffnet die Tür.</span></span></section>`;
    }
    if (e.versuche.length > 1) {
      html += `<section class="karte" style="margin-top:18px;padding:6px 16px" aria-label="Versuche">${[...e.versuche].reverse().map((v) =>
        `<div class="versuch"><span class="mono leise" style="font-size:13px">${uhrzeit(v.zeit)}</span><span style="flex:1">Kein Treffer</span>${v.bild ? `<span class="leise" style="display:flex;gap:6px;font-size:12px">${icon("kamera", 16)}Foto</span>` : ""}</div>`).join("")}</section>`;
    }
    if (e.art === "unbekannt") {
      const g = this._stand.einstellungen.sperre_ab;
      html += `<div style="margin:20px 4px 0;display:flex;justify-content:space-between;font-size:13px"><span class="leise">Fehlversuche bis zur Sperre</span><span class="mono">${Math.min(this._stand.fehlversuche, g)} / ${g}</span></div>
        <div class="segmente" style="margin:10px 4px 0">${Array.from({ length: g }, (_, i) => `<span class="${i < this._stand.fehlversuche ? "an" : ""}"></span>`).join("")}</div>`;
    }
    if (bildId) html += `<div style="margin-top:24px"><a class="knopf" style="text-decoration:none;color:inherit" data-speichern="${bildId}" download="portier-${bildId}.jpg">Foto speichern</a></div>`;
    return html + "</div>";
  }

  _person(s) {
    const p = this._stand.personen.find((x) => x.id === s.id);
    if (!p) return this._kopfZurueck("Personen") + '<div class="leer">Diese Person gibt es nicht mehr.</div>';
    const auswahl = s.finger || null;
    const angelernt = auswahl && auswahl in p.finger;
    let html = `<div class="kopf">${this._zurueckKnopf("Personen")}<span style="flex:1"></span>${this._admin ? `<button class="zurueck" data-aktion="bearbeiten" data-wert="${p.id}">Bearbeiten</button>` : ""}</div>
      <div class="inhalt"><h1 class="titel">${esc(p.name)}</h1><p class="unter">${p.gueltig_bis ? `${p.abgelaufen ? "Abgelaufen am" : "Gültig bis"} ${datumKurz(p.gueltig_bis)} – danach löscht Portier die Finger aus dem Sensor.` : "Unbefristet"}</p>
      <section class="karte abschnitt" style="margin-top:18px"><h3>Finger</h3><p class="leise" style="margin:4px 0 0;font-size:13px">${this._admin ? "Tippe auf einen Finger, um ihn anzulernen oder zu entfernen." : "Angelernte Finger"}</p>
        ${hand(p.finger, { auswahl, waehlbar: this._admin })}<div class="hand-legende"><span>linke Hand</span><span>rechte Hand</span></div></section>`;
    if (auswahl && this._admin) {
      html += `<section class="karte abschnitt"><h3>${esc(grossAnfang(FINGER_NAMEN[auswahl]))}</h3>
        <p class="leise" style="margin:4px 0 12px;font-size:13px">${angelernt ? `Im Sensor als ID ${p.finger[auswahl]}.` : "Noch nicht angelernt."}</p>
        ${angelernt ? `<button class="knopf" data-aktion="finger-loesen" data-wert="${p.finger[auswahl]}">Nur Zuordnung lösen</button>
          <p class="leise" style="font-size:12px;margin:6px 2px 12px;line-height:1.4">Der Finger bleibt im Sensor und öffnet weiter. Er steht danach unter Personen als „ohne Namen“ und lässt sich jemand anderem zuordnen.</p>
          <button class="knopf gefahr" data-aktion="finger-entfernen" data-wert="${p.finger[auswahl]}">Aus dem Sensor löschen</button>`
          : `<button class="knopf haupt" data-aktion="anlernen" ${this._stand.demo ? "disabled" : ""}>${icon("plus", 18)}Jetzt anlernen</button>${this._stand.demo ? '<p class="leise" style="font-size:12px;margin:8px 0 0">In der Demo ohne ESP nicht möglich.</p>' : ""}`}</section>`;
    }
    return html + "</div>";
  }

  _personBearbeiten(s) {
    const p = s.id ? this._stand.personen.find((x) => x.id === s.id) : null;
    return `<div class="kopf">${this._zurueckKnopf(p ? esc(p.name) : "Personen")}</div><div class="inhalt">
      <h1 class="titel">${p ? "Person bearbeiten" : "Neue Person"}</h1>
      <form data-form="person"><label class="feld">Name<input name="name" required maxlength="40" autocomplete="off" value="${esc(p?.name || "")}"></label>
      <label class="feld">Gültig bis (für Gäste, optional)<input name="gueltig_bis" type="date" value="${esc(p?.gueltig_bis || "")}"></label>
      <button class="knopf haupt" style="margin-top:24px" type="submit">Speichern</button></form>
      ${p ? `<button class="knopf gefahr" style="margin-top:10px" data-aktion="person-loeschen" data-wert="${p.id}">Person und ihre Finger löschen</button>` : ""}</div>`;
  }

  _anlernen(s) {
    const lauf = this._stand.anlernen;
    const p = this._stand.personen.find((x) => x.id === s.person);
    const status = lauf?.status || "laeuft";
    const anteil = lauf ? lauf.scans / lauf.gesamt : 0;
    const texte = {
      laeuft: lauf ? [`Scan ${Math.min(lauf.scans + 1, lauf.gesamt)} von ${lauf.gesamt}`, lauf.scans ? "Finger kurz anheben und wieder auflegen." : "Finger flach auf den Sensor legen."] : ["Einen Moment …", ""],
      fertig: ["Angelernt", "Der Finger öffnet ab jetzt die Tür."],
      fehler: ["Hat nicht geklappt", "Nochmal versuchen, Finger ruhig und flach auflegen."],
    }[status];
    return `<div class="kopf"><button class="ikon" data-aktion="anlernen-abbrechen" aria-label="Abbrechen">${icon("zu")}</button><span style="flex:1;text-align:right;padding-right:12px;font-size:13px" class="leise">Finger anlernen</span></div>
      <div class="inhalt"><h1 class="titel" style="font-size:22px">${esc(p?.name || "")} · ${esc(grossAnfang(FINGER_NAMEN[s.finger] || ""))}</h1>
      <p class="unter mono" style="font-size:12px">${lauf ? `Platz im Sensor: ID ${lauf.finger_id}` : ""}</p>
      ${fingerabdruck(anteil, status)}
      <div class="mitte" style="margin-top:26px"><h2 class="stark" style="margin:0;font-size:26px;font-weight:600${status === "fehler" ? ";color:var(--ds-error)" : ""}">${texte[0]}</h2><p class="leise" style="margin:6px 0 0;font-size:15px">${texte[1]}</p>
      ${lauf ? `<div class="segmente" style="width:${44 * lauf.gesamt}px;margin:18px auto 0">${Array.from({ length: lauf.gesamt }, (_, i) => `<span style="${i < lauf.scans ? "background:var(--ds-gold)" : ""}"></span>`).join("")}</div>` : ""}</div>
      <div style="margin-top:28px;display:flex;flex-direction:column;gap:12px">
      ${status === "laeuft" ? '<p class="hinweis">Jedes Mal etwas anders auflegen – mal mehr die Spitze, mal mehr die Mitte. Das macht das Erkennen später zuverlässiger.</p>' : ""}
      ${status === "fertig" ? '<button class="knopf haupt" data-aktion="anlernen-fertig">Fertig</button>' : ""}
      ${status === "fehler" ? '<button class="knopf haupt" data-aktion="anlernen-nochmal">Nochmal</button>' : ""}</div></div>`;
  }

  _zuordnen(s) {
    const personen = this._stand.personen;
    const p = personen.find((x) => x.id === s.person) || personen[0];
    return `<div class="kopf">${this._zurueckKnopf("Personen")}</div><div class="inhalt">
      <h1 class="titel">Finger ${s.id} zuordnen</h1><p class="unter">Der Sensor kennt diesen Finger schon. Wem gehört er?</p>
      ${personen.length ? `<div class="chips">${personen.map((x) => `<button class="chip ${p && x.id === p.id ? "an" : ""}" aria-pressed="${p && x.id === p.id}" data-aktion="zuordnen-person" data-wert="${x.id}">${esc(x.name)}</button>`).join("")}</div>
      <section class="karte abschnitt" style="margin-top:14px"><h3>Welcher Finger?</h3>${hand(p.finger, { auswahl: s.finger, waehlbar: true })}<div class="hand-legende"><span>linke Hand</span><span>rechte Hand</span></div></section>
      <button class="knopf haupt" style="margin-top:18px" data-aktion="zuordnen-speichern" ${s.finger ? "" : "disabled"}>${s.finger ? `Als ${esc(FINGER_NAMEN[s.finger])} speichern` : "Finger wählen"}</button>`
        : '<div class="leer">Lege zuerst eine Person an.</div>'}
      ${this._admin ? `<button class="knopf gefahr" style="margin-top:10px" data-aktion="finger-entfernen" data-wert="${s.id}">Aus dem Sensor löschen</button>` : ""}</div>`;
  }

  _zurueckKnopf(text) {
    return `<button class="zurueck" data-aktion="schliessen">${icon("zurueck")}${text}</button>`;
  }

  _kopfZurueck(text) {
    return `<div class="kopf">${this._zurueckKnopf(text)}</div>`;
  }

  async _bilderLaden() {
    for (const img of this.shadowRoot.querySelectorAll("img[data-bild]:not([src])")) {
      const id = img.dataset.bild;
      let url = this._urls.get(id);
      if (!url) {
        try {
          const r = await this._hass.callWS({ type: "auth/sign_path", path: `/api/portier/bild/${id}`, expires: 3600 });
          url = r.path;
          this._urls.set(id, url);
        } catch {
          continue;
        }
      }
      img.src = url;
    }
    for (const a of this.shadowRoot.querySelectorAll("a[data-speichern]")) {
      const url = this._urls.get(a.dataset.speichern);
      if (url) a.href = url;
    }
  }

  // --- Bedienung -------------------------------------------------------------------

  _oeffnen(schicht) {
    this._schicht = schicht;
    this._schichtZeichnen();
  }

  async _klick(e) {
    const ziel = e.target.closest?.("[data-aktion]");
    if (ziel && ziel.tagName === "INPUT") return;
    const form = e.target.closest?.("form[data-form]");
    if (form && e.target.type === "submit") {
      e.preventDefault();
      await this._formSpeichern(form);
      return;
    }
    if (!ziel) return;
    const { aktion, wert } = ziel.dataset;
    const s = this._schicht;
    switch (aktion) {
      case "ansicht": this._ansicht = wert; this._zeichnen(); this.shadowRoot.querySelector(".inhalt").scrollTop = 0; break;
      case "live": await this._live.oeffnen(this._hass, this._stand); break;
      case "live-zu":
        liveMerker.bis = 0;
        liveMerker.erledigt = geradeGeklingelt(this._stand.ereignisse);
        this._live.schliessen();
        break;
      case "live-ton": this._live.tonUmschalten(); break;
      case "live-sprechen": await this._live.sprechenUmschalten(); break;
      case "filter": this._filter = wert; this._zeichnen(); break;
      case "detail": this._oeffnen({ typ: "detail", id: wert, zurueckText: this._ansicht === "klingel" ? "Klingel" : "Protokoll" }); break;
      case "serie": this._oeffnen({ ...s, bild: Number(wert) }); break;
      case "nachricht-an":
      case "nachricht-bei": {
        const feld = aktion === "nachricht-an" ? "benachrichtigen" : "benachrichtigen_bei";
        const alt = this._stand.einstellungen[feld];
        await this._ws({ type: "portier/einstellungen", [feld]: alt.includes(wert) ? alt.filter((x) => x !== wert) : [...alt, wert] });
        break;
      }
      case "person": this._oeffnen({ typ: "person", id: wert }); break;
      case "neue-person": this._oeffnen({ typ: "person-bearbeiten", id: null }); break;
      case "bearbeiten": this._oeffnen({ typ: "person-bearbeiten", id: wert, zurueck: { typ: "person", id: wert } }); break;
      case "zuordnen": this._oeffnen({ typ: "zuordnen", id: Number(wert), person: this._stand.personen[0]?.id, finger: null }); break;
      case "zuordnen-person": this._oeffnen({ ...s, person: wert, finger: null }); break;
      case "finger-waehlen": this._oeffnen({ ...s, finger: ziel.dataset.finger }); break;
      case "schliessen": this._oeffnen(s?.zurueck || null); break;
      case "zuordnen-speichern":
        await this._ws({ type: "portier/finger/zuordnen", finger_id: s.id, person_id: s.person || this._stand.personen[0].id, finger: s.finger });
        this._oeffnen(null); this._melden("Zugeordnet."); break;
      case "finger-loesen":
        if (!confirm("Zuordnung lösen? Der Finger bleibt im Sensor und öffnet die Tür weiter.")) return;
        await this._ws({ type: "portier/finger/loesen", finger_id: Number(wert) });
        this._oeffnen({ ...s, finger: null }); this._melden("Zuordnung gelöst."); break;
      case "finger-entfernen":
        if (!confirm("Diesen Finger aus dem Sensor löschen? Er öffnet die Tür danach nicht mehr.")) return;
        await this._ws({ type: "portier/finger/loeschen", finger_id: Number(wert) });
        this._oeffnen(s?.typ === "person" ? { ...s, finger: null } : null); this._melden("Finger gelöscht."); break;
      case "person-loeschen":
        if (!confirm("Person löschen? Ihre Finger werden auch aus dem Sensor gelöscht. Sollen sie weiter öffnen, vorher die Zuordnung der Finger lösen.")) return;
        await this._ws({ type: "portier/person/loeschen", person_id: wert });
        this._oeffnen(null); break;
      case "anlernen":
        await this._ws({ type: "portier/anlernen/start", person_id: s.id, finger: s.finger });
        this._oeffnen({ typ: "anlernen", person: s.id, finger: s.finger, zurueck: { typ: "person", id: s.id } }); break;
      case "anlernen-nochmal":
        await this._ws({ type: "portier/anlernen/abbrechen" });
        await this._ws({ type: "portier/anlernen/start", person_id: s.person, finger: s.finger }); break;
      case "anlernen-abbrechen":
      case "anlernen-fertig":
        await this._ws({ type: "portier/anlernen/abbrechen" }).catch(() => {});
        this._oeffnen(s.zurueck); break;
      case "eintrag-loeschen":
        if (!confirm("Eintrag und Foto löschen?")) return;
        await this._ws({ type: "portier/ereignis/loeschen", ereignis_id: wert });
        this._oeffnen(null); break;
      case "schloss-verriegeln":
        await this._ws({ type: "portier/schloss", befehl: "verriegeln" });
        this._melden("Wird verriegelt …"); break;
      case "leise":
        this._leise = !this._leise;
        localStorage.setItem("portier-leise", this._leise ? "1" : "0");
        this._zeichnen(); break;
      case "post-melden":
        await this._ws({ type: "portier/einstellungen", post_melden: !this._stand.einstellungen.post_melden }); break;
      case "klingel-laut":
        await this._ws({ type: "portier/einstellungen", klingel_laut: !this._stand.einstellungen.klingel_laut }); break;
      case "oeffnen-alle":
        await this._ws({ type: "portier/einstellungen", oeffnen_nur: null }); break;
      case "oeffnen-auswahl":
        if (this._stand.einstellungen.oeffnen_nur == null) await this._ws({ type: "portier/einstellungen", oeffnen_nur: [] });
        break;
      case "oeffnen-benutzer": {
        const alt = this._stand.einstellungen.oeffnen_nur || [];
        await this._ws({ type: "portier/einstellungen", oeffnen_nur: alt.includes(wert) ? alt.filter((x) => x !== wert) : [...alt, wert] });
        break;
      }
      case "schloss-foto":
        await this._ws({ type: "portier/einstellungen", schloss_foto: wert }); break;
      case "entsperren":
        await this._hass.callService("button", "press", { entity_id: this._stand.entitaeten.sperre_aufheben }); break;
      case "foto-bei": {
        const alt = this._stand.einstellungen.fotos_bei;
        await this._ws({ type: "portier/einstellungen", fotos_bei: alt.includes(wert) ? alt.filter((x) => x !== wert) : [...alt, wert] });
        break;
      }
      default:
    }
  }

  async _aenderung(e) {
    const aktion = e.target.dataset?.aktion;
    if (aktion === "aktiv") {
      await this._hass.callService("switch", e.target.checked ? "turn_on" : "turn_off", { entity_id: this._stand.entitaeten.aktiv });
    } else if (aktion === "summer-dauer") {
      await this._hass.callService("number", "set_value", { entity_id: this._stand.entitaeten.summer_dauer, value: Number(e.target.value) });
    } else if (aktion === "leise-dauer") {
      await this._ws({ type: "portier/einstellungen", leise_ms: Number(e.target.value) });
    } else if (aktion === "alarm-leer") {
      await this._ws({ type: "portier/einstellungen", alarm_leer: e.target.checked });
    } else if (aktion === "vorher-fotos") {
      await this._ws({ type: "portier/einstellungen", vorher_fotos: e.target.checked });
    } else if (aktion === "tuer-nachlauf") {
      await this._ws({ type: "portier/einstellungen", tuer_nachlauf: Number(e.target.value) });
    } else if (aktion === "aufbewahrung") {
      await this._ws({ type: "portier/einstellungen", aufbewahrung_tage: Number(e.target.value) });
    }
  }

  async _formSpeichern(form) {
    if (!form.reportValidity()) return;
    const daten = new FormData(form);
    const s = this._schicht;
    const r = await this._ws({ type: "portier/person/speichern", ...(s.id ? { person_id: s.id } : {}), name: daten.get("name"), gueltig_bis: daten.get("gueltig_bis") || null });
    this._schicht = null;
    this._oeffnen({ typ: "person", id: r.person_id, finger: null });
  }

  _halten(e) {
    const knopf = e.target.closest?.("[data-halten]");
    if (!knopf || knopf.disabled) return;
    if (e.type === "pointerdown") {
      knopf.setPointerCapture?.(e.pointerId);
      knopf.classList.add("drueckt");
      this._haltenTimer = setTimeout(async () => {
        knopf.classList.remove("drueckt");
        const befehl = knopf.dataset.halten;
        const text = knopf.dataset.text || "Halten";
        try {
          if (befehl) await this._ws({ type: "portier/schloss", befehl });
          else await this._ws({ type: "portier/oeffnen", ...(this._leise && this._stand.leise_moeglich ? { leise: true } : {}) });
          knopf.classList.add("offen");
          knopf.querySelector("small").textContent = befehl === "entriegeln" ? "Entriegelt" : "Offen";
          setTimeout(() => { knopf.classList.remove("offen"); knopf.querySelector("small").textContent = text; }, 2500);
        } catch { /* gemeldet */ }
      }, HALTEN_MS);
    } else {
      clearTimeout(this._haltenTimer);
      knopf.classList.remove("drueckt");
    }
  }
}

if (!customElements.get("portier-panel")) customElements.define("portier-panel", PortierPanel);
