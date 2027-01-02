# Portier

Zutrittskontrolle für die Haustür in Home Assistant: Wer hat wann aufgesperrt, wer wollte rein und wurde nicht erkannt, wer hat geklingelt – mit Foto der Türkamera. Personen und Finger verwaltest du in einem eigenen Panel, Finger lernst du direkt dort an.

Portier arbeitet mit einem selbstgebauten Fingerabdruck-Öffner: ESP32 mit Grow-R503-Sensor unter ESPHome. Die passende ESPHome-Konfiguration liegt in [`esphome/`](esphome/).

> [!WARNING]
> **Nutzung auf eigene Gefahr.** Privates, inoffizielles Projekt. Für Probleme, Fehlfunktionen oder Schäden an Geräten, Anlagen, Gebäuden oder anderen Dingen, die durch die Nutzung entstehen, wird keine Haftung und keine Verantwortung übernommen. Es gilt die MIT-Lizenz ohne jede Gewährleistung (siehe `LICENSE`). Ein selbstgebauter Türöffner ersetzt kein geprüftes Schließsystem.

## Was Portier kann

| Bereich | Was du bekommst |
|---|---|
| Protokoll | Zeitleiste aller Zugänge, unbekannten Finger, Sperren und Klingeln, mit Foto; unbekannte Versuche kurz hintereinander werden zusammengefasst. Zuerst die letzten 3 Tage mit Einträgen, „Ältere Einträge laden“ holt je 7 weitere |
| Live-Bild | Eine oder zwei Türkameras live auf einer Seite, mit Gegensprechen, Ton und Öffnen; ein Tipp auf die Klingelmeldung führt direkt dorthin, siehe [Live-Bild und Gegensprechen](#live-bild-und-gegensprechen) |
| Klingel | Eigener Verlauf als Fotogalerie; zu jedem Klingeln eine Serie aus 3 Fotos (sofort, nach 2 s und 5 s) und ob danach geöffnet wurde. Zuerst die letzten 3 Tage, an denen es geklingelt hat, ältere auf Knopfdruck |
| Benachrichtigungen | An die Home-Assistant-App, mit Foto; beim Klingeln mit Knopf „Tür öffnen“ (iPhone: nur nach Face ID, 10 Minuten gültig) |
| Öffnen über HA | Wird die Tür über App, Dashboard, Panel oder Benachrichtigung geöffnet, steht es mit dem Namen des HA-Benutzers im Protokoll |
| Wer öffnen darf | Alle HA-Benutzer (Standard) oder nur ausgewählte, siehe [Öffnen dürfen](#öffnen-dürfen) |
| Öffnen | Knopf „Gedrückt halten“ (1,2 s) im Panel, damit nichts versehentlich aufgeht |
| Personen | Namen zu den Finger-IDs des Sensors, Hand-Diagramm je Person, Gäste mit Ablaufdatum |
| Anlernen | Unter Personen „Finger anlernen“: Person wählen oder neu anlegen, Finger auf der Hand antippen, auflegen, Fortschritt live im Panel; Portier sucht die freie ID selbst |
| Sicherheit | Fingerabdruck an/aus, Fehlversuche bis zur Sperre, Sperre aufheben, Zustand des Sensors |
| Fotos | Beim Klingeln immer, bei Zugang und unbekanntem Finger wählbar; nur lokal, nach 7–90 Tagen automatisch gelöscht |
| Türkontakt | Optional: jedes Öffnen der Tür im Protokoll mit Dauer, geprüft gegen Finger, Summer und Schloss; Alarm, wenn die Tür bei verriegeltem Schloss ohne Zugang aufgeht |
| Alarmanlage | Optional: Bewegungsmelder im Haus und Haustür, Entität mit PIN fürs Dashboard, blinkende Lampen, Sirene auf Lautsprechern, siehe [Alarmanlage](#alarmanlage) |
| Briefkasten | Optional: Kontakt an der Klappe, „Post ist da“ mit Foto und Benachrichtigung, 10 Minuten Sperrzeit |
| Aktion je Finger | Optional mit Nuki: Jeder Finger schaltet den Türsummer oder bedient das Nuki, auch ohne Home Assistant, siehe [Nuki am Tür-ESP](#nuki-am-tür-esp) |
| Auto-Unlock | Optional: macht auf, wenn jemand heimkommt und sein iPhone oder seine Apple Watch an der Tür ist, mit Testmodus, siehe [Auto-Unlock](#auto-unlock) |
| Türschloss | Optional, etwa ein Nuki: Zustand, Türkontakt, Batterie; Verriegeln, Entriegeln und Falle ziehen im Panel; jede Änderung im Protokoll |
| Automationen | Event `event.portier_ereignis` mit Person und Finger (beim Schloss `aktion`, `quelle`, `wer`), Sensoren „Zuletzt geöffnet von“ und „Zuletzt geöffnet“ |

Die Entscheidung, ob die Tür aufgeht, trifft weiterhin der ESP. Fällt Home Assistant aus, öffnet der Finger trotzdem; Portier trägt dann nur nichts ins Protokoll ein.

## Voraussetzungen

| Was | Version / Hinweis |
|---|---|
| Home Assistant | ab 2026.10 |
| ESPHome auf dem ESP | ab 2026.12.2, Konfiguration aus `esphome/portier-tuer.yaml` |
| Sensor | Grow R503 (andere Grow-Sensoren mit ESPHome `fingerprint_grow` sollten gehen) |
| Kamera | optional, jede Kamera-Entität in HA (z. B. eine HomeKit-Türklingel) |
| Kamera zum Sprechen | optional, eine zweite Kamera mit Lautsprecher und Mikrofon (z. B. Reolink); Gegensprechen braucht Home Assistant ab 2026.11 |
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
| Nuki | lock | Türschloss am ESP |
| Nuki koppeln, Nuki entkoppeln | switch, button | Kopplung im Panel |
| Nuki gekoppelt, Nuki verbunden | binary_sensor | Stand der Kopplung |
| Nuki Batterie | sensor | Anzeige |
| Nuki Signal | sensor | Empfang des Nuki, jede Minute; unbekannt nach 5 Minuten ohne Signal |
| Finger Aktionen | text_sensor | was jeder Finger auslöst, gemeldet vom ESP |
| Handy Signal, Handys gekoppelt, Handy Kopplung | text_sensor | Auto-Unlock |
| Speicher frei, Speicher Tiefststand, Speicher größter Block | sensor | Arbeitsspeicher des ESP |
| Neustartgrund, Uptime | text_sensor, sensor | Diagnose |

Dazu die Aktionen `enroll`, `cancel_enroll` und `delete` unter `api: actions:`, für „Leise öffnen“ auch `oeffnen` (Variable `dauer_ms`), für die Aktion je Finger `finger_aktion` (Variablen `finger_id`, `aktion`), für Auto-Unlock `handy_koppeln` und `handy_loeschen` (Variable `platz`).

Werte der Konfiguration:

| Einstellung | Wert |
|---|---|
| Sperre nach | 10 unbekannten Fingern |
| Dauer der Sperre | 5 Minuten |
| Fehlversuche verfallen nach | 10 Minuten ohne neuen Fehlversuch |
| Summer an | 2 Sekunden ab Werk, in HA 0,2–5 s („Summer Dauer“, bleibt über Neustarts) |
| Leise öffnen | 0,5 Sekunden ab Werk, im Panel 0,2–1,5 s; der ESP lässt 0,1–5 s zu |

**Leise öffnen:** Im Panel unter dem Knopf „Halten“ „Leise öffnen“ antippen; das Panel merkt sich die Wahl auf diesem Gerät. Dann zieht der Summer nur kurz. Ob die Tür bei so kurzer Zeit aufgeht, hängt vom Türöffner ab, deshalb erst ausprobieren. Finger, Benachrichtigung und Dashboard öffnen immer mit der normalen Dauer.

## Nuki am Tür-ESP

Der Tür-ESP kann ein Nuki Smart Lock über Bluetooth selbst bedienen ([ESPHome_nuki_lock](https://github.com/uriyacovy/ESPHome_nuki_lock), auf einen Stand festgelegt). Er koppelt sich als Bridge und ersetzt die Nuki Bridge; die App am Handy funktioniert an der Tür weiter.

Ob es mit deinem Schloss und deinem ESP zuverlässig läuft, musst du ausprobieren: Gebaut und übersetzt ist es für ein Nuki 3.0 und einen ESP32 ohne PSRAM, an einer echten Tür ist es noch nicht bestätigt.

| Auswahl bei einem Finger | Nummer am ESP | Im Protokoll |
|---|---|---|
| Türsummer (ab Werk) | 0 | Zugang |
| Nuki: aufschließen und Tür öffnen (Falle ziehen) | 1 | Zugang, „Nuki öffnet die Tür“ |
| Nuki: nur aufschließen | 2 | Zugang, „Nuki schließt auf“ |
| Nuki: abschließen | 3 | „Nuki schließt ab“, zählt nicht als Zugang |

Die Wahl steht am ESP und übersteht Neustarts und Updates. Portier zeigt nur, was der ESP meldet, und gibt einen Fehler aus, wenn er eine Änderung nicht innerhalb von 5 s bestätigt. Wird ein Finger gelöscht oder neu angelernt, gilt für diese Nummer wieder der Türsummer.

Beim Löschen prüft Portier über „Door Fingerprint Count“, dass der Sensor danach einen Finger weniger hat. Bleibt das 5 s aus, bleibt der Finger in der Liste und es kommt eine Fehlermeldung, denn er öffnet womöglich noch. Abgelaufene Gäste versucht Portier stündlich erneut zu löschen.

| Ring am Sensor | Bedeutung |
|---|---|
| blau, zweimal | erledigt |
| blau, ruhig | Finger erkannt, er darf weg. Der ESP verbindet sich mit dem Nuki |
| blau, dauerhaft blinkend | verbunden, das Nuki arbeitet |
| rot | unbekannt, gesperrt oder das Nuki hat nicht reagiert |

Am ESP steht, wo die Zeit bleibt:

| Anzeige | Bedeutung |
|---|---|
| Nuki Ablauf | Dauer beim letzten Finger: Scan, dann ab erkanntem Finger Funkstrecke, Verbindung, fertig. „Fertig“ meldet das Schloss erst, wenn es die Falle wieder losgelassen hat, die Tür geht früher auf |
| Nuki Meldungen | wie oft das Schloss in der letzten Minute zu hören war. Je seltener, desto länger dauert das Verbinden |
| Nuki Energiesparmodus | Einstellung des Schlosses, zu ändern in der Nuki-App. Sparsamer heißt langsamer |

**Koppeln** (unter Sicherheit → „Nuki am Tür-ESP“, nur Administratoren):

1. Nuki Bridge abstecken.
2. In der Nuki-App beim Schloss unter Einstellungen → Funktionen & Konfiguration → Taste und LED das Koppeln über Bluetooth erlauben.
3. In Portier „Nuki koppeln“ tippen. Der ESP sucht 5 Minuten.
4. Am Schloss die Taste etwa 5 Sekunden halten, bis der Ring dauerhaft leuchtet.
5. „Dieses Schloss in Portier verwenden“ tippen, falls Portier noch ein anderes Schloss nutzt.

Beim Entkoppeln vergisst nur der ESP das Schloss. Der Eintrag „haustuer_portier“ in der Nuki-App muss dort gelöscht werden.

| Ohne Nuki Bridge | |
|---|---|
| Fernzugriff der Nuki-App | geht nicht mehr, dafür Portier und Home Assistant |
| Wer am Schloss geöffnet hat (App, Auto-Unlock, Taste) | meldet der ESP nicht, im Protokoll steht „Am Schloss“ |
| Nuki Web und Dienste, die darüber laufen | ohne Verbindung |

**Arbeitsspeicher:** Bluetooth, WLAN und Verschlüsselung teilen sich auf einem ESP32 ohne PSRAM wenig Speicher. Unter Sicherheit stehen freier Speicher, Tiefststand seit dem Neustart, größter freier Block und der Grund des letzten Neustarts. Unter 20 KB Tiefststand warnt das Panel; der Wert ist eine vorsichtige Annahme, nicht gemessen.

**Flash:** Die übersetzte Firmware ist mit ESPHome 2026.12.3 rund 1,29 MB groß (mit Auto-Unlock), für Updates über WLAN stehen auf einem ESP32 mit 4 MB 1,83 MB bereit.

## Live-Bild und Gegensprechen

Die Seite öffnet sich beim Tipp auf die Klingelmeldung oder unter Klingel → „Live ansehen“. Sie zeigt zuerst die Kamera an der Haustür, darunter die Kamera zum Sprechen. Ist nur eine gewählt, zeigt und spricht Portier über diese.

| Knopf | Wirkung |
|---|---|
| Ton | Ton der Sprechkamera an oder aus. Beim Öffnen immer aus |
| Sprechen | Mikrofon an oder aus, schaltet den Ton mit ein. Beim ersten Tippen verbindet sich die Sprechkamera kurz neu |
| Halten | öffnet die Tür wie im Protokoll |

| Voraussetzung zum Sprechen | Wo |
|---|---|
| Home Assistant ab 2026.11 | – |
| „Two-way audio“ eingeschaltet | Einstellungen → System → Labs |
| Kamera meldet Gegensprechen an Home Assistant | bei Reolink in den Optionen der Integration das Protokoll RTSP wählen |
| HTTPS oder die Home-Assistant-App | iPhone ab 2026.10.3, Android ab 2026.12.1 |

Fehlt etwas davon, nennt die Seite den Grund und der Knopf bleibt gesperrt; das Live-Bild geht trotzdem. Unterwegs läuft das Bild über WebRTC: Kommt keine direkte Verbindung zustande, braucht es einen TURN-Server, etwa den von Home Assistant Cloud.

| Klingelmeldung | Wert |
|---|---|
| Wartet auf das erste Foto | höchstens 2 s |
| Vorschaubild | Kamera an der Haustür; ist sie zu langsam, die Kamera zum Sprechen; fehlt auch das, wird das Bild ohne Ton nachgereicht (nicht bei „Laut, auch wenn stumm“, weil das iPhone kritische Mitteilungen nicht ersetzt) |
| Dringlichkeit auf dem iPhone | zeitkritisch |
| „Laut, auch wenn stumm“ (unter Sicherheit, ab Werk aus) | kritische Mitteilung mit voller Lautstärke (iPhone) bzw. Alarmkanal (Android) |
| Tipp darauf | bis 10 Minuten nach dem Klingeln das Live-Bild, danach die Fotos dieses Klingelns |
| Gedrückt halten | Knöpfe „Live ansehen und sprechen“ und „Tür öffnen“ |
| Portier ohne die Meldung öffnen | bis 2 Minuten nach dem Klingeln ebenfalls das Live-Bild |

## Auto-Unlock

Portier kann die Tür öffnen, wenn jemand heimkommt. Der Tür-ESP erkennt iPhone und Apple Watch über Bluetooth, die Entscheidung trifft Portier in Home Assistant. Ab Werk ist es aus, und nach dem Einschalten läuft zuerst der Testmodus. An einer echten Tür ist es noch nicht bestätigt.

**Koppeln** (einmal je Gerät, unter Personen → Person → Auto-Unlock, nur Administratoren): iPhone und Apple Watch wechseln laufend ihre Bluetooth-Adresse. Beim Koppeln bekommt der ESP den Schlüssel, mit dem er sie wiedererkennt. Dafür zeigt er sich 2 Minuten lang als Pulsmesser „Portier“ in den Bluetooth-Einstellungen. Danach braucht das Gerät keine Verbindung mehr, der Eintrag „Portier“ darf dort wieder weg. Am ESP ist Platz für 6 Geräte. Die Uhr hat einen eigenen Schlüssel und wird getrennt gekoppelt.

Geöffnet wird nur, wenn alles zusammenkommt:

| Bedingung | Wert |
|---|---|
| Home Assistant meldet die Person als heimgekommen | höchstens 10 Minuten her (2–30 einstellbar) |
| Sie war vorher weg | mindestens 5 Minuten (3–60 einstellbar) |
| Der ESP hat ihr Gerät vorher nicht gesehen | mindestens 3 Minuten lang. Ein Handy, das im Flur liegen blieb, öffnet also nicht |
| Das Gerät ist jetzt nah | ab −70 dBm (−50 bis −85 einstellbar) |
| Die Tür ist zu und war es auch | kein Öffnen in den 3 Minuten, bevor das Gerät auftaucht, und danach; beim eigenen Finger 15 Minuten und immer, wenn er nach der Heimkehr kam |
| Noch nicht geöffnet | einmal je Heimkehr; kommen zwei zusammen, genügt einmal |

Ob zuerst die Ortung oder das Bluetooth-Signal da ist, spielt keine Rolle. Ist das Gerät zuerst an der Tür, wartet Portier bis zu 10 Minuten auf die Ortung.

| Einstellung (unter Sicherheit) | Wirkung |
|---|---|
| Testmodus (ab Werk an) | Statt zu öffnen kommt „Test: Jetzt würde ich für … aufmachen“. Der Eintrag im Protokoll zählt nicht als Zugang. Öffnet die Nuki-App die Tür, kommt die Nachricht trotzdem |
| Was tun? | „Öffnen“ zieht die Falle, „Nur aufschließen“ nicht |
| Ab welcher Signalstärke | Darunter steht, wie stark die Geräte gerade zu sehen sind |
| Nach der Heimkehr bereit | So lange nach der Rückkehr in die Zuhause-Zone darf die Tür noch aufgehen, 2 bis 30 Minuten, ab Werk 10. Kürzer ist sicherer. Zu kurz wird es, wenn die Zone groß ist oder man erst parkt und auslädt |
| Letzte Heimkehr | die letzten 5 Ergebnisse, auch warum nicht geöffnet wurde |

Ist der Testmodus aus, Auto-Unlock in der Nuki-App ausschalten, sonst öffnen beide.

| Grenze | |
|---|---|
| Ortung | kommt aus der Person in Home Assistant, also vom iPhone. Kommt jemand nur mit der Uhr heim, während das iPhone zu Hause liegt, bleibt die Tür zu |
| Home Assistant | muss laufen. Finger funktionieren auch ohne |
| Ungenaue Ortung | Meldet Home Assistant jemanden fälschlich als weg und wieder da, während sein Gerät außer Reichweite der Tür im Haus war, kann die Tür aufgehen, wenn es danach in ihre Nähe kommt |
| Missbrauch | Bluetooth-Signale lassen sich aufzeichnen, nachahmen oder verlängern. Deshalb reicht das Signal nie allein. In der eingestellten Zeit (ab Werk 10 Minuten) nach einer echten Heimkehr, bei der die Tür noch nicht geöffnet wurde, schützt aber nur noch das Signal. Auto-Unlock ist bequem, nicht so sicher wie der Finger |
| Alarmanlage | Öffnet Auto-Unlock, wird sie unscharf wie bei jedem Öffnen am Schloss |
| Arbeitsspeicher | Die Suche nach Bluetooth läuft für das Nuki ohnehin dauernd, dazu kommen wenige Hundert Byte. Nach dem Flashen Tiefststand und Neustarts unter Sicherheit beobachten |

Die Schlüssel der Geräte bleiben auf dem ESP, sie stehen weder in Home Assistant noch in der Diagnose-Datei. Nach einem Tausch des ESP neu koppeln.

Wer Auto-Unlock nicht will, kann in der ESPHome-Datei den Block `portier_handys`, die Aktionen `handy_koppeln` und `handy_loeschen` und die zweite Quelle unter `external_components` löschen.

## Türschloss (Nuki)

Portier liest die `lock`-Entität des Schlosses und sucht am selben Gerät den Türkontakt (`binary_sensor`, Geräteklasse „Tür“) und die Batterie. Das Schloss selbst wird weiter von seiner eigenen Integration verbunden; Portier bedient es nur über Home Assistant.

| Zustand des Schlosses | Eintrag im Protokoll | Foto | Nachricht (wenn gewählt) |
|---|---|---|---|
| `unlocked` | Entriegelt | ja, siehe unten | ja |
| `open`, oder `opening` und danach `unlocked` | Tür geöffnet (Falle gezogen) | ja, siehe unten | ja |
| `unlocking` und danach `unlocked`, obwohl schon entriegelt (nur Nuki am Tür-ESP, es meldet `open` nie) | Entriegelt; kam der Befehl zum Öffnen aus Portier, Tür geöffnet | ja, siehe unten | ja |
| `unlocked` direkt nach `open` | – (Rückfall nach dem Falle-Ziehen) | – | – |
| `locked` | Verriegelt | nein | nein |
| `jammed` | Schloss blockiert | nein | ja |

| Wer | Woran Portier es erkennt |
|---|---|
| Benutzer in Home Assistant | Befehl aus Portier (bis 60 s bis zur Rückmeldung des Schlosses) oder Benutzer im Kontext der Änderung (Dashboard, App) |
| Finger am Sensor | Ereignis des Tür-ESP; die Meldung des Schlosses dazu (bis 60 s) wird nicht noch einmal eingetragen |
| Auto-Unlock von Portier | eigener Befehl an das Schloss (bis 60 s bis zur Rückmeldung), mit dem Namen der Person |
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

Geht die Tür auf (Kontakt von `off` nach `on`, auch mit einem Ausfall dazwischen), sucht Portier den neuesten Zugang davor und ordnet das Öffnen ein. Das Foto entsteht sofort, Bewertung, Event und Nachricht erst nach der Wartezeit: So lange darf die Meldung von Finger oder Schloss noch nachkommen.

| Wartezeit („Auf das Schloss warten“, unter Sicherheit) | Wert |
|---|---|
| Standard | 10 s |
| Bereich | 5–120 s |
| Wann erhöhen | das Schloss meldet später, erkennbar an einem Alarm und direkt danach „Entriegelt“ im Protokoll |
| Folge | ein echter Alarm kommt um dieselbe Zeit später |

| Bewertung | Bedingung | Protokoll | Foto | Nachricht |
|---|---|---|---|---|
| In Ordnung | in den 3 Minuten davor Finger, Summer oder Öffnen über HA, oder Schloss entriegelt bzw. Falle gezogen | „Tür geöffnet – nach Zugang von …“ | wenn „Tür geöffnet“ bei den Fotos gewählt | wenn „Tür geöffnet“ gewählt |
| Ohne Zugang | nichts davor, Schloss nicht verriegelt und jemand zu Hause (meist von innen) | „Tür geöffnet – ohne Zugang davor, wohl von innen“ | ja | wenn „Tür geöffnet“ gewählt |
| Alarm | nichts davor und Schloss verriegelt, Alarmanlage scharf oder niemand zu Hause | „Tür ohne Zugang geöffnet“, rot | ja | immer an alle gewählten Handys, als kritische Mitteilung (iPhone) bzw. Alarmkanal (Android) |

Ist kein Handy gewählt oder keines der gewählten mehr in Home Assistant, erreicht der Alarm niemanden. Portier warnt dann unter Sicherheit und in Home Assistant unter Einstellungen → Reparaturen (geprüft beim Start, bei jeder Änderung der Einstellungen und stündlich).

| Alarm bei leerem Haus („Alarm, wenn niemand zu Hause ist“, unter Sicherheit, ab Werk an) | Wert |
|---|---|
| Niemand zu Hause | alle Personen in Home Assistant mit zugeordnetem Handy sind weg; Personen ohne Handy zählen nicht mit |
| Ort eines Bewohners unbekannt | kein Alarm |
| Zugang in den 30 Minuten davor | kein Alarm, es darf jemand drin sein |
| Beim Öffnen weg, nach der Wartezeit zu Hause gemeldet | kein Alarm |
| Fehlalarm möglich | ein Gast ohne geortetes Handy öffnet mehr als 30 Minuten nach dem letzten Zugang von innen |

| Bilder von vor dem Öffnen (unter Sicherheit, ab Werk an) | Wert |
|---|---|
| Wann | nur solange niemand zu Hause und die Tür zu ist |
| Kamera | die Kamera zum Sprechen, sonst die an der Haustür |
| Abstand | 5 s; braucht ein Bild länger als 1 s, das Vierfache dieser Zeit; nach einem Fehler 60 s |
| Speicher | nur Arbeitsspeicher, höchstens 20 s |
| Kamera liefert zweimal dasselbe Bild | zählt nicht, weil seine Zeit nicht stimmt; manche Integrationen geben ein Bild minutenlang aus dem Zwischenspeicher |
| Gespeichert | nur bei einem Alarm: die Bilder, die 10 s und 5 s vor dem Öffnen am nächsten liegen |

Ohne Türschloss gibt es nur den Alarm bei leerem Haus, denn Portier kann dann „von innen“ und „von außen ohne Zugang“ nicht unterscheiden. Ein Schlüssel im Zylinder meldet sich nicht: Wer die verriegelte Tür mit dem Schlüssel öffnet, löst den Alarm aus. Schließt die Tür, steht die Dauer am Eintrag. Event `event.portier_ereignis` mit Typ `tuer` und den Attributen `bewertung` (`ok`, `ohne_zugang`, `einbruch`) und `grund` (`verriegelt`, `scharf`, `leer`) für eigene Automationen.

## Alarmanlage

Ab Werk aus. Unter Sicherheit einschalten, dann „Einrichten und testen“. Damit entsteht die Entität `alarm_control_panel.portier_alarmanlage` für Dashboards und Automationen; ist die Funktion aus, ist sie nicht verfügbar. Der Alarm an der Haustür bei verriegeltem Schloss oder leerem Haus bleibt davon unabhängig bestehen, dann aber ohne Licht und Ton.

Sie ersetzt keine geprüfte Alarmanlage: Fallen Strom, Netz oder Home Assistant aus, überwacht niemand.

| Zustand | In Home Assistant | Bedeutung |
|---|---|---|
| Unscharf | `disarmed` | nichts wird überwacht |
| Wird scharf | `arming` | Zeit zum Hinausgehen, 0–300 s, ab Werk 60 s |
| Scharf | `armed_away` | Melder und Haustür zählen; bleibt über einen Neustart erhalten |
| Haustür offen | `pending` | wartet auf Finger, Schloss oder PIN, so lange wie „Auf das Schloss warten“ |
| Alarm | `triggered` | 30 s bis 10 min, ab Werk 3 min; danach wieder scharf |

| Auslöser | Folge |
|---|---|
| Erste Bewegung | nur Nachricht (iPhone: zeitkritisch) und Eintrag im Protokoll |
| Weitere Bewegung innerhalb von 10 min | Alarm. Derselbe Melder zählt erst nach 10 s wieder |
| Haustür ohne Finger, Summer oder Schloss davor | nach der Wartezeit Alarm |
| Bewegung, während die Haustür geprüft wird | zählt nicht, die Tür entscheidet |

| Schalten | Womit |
|---|---|
| Scharf | Panel, Entität; auf Wunsch von selbst, wenn 5 min lang niemand zu Hause ist (ab Werk aus) |
| Unscharf | Finger, Türsummer, Entriegeln am Schloss, Panel, Entität |
| Unscharf während eines Alarms | nur Finger, Panel und Entität, denn das Schloss lässt sich von innen aufdrehen |
| Unscharf in der Zeit zum Hinausgehen | nur Finger, Panel und Entität, denn beim Gehen öffnet man selbst |

In den 3 Minuten nach einem Zugang oder Entriegeln gilt ein Öffnen der Haustür als in Ordnung, auch wenn die Anlage inzwischen scharf ist.

**Ausfälle:** Ist ein gewählter Melder, der Türkontakt oder der Tür-ESP beim Scharfschalten nicht erreichbar, steht das in einer Mitteilung. Fehlt bei scharfer Anlage etwas länger als 5 min oder steht so lange die Haustür offen, kommt einmal „Alarmanlage überwacht nicht alles“. Meldet sich der Türkontakt nach einem Ausfall offen zurück und war davor zu, zählt das als Öffnen der Tür; ein Zugang während des Ausfalls gilt dann mit.

**PIN:** optional, 4 bis 8 Ziffern, nötig zum Unscharfschalten in Panel und Entität, auf Wunsch auch zum Scharfschalten. Nach 5 falschen Eingaben 60 s Pause. Gespeichert wird nur ein Prüfwert. Ohne PIN kann jeder angemeldete Benutzer schalten. PIN vergessen: mit dem Finger unscharf schalten, dann kann ein Administrator eine neue setzen.

**Saugroboter:** Bei jedem Melder lässt sich „Pause bei Saugroboter“ einstellen (ab Werk an). Er zählt nicht, solange eine `vacuum`-Entität `cleaning` oder `returning` meldet, und 2 min danach. Bei solchen Meldern wartet Portier 5 s mit der Bewertung, weil sie den Roboter oft vor seiner Statusmeldung sehen. In dieser Zeit ist das Haus innen schwächer überwacht, die Haustür nicht.

**Testbetrieb:** unter Sicherheit einschalten (ab Werk aus, nur bei unscharfer Anlage umschaltbar). Bleibt an, bis du ihn ausschaltest.

| Banner oben auf den vier Seiten von Portier | Wann |
|---|---|
| Golden, „Alarmanlage scharf“ | scharf, in der Zeit zum Hinausgehen und solange die Haustür geprüft wird |
| Rot, „Alarm ausgelöst“ | während eines Alarms |
| Gestrichelter Rahmen, „Testbetrieb“ | solange der Testbetrieb an ist, auch unscharf |
| Keins | unscharf ohne Testbetrieb |

| Im Testbetrieb | Verhalten |
|---|---|
| Scharf, unscharf, Melder, Fristen, PIN | wie im Ernstfall |
| Licht und Ton | bleiben aus; die beiden Testknöpfe gehen weiter |
| Mitteilungen | beginnen mit „Test:“, zeitkritisch statt als kritische Mitteilung |
| Haustür bei verriegeltem Schloss oder leerem Haus | echter Alarm, unabhängig von der Alarmanlage |
| Entität | zeigt dieselben Zustände (auch `triggered`), dazu das Attribut `testbetrieb` für eigene Automationen |

| Licht | Wert |
|---|---|
| Lampen | alle in Home Assistant außer Gruppen, technischen Lampen (etwa Anzeige-LEDs) und abgewählten |
| Takt | 2 s an, 2 s aus; farbige Lampen rot, dimmbare mit voller Helligkeit |
| Danach | wie vorher. Lampen, die aus waren, gehen zuerst kurz normal an, damit Portier ihre gemerkte Farbe zurückgeben kann |

| Ton | Wert |
|---|---|
| Lautsprecher | die gewählten (ab Werk keiner); sie müssen eine MP3 von Home Assistant abspielen können, bei Amazon Echo geht das meist nicht |
| Adresse | die interne aus Einstellungen → System → Netzwerk |
| Lautstärke | 10–100 %, ab Werk 60 %; danach wie vorher |
| Musik, die gerade lief | läuft nicht von selbst weiter |

Event `event.portier_ereignis` mit Typ `anlage`, `aktion` (`scharf`, `unscharf`, `bewegung`, `alarm`, `ausfall`), `ort` (Name des Melders oder was fehlt) und `testbetrieb`.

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
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → Portier. Fingerabdruck-ESP wählen und, falls vorhanden, Kamera, Kamera zum Sprechen, Türschloss, Bewegungsmelder und Türkontakt.
4. In der Seitenleiste erscheint „Portier“.

**Schon angelernte Finger:** Portier weiß anfangs nicht, wem welche ID gehört. Sobald ein Finger einmal erkannt wird, steht er unter „Personen“ als „Finger 3 – ohne Namen“ und lässt sich dort zuordnen. Frühere Einträge mit dieser ID bekommen den Namen dann rückwirkend.

**Entfernen:** Integration in Geräte & Dienste löschen. Fotos liegen unter `config/portier/` und können danach gelöscht werden. Die Finger im Sensor bleiben erhalten.

## Datenschutz

Gespeichert werden Fotos nur bei einem Ereignis (beim Klingeln drei). Ist niemand zu Hause, hält Portier zusätzlich die letzten 20 Sekunden im Arbeitsspeicher, abschaltbar unter Sicherheit. Die Fotos bleiben in Home Assistant und werden nach der eingestellten Frist gelöscht. Sie landen auch in HA-Backups. Zeigt die Kamera öffentlichen Raum (Gehweg, Straße), gelten die Regeln für Videoüberwachung; im Zweifel Fotos bei Zugängen ausschalten.

Benachrichtigungen enthalten das Foto. Der Knopf „Tür öffnen“ verlangt auf dem iPhone Face ID oder den Code; Android kennt diese Abfrage nicht, dort öffnet der Knopf ohne weitere Bestätigung. Ein Tipp auf die Benachrichtigung öffnet beim Klingeln das Live-Bild, sonst den Eintrag im Protokoll. Live-Bild und Gespräch zeichnet Portier nicht auf.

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
| Portier | Zuordnung am ESP, Nuki und Aktion je Finger, Auto-Unlock mit den letzten 20 Entscheidungen, Arbeitsspeicher und Grund des letzten Neustarts des ESP, Schloss, Kontakte, letzte 100 Ereignisse, Einstellungen |
| Entitäten | eigene und gewählte mit Zustand, Attributen und Gerät; fehlende mit ähnlichen Namen |
| Verlauf | 48 Stunden, Zahlen als Viertelstunden-Mittel, höchstens 80 Entitäten |
| Statistik | Tageswerte der letzten 14 Tage |
| Automationen, Skripte | die eine dieser Entitäten benutzen, mit Konfiguration |
| Protokoll | Warnungen und Fehler seit dem Start von Home Assistant, höchstens 30 |

Geschwärzt sind IP- und MAC-Adressen, Zugangsdaten, E-Mail-Adressen und Standort; Namen aus Portier und Home Assistant sind durch „Person 1“ und „Benutzer 1“ ersetzt. Vor dem Veröffentlichen, etwa in einem Issue, trotzdem durchsehen: Der Verlauf zeigt, wann jemand zu Hause war.

## Stand

Version 0.15.3.
