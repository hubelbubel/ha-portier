// Design-System „Anthrazit & Gold“, gemeinsam für alle Integrationen des Nutzers.
//
// Quelle: MOVA Cockpit `frontend/src/design.ts` (dort als Lit-CSS). Hier dieselben Werte als
// Text, weil das Panel ohne Build-Schritt auskommt. Werte nur gemeinsam mit der Quelle ändern.
//
// Dunkel ist der Normalfall; steht Home Assistant auf hell, bekommt das Panel das Attribut
// `hell`. Gold nur als Signal (gewählt, aktiv, wichtige Zahl), Zustände gedämpft in Grün,
// Bernstein und Rot. Text auf Flächen mindestens 4,5:1.

export const TOKENS = `
:host{
  --ds-bg:#151412;--ds-surface:#1f1e1b;--ds-surface-2:#2a2925;--ds-surface-3:#353430;
  --ds-line:rgba(255,248,235,.08);--ds-glass:rgba(42,41,37,.72);
  --ds-text:#f5f2eb;--ds-text-2:#bdb7ab;--ds-text-3:#8d887e;
  --ds-gold:#edc96e;--ds-gold-soft:rgba(237,201,110,.16);--ds-gold-text:#edc96e;--ds-on-gold:#1d1b16;
  --ds-ok:#7cc59a;--ds-warn:#e9a95a;--ds-error:#e8735f;--ds-info:#8bb8dc;
  --ds-radius-l:24px;--ds-radius-m:16px;--ds-radius-s:12px;--ds-pill:999px;--ds-gap:12px;
  --ds-shadow:0 8px 24px rgba(0,0,0,.35);--ds-blur:blur(18px) saturate(140%);--ds-ease:cubic-bezier(.2,.8,.2,1);
  --ds-img-shadow:rgba(0,0,0,.55);--ds-img-floor:rgba(237,201,110,.1);
}
:host([hell]){
  --ds-bg:#f3efe6;--ds-surface:#fffdf8;--ds-surface-2:#ece6da;--ds-surface-3:#e0d9cb;
  --ds-line:rgba(40,34,20,.1);--ds-glass:rgba(255,253,248,.78);
  --ds-text:#1f1d19;--ds-text-2:#5c574d;--ds-text-3:#7a7468;
  --ds-gold:#e2b54d;--ds-gold-soft:rgba(201,150,40,.16);--ds-gold-text:#8a6410;--ds-on-gold:#1f1d19;
  --ds-ok:#2f8a57;--ds-warn:#b86a12;--ds-error:#c2412d;--ds-info:#2f6f9f;
  --ds-shadow:0 6px 20px rgba(60,45,15,.12);
  --ds-img-shadow:rgba(60,45,15,.28);--ds-img-floor:rgba(201,150,40,.12);
}`;

// Variablen von Home Assistant auf die Tokens legen, damit eingebettete Bausteine
// (Menüknopf, Auswahllisten) mitziehen.
export const BRUECKE = `
:host{
  --primary-color:var(--ds-gold);--text-primary-color:var(--ds-on-gold);
  --primary-background-color:var(--ds-bg);--secondary-background-color:var(--ds-surface-2);
  --card-background-color:var(--ds-surface);--ha-card-background:var(--ds-surface);
  --primary-text-color:var(--ds-text);--secondary-text-color:var(--ds-text-2);--disabled-text-color:var(--ds-text-3);
  --divider-color:var(--ds-line);--error-color:var(--ds-error);--warning-color:var(--ds-warn);
  --success-color:var(--ds-ok);--info-color:var(--ds-info);--mdc-theme-primary:var(--ds-gold);
  color:var(--ds-text);-webkit-font-smoothing:antialiased;
}`;
