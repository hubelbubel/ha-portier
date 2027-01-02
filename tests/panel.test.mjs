// Tests der Panel-Hilfsfunktionen: node --test tests/*.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  GERAETE, anDerTuer, autoErgebnis, handySignale,
  anlageBanner, anlageZustand, anlernWahl, bandProzent, beschreibung, direktlink, fingerAktion, fingerAktionKurz, geradeGeklingelt, geraeteName, gruppieren, liveKameras, nachBereich, nukiZustand, restSekunden, speicherStand, sprechHindernis, tagName, tagesZahlen, tuerZustand, vereinen, zahlenText, zusammenfassen,
} from "../custom_components/portier/frontend/logik.js";

const jetzt = new Date(2026, 11, 15, 9, 0);
const um = (tag, h, m) => new Date(2026, 11, tag, h, m).toISOString();
const ereignisse = [
  { id: "a", zeit: um(15, 8, 42), art: "zugang", person: "Alex", finger: "rechts_daumen", finger_id: 1, bild: true },
  { id: "k", zeit: um(15, 8, 15), art: "klingel", bild: true },
  { id: "u3", zeit: um(15, 7, 58), art: "unbekannt", bild: true },
  { id: "u2", zeit: um(15, 7, 57), art: "unbekannt", bild: false },
  { id: "u1", zeit: um(15, 7, 57), art: "unbekannt", bild: false },
  { id: "s", zeit: um(15, 7, 31), art: "zugang", person: null, finger: null, finger_id: 9 },
  { id: "g", zeit: um(14, 16, 12), art: "zugang", person: "Putzhilfe", finger: "rechts_mittel", finger_id: 5 },
];

test("unbekannte Finger kurz hintereinander werden ein Eintrag", () => {
  const z = zusammenfassen(ereignisse);
  const u = z.find((e) => e.art === "unbekannt");
  assert.equal(u.versuche.length, 3);
  assert.equal(u.bild_id, "u3");
  assert.equal(z.length, 5);
});

test("Tage heißen Heute, Gestern und sonst mit Datum", () => {
  assert.equal(tagName(um(15, 1, 0), jetzt), "Heute");
  assert.equal(tagName(um(14, 23, 0), jetzt), "Gestern");
  assert.equal(tagName(um(12, 10, 0), jetzt), "Sa, 12.12.");
  assert.deepEqual(gruppieren(zusammenfassen(ereignisse), jetzt).map((g) => g.name), ["Heute", "Gestern"]);
});

test("Zahlen des Tages", () => {
  const z = tagesZahlen(ereignisse, jetzt);
  assert.deepEqual(z, { zugaenge: 2, unbekannt: 1, klingeln: 1 });
  assert.equal(zahlenText(z), "2 Zugänge · 1 unbekannt · 1× geklingelt");
  assert.equal(zahlenText({ zugaenge: 1, unbekannt: 0, klingeln: 0 }), "1 Zugang");
});

test("Beschreibungen", () => {
  const z = zusammenfassen(ereignisse);
  assert.deepEqual(beschreibung(z[0]), { titel: "Alex", unter: "Daumen rechts · geöffnet", ton: "gut" });
  assert.equal(beschreibung(z.find((e) => e.art === "unbekannt")).unter, "3 Versuche · mit Foto");
  assert.equal(beschreibung(z.find((e) => e.id === "s")).titel, "Finger 9");
  assert.equal(beschreibung(ereignisse[1], ereignisse).unter, "Nicht geöffnet");
  const kurzDanach = [{ zeit: um(15, 8, 18), art: "zugang", person: "Alex" }, ereignisse[1]];
  assert.equal(beschreibung(ereignisse[1], kurzDanach).unter, "Geöffnet von Alex");
  const perApp = { zeit: um(15, 8, 16), art: "zugang", quelle: "ha", wer: "Mama" };
  assert.deepEqual(beschreibung(perApp), { titel: "Mama", unter: "Über Home Assistant geöffnet", ton: "gut" });
  assert.equal(beschreibung(ereignisse[1], [perApp, ereignisse[1]]).unter, "Geöffnet von Mama");
});

test("Tagesband", () => {
  assert.equal(bandProzent(um(15, 14, 0)), 50);
  assert.equal(bandProzent(um(15, 3, 0)), 0);
  assert.equal(bandProzent(um(15, 23, 30)), 100);
});

test("Zustand der Tür", () => {
  assert.equal(tuerZustand({ online: false, aktiv: true, gesperrt: false }).titel, "Nicht erreichbar");
  assert.equal(tuerZustand({ online: true, aktiv: true, gesperrt: true }).titel, "Gesperrt");
  assert.equal(tuerZustand({ online: true, aktiv: false }).titel, "Finger aus");
  assert.equal(tuerZustand({}).titel, "Bereit");
});

test("Gerätenamen", () => {
  assert.equal(geraeteName("mobile_app_pixel_7"), "Pixel 7");
});

test("Direktlink aus der Klingel-Benachrichtigung öffnet die Klingel mit dem Ereignis", () => {
  assert.deepEqual(direktlink("?ansicht=klingel&ereignis=k", ereignisse), { ansicht: "klingel", ereignis: "k" });
  // Ältere Benachrichtigungen ohne Ansicht: Klingeln landet trotzdem in der Klingel
  assert.deepEqual(direktlink("?ereignis=k", ereignisse), { ansicht: "klingel", ereignis: "k" });
  assert.deepEqual(direktlink("?ereignis=a", ereignisse), { ansicht: "protokoll", ereignis: "a" });
  assert.deepEqual(direktlink("?ereignis=unbekannt", ereignisse), { ansicht: "protokoll", ereignis: "u3" });
  assert.deepEqual(direktlink("?ansicht=personen", ereignisse), { ansicht: "personen", ereignis: null });
  assert.equal(direktlink("", ereignisse), null);
  assert.equal(direktlink("?ansicht=kamera", ereignisse), null);
});

test("Bild der Haustür folgt dem Zustand des Lesers", async () => {
  const { tuerBild, tuerBildZustand } = await import("../custom_components/portier/frontend/bilder.js");
  assert.equal(tuerBildZustand({ online: true, aktiv: true, gesperrt: false }), "bereit");
  assert.equal(tuerBildZustand({ online: false, aktiv: true, gesperrt: true }), "offline");
  assert.equal(tuerBildZustand({ online: true, aktiv: true, gesperrt: true }), "gesperrt");
  assert.equal(tuerBildZustand({ online: true, aktiv: false, gesperrt: false }), "aus");
  assert.match(tuerBild("bereit"), /var\(--ds-gold\)/);
  assert.match(tuerBild("gesperrt"), /var\(--ds-error\)/);
  assert.doesNotMatch(tuerBild("aus"), /glimmen\)"/);
  // IDs der Verläufe sind je Präfix eindeutig
  assert.match(tuerBild("bereit", "x"), /id="x-blatt"/);
});

test("Design-Tokens haben dunkel und hell dieselben Farbnamen", async () => {
  const { TOKENS } = await import("../custom_components/portier/frontend/design.js");
  const [dunkel, hell] = TOKENS.split(":host([hell])");
  const namen = (t) => new Set([...t.matchAll(/(--ds-[a-z0-9-]+):/g)].map((m) => m[1]));
  for (const n of namen(hell)) assert.ok(namen(dunkel).has(n), n);
  assert.ok(namen(dunkel).has("--ds-gold"));
});

test("Türschloss im Protokoll: am Schloss, über Home Assistant, blockiert", async () => {
  const { schlossZustand, oeffnet } = await import("../custom_components/portier/frontend/logik.js");
  assert.deepEqual(beschreibung({ art: "schloss", aktion: "entriegelt", quelle: "schloss", bild: true }),
    { titel: "Entriegelt", unter: "Am Schloss entriegelt · mit Foto", ton: "gut" });
  assert.deepEqual(beschreibung({ art: "schloss", aktion: "geoeffnet", quelle: "ha", wer: "Sam" }),
    { titel: "Sam", unter: "Schloss über Home Assistant Falle gezogen", ton: "gut" });
  assert.equal(beschreibung({ art: "schloss", aktion: "blockiert", quelle: "schloss" }).ton, "warn");
  assert.equal(beschreibung({ art: "schloss", aktion: "verriegelt", quelle: "schloss" }).ton, "neutral");
  assert.equal(oeffnet({ art: "schloss", aktion: "verriegelt" }), false);
  const z = schlossZustand("locked", "off");
  assert.equal(z.titel, "Verriegelt");
  assert.equal(z.tuer, "Tür zu");
  assert.equal(schlossZustand("unavailable").erreichbar, false);
});

test("Klingeln, dann Schloss entriegelt, zählt als geöffnet", () => {
  const liste = [
    { id: "s", zeit: um(15, 8, 17), art: "schloss", aktion: "entriegelt", quelle: "schloss" },
    { id: "k", zeit: um(15, 8, 15), art: "klingel" },
  ];
  assert.equal(beschreibung(liste[1], liste).unter, "Am Schloss geöffnet");
});

test("Türkontakt: Zugang mit „Tür nach … auf“, von innen, ohne Zugang", async () => {
  const { dauerText } = await import("../custom_components/portier/frontend/logik.js");
  const liste = [
    { id: "t2", zeit: um(15, 9, 30), art: "tuer", bewertung: "einbruch", dauer: null },
    { id: "t1", zeit: um(15, 8, 16), art: "tuer", bewertung: "ohne_zugang", dauer: 30 },
    { id: "k", zeit: um(15, 8, 15), art: "klingel" },
    { id: "t0", zeit: new Date(new Date(um(15, 7, 0)).getTime() + 40000).toISOString(), art: "tuer", bewertung: "ok", bezug: "z", dauer: 125 },
    { id: "z", zeit: um(15, 7, 0), art: "zugang", person: "Alex", finger: "rechts_daumen", finger_id: 1 },
  ];
  assert.equal(beschreibung(liste[4], liste).unter, "Daumen rechts · geöffnet · Tür nach 40 s auf");
  assert.equal(beschreibung(liste[3], liste).unter, "Nach Zugang von Alex · 2 min offen");
  assert.equal(beschreibung(liste[2], liste).unter, "Von innen geöffnet · Tür nach 1 min auf");
  assert.equal(beschreibung(liste[1], liste).titel, "Tür geöffnet");
  assert.deepEqual(beschreibung(liste[0], liste), { titel: "Tür ohne Zugang geöffnet", unter: "Schloss war verriegelt, kein Finger · steht offen", ton: "warn" });
  assert.equal(dauerText(3700), "1 h 2 min");
});

test("Post im Protokoll und in den Zahlen des Tages", () => {
  const liste = [{ id: "p", zeit: um(15, 8, 5), art: "post", bild: true }];
  assert.deepEqual(beschreibung(liste[0], liste), { titel: "Post ist da", unter: "Briefkasten · mit Foto", ton: "neutral" });
  assert.equal(zahlenText(tagesZahlen(liste, jetzt)), "0 Zugänge · Post 08:05");
});

test("Klingelmeldung öffnet das Live-Bild, nach 10 Minuten die Fotos", () => {
  const nach = (min) => new Date(2026, 11, 15, 8, 15 + min);
  assert.deepEqual(direktlink("?ansicht=live&ereignis=k", ereignisse, nach(1)), { ansicht: "klingel", ereignis: null, live: true });
  assert.deepEqual(direktlink("?ansicht=live&ereignis=k", ereignisse, nach(11)), { ansicht: "klingel", ereignis: "k" });
  assert.equal(direktlink("?ansicht=live", ereignisse, nach(1)).live, true);
  // Mit Zeit im Link zählt das Alter auch, wenn das Protokoll das Klingeln noch nicht kennt
  const zeit = nach(0).getTime() / 1000;
  assert.equal(direktlink(`?ansicht=live&ereignis=neu&zeit=${zeit}`, [], nach(1)).live, true);
  assert.deepEqual(direktlink(`?ansicht=live&ereignis=neu&zeit=${zeit}`, [], nach(11)), { ansicht: "klingel", ereignis: "neu" });
});

test("Alarm bei leerem Haus: Text, Fotozeiten und wer mitzählt", async () => {
  const { anwesenheitText, fotoZeit } = await import("../custom_components/portier/frontend/logik.js");
  const t = { id: "t", zeit: um(15, 9, 0), art: "tuer", bewertung: "einbruch", grund: "leer", dauer: null };
  assert.equal(beschreibung(t, [t]).unter, "Niemand zu Hause, kein Finger · steht offen");
  assert.deepEqual([0, 1, 2].map((n) => fotoZeit([0, -11, -6], n)), ["Beim Öffnen", "11 s vor dem Öffnen", "6 s vor dem Öffnen"]);
  assert.equal(fotoZeit([], 0), null);
  assert.equal(anwesenheitText({ Alex: "weg", Kim: "zu_hause", Tablet: "ohne_ortung" }), "Gerade: Alex weg, Kim zu Hause. Ohne Handy, zählt nicht mit: Tablet.");
  assert.match(anwesenheitText({ Tablet: "ohne_ortung" }), /ortet noch niemanden/);
});

test("Portier kurz nach dem Klingeln geöffnet: höchstens 2 Minuten", () => {
  const nach = (min) => new Date(2026, 11, 15, 8, 15 + min);
  assert.equal(geradeGeklingelt(ereignisse, nach(1)), "k");
  assert.equal(geradeGeklingelt(ereignisse, nach(3)), null);
  assert.equal(geradeGeklingelt([], nach(1)), null);
});

test("Live-Bild nimmt beide Kameras und spricht über die zweite", () => {
  assert.deepEqual(liveKameras({ kamera: "camera.a", sprechkamera: "camera.b" }), { alle: ["camera.a", "camera.b"], sprechen: "camera.b" });
  assert.deepEqual(liveKameras({ kamera: "camera.a", sprechkamera: null }), { alle: ["camera.a"], sprechen: "camera.a" });
  assert.deepEqual(liveKameras({ kamera: "camera.a", sprechkamera: "camera.a" }).alle, ["camera.a"]);
  assert.deepEqual(liveKameras({}), { alle: [], sprechen: null });
});

test("Sprechen nennt den Grund, wenn es nicht geht", () => {
  const gut = { kann: true, strom: "web_rtc", sicher: true, appMikro: false, mikro: "off" };
  assert.equal(sprechHindernis(gut), null);
  assert.equal(sprechHindernis({ ...gut, sicher: false, appMikro: true }), null);
  assert.match(sprechHindernis({ ...gut, sicher: false }), /HTTPS/);
  assert.match(sprechHindernis({ ...gut, kann: false }), /Labs/);
  assert.match(sprechHindernis({ ...gut, mikro: "denied" }), /gesperrt/);
  assert.match(sprechHindernis({ ...gut, strom: "hls" }), /WebRTC/);
  assert.match(sprechHindernis({ ...gut, kann: undefined }), /aufgebaut/);
});

test("Alarmanlage: Einträge im Protokoll und Zustand der Karte", () => {
  const e = (aktion, mehr = {}) => beschreibung({ art: "anlage", aktion, ...mehr });
  assert.deepEqual(e("bewegung", { ort: "Flur" }), { titel: "Bewegung im Haus", unter: "Flur · nur gemeldet", ton: "warn" });
  assert.equal(e("alarm", { ort: "Küche" }).titel, "Alarm: Bewegung im Haus");
  assert.equal(e("scharf", { wer: "Alex", quelle: "ha", ort: "Haustür offen" }).unter, "Alex · Haustür offen");
  assert.equal(e("scharf").unter, "Automatisch, niemand zu Hause");
  assert.equal(e("unscharf", { wer: "Alex", quelle: "zugang" }).unter, "Alex · Durch Zugang");
  const tuer = { art: "tuer", bewertung: "einbruch", grund: "scharf", dauer: 4 };
  assert.equal(beschreibung(tuer).unter, "Alarmanlage scharf, kein Finger · 4 s offen");
  const a = { zustand: "scharf", haustuer: true, melder: { x: true }, roboter_unterwegs: false };
  assert.equal(anlageZustand(a).unter, "Überwacht: Haustür und 1 Bewegungsmelder.");
  assert.match(anlageZustand({ ...a, roboter_unterwegs: true }).unter, /Saugroboter/);
  assert.equal(anlageZustand({ zustand: "unscharf" }).an, false);
  assert.equal(anlageZustand({ zustand: "alarm" }).ton, "fehler");
  assert.equal(anlageZustand({ zustand: "alarm", testbetrieb: true }).titel, "Testalarm");
  assert.equal(e("alarm", { ort: "Flur", testbetrieb: true }).unter, "Flur · ohne Licht und Ton");
  assert.equal(e("scharf", { quelle: "ha", testbetrieb: true }).titel, "Test: Alarmanlage scharf");
  assert.match(beschreibung({ ...tuer, testbetrieb: true }).titel, /^Test: /);
});

test("Restzeit und Gruppen nach Bereich", () => {
  assert.equal(restSekunden(new Date(+jetzt + 41200).toISOString(), jetzt), 42);
  assert.equal(restSekunden(new Date(+jetzt - 5000).toISOString(), jetzt), 0);
  const g = nachBereich([{ id: 1, bereich: "Bad" }, { id: 2, bereich: "Bad" }, { id: 3, bereich: null }]);
  assert.deepEqual(g.map((x) => [x.name, x.eintraege.length]), [["Bad", 2], ["Ohne Bereich", 1]]);
});

test("Listen vereinen: ohne Doppelte, neueste zuerst, die erste Fassung gilt", () => {
  const neu = { ...ereignisse[1], person: "neu" };
  const alle = vereinen([neu, ereignisse[4]], [ereignisse[0], ereignisse[1], ereignisse[6]]);
  assert.deepEqual(alle.map((e) => e.id), ["a", "k", "u1", "g"]);
  assert.equal(alle[1].person, "neu");
});

test("Finger anlernen: erst Person, dann Finger, angelernte nicht doppelt", () => {
  const personen = [{ id: "a", name: "Alex", finger: { rechts_daumen: 1 } }, { id: "s", name: "Sam", finger: {} }];
  assert.deepEqual(anlernWahl(personen, null, null), { person: null, bereit: false, knopf: "Finger wählen", hinweis: "" });
  assert.equal(anlernWahl(personen, "weg", "links_zeige").bereit, false);
  assert.equal(anlernWahl(personen, "a", null).knopf, "Finger wählen");
  const belegt = anlernWahl(personen, "a", "rechts_daumen");
  assert.equal(belegt.bereit, false);
  assert.match(belegt.hinweis, /^Daumen rechts ist bei Alex schon angelernt/);
  const frei = anlernWahl(personen, "s", "rechts_daumen");
  assert.equal(frei.bereit, true);
  assert.equal(frei.knopf, "Daumen rechts anlernen");
});

test("Alarmanlage: Banner, solange sie scharf ist, Testbetrieb und Ernstfall verschieden", () => {
  const b = (zustand, mehr = {}) => anlageBanner({ aktiv: true, zustand, haustuer: true, melder: {}, ...mehr });
  assert.equal(anlageBanner(undefined), null);
  assert.equal(b("scharf", { aktiv: false }), null);
  assert.equal(b("unscharf"), null);
  assert.deepEqual(b("scharf"), { art: "scharf", titel: "Alarmanlage scharf", text: "Überwacht: Haustür.", ziel: "protokoll" });
  assert.equal(b("wird_scharf").art, "scharf");
  assert.equal(b("prueft").art, "scharf");
  assert.equal(b("alarm").art, "alarm");
  assert.equal(b("unscharf", { testbetrieb: true }).ziel, "sicherheit");
  for (const z of ["wird_scharf", "scharf", "prueft", "alarm"]) {
    assert.equal(b(z, { testbetrieb: true }).art, "test");
    assert.match(b(z, { testbetrieb: true }).titel, /^Testbetrieb: /);
  }
});

test("Finger bedient das Nuki am ESP", () => {
  const e = { zeit: um(15, 8, 42), art: "zugang", person: "Alex", finger: "links_daumen", finger_id: 3 };
  assert.equal(beschreibung({ ...e, aktion: "geoeffnet" }).unter, "Daumen links · Nuki öffnet die Tür");
  assert.equal(beschreibung({ ...e, aktion: "entriegelt" }).unter, "Daumen links · Nuki schließt auf");
  const s = { ...e, art: "schloss", quelle: "finger" };
  assert.deepEqual(beschreibung({ ...s, aktion: "verriegelt" }), { titel: "Alex", unter: "Daumen links · Nuki schließt ab", ton: "neutral" });
  assert.deepEqual(beschreibung({ ...s, aktion: "gescheitert" }), { titel: "Nuki hat nicht reagiert", unter: "Alex · bitte am Schloss nachsehen", ton: "warn" });
});

test("Aktion je Finger: ohne Eintrag der Türsummer", () => {
  const nuki = { finger: { 3: "nuki_abschliessen" } };
  assert.equal(fingerAktionKurz(fingerAktion(nuki, 3)), "Nuki schließt ab");
  assert.equal(fingerAktionKurz(fingerAktion(nuki, 4)), "Türsummer");
  assert.equal(fingerAktion(null, 4), "summer");
});

test("Stand des Nuki am ESP", () => {
  assert.equal(nukiZustand({ gekoppelt: undefined }).art, "weg");
  assert.equal(nukiZustand({ online: false, gekoppelt: true }).art, "weg");
  assert.equal(nukiZustand({ gekoppelt: false, koppelt: false }).art, "frei");
  assert.equal(nukiZustand({ gekoppelt: false, koppelt: true }).art, "koppelt");
  assert.equal(nukiZustand({ gekoppelt: true, verbunden: true }).ton, "ok");
  assert.equal(nukiZustand({ gekoppelt: true, verbunden: false }).ton, "fehler");
});

test("Arbeitsspeicher des ESP", () => {
  assert.deepEqual(speicherStand({ frei: "81920", tief: "51200", block: "40960" }), { frei: "80 KB", tief: "50 KB", block: "40 KB", knapp: false });
  assert.equal(speicherStand({ frei: "40960", tief: "10240" }).knapp, true);
  assert.equal(speicherStand({ frei: "unavailable" }), null);
});

test("Auto-Unlock: Signale vom ESP je Person", () => {
  const personen = [{ name: "Alex", geraete: { iphone: 1, watch: 2 } }, { name: "Sam", geraete: { iphone: 3 } }, { name: "Gast", geraete: {} }];
  assert.deepEqual(handySignale("1:-62 3:-80"), { 1: -62, 3: -80 });
  assert.equal(handySignale("unavailable"), null);
  assert.equal(anDerTuer(personen, "1:-70 2:-62 3:-80"), "Gerade zu sehen: Alex −62 dBm, Sam −80 dBm");
  assert.equal(anDerTuer(personen, "keins"), "Gerade ist kein Gerät zu sehen.");
  assert.equal(anDerTuer(personen, undefined), "Der ESP meldet gerade nichts.");
});

test("Auto-Unlock im Protokoll und in der Liste der Heimkehrer", () => {
  assert.equal(beschreibung({ art: "auto", person: "Alex", testbetrieb: true }).titel, "Test: Alex");
  assert.equal(autoErgebnis("aufmachen", -60, true), "Test: Hätte aufgemacht (−60 dBm)");
  assert.equal(beschreibung({ art: "auto", person: "Alex", aktion: "gescheitert" }).ton, "warn");
  const echt = { id: "a", art: "schloss", quelle: "auto", wer: "Alex", aktion: "geoeffnet", zeit: "2027-01-01T12:00:00+01:00" };
  assert.equal(beschreibung(echt).titel, "Alex");
  assert.match(beschreibung(echt).unter, /^Auto-Unlock hat /);
  assert.equal(autoErgebnis("zu_schwach", -78), "Nicht geöffnet, Signal zu schwach (−78 dBm)");
  for (const { schritte } of Object.values(GERAETE)) assert.ok(schritte.some((x) => x.includes("„Portier“")));
});

test("Alarmanlage: Ausfall eines Melders im Protokoll", () => {
  const b = beschreibung({ art: "anlage", aktion: "ausfall", ort: "Flur nicht erreichbar" });
  assert.deepEqual([b.titel, b.unter, b.ton], ["Alarmanlage überwacht nicht alles", "Flur nicht erreichbar", "warn"]);
});
