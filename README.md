# Portier

Zutrittskontrolle für die Haustür in Home Assistant: Wer hat wann aufgesperrt, wer wollte rein und wurde nicht erkannt, wer hat geklingelt – mit Foto der Türkamera. Personen und Finger verwaltest du in einem eigenen Panel, Finger lernst du direkt dort an.

Portier arbeitet mit einem selbstgebauten Fingerabdruck-Öffner: ESP32 mit Grow-R503-Sensor unter ESPHome. Die passende ESPHome-Konfiguration liegt in [`esphome/`](esphome/).

> [!WARNING]
> **Nutzung auf eigene Gefahr.** Privates, inoffizielles Projekt. Für Probleme, Fehlfunktionen oder Schäden an Geräten, Anlagen, Gebäuden oder anderen Dingen, die durch die Nutzung entstehen, wird keine Haftung und keine Verantwortung übernommen. Es gilt die MIT-Lizenz ohne jede Gewährleistung (siehe `LICENSE`). Ein selbstgebauter Türöffner ersetzt kein geprüftes Schließsystem.

## Was Portier kann

| Bereich | Was du bekommst |
|---|---|
| Protokoll | Zeitleiste aller Zugänge, unbekannten Finger, Sperren und Klingeln, mit Foto; unbekannte Versuche kurz hintereinander werden zusammengefasst |
| Klingel | Eigener Verlauf als Fotogalerie; zu jedem Klingeln eine Serie aus 3 Fotos (sofort, nach 2 s und 5 s) und ob danach geöffnet wurde |
| Benachrichtigungen | An die Home-Assistant-App, mit Foto; beim Klingeln mit Knopf „Tür öffnen“ (iPhone: nur nach Face ID, 10 Minuten gültig) |
| Öffnen über HA | Wird die Tür über App, Dashboard, Panel oder Benachrichtigung geöffnet, steht es mit dem Namen des HA-Benutzers im Protokoll |
| Wer öffnen darf | Alle HA-Benutzer (Standard) oder nur ausgewählte, siehe [Öffnen dürfen](#öffnen-dürfen) |
| Öffnen | Knopf „Gedrückt halten“ (1,2 s) im Panel, damit nichts versehentlich aufgeht |
| Personen | Namen zu den Finger-IDs des Sensors, Hand-Diagramm je Person, Gäste mit Ablaufdatum |
| Anlernen | Finger auf der Hand antippen, auflegen, Fortschritt live im Panel; Portier sucht die freie ID selbst |
| Sicherheit | Fingerabdruck an/aus, Fehlversuche bis zur Sperre, Sperre aufheben, Zustand des Sensors |
| Fotos | Beim Klingeln immer, bei Zugang und unbekanntem Finger wählbar; nur lokal, nach 7–90 Tagen automatisch gelöscht |
| Türkontakt | Optional: jedes Öffnen der Tür im Protokoll mit Dauer, geprüft gegen Finger, Summer und Schloss; Alarm, wenn die Tür bei verriegeltem Schloss ohne Zugang aufgeht |
| Briefkasten | Optional: Kontakt an der Klappe, „Post ist da“ mit Foto und Benachrichtigung, 10 Minuten Sperrzeit |
| Türschloss | Optional, etwa ein Nuki: Zustand, Türkontakt, Batterie; Verriegeln, Entriegeln und Falle ziehen im Panel; jede Änderung im Protokoll |
| Automationen | Event `event.portier_ereignis` mit Person und Finger (beim Schloss `aktion`, `quelle`, `wer`), Sensoren „Zuletzt geöffnet von“ und „Zuletzt geöffnet“ |

Die Entscheidung, ob die Tür aufgeht, trifft weiterhin der ESP. Fällt Home Assistant aus, öffnet der Finger trotzdem; Portier trägt dann nur nichts ins Protokoll ein.

## Voraussetzungen

| Was | Version / Hinweis |
|---|---|
| Home Assistant | ab 2026.10 |
| ESPHome auf dem ESP | ab 2026.9 (verschlüsselte Updates), Konfiguration aus `esphome/portier-tuer.yaml` |
| Sensor | Grow R503 (andere Grow-Sensoren mit ESPHome `fingerprint_grow` sollten gehen) |
| Kamera | optional, jede Kamera-Entität in HA (z. B. eine HomeKit-Türklingel) |
| Türschloss | optional, jede `lock`-Entität; „Öffnen“ (Falle ziehen) nur, wenn das Schloss es kann (Nuki-Integration und Nuki-MQTT ja, über Matter je nach Firmware) |
| Bewegungsmelder | optional, jeder `binary_sensor` vor der Tür |
| Türkontakt | optional, jeder `binary_sensor` an der Haustür (`on` = offen); sonst der Türsensor des Schlosses |

## ESPHome

1. `esphome/portier-tuer.yaml` in den ESPHome Builder übernehmen und die Pins an deine Verdrahtung anpassen.
2. `esphome/secrets.example.yaml` als Vorlage für deine Secrets nehmen. Keys und Passwörter gehören nur in deine `secrets.yaml`, nie ins Repo.
3. Flashen. Portier findet die Entitäten über ihre Namen; diese Namen deshalb nicht ändern:

| Name in ESPHome | Plattform | Für Portier |
|---|---|---|
| Fingerabdruck | event | nötig |
| Door Fingerprint Last Finger ID | sensor | nötig |
| Door Fingerprint State | text_sensor | Fortschritt beim Anlernen |
| Door Fingerprint Last Confidence, Count, Capacity, Security Level | sensor | Anzeige |
| Klingel | event | Klingeln im Protokoll |
| Eingangstüre Summer | switch | Öffnen aus dem Panel |
| Summer Dauer | number | Haltedauer des Summers, im Panel unter Sicherheit einstellbar |
| Fingerabdruck aktiv | switch | An/aus im Panel |
| Fingerabdruck gesperrt | binary_sensor | Anzeige der Sperre |
| Fingerabdruck-Sperre aufheben | button | Sperre aufheben im Panel |
| Status | binary_sensor | Erreichbarkeit |

Dazu die Aktionen `enroll`, `cancel_enroll` und `delete` unter `api: actions:`, für „Leise öffnen“ auch `oeffnen` (Variable `dauer_ms`).

Werte der Konfiguration:

| Einstellung | Wert |
|---|---|
| Sperre nach | 10 unbekannten Fingern |
| Dauer der Sperre | 5 Minuten |
| Fehlversuche verfallen nach | 10 Minuten ohne neuen Fehlversuch |
| Summer an | 2 Sekunden ab Werk, in HA 0,2–5 s („Summer Dauer“, bleibt über Neustarts) |
| Leise öffnen | 0,5 Sekunden ab Werk, im Panel 0,2–1,5 s; der ESP lässt 0,1–5 s zu |

**Leise öffnen:** Im Panel unter dem Knopf „Halten“ „Leise öffnen“ antippen; das Panel merkt sich die Wahl auf diesem Gerät. Dann zieht der Summer nur kurz. Ob die Tür bei so kurzer Zeit aufgeht, hängt vom Türöffner ab, deshalb erst ausprobieren. Finger, Benachrichtigung und Dashboard öffnen immer mit der normalen Dauer.

## Türschloss (Nuki)

Portier liest die `lock`-Entität des Schlosses und sucht am selben Gerät den Türkontakt (`binary_sensor`, Geräteklasse „Tür“) und die Batterie. Das Schloss selbst wird weiter von seiner eigenen Integration verbunden; Portier bedient es nur über Home Assistant.

| Zustand des Schlosses | Eintrag im Protokoll | Foto | Nachricht (wenn gewählt) |
|---|---|---|---|
| `unlocked` | Entriegelt | ja, siehe unten | ja |
| `open`, oder `opening` und danach `unlocked` | Tür geöffnet (Falle gezogen) | ja, siehe unten | ja |
| `unlocked` direkt nach `open` | – (Rückfall nach dem Falle-Ziehen) | – | – |
| `locked` | Verriegelt | nein | nein |
| `jammed` | Schloss blockiert | nein | ja |

| Wer | Woran Portier es erkennt |
|---|---|
| Benutzer in Home Assistant | Befehl aus Portier (bis 60 s bis zur Rückmeldung des Schlosses) oder Benutzer im Kontext der Änderung (Dashboard, App) |
| Am Schloss | alles andere: Nuki-App, Auto-Unlock, Keypad, Drehknauf, Automationen. Meldet das Schloss `changed_by`, steht das dabei |

**Foto beim Entriegeln** (Sicherheit → Kamera):

| Einstellung | Wann das Foto entsteht |
|---|---|
| Wenn jemand da ist (Standard) | sofort, wenn Bewegungsmelder oder Türkontakt an sind oder in den letzten 60 s angesprochen haben; sonst beim ersten Ansprechen innerhalb von 3 Minuten, danach keins. Zwei Fotos (sofort und nach 2 s). Ohne Bewegungsmelder und Türkontakt: sofort |
| Sofort | beim Entriegeln oder Öffnen |
| Nie | kein Foto |

Bei „Wenn jemand da ist“ kommt die Nachricht gleich beim Entriegeln, das Foto steht danach im Protokoll.

## Öffnen dürfen

Ein Administrator stellt unter Sicherheit ein, wer über Portier öffnen darf:

| Einstellung | Öffnen und Entriegeln im Panel, „Tür öffnen“ in der Benachrichtigung | Verriegeln |
|---|---|---|
| Alle Benutzer (Standard) | jeder angemeldete HA-Benutzer | jeder |
| Nur ausgewählte | die gewählten Benutzer und immer Administratoren | jeder |

Wer nicht öffnen darf, bekommt in der Benachrichtigung keinen Knopf „Tür öffnen“; ein Versuch wird abgelehnt. Finger am Sensor sind davon nicht betroffen.

**Grenze:** Das gilt nur für Portier. Home Assistant selbst kennt keine Rechte je Entität in der Oberfläche: Wer sich dort anmelden kann, kann den Schalter „Eingangstüre Summer“ oder das Schloss weiter über ein Dashboard, die Suche oder die App schalten. Wem du das nicht zutraust, dem gib kein Konto in Home Assistant.

## Türkontakt

Geht die Tür auf (Kontakt von `off` nach `on`), sucht Portier den neuesten Zugang davor und ordnet das Öffnen ein. Das Foto entsteht sofort, Bewertung, Event und Nachricht erst nach der Wartezeit: So lange darf die Meldung von Finger oder Schloss noch nachkommen.

| Wartezeit („Auf das Schloss warten“, unter Sicherheit) | Wert |
|---|---|
| Standard | 10 s |
| Bereich | 5–120 s |
| Wann erhöhen | das Schloss meldet später, erkennbar an einem Alarm und direkt danach „Entriegelt“ im Protokoll |
| Folge | ein echter Alarm kommt um dieselbe Zeit später |

| Bewertung | Bedingung | Protokoll | Foto | Nachricht |
|---|---|---|---|---|
| In Ordnung | in den 3 Minuten davor Finger, Summer oder Öffnen über HA, oder Schloss entriegelt bzw. Falle gezogen | „Tür geöffnet – nach Zugang von …“ | wenn „Tür geöffnet“ bei den Fotos gewählt | wenn „Tür geöffnet“ gewählt |
| Ohne Zugang | nichts davor, Schloss nicht verriegelt (meist von innen) | „Tür geöffnet – ohne Zugang davor, wohl von innen“ | ja | wenn „Tür geöffnet“ gewählt |
| Alarm | nichts davor und Schloss verriegelt | „Tür ohne Zugang geöffnet“, rot | ja | immer an alle gewählten Handys, als kritische Mitteilung (iPhone) bzw. Alarmkanal (Android) |

Ist kein Handy gewählt oder keines der gewählten mehr in Home Assistant, erreicht der Alarm niemanden. Portier warnt dann unter Sicherheit und in Home Assistant unter Einstellungen → Reparaturen (geprüft beim Start, bei jeder Änderung der Einstellungen und stündlich).

Ohne Türschloss gibt es keinen Alarm, denn Portier kann dann „von innen“ und „von außen ohne Zugang“ nicht unterscheiden. Ein Schlüssel im Zylinder meldet sich nicht: Wer die verriegelte Tür mit dem Schlüssel öffnet, löst den Alarm aus. Schließt die Tür, steht die Dauer am Eintrag. Event `event.portier_ereignis` mit Typ `tuer` und Attribut `bewertung` (`ok`, `ohne_zugang`, `einbruch`) für eigene Automationen.

## Briefkasten

| Was | Wert |
|---|---|
| Auslöser | Kontakt an der Klappe von `off` nach `on` |
| Fotos | 2 (sofort und nach 2 s), wenn eine Kamera gewählt ist |
| Sperrzeit | 10 Minuten nach „Post ist da“ zählt der Briefkasten nicht noch einmal (Klappe zweimal bewegt, Leeren) |
| Benachrichtigung | „Post ist da“, an die unter Sicherheit gewählten Handys; mit „Post ist da“ ein- und ausschaltbar |

Das Leeren wird nicht erfasst.

## Finger-Nummer

ESPHome schickt das Ereignis „Fingerabdruck“ sofort, Sensorwerte wie „Last Finger ID“ aber gesammelt etwa 100 ms später. Portier nimmt die Nummer deshalb erst, wenn der Sensor nach dem Ereignis gemeldet hat, und wartet darauf höchstens 2 Sekunden.

## Installation

1. In HACS → Benutzerdefinierte Repositories → `https://github.com/hubelbubel/ha-portier`, Typ „Integration“. Für Vorabversionen „Beta-Versionen anzeigen“ einschalten.
2. Portier installieren, Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → Portier. Fingerabdruck-ESP wählen und, falls vorhanden, Kamera, Türschloss, Bewegungsmelder und Türkontakt.
4. In der Seitenleiste erscheint „Portier“.

**Schon angelernte Finger:** Portier weiß anfangs nicht, wem welche ID gehört. Sobald ein Finger einmal erkannt wird, steht er unter „Personen“ als „Finger 3 – ohne Namen“ und lässt sich dort zuordnen. Frühere Einträge mit dieser ID bekommen den Namen dann rückwirkend.

**Entfernen:** Integration in Geräte & Dienste löschen. Fotos liegen unter `config/portier/` und können danach gelöscht werden. Die Finger im Sensor bleiben erhalten.

## Datenschutz

Fotos entstehen nur bei einem Ereignis (beim Klingeln drei), bleiben in Home Assistant und werden nach der eingestellten Frist gelöscht. Sie landen auch in HA-Backups. Zeigt die Kamera öffentlichen Raum (Gehweg, Straße), gelten die Regeln für Videoüberwachung; im Zweifel Fotos bei Zugängen ausschalten.

Benachrichtigungen enthalten das Foto. Der Knopf „Tür öffnen“ verlangt auf dem iPhone Face ID oder den Code; Android kennt diese Abfrage nicht, dort öffnet der Knopf ohne weitere Bestätigung. Ein Tipp auf die Benachrichtigung öffnet Portier beim Klingeln in der Klingel-Ansicht mit diesem Klingeln, sonst den Eintrag im Protokoll.

## Entwicklung

```bash
bash dev/setup.sh && source .venv/bin/activate
pytest tests -q && node --test tests/*.mjs
ruff check custom_components tests dev && ruff format --check custom_components && mypy
python dev/build_translations.py
python dev/brand.py
python dev/ha_sandbox.py /tmp/ha-shots
```

Das Panel (`custom_components/portier/frontend/`) braucht keinen Build-Schritt. Es folgt dem gemeinsamen Design „Anthrazit & Gold“ der Integrationen von hubelbubel (Quelle: MOVA Cockpit, `frontend/src/design.ts`); die Werte stehen als CSS-Variablen `--ds-…` in `frontend/design.js`, das Bild der Haustür in `frontend/bilder.js`.

| Regel | Umsetzung in Portier |
|---|---|
| Dunkel zuerst, hell gleichwertig | Steht Home Assistant auf hell, wechseln alle Farben mit (Attribut `hell`) |
| Gold nur als Signal | Gewählter Reiter, Filter, Hauptknopf, Tagesbalken, Leser „bereit“ |
| Eine große Zahl im Kopf | Zugänge heute (48 px), darunter der Tagesverlauf 6–22 Uhr |
| Zustände gedämpft | Zugang grün, unbekannt/abgelehnt/Sperre rot, „Finger aus“ bernstein |
| Schrift | Die von Home Assistant, keine eigene Webschrift |

## Diagnose

Die Diagnose-Datei (Einstellungen → Geräte & Dienste → Portier → ⋮ → Diagnose herunterladen) reicht für eine Fehlersuche ohne weitere Angaben:

| Inhalt | Umfang |
|---|---|
| Portier | Zuordnung am ESP, Schloss, Kontakte, letzte 100 Ereignisse, Einstellungen |
| Entitäten | eigene und gewählte mit Zustand, Attributen und Gerät; fehlende mit ähnlichen Namen |
| Verlauf | 48 Stunden, Zahlen als Viertelstunden-Mittel, höchstens 80 Entitäten |
| Statistik | Tageswerte der letzten 14 Tage |
| Automationen, Skripte | die eine dieser Entitäten benutzen, mit Konfiguration |
| Protokoll | Warnungen und Fehler seit dem Start von Home Assistant, höchstens 30 |

Geschwärzt sind IP- und MAC-Adressen, Zugangsdaten, E-Mail-Adressen und Standort; Namen aus Portier und Home Assistant sind durch „Person 1“ und „Benutzer 1“ ersetzt. Vor dem Veröffentlichen, etwa in einem Issue, trotzdem durchsehen: Der Verlauf zeigt, wann jemand zu Hause war.

## Stand

Version 0.7.0.
