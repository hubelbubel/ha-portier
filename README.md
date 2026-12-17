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
| Öffnen | Knopf „Gedrückt halten“ (1,2 s) im Panel, damit nichts versehentlich aufgeht |
| Personen | Namen zu den Finger-IDs des Sensors, Hand-Diagramm je Person, Gäste mit Ablaufdatum |
| Anlernen | Finger auf der Hand antippen, auflegen, Fortschritt live im Panel; Portier sucht die freie ID selbst |
| Sicherheit | Fingerabdruck an/aus, Fehlversuche bis zur Sperre, Sperre aufheben, Zustand des Sensors |
| Fotos | Beim Klingeln immer, bei Zugang und unbekanntem Finger wählbar; nur lokal, nach 7–90 Tagen automatisch gelöscht |
| Automationen | Event `event.portier_ereignis` mit Person und Finger, Sensoren „Zuletzt geöffnet von“ und „Zuletzt geöffnet“ |

Die Entscheidung, ob die Tür aufgeht, trifft weiterhin der ESP. Fällt Home Assistant aus, öffnet der Finger trotzdem; Portier trägt dann nur nichts ins Protokoll ein.

## Voraussetzungen

| Was | Version / Hinweis |
|---|---|
| Home Assistant | ab 2026.10 |
| ESPHome auf dem ESP | ab 2026.9 (verschlüsselte Updates), Konfiguration aus `esphome/portier-tuer.yaml` |
| Sensor | Grow R503 (andere Grow-Sensoren mit ESPHome `fingerprint_grow` sollten gehen) |
| Kamera | optional, jede Kamera-Entität in HA (z. B. eine HomeKit-Türklingel) |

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
| Fingerabdruck aktiv | switch | An/aus im Panel |
| Fingerabdruck gesperrt | binary_sensor | Anzeige der Sperre |
| Fingerabdruck-Sperre aufheben | button | Sperre aufheben im Panel |
| Status | binary_sensor | Erreichbarkeit |

Dazu die Aktionen `enroll`, `cancel_enroll` und `delete` unter `api: actions:`.

Werte der Konfiguration:

| Einstellung | Wert |
|---|---|
| Sperre nach | 10 unbekannten Fingern |
| Dauer der Sperre | 5 Minuten |
| Fehlversuche verfallen nach | 10 Minuten ohne neuen Fehlversuch |
| Summer an | 2 Sekunden |

## Installation

1. In HACS → Benutzerdefinierte Repositories → `https://github.com/hubelbubel/ha-portier`, Typ „Integration“. Für Vorabversionen „Beta-Versionen anzeigen“ einschalten.
2. Portier installieren, Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → Portier. Fingerabdruck-ESP wählen und, falls vorhanden, die Kamera.
4. In der Seitenleiste erscheint „Portier“.

**Schon angelernte Finger:** Portier weiß anfangs nicht, wem welche ID gehört. Sobald ein Finger einmal erkannt wird, steht er unter „Personen“ als „Finger 3 – ohne Namen“ und lässt sich dort zuordnen.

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

## Stand

Version 0.2.0b1.
