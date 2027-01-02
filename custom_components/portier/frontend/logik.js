// Reine Hilfsfunktionen des Panels, ohne DOM. Getestet mit `node --test tests/*.mjs`.

export const FINGER_NAMEN = {
  links_klein: "kleiner Finger links",
  links_ring: "Ringfinger links",
  links_mittel: "Mittelfinger links",
  links_zeige: "Zeigefinger links",
  links_daumen: "Daumen links",
  rechts_daumen: "Daumen rechts",
  rechts_zeige: "Zeigefinger rechts",
  rechts_mittel: "Mittelfinger rechts",
  rechts_ring: "Ringfinger rechts",
  rechts_klein: "kleiner Finger rechts",
};

// Balken des Hand-Diagramms: x-Position und Höhe je Finger (viewBox 320 × 32)
export const HAND = [
  ["links_klein", 0, 20], ["links_ring", 28, 26], ["links_mittel", 56, 30],
  ["links_zeige", 84, 26], ["links_daumen", 112, 16],
  ["rechts_daumen", 190, 16], ["rechts_zeige", 218, 26], ["rechts_mittel", 246, 30],
  ["rechts_ring", 274, 26], ["rechts_klein", 302, 20],
];

const TAGE = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
const ZUSAMMEN_MS = 5 * 60 * 1000;

export function grossAnfang(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function uhrzeit(iso) {
  const d = new Date(iso);
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

export function datumKurz(iso) {
  const d = new Date(iso);
  return `${String(d.getDate()).padStart(2, "0")}.${String(d.getMonth() + 1).padStart(2, "0")}.${d.getFullYear()}`;
}

function tagesSchluessel(d) {
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
}

export function tagName(iso, jetzt = new Date()) {
  const d = new Date(iso);
  const gestern = new Date(jetzt);
  gestern.setDate(jetzt.getDate() - 1);
  if (tagesSchluessel(d) === tagesSchluessel(jetzt)) return "Heute";
  if (tagesSchluessel(d) === tagesSchluessel(gestern)) return "Gestern";
  return `${TAGE[d.getDay()]}, ${String(d.getDate()).padStart(2, "0")}.${String(d.getMonth() + 1).padStart(2, "0")}.`;
}

// Fasst aufeinanderfolgende unbekannte Finger (innerhalb von 5 Minuten) zu einem Eintrag
// zusammen. Eingabe und Ausgabe: neueste zuerst.
export function zusammenfassen(ereignisse) {
  const aus = [];
  for (const e of ereignisse) {
    const vorher = aus[aus.length - 1];
    if (
      vorher && e.art === "unbekannt" && vorher.art === "unbekannt" &&
      new Date(vorher.versuche[vorher.versuche.length - 1].zeit) - new Date(e.zeit) <= ZUSAMMEN_MS
    ) {
      vorher.versuche.push(e);
      if (!vorher.bild && e.bild) vorher.bild_id = e.id;
      vorher.bild = vorher.bild || e.bild;
      continue;
    }
    aus.push({ ...e, versuche: [e], bild_id: e.bild ? e.id : null });
  }
  return aus;
}

export function gruppieren(eintraege, jetzt = new Date()) {
  const gruppen = [];
  for (const e of eintraege) {
    const name = tagName(e.zeit, jetzt);
    if (!gruppen.length || gruppen[gruppen.length - 1].name !== name) gruppen.push({ name, eintraege: [] });
    gruppen[gruppen.length - 1].eintraege.push(e);
  }
  return gruppen;
}

// Zwei Listen (neueste zuerst) ohne Doppelte zu einer; bei gleicher id gilt die erste
export function vereinen(a, b) {
  const ids = new Set(a.map((e) => e.id));
  return [...a, ...b.filter((e) => !ids.has(e.id))].sort((x, y) => new Date(y.zeit) - new Date(x.zeit));
}

export function tagesZahlen(ereignisse, jetzt = new Date()) {
  const heute = ereignisse.filter((e) => tagName(e.zeit, jetzt) === "Heute");
  const post = heute.find((e) => e.art === "post");
  return {
    zugaenge: heute.filter((e) => e.art === "zugang").length,
    unbekannt: zusammenfassen(heute).filter((e) => e.art === "unbekannt").length,
    klingeln: heute.filter((e) => e.art === "klingel").length,
    ...(post ? { post: post.zeit } : {}),
  };
}

export function zahlenText(z) {
  const teile = [];
  teile.push(`${z.zugaenge} ${z.zugaenge === 1 ? "Zugang" : "Zugänge"}`);
  if (z.unbekannt) teile.push(`${z.unbekannt} unbekannt`);
  if (z.klingeln) teile.push(`${z.klingeln}× geklingelt`);
  if (z.post) teile.push(`Post ${uhrzeit(z.post)}`);
  return teile.join(" · ");
}

// Position im Tagesband 6–22 Uhr in Prozent, außerhalb an den Rand geklemmt
export function bandProzent(iso, von = 6, bis = 22) {
  const d = new Date(iso);
  const stunden = d.getHours() + d.getMinutes() / 60;
  return Math.max(0, Math.min(100, ((stunden - von) / (bis - von)) * 100));
}

function oeffnerName(e) {
  if (e.quelle === "ha") return e.wer || "Home Assistant";
  if (e.art === "schloss") return e.wer || "Schloss";
  return e.person || `Finger ${e.finger_id}`;
}

// Öffnet das Ereignis die Tür? Zugang per Finger oder Summer, Schloss entriegelt oder geöffnet.
export function oeffnet(e) {
  return e.art === "zugang" || (e.art === "schloss" && ["entriegelt", "geoeffnet"].includes(e.aktion));
}

// Wurde nach dem Klingeln innerhalb von 5 Minuten geöffnet? Gibt den Zugang zurück.
export function geoeffnetNach(klingel, ereignisse) {
  return ereignisse.find(
    (x) => oeffnet(x) && new Date(x.zeit) > new Date(klingel.zeit) &&
      new Date(x.zeit) - new Date(klingel.zeit) < ZUSAMMEN_MS,
  ) || null;
}

// Was ein Finger am Sensor auslöst: Schlüssel vom Server, Text in der Auswahl, Kurzform in Listen
export const FINGER_AKTIONEN = [
  ["summer", "Türsummer", "Türsummer"],
  ["nuki_oeffnen", "Nuki: aufschließen und Tür öffnen", "Nuki öffnet die Tür"],
  ["nuki_aufschliessen", "Nuki: nur aufschließen", "Nuki schließt auf"],
  ["nuki_abschliessen", "Nuki: abschließen", "Nuki schließt ab"],
];

export function fingerAktion(nuki, fingerId) {
  return nuki?.finger?.[fingerId] || "summer";
}

export function fingerAktionKurz(aktion) {
  return (FINGER_AKTIONEN.find(([id]) => id === aktion) || FINGER_AKTIONEN[0])[2];
}

// Stand des Nuki am ESP. Die Werte sind true, false oder undefined (nicht gemeldet).
export function nukiZustand({ online, gekoppelt, koppelt, verbunden }) {
  if (online === false || gekoppelt === undefined) return { art: "weg", titel: "ESP nicht erreichbar", ton: "fehler" };
  if (gekoppelt) return verbunden === false
    ? { art: "gekoppelt", titel: "Gekoppelt, Schloss antwortet nicht", ton: "fehler" }
    : { art: "gekoppelt", titel: "Gekoppelt", ton: "ok" };
  return koppelt ? { art: "koppelt", titel: "Sucht das Nuki …", ton: "warn" } : { art: "frei", titel: "Nicht gekoppelt", ton: "aus" };
}

// Unter diesem Tiefststand wird es eng: Bluetooth und WLAN brauchen kurzzeitig je einige KB
export const SPEICHER_KNAPP_KB = 20;

// Arbeitsspeicher des ESP (Byte als Text) für das Panel; null, wenn er nichts meldet
export function speicherStand({ frei, tief, block }) {
  const kb = (x) => (Number.isFinite(parseFloat(x)) ? Math.round(parseFloat(x) / 1024) : null);
  const w = { frei: kb(frei), tief: kb(tief), block: kb(block) };
  if (w.frei == null) return null;
  const text = (x) => (x == null ? "–" : `${x} KB`);
  const knapp = w.tief != null && w.tief < SPEICHER_KNAPP_KB;
  return { frei: text(w.frei), tief: text(w.tief), block: text(w.block), knapp };
}

const SCHLOSS_TITEL = {
  entriegelt: "Entriegelt", geoeffnet: "Tür geöffnet", verriegelt: "Verriegelt", blockiert: "Schloss blockiert",
};
const SCHLOSS_VERB = {
  entriegelt: "entriegelt", geoeffnet: "Falle gezogen", verriegelt: "verriegelt", blockiert: "blockiert",
};

// Protokolleintrag des Türschlosses (Nuki). Am Schloss heißt: Nuki-App, Auto-Unlock, Keypad
// oder Drehknauf – das Schloss sagt Home Assistant meist nicht, was davon.
function schlossBeschreibung(e) {
  if (e.quelle === "finger") {
    const wer = e.person || `Finger ${e.finger_id ?? "?"}`;
    if (e.aktion === "gescheitert") return { titel: "Nuki hat nicht reagiert", unter: `${wer} · bitte am Schloss nachsehen`, ton: "warn" };
    return { titel: wer, unter: `${fingerText(e)} · Nuki schließt ab`, ton: "neutral" };
  }
  const verb = SCHLOSS_VERB[e.aktion] || e.aktion;
  const ton = e.aktion === "blockiert" ? "warn" : e.aktion === "verriegelt" ? "neutral" : "gut";
  if (e.aktion === "blockiert") return { titel: SCHLOSS_TITEL.blockiert, unter: "Schloss klemmt, bitte nachsehen", ton };
  if (e.quelle === "auto") return { titel: e.wer || "Auto-Unlock", unter: `Auto-Unlock hat ${verb}`, ton };
  if (e.quelle === "ha") return { titel: e.wer || "Home Assistant", unter: `Schloss über Home Assistant ${verb}`, ton };
  const foto = e.bild ? " · mit Foto" : "";
  return { titel: SCHLOSS_TITEL[e.aktion] || "Schloss", unter: `${e.wer ? `${e.wer} · ` : ""}Am Schloss ${verb}${foto}`, ton };
}

// „8 s“, „2 min“, „1 h 5 min“
export function dauerText(sekunden) {
  if (sekunden < 60) return `${sekunden} s`;
  const min = Math.round(sekunden / 60);
  if (min < 60) return `${min} min`;
  return `${Math.floor(min / 60)} h${min % 60 ? ` ${min % 60} min` : ""}`;
}

// Öffnung der Tür (Türkontakt), die zu einem Zugang oder Klingeln gehört
export function tuerNach(e, ereignisse) {
  if (e.art === "klingel") {
    return ereignisse.find((x) => x.art === "tuer" && new Date(x.zeit) >= new Date(e.zeit) &&
      new Date(x.zeit) - new Date(e.zeit) < ZUSAMMEN_MS) || null;
  }
  return ereignisse.find((x) => x.art === "tuer" && x.bezug === e.id) || null;
}

// „Tür nach 40 s auf · 2 min offen“
function tuerZusatz(e, ereignisse) {
  const t = tuerNach(e, ereignisse);
  if (!t) return "";
  const nach = Math.max(0, Math.round((new Date(t.zeit) - new Date(e.zeit)) / 1000));
  return ` · Tür ${nach < 5 ? "gleich" : `nach ${dauerText(nach)}`} auf`;
}

function tuerBeschreibung(e, ereignisse) {
  const offen = e.dauer != null ? ` · ${dauerText(e.dauer)} offen` : " · steht offen";
  if (e.bewertung === "einbruch") {
    if (e.testbetrieb) return { titel: "Test: Tür ohne Zugang geöffnet", unter: `Alarmanlage im Testbetrieb${offen}`, ton: "warn" };
    return { titel: "Tür ohne Zugang geöffnet", unter: `${{ leer: "Niemand zu Hause", scharf: "Alarmanlage scharf" }[e.grund] || "Schloss war verriegelt"}, kein Finger${offen}`, ton: "warn" };
  }
  if (e.bewertung === "ohne_zugang") {
    return { titel: "Tür geöffnet", unter: `Ohne Zugang davor, wohl von innen${offen}`, ton: "neutral" };
  }
  const bezug = ereignisse.find((x) => x.id === e.bezug);
  const wer = bezug ? oeffnerName(bezug) : null;
  return { titel: "Tür geöffnet", unter: `${wer ? `Nach Zugang von ${wer}` : "Nach Zugang"}${offen}`, ton: "gut" };
}

// Zustand der Entität `lock` für die Schloss-Karte; `tuer` ist der Türkontakt ("on" = offen)
export function schlossZustand(zustand, tuer) {
  const tuerText = tuer === "on" ? "Tür offen" : tuer === "off" ? "Tür zu" : null;
  const z = {
    locked: { titel: "Verriegelt", ton: "ok", bild: "zu" },
    unlocked: { titel: "Entriegelt", ton: "warn", bild: "auf" },
    open: { titel: "Falle gezogen", ton: "warn", bild: "auf" },
    opening: { titel: "Öffnet …", ton: "warn", bild: "auf" },
    unlocking: { titel: "Entriegelt …", ton: "warn", bild: "auf" },
    locking: { titel: "Verriegelt …", ton: "ok", bild: "zu" },
    jammed: { titel: "Blockiert", ton: "fehler", bild: "zu" },
  }[zustand] || { titel: "Nicht erreichbar", ton: "fehler", bild: "zu" };
  return { ...z, tuer: tuerText, erreichbar: zustand in { locked: 1, unlocked: 1, open: 1, opening: 1, unlocking: 1, locking: 1, jammed: 1 } };
}

// „mobile_app_pixel_7“ -> „Pixel 7“
export function geraeteName(dienst) {
  const rest = dienst.replace(/^mobile_app_/, "").replace(/_/g, " ");
  return rest.charAt(0).toUpperCase() + rest.slice(1);
}

function fingerText(e) {
  return e.finger ? grossAnfang(FINGER_NAMEN[e.finger] || e.finger) : `Finger ${e.finger_id}`;
}

// Titel und Unterzeile eines Protokolleintrags; `ereignisse` (neueste zuerst) für den Kontext
export function beschreibung(e, ereignisse = []) {
  switch (e.art) {
    case "zugang":
      if (e.quelle === "ha") return { titel: e.wer || "Home Assistant", unter: `Über Home Assistant geöffnet${tuerZusatz(e, ereignisse)}`, ton: "gut" };
      return { titel: e.person || `Finger ${e.finger_id}`, unter: `${fingerText(e)} · ${{ geoeffnet: "Nuki öffnet die Tür", entriegelt: "Nuki schließt auf" }[e.aktion] || "geöffnet"}${tuerZusatz(e, ereignisse)}`, ton: "gut" };
    case "abgelehnt":
      return { titel: e.person || `Finger ${e.finger_id}`, unter: "Erkannt, aber gesperrt", ton: "warn" };
    case "unbekannt": {
      const n = e.versuche ? e.versuche.length : 1;
      return {
        titel: "Unbekannter Finger",
        unter: `${n} ${n === 1 ? "Versuch" : "Versuche"}${e.bild ? " · mit Foto" : ""}`,
        ton: "warn",
      };
    }
    case "sperre":
      return { titel: "Sensor gesperrt", unter: "Zu viele Fehlversuche", ton: "warn" };
    case "schloss": {
      const b = schlossBeschreibung(e);
      return oeffnet(e) ? { ...b, unter: b.unter + tuerZusatz(e, ereignisse) } : b;
    }
    case "tuer":
      return tuerBeschreibung(e, ereignisse);
    case "anlage":
      return anlageBeschreibung(e);
    case "auto":
      return e.aktion === "gescheitert"
        ? { titel: "Auto-Unlock hat nicht geöffnet", unter: `${e.person || "Jemand"} war da, das Schloss hat nicht reagiert`, ton: "warn" }
        : { titel: `Test: ${e.person || "Jemand"}`, unter: "Auto-Unlock hätte jetzt aufgemacht", ton: "neutral" };
    case "post":
      return { titel: "Post ist da", unter: `Briefkasten${e.bild ? " · mit Foto" : ""}`, ton: "neutral" };
    case "klingel": {
      const danach = geoeffnetNach(e, ereignisse);
      const tuer = tuerNach(e, ereignisse);
      const basis = !danach ? (tuer ? "Von innen geöffnet" : "Nicht geöffnet")
        : danach.art === "schloss" && danach.quelle !== "ha" && !danach.wer ? "Am Schloss geöffnet"
        : `Geöffnet von ${oeffnerName(danach)}`;
      return { titel: "Es hat geklingelt", unter: basis + tuerZusatz(e, ereignisse), ton: "neutral" };
    }
    default:
      return { titel: e.art, unter: "", ton: "neutral" };
  }
}

// Geräte für Auto-Unlock und wie man sie koppelt
export const GERAETE = {
  iphone: {
    name: "iPhone",
    schritte: [
      "Mit dem iPhone zur Haustür gehen.",
      "Einstellungen → Bluetooth öffnen und offen lassen.",
      "Unter „Andere Geräte“ auf „Portier“ tippen.",
      "„Koppeln“ bestätigen.",
    ],
  },
  watch: {
    name: "Apple Watch",
    schritte: [
      "Mit der Uhr zur Haustür gehen.",
      "Auf der Uhr Einstellungen → Bluetooth öffnen und offen lassen.",
      "Weiter unten, bei den Gesundheitsgeräten, auf „Portier“ tippen.",
      "„Koppeln“ bestätigen.",
    ],
  },
};

// „1:-62 3:-80“ vom ESP -> { 1: -62, 3: -80 }; null, wenn er nichts meldet
export function handySignale(text) {
  if (!text || ["unknown", "unavailable"].includes(text)) return null;
  return Object.fromEntries([...text.matchAll(/\b([1-6]):(-\d+)\b/g)].map((m) => [m[1], Number(m[2])]));
}

// Wer ist gerade wie stark an der Tür zu sehen? „Alex −62 dBm, Sam −80 dBm“
export function anDerTuer(personen, text) {
  const signale = handySignale(text);
  if (!signale) return "Der ESP meldet gerade nichts.";
  const da = personen.map((p) => [p.name, Math.max(...Object.values(p.geraete || {}).map((platz) => signale[platz] ?? -Infinity))])
    .filter(([, s]) => Number.isFinite(s));
  return da.length ? `Gerade zu sehen: ${da.map(([n, s]) => `${n} −${-s} dBm`).join(", ")}` : "Gerade ist kein Gerät zu sehen.";
}

// Ausgang einer Heimkehr für die Liste unter Sicherheit
export function autoErgebnis(ergebnis, signal, test = false) {
  const staerke = signal != null ? ` (−${-signal} dBm)` : "";
  return {
    aufmachen: `${test ? "Test: Hätte aufgemacht" : "Aufgemacht"}${staerke}`,
    schon_offen: "Nicht nötig, die Tür war schon offen",
    zu_kurz: "Nicht geöffnet, zu kurz weg",
    zu_schwach: `Nicht geöffnet, Signal zu schwach${staerke}`,
    nicht_gesehen: "Nicht geöffnet, kein Gerät neu an der Tür gesehen",
    ort_fehlt: "Nicht geöffnet, die Ortung hat keine Heimkehr gemeldet",
  }[ergebnis] || ergebnis;
}

const ANLAGE_WOMIT = { ha: "Über Home Assistant", zugang: "Durch Zugang", schloss: "Durch das Türschloss" };

function anlageBeschreibung(e) {
  if (!e.testbetrieb) return anlageEintrag(e);
  const b = anlageEintrag(e);
  return { ...b, titel: `Test: ${b.titel}`, unter: e.aktion === "alarm" ? `${e.ort || "Bewegungsmelder"} · ohne Licht und Ton` : b.unter };
}

function anlageEintrag(e) {
  const wer = e.wer || (e.quelle === "ha" ? "Über Home Assistant" : null);
  switch (e.aktion) {
    case "alarm":
      return { titel: "Alarm: Bewegung im Haus", unter: `${e.ort || "Bewegungsmelder"} · Alarmanlage ausgelöst`, ton: "warn" };
    case "bewegung":
      return { titel: "Bewegung im Haus", unter: `${e.ort || "Bewegungsmelder"} · nur gemeldet`, ton: "warn" };
    case "ausfall":
      return { titel: "Alarmanlage überwacht nicht alles", unter: e.ort || "Ein Gerät fehlt", ton: "warn" };
    case "scharf":
      return { titel: "Alarmanlage scharf", unter: `${wer || "Automatisch, niemand zu Hause"}${e.ort ? ` · ${e.ort}` : ""}`, ton: "neutral" };
    default:
      return { titel: "Alarmanlage unscharf", unter: `${e.wer ? `${e.wer} · ` : ""}${ANLAGE_WOMIT[e.quelle] || "Ausgeschaltet"}`, ton: "neutral" };
  }
}

// Sekunden bis `bis` (ISO), nie negativ
export function restSekunden(bis, jetzt = new Date()) {
  return bis ? Math.max(0, Math.ceil((new Date(bis) - jetzt) / 1000)) : 0;
}

// Zustand der Alarmanlage für ihre Karte. `an`: Der Knopf schaltet unscharf.
export function anlageZustand(anlage) {
  const melder = Object.keys(anlage.melder || {}).length;
  const wacht = [anlage.haustuer && "Haustür", melder && `${melder} Bewegungsmelder`].filter(Boolean).join(" und ");
  const z = {
    unscharf: { titel: "Unscharf", ton: "aus", unter: "Nichts wird überwacht.", an: false },
    wird_scharf: { titel: "Wird scharf", ton: "warn", unter: "Jetzt hinausgehen. Der Finger am Sensor bricht ab.", an: true },
    scharf: { titel: "Scharf", ton: "ok", unter: anlage.roboter_unterwegs && Object.values(anlage.melder || {}).some(Boolean)
      ? "Saugroboter unterwegs, markierte Melder pausieren." : `Überwacht: ${wacht}.`, an: true },
    prueft: { titel: "Haustür offen", ton: "warn", unter: "Wartet auf Finger, Schloss oder PIN.", an: true },
    alarm: { titel: "Alarm", ton: "fehler", unter: "Unscharf mit Finger oder hier.", an: true },
  }[anlage.zustand] || { titel: "Unbekannt", ton: "fehler", unter: "", an: false };
  if (anlage.testbetrieb && anlage.zustand === "alarm") return { ...z, titel: "Testalarm", ton: "warn", unter: "Licht und Ton bleiben aus. Unscharf mit Finger oder hier." };
  return z;
}

// Hinweis oben auf jeder Seite: im Ernst nur, solange die Anlage nicht unscharf ist, im
// Testbetrieb immer, damit er nicht vergessen wird. `art`: scharf, alarm oder test.
export function anlageBanner(anlage) {
  if (!anlage?.aktiv) return null;
  const { testbetrieb: test, zustand } = anlage;
  if (zustand === "unscharf") {
    return test ? { art: "test", titel: "Alarmanlage im Testbetrieb", text: "Zurzeit unscharf. Bei einem Alarm kommen nur Mitteilungen.", ziel: "sicherheit" } : null;
  }
  const z = anlageZustand(anlage);
  const titel = { wird_scharf: "Alarmanlage wird scharf", scharf: "Alarmanlage scharf", prueft: "Alarmanlage scharf, Haustür offen", alarm: "Alarm ausgelöst" }[zustand] || `Alarmanlage: ${z.titel}`;
  const text = zustand === "alarm" ? "Unscharf mit Finger oder unter Protokoll." : z.unter;
  return test
    ? { art: "test", titel: `Testbetrieb: ${titel}`, text: `${text} Licht und Ton bleiben aus.`, ziel: "protokoll" }
    : { art: zustand === "alarm" ? "alarm" : "scharf", titel, text, ziel: "protokoll" };
}

// Einträge einer Auswahl nach Bereich gruppieren (kommen schon sortiert)
export function nachBereich(eintraege) {
  const gruppen = [];
  for (const e of eintraege) {
    const name = e.bereich || "Ohne Bereich";
    if (gruppen.at(-1)?.name !== name) gruppen.push({ name, eintraege: [] });
    gruppen.at(-1).eintraege.push(e);
  }
  return gruppen;
}

export function initialen(name) {
  return (name || "?").trim().charAt(0).toUpperCase();
}

// Zustand der Tür für die große Karte
export function tuerZustand({ online, aktiv, gesperrt }) {
  if (online === false) return { titel: "Nicht erreichbar", unter: "Der Fingerabdruck-ESP ist offline." };
  if (gesperrt) return { titel: "Gesperrt", unter: "Zu viele Fehlversuche." };
  if (aktiv === false) return { titel: "Finger aus", unter: "Öffnen nur über Home Assistant." };
  return { titel: "Bereit", unter: null };
}

// Darf und kann man über diese Kamera sprechen? Gibt null (ja) oder den Grund als Text zurück.
// `kann` kommt aus den Fähigkeiten der Kamera in Home Assistant (undefined: noch unbekannt).
export function sprechHindernis({ kann, strom, sicher, appMikro, mikro }) {
  if (kann === undefined) return "Verbindung zur Kamera wird aufgebaut …";
  if (!kann) {
    return "Home Assistant meldet für diese Kamera kein Gegensprechen. Nötig sind Home Assistant ab 2026.11, „Two-way audio“ unter Einstellungen → System → Labs und bei Reolink das Protokoll RTSP.";
  }
  if (!sicher && !appMikro) return "Das Mikrofon geht nur über HTTPS oder in der aktuellen Home-Assistant-App.";
  if (mikro === "denied") return "Das Mikrofon ist gesperrt. In den Einstellungen des Handys für Home Assistant erlauben, dann das Live-Bild neu öffnen.";
  if (strom === undefined) return "Verbindung zur Kamera wird aufgebaut …";
  if (strom !== "web_rtc") return "Das Bild läuft gerade nicht über WebRTC. Live-Bild schließen und neu öffnen.";
  return null;
}

// Kameras für das Live-Bild: zuerst die an der Haustür, dann die zum Sprechen, ohne Doppelte
export function liveKameras({ kamera, sprechkamera }) {
  return { alle: [...new Set([kamera, sprechkamera].filter(Boolean))], sprechen: sprechkamera || kamera || null };
}

export const LIVE_GUELTIG_MS = 10 * 60 * 1000;

// Beschriftung eines Fotos: „10 s vor dem Öffnen“; ohne Zeiten (gewöhnliche Serie) keine
export function fotoZeit(zeiten, nummer) {
  const s = zeiten?.[nummer];
  if (s == null) return null;
  return s < 0 ? `${-s} s vor dem Öffnen` : "Beim Öffnen";
}

// Wer zählt beim Alarm für das leere Haus? { "Alex": "weg", … } → Satz für das Panel
export function anwesenheitText(anwesenheit = {}) {
  const alle = Object.entries(anwesenheit);
  const geortet = alle.filter(([, z]) => z !== "ohne_ortung");
  if (!geortet.length) return "Home Assistant ortet noch niemanden. Dafür unter Einstellungen → Personen jedem Bewohner sein Handy zuordnen.";
  const wort = { zu_hause: "zu Hause", weg: "weg", unbekannt: "Ort unbekannt" };
  const ohne = alle.filter(([, z]) => z === "ohne_ortung").map(([n]) => n);
  return `Gerade: ${geortet.map(([n, z]) => `${n} ${wort[z]}`).join(", ")}.${ohne.length ? ` Ohne Handy, zählt nicht mit: ${ohne.join(", ")}.` : ""}`;
}

export const GERADE_MS = 2 * 60 * 1000;

// Das Klingeln, wenn es höchstens 2 Minuten her ist: Wer Portier dann öffnet, will an die Tür.
export function geradeGeklingelt(ereignisse = [], jetzt = new Date()) {
  const e = ereignisse.find((x) => x.art === "klingel");
  return e && jetzt - new Date(e.zeit) <= GERADE_MS ? e.id : null;
}

// Direktlink, etwa aus einer Benachrichtigung: ?ansicht=klingel&ereignis=<id>
// (ereignis=unbekannt: der neueste unbekannte Finger). Ohne Ansicht öffnet ein
// Klingel-Ereignis die Klingel-Ansicht, alle anderen das Protokoll.
// ansicht=live öffnet das Live-Bild. Ist das Klingeln länger als 10 Minuten her, steht dort
// niemand mehr: Dann kommen stattdessen die Fotos dieses Klingelns.
export function direktlink(suche, ereignisse = [], jetzt = new Date()) {
  const q = new URLSearchParams(suche);
  if (q.get("ansicht") === "live") {
    const e = ereignisse.find((x) => x.id === q.get("ereignis"));
    const zeit = Number(q.get("zeit")) * 1000 || (e && new Date(e.zeit));
    if (zeit && jetzt - zeit > LIVE_GUELTIG_MS) return { ansicht: "klingel", ereignis: q.get("ereignis") };
    return { ansicht: "klingel", ereignis: null, live: true };
  }
  const ansichten = ["protokoll", "klingel", "personen", "sicherheit"];
  let ansicht = ansichten.includes(q.get("ansicht")) ? q.get("ansicht") : null;
  let id = q.get("ereignis");
  if (id === "unbekannt") id = ereignisse.find((e) => e.art === "unbekannt")?.id ?? null;
  if (!id) return ansicht ? { ansicht, ereignis: null } : null;
  const art = ereignisse.find((e) => e.id === id)?.art;
  if (!ansicht) ansicht = art === "klingel" ? "klingel" : "protokoll";
  return { ansicht, ereignis: id };
}

/** Seite „Finger anlernen“: gewählte Person und was der Knopf gerade sagt. */
export function anlernWahl(personen, personId, finger) {
  const person = personen.find((p) => p.id === personId) || null;
  if (!person || !finger) return { person, bereit: false, knopf: "Finger wählen", hinweis: "" };
  const name = grossAnfang(FINGER_NAMEN[finger]);
  if (finger in person.finger) {
    return { person, bereit: false, knopf: "Schon angelernt", hinweis: `${name} ist bei ${person.name} schon angelernt. Zum Neuanlernen erst unter Personen aus dem Sensor löschen.` };
  }
  return { person, bereit: true, knopf: `${name} anlernen`, hinweis: "" };
}
