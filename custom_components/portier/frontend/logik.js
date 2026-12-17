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

export function filtern(ereignisse, filter) {
  if (filter === "zugang") return ereignisse.filter((e) => e.art === "zugang");
  if (filter === "unbekannt") return ereignisse.filter((e) => ["unbekannt", "abgelehnt", "sperre"].includes(e.art));
  if (filter === "klingel") return ereignisse.filter((e) => e.art === "klingel");
  return ereignisse;
}

export function tagesZahlen(ereignisse, jetzt = new Date()) {
  const heute = ereignisse.filter((e) => tagName(e.zeit, jetzt) === "Heute");
  return {
    zugaenge: heute.filter((e) => e.art === "zugang").length,
    unbekannt: zusammenfassen(heute).filter((e) => e.art === "unbekannt").length,
    klingeln: heute.filter((e) => e.art === "klingel").length,
  };
}

export function zahlenText(z) {
  const teile = [];
  teile.push(`${z.zugaenge} ${z.zugaenge === 1 ? "Zugang" : "Zugänge"}`);
  if (z.unbekannt) teile.push(`${z.unbekannt} unbekannt`);
  if (z.klingeln) teile.push(`${z.klingeln}× geklingelt`);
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
  return e.person || `Finger ${e.finger_id}`;
}

// Wurde nach dem Klingeln innerhalb von 5 Minuten geöffnet? Gibt den Zugang zurück.
export function geoeffnetNach(klingel, ereignisse) {
  return ereignisse.find(
    (x) => x.art === "zugang" && new Date(x.zeit) > new Date(klingel.zeit) &&
      new Date(x.zeit) - new Date(klingel.zeit) < ZUSAMMEN_MS,
  ) || null;
}

export function klingelZahlen(ereignisse, jetzt = new Date()) {
  const klingeln = ereignisse.filter((e) => e.art === "klingel");
  const woche = new Date(jetzt);
  woche.setDate(jetzt.getDate() - 6);
  woche.setHours(0, 0, 0, 0);
  return {
    heute: klingeln.filter((e) => tagName(e.zeit, jetzt) === "Heute").length,
    woche: klingeln.filter((e) => new Date(e.zeit) >= woche).length,
    verpasst: klingeln.filter((e) => new Date(e.zeit) >= woche && !geoeffnetNach(e, ereignisse)).length,
  };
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
      if (e.quelle === "ha") return { titel: e.wer || "Home Assistant", unter: "Über Home Assistant geöffnet", ton: "gut" };
      return { titel: e.person || `Finger ${e.finger_id}`, unter: `${fingerText(e)} · geöffnet`, ton: "gut" };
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
    case "klingel": {
      const danach = geoeffnetNach(e, ereignisse);
      return {
        titel: "Es hat geklingelt",
        unter: danach ? `Geöffnet von ${oeffnerName(danach)}` : "Nicht geöffnet",
        ton: "neutral",
      };
    }
    default:
      return { titel: e.art, unter: "", ton: "neutral" };
  }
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

// Direktlink, etwa aus einer Benachrichtigung: ?ansicht=klingel&ereignis=<id>
// (ereignis=unbekannt: der neueste unbekannte Finger). Ohne Ansicht öffnet ein
// Klingel-Ereignis die Klingel-Ansicht, alle anderen das Protokoll.
export function direktlink(suche, ereignisse = []) {
  const q = new URLSearchParams(suche);
  const ansichten = ["protokoll", "klingel", "personen", "sicherheit"];
  let ansicht = ansichten.includes(q.get("ansicht")) ? q.get("ansicht") : null;
  let id = q.get("ereignis");
  if (id === "unbekannt") id = ereignisse.find((e) => e.art === "unbekannt")?.id ?? null;
  if (!id) return ansicht ? { ansicht, ereignis: null } : null;
  const art = ereignisse.find((e) => e.id === id)?.art;
  if (!ansicht) ansicht = art === "klingel" ? "klingel" : "protokoll";
  return { ansicht, ereignis: id };
}
