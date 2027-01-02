// Panel „Portier“: Protokoll, Personen und Finger, Anlernen, Sicherheit.
// Ohne Build-Schritt: ein Web Component, Daten über die Websocket-Befehle `portier/*`.

import {
  FINGER_AKTIONEN, FINGER_NAMEN, GERAETE, HAND, anDerTuer, anlageBanner, anlageZustand, anlernWahl, anwesenheitText, autoErgebnis, bandProzent, beschreibung, datumKurz, dauerText, direktlink, fingerAktion, fingerAktionKurz, fotoZeit, geoeffnetNach, geradeGeklingelt, geraeteName,
  grossAnfang, gruppieren, initialen, liveKameras, nachBereich, nukiZustand, oeffnet, restSekunden, schlossZustand, speicherStand, tagName, tagesZahlen, tuerNach, tuerZustand, uhrzeit,
  vereinen, zahlenText, zusammenfassen,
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
  finger: '<path d="M6 17.5c.7-1.6 1-3.3 1-5.5a5 5 0 0 1 10 0c0 2.6-.3 4.8-.9 7"/><path d="M12 11.5c0 3.4-.6 6.2-1.8 8.5M3.8 14c.2-.7.2-1.3.2-2a8 8 0 0 1 13-6.2M19.6 9.5c.3.8.4 1.6.4 2.5 0 1.5-.1 2.8-.3 4"/>',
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
.zustand.aus{color:var(--ds-text-2)}.zustand.ok{color:var(--ds-ok)}.zustand.warn{color:var(--ds-warn)}.zustand.fehler{color:var(--ds-error)}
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
.laedt{animation:rein .3s .4s both}
.aeltere{margin-top:20px}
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
.anlage{padding:18px 18px 18px 20px;margin:4px 0 10px}
.anlage .reihe{display:flex;align-items:center;gap:14px}
.anlage .reihe>div{flex:1;min-width:0}
.anlage .name{font-size:18px;font-weight:600;line-height:1.2}
.anlage p{margin:8px 0 0;font-size:13px;line-height:1.4;color:var(--ds-text-2)}
.anlage p.warn{color:var(--ds-warn)}
.anlage .knopf{width:auto;flex:none;padding:0 18px}
.banner{display:flex;align-items:center;gap:12px;width:100%;box-sizing:border-box;margin:0 0 14px;padding:12px 16px;border:1px solid transparent;border-radius:var(--ds-radius-m);font:inherit;font-size:13px;line-height:1.4;text-align:left}
.banner b{display:block;font-weight:600}
.banner svg{flex:none}
.banner.scharf{background:var(--ds-gold);color:var(--ds-on-gold)}
.banner.alarm{background:var(--ds-error);color:var(--ds-bg)}
.banner.test{border:1px dashed var(--ds-warn);background:var(--ds-surface);color:var(--ds-text)}
.banner.test b,.banner.test svg{color:var(--ds-warn)}
button.banner{cursor:pointer}
.anlage.alarm{outline:2px solid var(--ds-error);outline-offset:-2px}
.wahl-zeile{padding:10px 0;border-bottom:1px solid var(--ds-line)}.wahl-zeile:last-child{border-bottom:0}
.wahl-zeile label{min-height:40px;display:flex;align-items:center;justify-content:space-between;gap:12px;font-size:15px}
.wahl-zeile small{display:block;font-size:12px;color:var(--ds-text-2);margin-top:2px}
.wahl-zeile .chip{margin-top:8px;min-height:34px;padding:0 12px;font-size:13px}
.zeile-knopf{width:100%;border:0;border-bottom:1px solid var(--ds-line);background:none;color:inherit;text-align:left;padding:12px 0}
.detail-oeffnen{display:flex;align-items:center;gap:16px;margin-top:18px;padding:14px 16px}
@keyframes blink{0%,100%{opacity:1}50%{opacity:.35}}
@keyframes puls{0%,100%{opacity:.3}50%{opacity:1}}
@keyframes zeichnen{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes rein{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
`;

const LAEDT = '<div class="leer laedt" role="status">Wird geladen …</div>';

// Übersteht, dass Home Assistant das Panel beim Zurückkehren in die App abhängt oder neu baut:
// `bis` = so lange kommt das Live-Bild dann wieder, `erledigt` = dieses Klingeln wurde geschlossen
const liveMerker = { bis: 0, erledigt: null };
const LIVE_MERKEN_MS = 60 * 1000;
const TAGE_ANFANG = 3;
const TAGE_MEHR = 7;

class PortierPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._ansicht = "protokoll";
    this._filter = "alle";
    this._leise = localStorage.getItem("portier-leise") === "1"; // je Gerät gemerkt
    this._stand = null;
    this._schicht = null; // {typ, ...}
    this._listen = {}; // je Filter: {tage, eintraege, alle, weitere}, kommt vom Server
    this._tage = {}; // je Filter: so viele Tage mit Einträgen zeigen, sonst TAGE_ANFANG
    this._einzeln = []; // nachgeladener Eintrag aus einer älteren Benachrichtigung, mit Umfeld
    this._urls = new Map();
    this._signatur = "";
  }

  set hass(hass) {
    const erstes = !this._hass;
    this._hass = hass;
    this.toggleAttribute("hell", hass.themes?.darkMode === false);
    if (erstes) this._starten();
    else if (this._stand && this._statusSignatur() !== this._signatur) this._zeichnen();
    if (this._stand) this._speicherZeigen();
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
    const filter = this._listenFilter;
    try {
      const [stand, liste] = await Promise.all([
        this._hass.callWS({ type: "portier/stand" }),
        filter ? this._listeHolen(filter) : null,
      ]);
      this._stand = stand;
      this._listen = {}; // die anderen Listen sind jetzt womöglich veraltet
      if (liste) this._listen[filter] = liste;
    } catch (err) {
      this._fehler(err);
      return;
    }
    this._zeichnen();
  }

  // Welche Liste die gezeigte Ansicht braucht
  get _listenFilter() {
    return { protokoll: this._filter, klingel: "klingel" }[this._ansicht] || null;
  }

  async _listeHolen(filter) {
    const tage = this._tage[filter] || TAGE_ANFANG;
    const l = await this._hass.callWS({ type: "portier/ereignisse", filter, tage });
    return { tage, eintraege: l.eintraege, alle: vereinen(l.eintraege, l.bezuege), weitere: l.weitere };
  }

  // Liste der Ansicht. Fehlt sie oder sind es zu wenige Tage, wird sie geholt und neu gezeichnet.
  _liste(filter) {
    const da = this._listen[filter];
    const tage = this._tage[filter] || TAGE_ANFANG;
    const schluessel = `${filter} ${tage}`;
    if (da?.tage !== tage && this._holt !== schluessel) {
      this._holt = schluessel;
      this._listeHolen(filter).then((l) => {
        this._listen[filter] = l;
      }, (err) => {
        // Bei den Tagen bleiben, die schon da sind; der Knopf lässt sich noch einmal drücken
        if (da) this._tage[filter] = da.tage;
        this._fehler(err);
      }).finally(() => {
        if (this._holt === schluessel) this._holt = null;
        if (this.isConnected && this._hass && this._listen[filter] && this._listenFilter === filter) this._zeichnen();
      });
    }
    return da;
  }

  // Ältere Einträge kommen erst auf Wunsch: 3 Tage am Anfang, je Tippen 7 weitere
  _aeltereKnopf(filter, liste) {
    if (!liste.weitere) return "";
    const holt = (this._tage[filter] || TAGE_ANFANG) !== liste.tage;
    return `<button class="knopf aeltere" data-aktion="aeltere" data-wert="${filter}" ${holt ? "disabled" : ""}>${holt ? "Wird geladen …" : "Ältere Einträge laden"}</button>`;
  }

  // Beim Verlassen einer Ansicht wieder mit wenigen Tagen anfangen
  _einklappen() {
    for (const f of Object.keys(this._tage)) delete this._listen[f];
    this._tage = {};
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
      handys_voll: "Am ESP sind alle 6 Plätze für Geräte belegt.",
      sensor_voll: "Im Sensor ist kein Platz mehr frei.",
      finger_belegt: "Dieser Finger ist bei der Person schon angelernt.",
      finger_unbekannt: "Dieser Finger gehört keiner Person mehr.",
      name_fehlt: "Bitte einen Namen eingeben.",
      nicht_erlaubt: "Du darfst die Tür nicht über Portier öffnen.",
      anlage_aus: "Die Alarmanlage ist ausgeschaltet.",
      anlage_erst_unscharf: "Dafür muss die Alarmanlage unscharf sein.",
      anlage_ohne_melder: "Es gibt nichts zu überwachen. Unter Sicherheit → Alarmanlage Bewegungsmelder wählen.",
      pin_falsch: "Die PIN stimmt nicht.",
      pin_gesperrt: "Zu viele falsche PINs. Warte eine Minute.",
      pin_ungueltig: "Die PIN muss aus 4 bis 8 Ziffern bestehen.",
      test_ohne_ziel: "Für diesen Test ist nichts ausgewählt.",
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
      nuki: this._stand.nuki && !this._stand.demo ? [an("nuki_gekoppelt"), an("nuki_koppeln"), an("nuki_verbunden")] : undefined,
      schlossBatterie: sch ? zustandVon(sch.batterie) : undefined,
      // In der Auswahl der Melder leuchtet mit, wer gerade Bewegung sieht
      melder: this._schicht?.wahl === "melder" ? this._auswahl?.melder.map((m) => zustandVon(m.id)) : undefined,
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
    inhalt.innerHTML = this._anlageBanner() + (ansichten[this._ansicht] || (() => this._protokoll()))();
    this._schichtZeichnen();
    this._bilderLaden();
    this._live.zeichnen();
    this._herunterzaehlen();
  }

  // Restzeit der Alarmanlage jede Sekunde nachführen, ohne neu zu zeichnen
  _herunterzaehlen() {
    clearTimeout(this._zaehler);
    const ziele = this.shadowRoot.querySelectorAll("[data-bis]");
    if (!ziele.length || !this.isConnected) return;
    for (const ziel of ziele) ziel.textContent = `noch ${dauerText(restSekunden(ziel.dataset.bis))}`;
    this._zaehler = setTimeout(() => this._herunterzaehlen(), 1000);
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
      (e.art !== "schloss" || oeffnet(e) || e.aktion === "blockiert") && (e.art !== "tuer" || e.bewertung === "einbruch") && (e.art !== "anlage" || ["alarm", "bewegung"].includes(e.aktion)) && !(e.art === "auto" && e.testbetrieb));
    const farbe = { zugang: "var(--ds-ok)", unbekannt: "var(--ds-error)", abgelehnt: "var(--ds-error)", sperre: "var(--ds-error)", schloss: "var(--ds-gold)", tuer: "var(--ds-error)", anlage: "var(--ds-error)", auto: "var(--ds-error)" };
    const jetzt = bandProzent(new Date().toISOString());
    let html = `${this._anlageKarte()}<section class="karte geraet" aria-label="Haustür">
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
    if (s.anlage?.aktiv || s.ereignisse.some((e) => e.art === "anlage")) filter.push(["anlage", "Alarmanlage"]);
    html += `<div class="chips filter" role="group" aria-label="Filter">${filter.map(([id, n]) =>
      `<button class="chip ${this._filter === id ? "an" : ""}" aria-pressed="${this._filter === id}" data-aktion="filter" data-wert="${id}">${n}</button>`).join("")}</div>`;
    const geladen = this._liste(this._filter);
    if (!geladen) return html + LAEDT;
    const liste = zusammenfassen(geladen.eintraege);
    if (!liste.length) {
      html += `<div class="leer"><span class="stark">Noch ruhig hier</span>Sobald jemand einen Finger auflegt oder klingelt, steht es in diesem Protokoll.</div>`;
      return html;
    }
    for (const g of gruppieren(liste)) {
      html += `<h2 class="gruppe">${g.name}</h2><div class="karte liste-karte">`;
      for (const e of g.eintraege) html += this._eintrag(e, geladen.alle);
      html += "</div>";
    }
    return html + this._aeltereKnopf(this._filter, geladen);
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

  // Auf jeder Seite sichtbar, solange die Anlage scharf oder im Testbetrieb ist
  _anlageBanner() {
    const a = this._stand.anlage;
    const b = anlageBanner(a);
    if (!b) return "";
    const inhalt = `${icon("schild", 20)}<span><b>${b.titel}${a.zustand === "wird_scharf" ? `, <span class="mono" data-bis="${a.bis}"></span>` : ""}</b>${b.text}</span>`;
    return this._ansicht !== b.ziel && (b.ziel === "protokoll" || this._admin)
      ? `<button class="banner ${b.art}" data-aktion="ansicht" data-wert="${b.ziel}">${inhalt}</button>`
      : `<div class="banner ${b.art}" role="${b.art === "alarm" ? "alert" : "status"}">${inhalt}</div>`;
  }

  // Alarmanlage: Zustand und der eine Knopf, ganz oben im Protokoll
  _anlageKarte() {
    const a = this._stand.anlage;
    if (!a?.aktiv) return "";
    const z = anlageZustand(a);
    return `<section class="karte anlage ${a.zustand === "alarm" && !a.testbetrieb ? "alarm" : ""}" aria-label="Alarmanlage" ${a.zustand === "alarm" ? 'role="alert"' : ""}>
      <div class="reihe"><div><div class="name">Alarmanlage</div><div class="zustand ${z.ton}"><span class="punkt-z"></span>${z.titel}
        ${a.zustand === "wird_scharf" ? `<span class="mono" data-bis="${a.bis}"></span>` : ""}</div></div>
        <button class="knopf ${z.an ? "" : "haupt"}" data-aktion="anlage-schalten" data-wert="${z.an ? "unscharf" : "scharf"}">${icon("schild", 18)}${z.an ? "Unscharf" : "Scharf schalten"}</button></div>
      <p>${z.unter}</p>${a.probleme.length ? `<p class="warn">${esc(a.probleme.join(", "))}: wird nicht überwacht.</p>` : ""}</section>`;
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
    const k = s.klingel;
    let html = `<h1 class="titel">Klingel</h1><p class="unter">Heute ${k.heute}× · in 7 Tagen ${k.woche}×${k.verpasst ? ` · ${k.verpasst} nicht geöffnet` : ""}</p>`;
    if (!s.entitaeten.klingel && !s.demo) {
      html += '<p class="hinweis" style="margin-top:16px">Am ESP gibt es kein Event „Klingel“. Mit der ESPHome-Konfiguration aus dem Repo landet jedes Klingeln hier.</p>';
    } else if (!s.kamera) {
      html += '<p class="hinweis" style="margin-top:16px">Noch keine Kamera gewählt. Unter Einstellungen → Geräte &amp; Dienste → Portier → Neu konfigurieren eine Kamera wählen, dann gibt es zu jedem Klingeln Fotos.</p>';
    }
    if (liveKameras(s).alle.length) {
      html += `<button class="karte live-start" data-aktion="live"><span class="rund">${icon("kamera")}</span><span style="flex:1"><span style="display:block;font-size:16px;font-weight:600">Live ansehen</span><span class="leise" style="font-size:13px">Bild der Haustür, sprechen und öffnen</span></span><span class="leise">${icon("weiter", 18)}</span></button>`;
    }
    const liste = this._liste("klingel");
    if (!liste) return html + LAEDT;
    if (!liste.eintraege.length) {
      return html + '<div class="leer"><span class="stark">Noch hat niemand geklingelt</span>Jedes Klingeln landet hier, mit einer kurzen Fotoserie der Türkamera.</div>';
    }
    for (const g of gruppieren(liste.eintraege)) {
      html += `<h2 class="gruppe">${g.name}</h2><div class="galerie">`;
      for (const e of g.eintraege) {
        const offen = geoeffnetNach(e, liste.alle) || tuerNach(e, liste.alle);
        const text = offen ? esc(beschreibung(e, liste.alle).unter) : "Nicht geöffnet";
        html += `<button class="besuch" data-aktion="detail" data-wert="${e.id}" aria-label="Klingeln um ${uhrzeit(e.zeit)}, ${text}">
          <span class="besuch-bild">${e.bild ? `<img data-bild="${e.id}" alt="">` : icon("klingel", 28)}
          <span class="marke-o" style="left:10px;bottom:10px">${uhrzeit(e.zeit)}</span>${e.bilder > 1 ? `<span class="anzahl">${e.bilder} Fotos</span>` : ""}</span>
          <span class="besuch-text ${offen ? "" : "warn"}">${text}</span></button>`;
      }
      html += "</div>";
    }
    return html + this._aeltereKnopf("klingel", liste);
  }

  _eintrag(e, ereignisse) {
    const b = beschreibung(e, ereignisse);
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
    if (this._admin) html += `<button class="knopf haupt" style="margin-top:18px" data-aktion="neue-person">${icon("plus", 18)}Person hinzufügen</button>
      <button class="knopf" style="margin-top:10px" data-aktion="finger-anlernen">${icon("finger", 18)}Finger anlernen</button>`;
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
    html += this._nukiAmEsp() + this._speicherKarte();
    html += this._autoUnlock();
    html += this._anlageSicherheit();
    html += this._summer();
    html += this._oeffnenDuerfen();
    html += this._nachrichten();
    html += this._nachlauf();
    return html;
  }

  _anlageSicherheit() {
    const a = this._stand.anlage;
    if (!a || (!a.aktiv && !this._admin)) return "";
    return `<section class="karte zeilen" style="margin-top:10px" aria-label="Alarmanlage">
      ${this._schalterZeile("anlage-aktiv", "Alarmanlage", "Bewegung im Haus oder die Haustür lösen aus, wenn du sie scharf schaltest. Mit Licht und auf Wunsch mit Ton.", a.aktiv)}
      ${a.aktiv ? this._schalterZeile("testbetrieb", "Testbetrieb", "Scharf schalten und auslösen wie im Ernstfall, aber nur mit Mitteilungen. Licht und Ton bleiben aus. Umschalten geht nur unscharf.", a.testbetrieb, "anlage") : ""}
      ${this._admin ? this._zeileKnopf("anlage-einrichten", "", "Einrichten und testen", "Bewegungsmelder, PIN, Licht und Ton") : ""}</section>`;
  }

  // Nuki über Bluetooth am Tür-ESP: koppeln, übernehmen, entkoppeln
  _nukiAmEsp() {
    const s = this._stand;
    if (s.demo) return "";
    if (!s.nuki) {
      return this._admin && !s.entitaeten.finger_aktionen ? `<section class="karte abschnitt" aria-label="Nuki am ESP"><h3>Nuki am Tür-ESP</h3>
        <p class="leise" style="margin:4px 0 0;font-size:13px;line-height:1.4">Finger können auch ein Nuki bedienen, ohne Nuki Bridge. Dafür die ESPHome-Datei aus dem Repo neu flashen.</p></section>` : "";
    }
    const [gekoppelt, koppelt, verbunden] = this._status().nuki;
    const z = nukiZustand({ online: this._status().online, gekoppelt, koppelt, verbunden });
    const signal = parseFloat(this._zustand("nuki_signal")?.state);
    const knopf = (befehl, text, art = "") => `<button class="knopf ${art}" style="margin-top:12px" data-aktion="nuki" data-wert="${befehl}">${text}</button>`;
    const schritte = `<ol class="leise" style="margin:12px 0 0;padding-left:20px;font-size:13px;line-height:1.5">
      <li>Nuki Bridge abstecken.</li>
      <li>In der Nuki-App beim Schloss unter Einstellungen → Funktionen &amp; Konfiguration → Taste und LED das Koppeln über Bluetooth erlauben.</li>
      <li>Hier „Nuki koppeln“ tippen.</li>
      <li>Am Schloss die Taste etwa 5 Sekunden halten, bis der Ring dauerhaft leuchtet.</li></ol>`;
    let html = `<section class="karte abschnitt" aria-label="Nuki am ESP"><h3>Nuki am Tür-ESP</h3>
      <div class="zustand ${z.ton}"><span class="punkt-z"></span>${z.titel}</div>`;
    if (z.art === "gekoppelt") {
      html += `<p class="leise" style="margin:6px 0 0;font-size:13px;line-height:1.4">${signal < 0 ? `Bluetooth-Signal ${Math.round(signal)} dBm. ` : ""}${s.nuki.in_portier ? "Was ein Finger tut, stellst du unter Personen ein." : "Portier bedient und überwacht noch ein anderes oder kein Schloss."}</p>`;
      if (this._admin) html += `${s.nuki.in_portier ? "" : knopf("verwenden", "Dieses Schloss in Portier verwenden", "haupt")}${knopf("entkoppeln", "Entkoppeln", "gefahr")}`;
    } else if (this._admin && z.art !== "weg") {
      html += schritte + (z.art === "koppelt" ? knopf("abbrechen", "Koppeln abbrechen") : knopf("koppeln", "Nuki koppeln", "haupt"));
    }
    return `${html}</section>`;
  }

  // Auto-Unlock: öffnen, wenn jemand heimkommt und sein Handy oder seine Uhr an der Tür ist
  _autoUnlock() {
    const s = this._stand;
    const a = s.auto;
    if (!a) {
      return this._admin && s.nuki ? `<section class="karte abschnitt" aria-label="Auto-Unlock"><h3>Auto-Unlock</h3>
        <p class="leise" style="margin:4px 0 0;font-size:13px;line-height:1.4">Portier kann iPhone und Apple Watch an der Tür erkennen und beim Heimkommen aufmachen. Dafür die ESPHome-Datei ab Portier 0.15.0 flashen.</p></section>` : "";
    }
    if (!a.aktiv && !this._admin) return "";
    const aus = this._admin ? "" : "disabled";
    const wahl = (name, text, feld, werte) => `<div class="zeile lang"><span><span style="display:block">${name}</span><span class="leise" style="display:block;font-size:12px;line-height:1.4">${text}</span></span>
      <select data-auto="${feld}" aria-label="${name}" ${aus}>${werte.map(([w, n]) => `<option value="${w}" ${w === a[feld] ? "selected" : ""}>${n}</option>`).join("")}</select></div>`;
    const mit = (werte, jetzt) => [...new Set([...werte, jetzt])].sort((x, y) => x - y);
    let html = `<section class="karte zeilen" style="margin-top:10px" aria-label="Auto-Unlock">
      ${this._schalterZeile("aktiv", "Auto-Unlock", "Macht auf, wenn jemand heimkommt und sein iPhone oder seine Apple Watch an der Tür ist.", a.aktiv, "auto")}`;
    if (!a.aktiv) return `${html}</section>`;
    const probleme = [];
    const mitGeraet = s.personen.filter((p) => a.personen[p.id]);
    if (!mitGeraet.length) probleme.push("Noch kein Gerät gekoppelt. Das geht unter Personen bei der jeweiligen Person.");
    for (const p of mitGeraet) {
      const lage = a.personen[p.id];
      if (!lage.bewohner) probleme.push(`${p.name}: Unter Personen die Person in Home Assistant wählen, sonst fehlt die Ortung.`);
      else if (!lage.ortung) probleme.push(`${p.name}: Die Person in Home Assistant hat kein Handy für die Ortung.`);
      if (lage.fehlt.length) probleme.push(`${p.name}: Der ESP kennt ${lage.fehlt.map((g) => GERAETE[g].name).join(" und ")} nicht mehr, bitte neu koppeln.`);
    }
    if (a.testmodus && !s.einstellungen.benachrichtigen.length) probleme.push("Für die Testnachrichten unten bei Benachrichtigungen ein Handy wählen.");
    html += `${this._schalterZeile("testmodus", "Testmodus", "Es kommt nur die Nachricht „Jetzt würde ich aufmachen“, die Tür bleibt zu.", a.testmodus, "auto")}
      ${wahl("Was tun?", "Öffnen zieht auch die Falle, die Tür springt auf", "aktion", [["oeffnen", "Öffnen"], ["aufschliessen", "Nur aufschließen"]])}
      ${wahl("Ab welcher Signalstärke", "Näher an 0 heißt: näher an der Tür", "schwelle", mit([-50, -55, -60, -65, -70, -75, -80, -85], a.schwelle).reverse().map((x) => [x, `−${-x} dBm`]))}
      ${wahl("Mindestens weg gewesen", "Kürzere Wege zählen nicht als Heimkommen", "abwesend", mit([3, 5, 10, 15, 30, 60], a.abwesend).map((x) => [x, `${x} min`]))}
      ${wahl("Nach der Heimkehr bereit", "So lange nach der Rückkehr in die Zuhause-Zone darf die Tür aufgehen. Kürzer ist sicherer", "fenster", mit([2, 3, 5, 10, 15, 20, 30], a.fenster).map((x) => [x, `${x} min`]))}
      <p class="leise" data-handy-signal style="margin:0;padding:12px 0;font-size:13px;line-height:1.4">${esc(this._handySignal())}</p>
      ${probleme.map((p) => `<p role="alert" style="margin:0;padding:0 0 12px;font-size:13px;line-height:1.4;color:var(--ds-error)">${esc(p)}</p>`).join("")}</section>`;
    if (a.letzte.length) {
      html += `<section class="karte zeilen" style="margin-top:10px" aria-label="Letzte Heimkehr">${a.letzte.slice(0, 5).map((e) =>
        `<div class="zeile lang"><span><span style="display:block">${esc(e.person || "Gelöschte Person")}</span><span class="leise" style="display:block;font-size:12px;line-height:1.4">${autoErgebnis(e.ergebnis, e.signal, e.test)}</span></span><span class="wert mono">${tagName(e.zeit)} ${uhrzeit(e.zeit)}</span></div>`).join("")}</section>`;
    }
    return html;
  }

  _handySignal() {
    return anDerTuer(this._stand.personen, this._zustand("handy_signal")?.state);
  }

  // Geräte einer Person für Auto-Unlock
  _personGeraete(p) {
    const a = this._stand.auto;
    if (!a || (!this._admin && !Object.keys(p.geraete).length)) return "";
    const lage = a.personen[p.id];
    const zeile = ([id, { name }]) => {
      const da = id in p.geraete;
      const fehlt = lage?.fehlt.includes(id);
      const knopf = !this._admin ? `<span class="wert">${da ? "Gekoppelt" : "–"}</span>`
        : da && !fehlt ? `<button class="chip" data-aktion="geraet-loeschen" data-wert="${id}" aria-label="${name} entfernen">Entfernen</button>`
          : `<button class="chip" data-aktion="geraet-koppeln" data-wert="${id}" aria-label="${name} koppeln">Koppeln</button>`;
      return `<div class="zeile"><span><span style="display:block">${name}</span><span class="leise" style="display:block;font-size:12px">${fehlt ? "Am ESP nicht mehr bekannt" : da ? "Gekoppelt" : "Nicht gekoppelt"}</span></span>${knopf}</div>`;
    };
    const wahl = `<div class="zeile lang"><span><span style="display:block">Ortung</span><span class="leise" style="display:block;font-size:12px;line-height:1.4">Person in Home Assistant, die zu Hause oder weg meldet</span></span>
      <select data-aktion="bewohner" data-wert="${p.id}" aria-label="Person in Home Assistant" ${this._admin ? "" : "disabled"}><option value="">${p.ha_person ? "Nach dem Namen" : lage && !lage.bewohner ? "Bitte wählen" : "Nach dem Namen"}</option>${a.bewohner.map((b) =>
        `<option value="${esc(b.entitaet)}" ${b.entitaet === p.ha_person ? "selected" : ""}>${esc(b.name)}</option>`).join("")}</select></div>`;
    return `<section class="karte zeilen" style="margin-top:10px" aria-label="Auto-Unlock">
      <div class="zeile"><h3>Auto-Unlock</h3><span class="wert">${a.aktiv ? (a.testmodus ? "Testmodus" : "An") : "Aus"}</span></div>
      ${Object.entries(GERAETE).map(zeile).join("")}${Object.keys(p.geraete).length ? wahl : ""}</section>`;
  }

  _koppeln(s) {
    const p = this._stand.personen.find((x) => x.id === s.person);
    const lauf = this._stand.auto?.kopplung;
    const status = lauf?.status || "laeuft";
    const { name, schritte } = GERAETE[s.geraet];
    const texte = {
      laeuft: ["Warte auf das Gerät …", "Portier ist 2 Minuten lang sichtbar."],
      fertig: ["Gekoppelt", `Portier erkennt das Gerät ab jetzt an der Tür. Den Eintrag „Portier“ kannst du auf dem Gerät wieder entfernen.`],
      abgelaufen: ["Kein Gerät hat sich gemeldet", "Geh näher an die Tür und versuche es noch einmal."],
      doppelt: ["Dieses Gerät ist schon gekoppelt", "Es gehört bereits zu einer Person. Dort zuerst entfernen."],
      fehler: ["Hat nicht geklappt", "Steht „Portier“ schon in den Bluetooth-Einstellungen, dort entfernen und noch einmal versuchen."],
    }[status];
    return `<div class="kopf"><button class="ikon" data-aktion="koppeln-ende" aria-label="Schließen">${icon("zu")}</button><span style="flex:1;text-align:right;padding-right:12px;font-size:13px" class="leise">Gerät koppeln</span></div>
      <div class="inhalt"><h1 class="titel" style="font-size:22px">${esc(p?.name || "")} · ${name}</h1>
      <div class="mitte" style="margin-top:26px" role="status"><h2 class="stark" style="margin:0;font-size:24px;font-weight:600${["laeuft", "fertig"].includes(status) ? "" : ";color:var(--ds-error)"}">${texte[0]}</h2><p class="leise" style="margin:6px 0 0;font-size:15px;line-height:1.4">${texte[1]}</p></div>
      ${status === "laeuft" ? `<section class="karte abschnitt" style="margin-top:24px"><ol style="margin:0;padding-left:20px;font-size:15px;line-height:1.6">${schritte.map((x) => `<li>${x}</li>`).join("")}</ol></section>` : ""}
      <div style="margin-top:28px">${status === "laeuft" ? "" : status === "fertig" ? '<button class="knopf haupt" data-aktion="koppeln-ende">Fertig</button>'
        : status === "doppelt" ? '<button class="knopf" data-aktion="koppeln-ende">Zurück</button>' : '<button class="knopf haupt" data-aktion="koppeln-nochmal">Nochmal</button>'}</div></div>`;
  }

  // Arbeitsspeicher des ESP; die Zahlen ändern sich jede Minute und werden ohne neues Zeichnen gesetzt
  _speicher() {
    const roh = (r) => this._zustand(r)?.state;
    return speicherStand({ frei: roh("speicher_frei"), tief: roh("speicher_tief"), block: roh("speicher_block") });
  }

  _speicherKarte() {
    const w = this._speicher();
    if (!w) return "";
    const grund = this._zustand("neustartgrund")?.state;
    const zeile = (name, feld) => `<div class="zeile"><span>${name}</span><span class="wert mono" data-speicher="${feld}">${w[feld]}</span></div>`;
    return `<section class="karte zeilen" style="margin-top:10px" aria-label="Arbeitsspeicher des ESP">
      ${zeile("ESP-Speicher frei", "frei")}${zeile("Tiefststand seit Neustart", "tief")}${zeile("Größter freier Block", "block")}
      ${grund && !["unknown", "unavailable"].includes(grund) ? `<div class="zeile"><span>Letzter Neustart</span><span class="wert">${esc(grund)}</span></div>` : ""}
      <p data-speicher-knapp ${w.knapp ? "" : "hidden"} style="margin:0;padding:12px 0;font-size:13px;line-height:1.4;color:var(--ds-error)">Der Speicher wird knapp, der ESP könnte abstürzen. Bitte die Diagnose-Datei schicken.</p></section>`;
  }

  _speicherZeigen() {
    const handy = this.shadowRoot.querySelector("[data-handy-signal]");
    if (handy && handy.textContent !== this._handySignal()) handy.textContent = this._handySignal();
    const felder = this.shadowRoot.querySelectorAll("[data-speicher]");
    const w = felder.length ? this._speicher() : null;
    if (!w) return;
    for (const f of felder) if (f.textContent !== w[f.dataset.speicher]) f.textContent = w[f.dataset.speicher];
    this.shadowRoot.querySelector("[data-speicher-knapp]").hidden = !w.knapp;
  }

  // Auswahl „Was macht der Finger?“, sobald der ESP das Nuki bedienen kann
  _fingerWahl(fingerId) {
    const { nuki } = this._stand;
    if (!nuki) return "";
    const jetzt = fingerAktion(nuki, fingerId);
    const offen = jetzt !== "summer" && this._status().nuki?.[0] === false;
    return `<label style="display:block;font-size:13px" class="leise">Was macht der Finger?
      <select style="display:block;width:100%;min-height:48px;margin-top:6px;font-size:15px;color:var(--ds-text)" data-aktion="finger-aktion" data-wert="${fingerId}" ${this._admin ? "" : "disabled"}>${FINGER_AKTIONEN.map(([id, text]) => `<option value="${id}" ${id === jetzt ? "selected" : ""}>${text}</option>`).join("")}</select></label>
      <p class="${offen ? "" : "leise"}" style="font-size:12px;margin:6px 2px 0;line-height:1.4${offen ? ";color:var(--ds-error)" : ""}">${offen ? "Das Nuki ist noch nicht gekoppelt, der Finger bewirkt so lange nichts. Koppeln unter Sicherheit." : "Gespeichert am Tür-ESP, gilt auch ohne Home Assistant."}</p>`;
  }

  _zeileKnopf(aktion, wert, name, text) {
    return `<button class="zeile zeile-knopf" data-aktion="${aktion}" data-wert="${wert}"><span><span style="display:block">${name}</span><span class="leise" style="display:block;font-size:12px;line-height:1.4">${esc(text)}</span></span><span class="leise">${icon("weiter", 18)}</span></button>`;
  }

  // Einstellungen der Alarmanlage (nur Administratoren)
  _anlageEinrichten() {
    const a = this._stand.anlage;
    const w = this._auswahl;
    let html = `<div class="kopf">${this._zurueckKnopf("Sicherheit")}</div><div class="inhalt"><h1 class="titel">Alarmanlage</h1>
      <p class="unter">${a.aktiv ? `Eingeschaltet, zurzeit ${anlageZustand(a).titel.toLowerCase()}` : "Ausgeschaltet. Einrichten und testen geht schon."}</p>`;
    if (!w) return `${html}<div class="leer">Wird geladen …</div></div>`;
    const wahl = (feld, name, text, werte, wert, form) => `<div class="zeile lang"><span><span style="display:block">${name}</span><span class="leise" style="display:block;font-size:12px;line-height:1.4">${text}</span></span>
      <select data-anlage="${feld}" aria-label="${name}">${[...new Set([...werte, wert])].sort((x, y) => x - y).map((x) => `<option value="${x}" ${x === wert ? "selected" : ""}>${form(x)}</option>`).join("")}</select></div>`;
    const abschnitt = (name, inhalt) => `<h2 class="gruppe">${name}</h2><section class="karte zeilen" aria-label="${name}">${inhalt}</section>`;
    const test = (was, name) => {
      const an = a.test[was];
      return `<div style="padding:14px 0"><button class="knopf" data-aktion="anlage-test" data-wert="${was}" data-an="${an ? "" : "1"}" ${a.zustand === "unscharf" ? "" : "disabled"}>${an ? "Test stoppen" : `${name} testen, 10 Sekunden`}</button></div>`;
    };
    const anzahl = (n, eins, viele) => (n === 1 ? `1 ${eins}` : `${n} ${viele}`);
    const melder = Object.keys(a.melder).length;
    const pausen = Object.values(a.melder).filter(Boolean).length;
    html += abschnitt("Überwachen", `
      ${this._zeileKnopf("anlage-liste", "melder", "Bewegungsmelder im Haus", melder
        ? `${melder} gewählt${w.roboter.length ? ` · ${pausen} mit Pause bei Saugroboter` : ""}` : "Noch keiner gewählt")}
      <div class="zeile"><span>Haustür</span><span class="wert">${this._stand.tuerkontakt ? "Immer dabei" : "Kein Türkontakt"}</span></div>`);
    html += `<p class="unter" style="line-height:1.45">Die erste Bewegung wird nur gemeldet. Eine weitere innerhalb von 10 Minuten ist ein Alarm, die Haustür ohne Finger oder Schloss sofort.</p>`;
    html += abschnitt("Scharf und unscharf", `
      ${wahl("verzoegerung", "Zeit zum Hinausgehen", "Vom Einschalten bis scharf", [0, 30, 60, 90, 120, 180, 300], a.verzoegerung, (x) => (x ? dauerText(x) : "Sofort"))}
      ${this._zeileKnopf("anlage-pin", "", "PIN", a.pin_gesetzt ? "Gesetzt. Nötig zum Unscharfschalten in Portier und auf dem Dashboard" : "Keine. Jeder angemeldete Benutzer kann unscharf schalten")}
      ${a.pin_gesetzt ? this._schalterZeile("pin_scharf", "PIN auch zum Scharfschalten", "Sonst nur zum Unscharfschalten", a.pin_scharf, "anlage") : ""}
      ${this._schalterZeile("automatisch", "Automatisch scharf", `Wenn 5 Minuten lang niemand zu Hause ist. ${esc(anwesenheitText(this._stand.anwesenheit))}`, a.automatisch, "anlage")}`);
    html += '<p class="unter" style="line-height:1.45">Unscharf wird sie auch durch Finger, Türsummer und Schloss. Während eines Alarms zählen nur Finger und PIN.</p>';
    const blinken = w.licht.filter((l) => !a.licht_ohne.includes(l.id)).length;
    html += abschnitt("Alarm", wahl("dauer", "Dauer", "Danach enden Licht und Ton, die Anlage bleibt scharf", [30, 60, 120, 180, 300, 600], a.dauer, dauerText));
    html += abschnitt("Licht", `
      ${this._schalterZeile("licht", "Lampen blinken", "Farbige in Rot. Danach leuchtet alles wieder wie vorher.", a.licht, "anlage")}
      ${this._zeileKnopf("anlage-liste", "licht", "Lampen", `${blinken} von ${w.licht.length} blinken mit`)}
      ${test("licht", "Licht")}`);
    const stufen = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100];
    html += abschnitt("Ton", `
      ${this._zeileKnopf("anlage-liste", "lautsprecher", "Lautsprecher", a.lautsprecher.length ? `${anzahl(a.lautsprecher.length, "Lautsprecher", "Lautsprecher")} gewählt` : "Keiner gewählt, der Alarm bleibt stumm")}
      ${wahl("lautstaerke", "Lautstärke", "Gilt auch für den Test. Danach wie vorher", stufen, a.lautstaerke, (x) => `${x} %`)}
      ${test("ton", "Ton")}`);
    return `${html}</div>`;
  }

  _anlageListe(s) {
    const a = this._stand.anlage;
    const w = this._auswahl;
    const [titel, text, leer] = {
      melder: ["Bewegungsmelder", "Nur Melder im Haus wählen, die draußen weglassen. Wer gerade Bewegung sieht, ist gekennzeichnet; so findest du den richtigen.", "Home Assistant kennt keine Bewegungsmelder."],
      licht: ["Lampen", "Neue Lampen blinken von selbst mit. Schalte aus, was nicht mitmachen soll, etwa Relais mit angeschlossenen Geräten.", "Home Assistant kennt keine Lampen."],
      lautsprecher: ["Lautsprecher", "Sie müssen Dateien aus dem Heimnetz abspielen können. Ob das klappt, zeigt der Test.", "Home Assistant kennt keine passenden Lautsprecher."],
    }[s.wahl];
    const liste = w[s.wahl];
    const an = (id) => (s.wahl === "melder" ? id in a.melder : s.wahl === "licht" ? !a.licht_ohne.includes(id) : a.lautsprecher.includes(id));
    const roboter = s.wahl === "melder" && w.roboter.length;
    let html = `<div class="kopf">${this._zurueckKnopf("Alarmanlage")}</div><div class="inhalt"><h1 class="titel">${titel}</h1><p class="unter" style="line-height:1.45">${text}</p>
      ${roboter ? `<p class="unter" style="line-height:1.45">„Pause bei Saugroboter“: Der Melder zählt nicht, solange ${esc(w.roboter.join(" oder "))} fährt, und 2 Minuten danach.</p>` : ""}`;
    if (!liste.length) html += `<div class="leer">${leer}</div>`;
    for (const g of nachBereich(liste)) {
      html += `<h2 class="gruppe">${esc(g.name)}</h2><section class="karte zeilen">${g.eintraege.map((e) => {
        const regt = s.wahl === "melder" && this._hass.states[e.id]?.state === "on";
        const neben = !e.da ? "Nicht erreichbar" : regt ? '<b style="color:var(--ds-gold-text)">Sieht gerade Bewegung</b>' : "";
        return `<div class="wahl-zeile"><label><span>${esc(e.name)}${neben ? `<small>${neben}</small>` : ""}</span>
          <input type="checkbox" role="switch" class="schalter" data-liste="${s.wahl}" data-wert="${esc(e.id)}" ${an(e.id) ? "checked" : ""}></label>
          ${roboter && an(e.id) ? `<button class="chip wahl ${a.melder[e.id] ? "an" : ""}" aria-pressed="${a.melder[e.id]}" data-aktion="melder-pause" data-wert="${esc(e.id)}">${a.melder[e.id] ? icon("haken", 14) : ""}Pause bei Saugroboter</button>` : ""}</div>`;
      }).join("")}</section>`;
    }
    return `${html}</div>`;
  }

  // PIN eingeben (schalten) oder festlegen
  _pin(s) {
    const setzen = s.typ === "pin-setzen";
    const a = this._stand.anlage;
    const feld = (name, text) => `<label class="feld">${text}<input name="${name}" type="password" inputmode="numeric" pattern="[0-9]{4,8}" minlength="4" maxlength="8" required autocomplete="off" title="4 bis 8 Ziffern"></label>`;
    return `<div class="kopf">${this._zurueckKnopf(setzen ? "Alarmanlage" : "Zurück")}</div><div class="inhalt">
      <h1 class="titel">${setzen ? (a.pin_gesetzt ? "PIN ändern" : "PIN festlegen") : s.scharf ? "Scharf schalten" : "Unscharf schalten"}</h1>
      ${setzen ? '<p class="unter" style="line-height:1.45">4 bis 8 Ziffern. Sie gilt für Portier und für die Alarmkarte auf dem Dashboard. Gespeichert wird nur ein Prüfwert, die PIN lässt sich nicht mehr anzeigen.</p>' : ""}
      <form data-form="${s.typ}">${feld("pin", "PIN")}${setzen ? feld("pin2", "PIN wiederholen") : ""}
      <button class="knopf haupt" style="margin-top:24px" type="submit">${setzen ? "Speichern" : s.scharf ? "Scharf schalten" : "Unscharf schalten"}</button></form>
      ${setzen && a.pin_gesetzt ? '<button class="knopf gefahr" style="margin-top:10px" data-aktion="pin-loeschen">PIN entfernen</button>' : ""}</div>`;
  }

  async _anlage(aenderung) {
    await this._ws({ type: "portier/anlage/einstellungen", ...aenderung });
  }

  async _anlageSchalten(scharf, pin) {
    await this._ws({ type: "portier/anlage/schalten", scharf, ...(pin ? { pin } : {}) });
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

  _schalterZeile(aktion, name, text, an, daten = "aktion") {
    return `<label class="zeile lang"><span><span style="display:block">${name}</span><span class="leise" style="display:block;font-size:12px;line-height:1.4">${text}</span></span>
      <input type="checkbox" role="switch" class="schalter" style="flex:none" data-${daten}="${aktion}" ${an ? "checked" : ""} ${this._admin ? "" : "disabled"}></label>`;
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
    // Mit dem Finger unscharf geschaltet, während die PIN-Eingabe offen war
    if (s.typ === "pin" && !s.scharf && this._stand.anlage.zustand === "unscharf") {
      this._schicht = null;
      ebene.innerHTML = "";
      return;
    }
    const kennung = `${s.typ} ${s.wahl || ""}`;
    const gleich = ebene.dataset.kennung === kennung && ebene.firstElementChild;
    ebene.dataset.kennung = kennung;
    // Eingabefelder beim Aktualisieren nicht überschreiben
    if (["person-bearbeiten", "pin", "pin-setzen"].includes(s.typ) && gleich) return;
    let html = "";
    if (s.typ === "detail") html = this._detail(s);
    else if (s.typ === "person") html = this._person(s);
    else if (s.typ === "person-bearbeiten") html = this._personBearbeiten(s);
    else if (s.typ === "finger-anlernen") html = this._fingerAnlernen(s);
    else if (s.typ === "anlernen") html = this._anlernen(s);
    else if (s.typ === "koppeln") html = this._koppeln(s);
    else if (s.typ === "zuordnen") html = this._zuordnen(s);
    else if (s.typ === "anlage") html = this._anlageEinrichten();
    else if (s.typ === "anlage-liste") html = this._anlageListe(s);
    else if (s.typ === "pin" || s.typ === "pin-setzen") html = this._pin(s);
    // Nur neu gezeichnet: ohne Einblenden und an derselben Stelle
    const scroll = gleich ? ebene.querySelector(".inhalt")?.scrollTop : 0;
    ebene.innerHTML = `<div class="schicht" role="dialog" aria-modal="true"${gleich ? ' style="animation:none"' : ""}><div class="app">${html}</div></div>`;
    if (scroll) ebene.querySelector(".inhalt").scrollTop = scroll;
    this._bilderLaden();
  }

  _detail(s) {
    const alle = vereinen(vereinen(this._stand.ereignisse, this._listen[this._listenFilter]?.alle || []), this._einzeln);
    const e = zusammenfassen(alle).find((x) => x.id === s.id || x.versuche.some((v) => v.id === s.id));
    if (!e) {
      if (!s.gesucht) this._einzelnLaden(s);
      return this._kopfZurueck("Protokoll") + (s.gesucht === "fertig" ? '<div class="leer">Dieser Eintrag ist nicht mehr da.</div>' : LAEDT);
    }
    const b = beschreibung(e, alle);
    const bildId = e.bild_id || (e.bild ? e.id : null);
    const n = Math.min(s.bild || 0, Math.max(0, (e.bilder || 1) - 1));
    const hauptbild = bildId && n ? `${bildId}_${n}` : bildId;
    let html = `<div class="kopf">${this._zurueckKnopf(s.zurueckText || "Protokoll")}<span style="flex:1"></span>${this._admin ? `<button class="ikon" data-aktion="eintrag-loeschen" data-wert="${e.id}" aria-label="Eintrag löschen">${icon("muell", 20)}</button>` : ""}</div>
      <div class="inhalt">${e.art === "anlage" ? `<p class="unter mono">${datumKurz(e.zeit)} · ${uhrzeit(e.zeit)}</p>` : `<div class="foto">${hauptbild ? `<img data-bild="${hauptbild}" alt="Foto der Kamera">` : `<span>${this._stand.kamera ? "Kein Foto" : "Keine Kamera eingerichtet"}</span>`}
        <span class="marke-o" style="left:14px;bottom:14px">${datumKurz(e.zeit)} · ${uhrzeit(e.zeit)}${fotoZeit(e.foto_zeiten, n) ? ` · ${fotoZeit(e.foto_zeiten, n)}` : ""}</span>${b.ton === "warn" ? `<span class="badge">${{ unbekannt: "Unbekannt", schloss: e.aktion === "gescheitert" ? "Fehlgeschlagen" : "Blockiert", sperre: "Gesperrt", tuer: "Ohne Zugang", auto: "Fehlgeschlagen" }[e.art] || "Abgelehnt"}</span>` : ""}</div>`}
      ${e.bilder > 1 ? `<div class="serie" role="group" aria-label="Fotoserie">${Array.from({ length: e.bilder }, (_, i) =>
        `<button class="${i === n ? "an" : ""}" data-aktion="serie" data-wert="${i}" aria-label="Foto ${i + 1}${fotoZeit(e.foto_zeiten, i) ? `, ${fotoZeit(e.foto_zeiten, i)}` : ""}" aria-pressed="${i === n}"><img data-bild="${bildId}${i ? `_${i}` : ""}" alt=""></button>`).join("")}</div>` : ""}
      <h1 class="titel" style="margin-top:20px;font-size:24px${b.ton === "warn" ? ";color:var(--ds-error)" : ""}">${esc(b.titel)}</h1><p class="unter" style="font-size:14px">${esc(b.unter)}${e.konfidenz ? ` · Übereinstimmung ${e.konfidenz}` : ""}</p>`;
    if (e.art === "klingel" && this._stand.darf_oeffnen !== false && !geoeffnetNach(e, alle) && Date.now() - new Date(e.zeit) < 10 * 60 * 1000) {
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

  // Eintrag aus einer Benachrichtigung, der älter ist als die geladenen Tage
  async _einzelnLaden(s) {
    s.gesucht = "laeuft";
    // Ein Fehler heißt meist: gelöscht. Das steht dann auf der Seite.
    this._einzeln = await this._hass.callWS({ type: "portier/ereignis", ereignis_id: s.id }).catch(() => []);
    s.gesucht = "fertig";
    if (this._schicht === s) this._schichtZeichnen();
  }

  _person(s) {
    const p = this._stand.personen.find((x) => x.id === s.id);
    if (!p) return this._kopfZurueck("Personen") + '<div class="leer">Diese Person gibt es nicht mehr.</div>';
    const auswahl = s.finger || null;
    const angelernt = auswahl && auswahl in p.finger;
    let html = `<div class="kopf">${this._zurueckKnopf("Personen")}<span style="flex:1"></span>${this._admin ? `<button class="zurueck" data-aktion="bearbeiten" data-wert="${p.id}">Bearbeiten</button>` : ""}</div>
      <div class="inhalt"><h1 class="titel">${esc(p.name)}</h1><p class="unter">${p.gueltig_bis ? `${p.abgelaufen ? "Abgelaufen am" : "Gültig bis"} ${datumKurz(p.gueltig_bis)} – danach löscht Portier Finger und Geräte am ESP.` : "Unbefristet"}</p>
      <section class="karte abschnitt" style="margin-top:18px"><h3>Finger</h3><p class="leise" style="margin:4px 0 0;font-size:13px">${this._admin ? "Tippe auf einen Finger, um ihn anzulernen oder zu entfernen." : "Angelernte Finger"}</p>
        ${hand(p.finger, { auswahl, waehlbar: this._admin })}<div class="hand-legende"><span>linke Hand</span><span>rechte Hand</span></div></section>`;
    if (this._stand.nuki && Object.keys(p.finger).length) {
      html += `<section class="karte zeilen" style="margin-top:10px" aria-label="Was die Finger machen">${Object.keys(FINGER_NAMEN).filter((f) => f in p.finger).map((f) =>
        `<div class="zeile"><span>${esc(grossAnfang(FINGER_NAMEN[f]))}</span><span class="wert">${fingerAktionKurz(fingerAktion(this._stand.nuki, p.finger[f]))}</span></div>`).join("")}</section>`;
    }
    if (auswahl && this._admin) {
      html += `<section class="karte abschnitt"><h3>${esc(grossAnfang(FINGER_NAMEN[auswahl]))}</h3>
        <p class="leise" style="margin:4px 0 12px;font-size:13px">${angelernt ? `Im Sensor als ID ${p.finger[auswahl]}.` : "Noch nicht angelernt."}</p>
        ${angelernt ? `${this._fingerWahl(p.finger[auswahl])}<button class="knopf" style="margin-top:14px" data-aktion="finger-loesen" data-wert="${p.finger[auswahl]}">Nur Zuordnung lösen</button>
          <p class="leise" style="font-size:12px;margin:6px 2px 12px;line-height:1.4">Der Finger bleibt im Sensor und funktioniert weiter. Er steht danach unter Personen als „ohne Namen“ und lässt sich jemand anderem zuordnen.</p>
          <button class="knopf gefahr" data-aktion="finger-entfernen" data-wert="${p.finger[auswahl]}">Aus dem Sensor löschen</button>`
          : this._anlernKnopf("Jetzt anlernen", true)}</section>`;
    }
    html += this._personGeraete(p);
    return html + "</div>";
  }

  _personBearbeiten(s) {
    const p = s.id ? this._stand.personen.find((x) => x.id === s.id) : null;
    return `<div class="kopf">${this._zurueckKnopf(p ? esc(p.name) : s.zurueck ? "Finger anlernen" : "Personen")}</div><div class="inhalt">
      <h1 class="titel">${p ? "Person bearbeiten" : "Neue Person"}</h1>
      <form data-form="person"><label class="feld">Name<input name="name" required maxlength="40" autocomplete="off" value="${esc(p?.name || "")}"></label>
      <label class="feld">Gültig bis (für Gäste, optional)<input name="gueltig_bis" type="date" value="${esc(p?.gueltig_bis || "")}"></label>
      <button class="knopf haupt" style="margin-top:24px" type="submit">${s.zurueck?.typ === "finger-anlernen" ? "Speichern und Finger wählen" : "Speichern"}</button></form>
      ${p ? `<button class="knopf gefahr" style="margin-top:10px" data-aktion="person-loeschen" data-wert="${p.id}">Person und ihre Finger löschen</button>` : ""}</div>`;
  }

  _anlernKnopf(text, bereit) {
    const { demo } = this._stand;
    return `<button class="knopf haupt" data-aktion="anlernen" ${bereit && !demo ? "" : "disabled"}>${icon("finger", 18)}${esc(text)}</button>${demo ? '<p class="leise" style="font-size:12px;margin:8px 0 0">In der Demo ohne ESP nicht möglich.</p>' : ""}`;
  }

  // Aus der Liste der Personen: erst die Person, dann der Finger
  _fingerAnlernen(s) {
    const { personen } = this._stand;
    const { person: p, bereit, knopf, hinweis } = anlernWahl(personen, s.person, s.finger);
    return `<div class="kopf">${this._zurueckKnopf("Personen")}</div><div class="inhalt">
      <h1 class="titel">Finger anlernen</h1><p class="unter">${personen.length ? "Wem gehört der Finger?" : "Lege zuerst an, wem der Finger gehört."}</p>
      <div class="chips">${personen.map((x) => `<button class="chip ${x === p ? "an" : ""}" aria-pressed="${x === p}" data-aktion="anlernen-person" data-wert="${x.id}">${esc(x.name)}</button>`).join("")}
        <button class="chip" data-aktion="anlernen-neue-person">${icon("plus", 16)}Neue Person</button></div>
      ${p ? `<section class="karte abschnitt" style="margin-top:14px"><h3>Welcher Finger?</h3><p class="leise" style="margin:4px 0 0;font-size:13px">Tippe auf den Finger. Goldene sind schon angelernt.</p>
        ${hand(p.finger, { auswahl: s.finger, waehlbar: true })}<div class="hand-legende"><span>linke Hand</span><span>rechte Hand</span></div></section>
      ${hinweis ? `<p class="hinweis" role="status" style="margin-top:14px">${esc(hinweis)}</p>` : ""}
      <div style="margin-top:18px">${this._anlernKnopf(knopf, bereit)}</div>` : ""}</div>`;
  }

  _anlernen(s) {
    const lauf = this._stand.anlernen;
    const p = this._stand.personen.find((x) => x.id === s.person);
    const status = lauf?.status || "laeuft";
    const anteil = lauf ? lauf.scans / lauf.gesamt : 0;
    const texte = {
      laeuft: lauf ? [`Scan ${Math.min(lauf.scans + 1, lauf.gesamt)} von ${lauf.gesamt}`, lauf.scans ? "Finger kurz anheben und wieder auflegen." : "Finger flach auf den Sensor legen."] : ["Einen Moment …", ""],
      fertig: ["Angelernt", this._stand.nuki ? "Der Finger funktioniert ab jetzt." : "Der Finger öffnet ab jetzt die Tür."],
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
      ${status === "fertig" ? `<div>${this._fingerWahl(lauf.finger_id)}</div>` : ""}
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
      ${this._stand.nuki ? `<section class="karte abschnitt">${this._fingerWahl(s.id)}</section>` : ""}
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
      case "ansicht": this._einklappen(); this._ansicht = wert; this._zeichnen(); this.shadowRoot.querySelector(".inhalt").scrollTop = 0; break;
      case "anlage-schalten": {
        const scharf = wert === "scharf";
        const a = this._stand.anlage;
        if (a.pin_gesetzt && (!scharf || a.pin_scharf)) this._oeffnen({ typ: "pin", scharf });
        else await this._anlageSchalten(scharf);
        break;
      }
      case "anlage-einrichten":
        this._oeffnen({ typ: "anlage" });
        this._auswahl = await this._ws({ type: "portier/anlage/auswahl" });
        this._schichtZeichnen();
        break;
      case "anlage-liste": this._oeffnen({ typ: "anlage-liste", wahl: wert, zurueck: { typ: "anlage" } }); break;
      case "anlage-pin": this._oeffnen({ typ: "pin-setzen", zurueck: { typ: "anlage" } }); break;
      case "anlage-test": await this._ws({ type: "portier/anlage/test", was: wert, an: !!ziel.dataset.an }); break;
      case "melder-pause": {
        const { melder } = this._stand.anlage;
        await this._anlage({ melder: { ...melder, [wert]: !melder[wert] } });
        break;
      }
      case "pin-loeschen":
        if (!confirm("PIN entfernen? Danach kann jeder angemeldete Benutzer unscharf schalten.")) return;
        await this._anlage({ pin: null });
        this._oeffnen(s.zurueck); this._melden("PIN entfernt."); break;
      case "live": await this._live.oeffnen(this._hass, this._stand); break;
      case "live-zu":
        liveMerker.bis = 0;
        liveMerker.erledigt = geradeGeklingelt(this._stand.ereignisse);
        this._live.schliessen();
        break;
      case "live-ton": this._live.tonUmschalten(); break;
      case "live-sprechen": await this._live.sprechenUmschalten(); break;
      case "filter": this._einklappen(); this._filter = wert; this._zeichnen(); break;
      case "aeltere": this._tage[wert] = (this._tage[wert] || TAGE_ANFANG) + TAGE_MEHR; this._zeichnen(); break;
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
      case "finger-anlernen": this._oeffnen({ typ: "finger-anlernen", person: null, finger: null }); break;
      case "anlernen-person": this._oeffnen({ ...s, person: wert, finger: null }); break;
      case "anlernen-neue-person": this._oeffnen({ typ: "person-bearbeiten", id: null, zurueck: s }); break;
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
        if (!confirm("Person löschen? Ihre Finger und Geräte werden auch am ESP gelöscht. Sollen sie weiter öffnen, vorher die Zuordnung der Finger lösen.")) return;
        await this._ws({ type: "portier/person/loeschen", person_id: wert });
        this._oeffnen(null); break;
      case "anlernen": {
        const person = s.typ === "finger-anlernen" ? s.person : s.id;
        await this._ws({ type: "portier/anlernen/start", person_id: person, finger: s.finger });
        this._oeffnen({ typ: "anlernen", person, finger: s.finger, zurueck: s }); break;
      }
      case "anlernen-nochmal":
        await this._ws({ type: "portier/anlernen/abbrechen" });
        await this._ws({ type: "portier/anlernen/start", person_id: s.person, finger: s.finger }); break;
      case "anlernen-abbrechen":
      case "anlernen-fertig":
        await this._ws({ type: "portier/anlernen/abbrechen" }).catch(() => {});
        // Fertig: zur Person mit dem neuen Finger. Abgebrochen: zurück zur Auswahl
        this._oeffnen(aktion === "anlernen-fertig" ? { typ: "person", id: s.person } : s.zurueck); break;
      case "eintrag-loeschen":
        if (!confirm("Eintrag und Foto löschen?")) return;
        await this._ws({ type: "portier/ereignis/loeschen", ereignis_id: wert });
        this._einzeln = [];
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
      case "nuki":
        if (wert === "entkoppeln" && !confirm("Nuki entkoppeln? Finger können es dann nicht mehr bedienen. Den Eintrag des ESP in der Nuki-App danach dort löschen.")) return;
        await this._ws({ type: "portier/nuki", befehl: wert });
        this._melden({ koppeln: "Jetzt die Taste am Schloss halten.", abbrechen: "Abgebrochen.", entkoppeln: "Wird entkoppelt …", verwenden: "Übernommen, Portier lädt neu …" }[wert]); break;
      case "geraet-koppeln":
        await this._ws({ type: "portier/auto/geraet", befehl: "koppeln", person_id: s.id, geraet: wert });
        this._oeffnen({ typ: "koppeln", person: s.id, geraet: wert }); break;
      case "koppeln-nochmal":
        await this._ws({ type: "portier/auto/geraet", befehl: "koppeln", person_id: s.person, geraet: s.geraet }); break;
      case "koppeln-ende":
        await this._ws({ type: "portier/auto/geraet", befehl: "abbrechen" }).catch(() => {});
        this._oeffnen({ typ: "person", id: s.person }); break;
      case "geraet-loeschen":
        if (!confirm(`${GERAETE[wert].name} entfernen? Auto-Unlock erkennt das Gerät danach nicht mehr.`)) return;
        await this._ws({ type: "portier/auto/geraet", befehl: "loeschen", person_id: s.id, geraet: wert });
        this._melden("Entfernt."); break;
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
    const { aktion, anlage, auto, liste, wert } = e.target.dataset || {};
    if (auto) {
      const neu = e.target.type === "checkbox" ? e.target.checked : auto === "aktion" ? e.target.value : Number(e.target.value);
      if (auto === "testmodus" && !neu && !confirm("Testmodus beenden? Portier macht die Tür dann wirklich auf. Auto-Unlock in der Nuki-App vorher ausschalten.")) {
        e.target.checked = true;
        return;
      }
      await this._ws({ type: "portier/auto/einstellungen", [auto]: neu }).catch(() => this._zeichnen());
    } else if (anlage) {
      const neu = e.target.type === "checkbox" ? e.target.checked : Number(e.target.value);
      await this._anlage({ [anlage]: neu }).catch(() => this._zeichnen());
    } else if (liste) {
      await this._listeAendern(liste, wert, e.target.checked).catch(() => this._zeichnen());
    } else if (aktion === "anlage-aktiv") {
      await this._anlage({ aktiv: e.target.checked }).catch(() => this._zeichnen());
    } else if (aktion === "aktiv") {
      await this._hass.callService("switch", e.target.checked ? "turn_on" : "turn_off", { entity_id: this._stand.entitaeten.aktiv });
    } else if (aktion === "finger-aktion") {
      e.target.disabled = true;
      await this._ws({ type: "portier/finger/aktion", finger_id: Number(wert), aktion: e.target.value }).then(() => this._melden("Am ESP gespeichert."), () => {});
      await this._laden();
    } else if (aktion === "bewohner") {
      await this._ws({ type: "portier/auto/bewohner", person_id: wert, ha_person: e.target.value || null });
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

  async _listeAendern(liste, id, an) {
    const a = this._stand.anlage;
    if (liste === "melder") {
      const melder = { ...a.melder };
      if (an) melder[id] = true;
      else delete melder[id];
      await this._anlage({ melder });
    } else if (liste === "licht") {
      await this._anlage({ licht_ohne: an ? a.licht_ohne.filter((x) => x !== id) : [...a.licht_ohne, id] });
    } else {
      await this._anlage({ lautsprecher: an ? [...a.lautsprecher, id] : a.lautsprecher.filter((x) => x !== id) });
    }
  }

  async _formSpeichern(form) {
    if (!form.reportValidity()) return;
    const daten = new FormData(form);
    const s = this._schicht;
    if (s.typ === "pin") {
      try {
        await this._anlageSchalten(s.scharf, daten.get("pin"));
        this._oeffnen(null);
      } catch { form.reset(); /* gemeldet */ }
      return;
    }
    if (s.typ === "pin-setzen") {
      if (daten.get("pin") !== daten.get("pin2")) {
        this._melden("Die beiden PINs sind verschieden.");
        return;
      }
      await this._anlage({ pin: daten.get("pin") });
      this._oeffnen(s.zurueck); this._melden("PIN gespeichert.");
      return;
    }
    const r = await this._ws({ type: "portier/person/speichern", ...(s.id ? { person_id: s.id } : {}), name: daten.get("name"), gueltig_bis: daten.get("gueltig_bis") || null });
    if (s.zurueck?.typ === "finger-anlernen") {
      await this._laden(); // die neue Person steht sonst noch nicht zur Wahl
      this._oeffnen({ ...s.zurueck, person: r.person_id, finger: null });
      return;
    }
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
