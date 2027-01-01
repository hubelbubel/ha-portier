# CLAUDE.md

Home-Assistant-Integration (Domain `portier`, per HACS installierbar). Entstanden aus `hubelbubel/ha-integration-vorlage`. Beschreibung für Nutzer: `README.md`.

## Aufbau

- `geraet/`: Verzeichnis (Personen, Finger-IDs, Protokoll) ohne HA-Importe.
- `coordinator.py`: hört auf die ESPHome-Entitäten, legt Ereignisse an, Fotos, Anlernen über den Statustext „Anlernen ID x: Scan n ok“ / „Finger x angelernt“.
- `schloss.py` + `geraet.SchlossVerfolger`: Türschloss (Nuki) als beliebige `lock`-Entität; Türkontakt und Batterie am selben Gerät. Foto beim Entriegeln erst bei Bewegungsmelder/Türkontakt (Auto-Unlock). Demo hat ein nachgebautes Schloss.
- Türkontakt (`door_contact`, sonst der des Schlosses): `Verzeichnis.tuer_geoeffnet` bewertet jedes Öffnen (ok / ohne_zugang / einbruch bei verriegeltem Schloss), `tuer_nachlauf` (5–120 s, Standard 10) für verspätete Meldungen, Alarm als kritische Mitteilung.
- Alarmanlage: Regeln, PIN und gespeicherte Einstellungen in `geraet/anlage.py`, Zustände und Fristen in `alarmanlage.py`, Licht und Ton in `signale.py` (stellt danach alles zurück), Entität in `alarm_control_panel.py` (entsteht erst beim Einschalten). Ton aus `dev/ton.py`. Ab Werk aus; der Türalarm bei leerem Haus oder verriegeltem Schloss ist davon unabhängig. Testbetrieb (`testbetrieb`) nimmt nur Licht, Ton und den kritischen Ton der Mitteilung weg; der Türalarm bei leerem Haus oder verriegeltem Schloss bleibt echt. Die PIN nie in `stand()` oder Diagnose ausgeben.
- `nuki.py`: Nuki per Bluetooth am Tür-ESP. Die Aktion je Finger steht nur am ESP (`finger_aktionen` in der YAML, Text „Finger Aktionen“ wie `3:1 7:3`), Portier liest und setzt sie über die Aktion `finger_aktion`. Nummern = Stelle in `geraet.FINGER_AKTIONEN`. Das Schloss am ESP meldet nie `open` (`SchlossVerfolger.ohne_open`); was ein Finger auslöst, trägt das ESPHome-Event ein, die Meldung des Schlosses dazu wird übersprungen (`QUELLE_FINGER`).
- Auto-Unlock: Entscheidung ohne HA und ohne Uhr in `geraet/autounlock.py` (`Waechter`), Ortung, Signal, Koppeln und Öffnen in `auto_unlock.py`. Bluetooth allein darf nie öffnen (Aufzeichnen, Verlängern), immer zusammen mit „gerade heimgekommen“. Der Testeintrag (`AUTO`) zählt nie als Zugang. Je Person `geraete` (iphone/watch → Platz 1–6 am ESP).
- `esphome/components/portier_handys/`: eigener ESPHome-Baustein (Bluedroid): koppelt als Pulsmesser, behält nur den Schlüssel (IRK), meldet „Platz:dBm“. Die Schlüssel nie an HA senden. Die YAML lädt ihn über das Tag der Version (`@0.15.0`): Ändert sich der Baustein, dort die Version anheben. Zum Übersetzen vor dem Release eine lokale Quelle eintragen.
- `esp.py`: findet die Entitäten am ESP über ihre ESPHome-Namen (`ROLLEN` in `const.py`). Namen in `esphome/portier-tuer.yaml` und `ROLLEN` gehören zusammen.
- `frontend/live.js`: Live-Bild und Gegensprechen (`camera`, `talk_camera`) über das HA-Element `ha-camera-stream` (`toggleMicrophone`, ab 2026.11); ohne HTTPS spricht die App über `hass.auth.external` (`webrtc/stream/start`). Liegt außerhalb der Teile, die `_zeichnen` ersetzt, sonst reißt das Bild ab.
- Listen im Panel: Filter und Tage rechnet `Verzeichnis.auszug` (`portier/ereignisse`, 3 Tage mit Einträgen, je Knopfdruck 7 mehr). `portier/stand` enthält nur heute, gestern und den neuesten Eintrag je Art; ältere einzelne Einträge holt `portier/ereignis`.
- `websocket.py`, `bild.py`, `frontend/`: Panel ohne Build-Schritt; reine Funktionen in `frontend/logik.js` mit Node-Tests.
- `esphome/`: Konfiguration für Nachbauer, nur `!secret`-Verweise, nie echte Zugangsdaten.
- Demo ohne ESP: Gerät `demo` im Config-Flow (Sandkasten).

## Wer und wie

- Der Nutzer arbeitet vom Handy aus. Claude Code läuft in der Cloud und erreicht weder sein Home Assistant noch seine Geräte.
- Rückmeldungen von der echten Anlage kommen als Diagnose-Datei oder Screenshot im Chat. Daraus werden Testdaten.
- Neue Funktionen zum Ausprobieren erst als Beta-Version (`0.2.0b1`), stabile Version nach seiner Rückmeldung.
- Keine Pull Requests: Änderungen direkt auf `main`. Gepusht wird erst nach ausdrücklichem „pushen“.
- Zu jeder Änderung an Oberflächen (Panel, Einrichtung, Entitäten) Screenshots schicken: Handy 390×844, Tablet 820×1180, aus `dev/ha_sandbox.py` (echtes HA) und, falls es ein Panel gibt, aus der Vorschau.

## Sprache und Stil

- Alles deutsch: Texte, README, Kommentare, Docstrings, Testnamen, Commit-Messages. Bezeichner im Code und Zustandsschlüssel der Entitäten englisch oder deutsch ohne Umlaute, immer klein mit Unterstrich.
- README sachlich, Schwellen und Bereiche als Tabellen mit echten Zahlen. Ganz oben der Hinweis „Nutzung auf eigene Gefahr“.

## Regeln für Home Assistant

- Einrichtung nur über die Oberfläche (`config_flow`), mit Prüfung vor dem Anlegen und Neu-Konfigurieren (`reconfigure`). Keine YAML-Konfiguration.
- Gerätelogik in einer eigenen Bibliothek ohne HA-Importe (`geraet/`); für Core müsste sie auf PyPI.
- `DataUpdateCoordinator`, `entry.runtime_data`, `has_entity_name`, Namen über `translation_key`, auch der Gerätename. Unique ID aus einer Seriennummer, wenn das Gerät eine liefert.
- Fehler als `UpdateFailed` bzw. `HomeAssistantError` mit `translation_key`. Zähler mit `TOTAL_INCREASING` behalten ihren Wert bei Ausfall (`RestoreSensor`).
- Selten Gebrauchtes `entity_registry_enabled_default=False`, Technisches `EntityCategory.DIAGNOSTIC`, Einstellungen `EntityCategory.CONFIG`, `PARALLEL_UPDATES` je Plattform.
- Diagnose mit geschwärzten Zugangsdaten. `quality_scale.yaml` ehrlich halten.
- Teilt sich das Gerät eine Verbindung mit anderen (Modbus), die gemeinsame Verbindung von HA nutzen (`homeassistant.components.modbus.async_get_unit`).

## Feste Abläufe

- **Texte** nur in `dev/build_translations.py`, dann `python dev/build_translations.py` und alle JSON committen. Ein Test prüft das.
- **Testbibliotheken:** CI und `dev/setup.sh` installieren die `.lock`-Datei. Änderungen nur in der `.txt`, dann `bash dev/sperren.sh` und beide committen; das setzt auch die Version von hassfest in der CI.
- **Gemeinsamer Test:** Die CI startet alle eigenen Integrationen zusammen (`ha-zuhause/tests_gemeinsam`), vor dem Release. Lokal: `cd ../ha-zuhause && pytest tests_gemeinsam -q -n auto`. Schlüssel, Attribute und Zustände, die andere Integrationen lesen, nicht einfach umbenennen.
- **Diagnose:** `diagnose.py` ist der gemeinsame Teil aller Integrationen (Abschrift aus `ha-integration-vorlage`, dort getestet, gemeinsam ändern), `diagnostics.py` ergänzt die eigenen Teile. Der Nutzer schickt nur diese Datei: Neue Zustände und Quellen dort aufnehmen. Teile als `lambda`, weil sie erst bei geladenem Eintrag gerechnet werden.
- **Icon:** Motiv in `dev/brand.py`, dann `python dev/brand.py` und `brand/` committen.
- **Version** in `const.py`, `manifest.json` und README „Stand“, dazu „## x.y.z – TT.MM.JJJJ“ in `CHANGELOG.md` mit Punkten für Nutzer (deutsch, ohne Interna). Die CI legt daraus das Release an.
- **Sandkasten:** `dev/sandbox.json` beschreibt Simulator (falls nötig), Eingaben im Config-Flow und die Seiten für Screenshots.

## Prüfen (vor jedem Commit)

```bash
pytest tests -q && node --test tests/*.mjs
ruff check custom_components tests dev && ruff format --check custom_components && mypy
python dev/ha_sandbox.py /tmp/ha-shots
```

Grüne Tests heißen nicht „funktioniert an der Anlage“. Sag dem Nutzer, was er an der echten Anlage prüfen soll.
