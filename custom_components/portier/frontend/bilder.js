// Plastisches Bild der Haustür für den Kopf im Panel (Design „Anthrazit & Gold“).
//
// Gezeichnet, nicht fotografiert: weiche Verläufe, Licht von oben links, Schatten am Boden.
// Anthrazitfarbene Tür mit Glasstreifen und Stangengriff, daneben der Fingerabdruck-Leser.
// Kein Abbild einer bestimmten Tür. Zarge, Tür und Griff sehen in beiden Themen gleich aus,
// nur Schatten und Bodenschein folgen dem Thema (`--ds-img-shadow`, `--ds-img-floor`).

// Farbe des Rings am Leser je Zustand: Gold heißt bereit, Rot gesperrt, sonst aus.
const RING = {
  bereit: "var(--ds-gold)",
  gesperrt: "var(--ds-error)",
  aus: "#6d6a64",
  offline: "#4a4844",
};

/** Zustand für das Bild aus dem Status der ESP-Entitäten. */
export function tuerBildZustand({ online, aktiv, gesperrt }) {
  if (online === false) return "offline";
  if (gesperrt) return "gesperrt";
  if (aktiv === false) return "aus";
  return "bereit";
}

/**
 * SVG der Haustür. `p` macht die IDs der Verläufe eindeutig, falls das Bild mehrfach auf der
 * Seite steht.
 */
export function tuerBild(zustand = "bereit", p = "tuer") {
  const ring = RING[zustand] || RING.aus;
  const leuchtet = zustand === "bereit" || zustand === "gesperrt";
  return `<svg class="tuerbild" viewBox="0 0 150 184" role="img" aria-label="Haustür mit Fingerabdruck-Leser">
  <defs>
    <radialGradient id="${p}-schatten" cx=".5" cy=".5" r=".5"><stop offset="0" style="stop-color:var(--ds-img-shadow)"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
    <radialGradient id="${p}-boden" cx=".5" cy=".5" r=".5"><stop offset="0" style="stop-color:var(--ds-img-floor)"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
    <linearGradient id="${p}-zarge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f4f1ea"/><stop offset=".55" stop-color="#ddd8ce"/><stop offset="1" stop-color="#b9b3a8"/></linearGradient>
    <linearGradient id="${p}-blatt" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5d5a54"/><stop offset=".45" stop-color="#3a3834"/><stop offset="1" stop-color="#252421"/></linearGradient>
    <linearGradient id="${p}-glas" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#a9b4ba"/><stop offset=".5" stop-color="#6f7b82"/><stop offset="1" stop-color="#3f484e"/></linearGradient>
    <linearGradient id="${p}-stahl" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#f6f4ef"/><stop offset=".4" stop-color="#d9d5cd"/><stop offset="1" stop-color="#8f8b83"/></linearGradient>
    <linearGradient id="${p}-leser" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3b3b3d"/><stop offset="1" stop-color="#111112"/></linearGradient>
    <radialGradient id="${p}-glimmen" cx=".5" cy=".5" r=".5"><stop offset="0" style="stop-color:${ring}" stop-opacity=".55"/><stop offset="1" style="stop-color:${ring}" stop-opacity="0"/></radialGradient>
  </defs>
  <ellipse cx="75" cy="176" rx="70" ry="8" fill="url(#${p}-boden)"/>
  <ellipse cx="78" cy="173" rx="60" ry="5" fill="url(#${p}-schatten)"/>
  <rect x="14" y="6" width="122" height="166" rx="6" fill="url(#${p}-zarge)"/>
  <rect x="22" y="14" width="96" height="156" rx="2" fill="#1a1917"/>
  <rect x="24" y="16" width="92" height="154" rx="2" fill="url(#${p}-blatt)"/>
  <path d="M24.6 169V16.6H115.4" fill="none" stroke="#fff" stroke-opacity=".16" stroke-width="1.2"/>
  <rect x="36" y="28" width="14" height="118" rx="3" fill="url(#${p}-glas)"/>
  <path d="M37 60l12-14v20L37 80zM37 96l12-14v6L37 102z" fill="#fff" opacity=".22"/>
  <rect x="36" y="28" width="14" height="118" rx="3" fill="none" stroke="#000" stroke-opacity=".35"/>
  <rect x="101" y="66" width="3" height="4" fill="#77736b"/><rect x="101" y="122" width="3" height="4" fill="#77736b"/>
  <rect x="104" y="56" width="6" height="80" rx="3" fill="url(#${p}-stahl)"/>
  ${leuchtet ? `<circle cx="80" cy="98" r="15" fill="url(#${p}-glimmen)"/>` : ""}
  <rect x="72" y="86" width="16" height="24" rx="5" fill="url(#${p}-leser)"/>
  <rect x="72.5" y="86.5" width="15" height="23" rx="4.5" fill="none" stroke="#fff" stroke-opacity=".12"/>
  <ellipse cx="80" cy="98" rx="4.6" ry="6.4" fill="none" style="stroke:${ring}" stroke-width="1.4"/>
  <path d="M80 94.2c-1.6 0-2.6 1.6-2.6 3.8s1 3.8 2.6 3.8" fill="none" style="stroke:${ring}" stroke-width=".9" stroke-linecap="round" opacity=".8"/>
  <circle cx="127" cy="84" r="2.2" fill="#2b2a28"/><circle cx="126.4" cy="83.4" r=".7" fill="#8bb8dc" opacity=".7"/>
  <circle cx="127" cy="100" r="4" fill="url(#${p}-stahl)"/><circle cx="127" cy="100" r="4" fill="none" stroke="#000" stroke-opacity=".2"/>
  <rect x="12" y="169" width="126" height="4" rx="1.5" fill="url(#${p}-stahl)"/>
</svg>`;
}
