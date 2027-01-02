# Änderungen

## 0.15.3 – 02.01.2027

- Auto-Unlock: Unter Sicherheit stellst du mit „Nach der Heimkehr bereit“ ein, wie lange nach der Rückkehr in die Zuhause-Zone die Tür noch aufgehen darf, 2 bis 30 Minuten. Bisher waren es fest 10, das bleibt der Standard.

Prüfung auf Sicherheit und Fehler:

- Der Alarm kommt jetzt auch, wenn die Kamera abstürzt, der Speicher voll ist oder der Eintrag im Protokoll gerade gelöscht wird. Bisher konnte dann die Mitteilung ausbleiben.
- Mitteilungen gehen an alle Handys gleichzeitig. Ein Handy, das nicht antwortet, hält die anderen nicht mehr auf.
- Finger löschen wird geprüft: Bestätigt der Sensor das nicht, bleibt der Finger in der Liste und Portier sagt es. Bisher konnte ein gelöschter Finger unbemerkt weiter öffnen.
- Dauert das Anlernen zu lange, bricht Portier es auch am Sensor ab.
- Ist der Tür-ESP beim Scharfschalten nicht erreichbar, steht das in der Mitteilung und im Panel. Dann schaltet kein Finger die Anlage unscharf.
- Wer den Summer mehrmals kurz hintereinander drückt, löst bei scharfer Anlage keinen Alarm mehr aus.
- Fällt bei scharfer Anlage ein Melder, der Türkontakt oder der Tür-ESP länger als 5 Minuten aus, kommt eine Mitteilung.
- Ging die Haustür auf, während der Türkontakt kurz nicht erreichbar war, bewertet Portier das jetzt wie jedes andere Öffnen. Bisher blieb der Alarm dann aus.
- „Automatisch scharf“: Ein Aussetzer der Ortung schaltet nicht noch einmal scharf, wenn etwa eine Putzhilfe im Haus ist.
- Die Bilder von vor dem Öffnen enden zuverlässig, sobald jemand zu Hause ist. Bisher fragte Portier die Kamera manchmal weiter ab.
- In der Nacht der Zeitumstellung stimmen alle Fristen.
- Ob die Anlage scharf ist, steht jetzt spätestens nach 2 Sekunden auf der Festplatte und übersteht auch einen Stromausfall.
- Ein gewähltes Handy, das beim Speichern gerade fehlt, bleibt gewählt.
- ESPHome-Datei: Zweimal „Leise öffnen“ kurz hintereinander verkürzt nicht mehr das nächste Öffnen. Flashen eilt nicht.

## 0.15.2 – 01.01.2027

- Der ESP horcht beim Verbinden jetzt ohne Pause nach dem Nuki statt nur die halbe Zeit. Das soll die Wartezeit nach dem Finger weiter verkürzen.
- Der Ring zeigt, was gerade passiert: ruhig blau heißt „Finger erkannt, er darf weg“, blinkend blau heißt „das Nuki arbeitet“.
- „Nuki Ablauf“ zeigt die Dauer jedes Schritts. Neu am ESP sind „Nuki Meldungen“ und „Nuki Energiesparmodus“.
- Alles steckt in der ESPHome-Datei, dafür den ESP neu flashen.

## 0.15.1 – 01.01.2027

- Das Nuki reagiert nach dem Finger schneller. Bisher wartete der ESP auf das Ende des lila Blinkens, bevor er den Befehl schickte. Außerdem verbindet er sich jetzt schon mit dem Schloss, während der Sensor den Finger noch vergleicht.
- Neu am ESP: „Nuki Ablauf“ zeigt, wie lange Verbindung und Bewegung beim letzten Finger gedauert haben.
- Beides steckt in der ESPHome-Datei, dafür den ESP neu flashen.

## 0.15.0 – 01.01.2027

- Neu: Auto-Unlock. Portier macht auf, wenn jemand heimkommt und sein iPhone oder seine Apple Watch an der Tür ist. Ab Werk ist es aus, einschalten unter Sicherheit.
- Nach dem Einschalten läuft zuerst der Testmodus: Es kommt nur die Nachricht „Jetzt würde ich aufmachen“, die Tür bleibt zu.
- iPhone und Apple Watch koppelst du einmal unter Personen bei der jeweiligen Person.
- Geöffnet wird nur nach echter Abwesenheit, einmal je Heimkehr, und nicht mehr, wenn die Tür schon anders geöffnet wurde, etwa mit dem Finger. Ein Handy im Flur öffnet nicht.
- Unter Sicherheit stehen die aktuelle Signalstärke und die letzten Ergebnisse, auch warum nicht geöffnet wurde.
- Dafür ist die neue ESPHome-Datei nötig. Ohne sie bleibt alles wie bisher.
- Behoben: „Nuki Signal“ blieb nach einem Neustart des ESP auf 0 dBm. Der Wert kommt jetzt jede Minute neu und ist unbekannt, wenn der ESP das Nuki 5 Minuten lang nicht hört.
- Behoben: In der Diagnose-Datei standen bei der Anwesenheit die Namen der Bewohner.

## 0.14.0 – 01.01.2027

- Neu: Jeder Finger kann etwas anderes auslösen: den Türsummer oder das Nuki (aufschließen und Tür öffnen, nur aufschließen, abschließen). Einstellen unter Personen → Person → Finger, direkt nach dem Anlernen oder beim Zuordnen. Gespeichert ist es am Tür-ESP und gilt auch ohne Home Assistant.
- Neu: Der Tür-ESP spricht über Bluetooth selbst mit dem Nuki und ersetzt die Nuki Bridge. Koppeln, entkoppeln und das Schloss in Portier übernehmen unter Sicherheit → „Nuki am Tür-ESP“.
- Dafür ist die neue ESPHome-Datei nötig (ESPHome ab 2026.12.2). Ohne sie bleibt alles wie bisher.
- Im Protokoll steht, wer mit welchem Finger das Nuki geöffnet oder abgeschlossen hat, und wenn das Nuki nicht reagiert hat.
- Neu unter Sicherheit und in der Diagnose-Datei: Arbeitsspeicher des ESP (frei, Tiefststand, größter Block) und Grund des letzten Neustarts, in der Diagnose mit Verlauf.
- Die ESPHome-Datei ist kürzer und nutzt ESP-IDF statt Arduino, das spart Speicher.

## 0.13.0 – 30.12.2026

- Neu unter Personen: „Finger anlernen“. Du wählst eine Person oder legst eine neue an, tippst auf den Finger und startest das Anlernen. Der Weg über die Seite einer Person bleibt.
- Schon angelernte Finger sind golden und lassen sich nicht aus Versehen ein zweites Mal anlernen.
- Wer das Anlernen von dort aus abbricht, kommt zurück zur Auswahl, Person und Finger bleiben gewählt.
- Neu: Testbetrieb für die Alarmanlage, unter Sicherheit. Du schaltest scharf und löst aus wie im Ernstfall, es kommen aber nur Mitteilungen, die mit „Test:“ beginnen. Lampen und Lautsprecher bleiben aus.
- Neu: Ein Banner oben auf jeder Seite zeigt, wenn die Alarmanlage scharf ist: golden im echten Betrieb, rot bei einem Alarm, mit gestricheltem Rahmen im Testbetrieb. Einträge im Protokoll aus dem Testbetrieb sind als Test gekennzeichnet.
- Der Alarm an der Haustür bei verriegeltem Schloss oder leerem Haus bleibt im Testbetrieb echt.

## 0.11.0 – 27.12.2026

- Protokoll und Klingel laden nur noch die letzten 3 Tage mit Einträgen und ihre Fotos. „Ältere Einträge laden“ am Ende der Liste holt jeweils 7 weitere Tage.
- Tage ohne Einträge zählen nicht mit: Unter Klingel stehen immer die letzten 3 Tage, an denen es geklingelt hat, auch wenn das Wochen her ist. Dasselbe gilt für jeden Filter im Protokoll.
- So kommst du jetzt an alle gespeicherten Einträge (höchstens 1000). Bisher war nach den neuesten 120 Schluss.

## 0.10.0 – 26.12.2026

- Neu: Alarmanlage. Unter Sicherheit einschalten, dann „Einrichten und testen“. Ab Werk ist sie aus.
- Scharf schaltest du sie selbst, oben im Protokoll oder mit der neuen Entität „Alarmanlage“ auf einem Dashboard. Auf Wunsch geht das auch von selbst, wenn niemand mehr zu Hause ist (ab Werk aus). Die Zeit zum Hinausgehen ist einstellbar.
- Unscharf wird sie mit Finger, Türsummer, Schloss oder im Panel. Eine PIN mit 4 bis 8 Ziffern ist möglich.
- Die Bewegungsmelder im Haus wählst du selbst aus. Die erste Bewegung wird nur gemeldet, eine weitere innerhalb von 10 Minuten löst den Alarm aus. Die Haustür ohne Finger oder Schloss löst ihn sofort nach der Wartezeit aus.
- Fährt ein Saugroboter, pausieren die Melder, bei denen du das eingestellt hast.
- Beim Alarm blinken die Lampen, farbige in Rot, und leuchten danach wieder wie vorher. Auf Wunsch spielen gewählte Lautsprecher eine Sirene. Licht und Ton lassen sich getrennt für 10 Sekunden testen.

## 0.9.0 – 26.12.2026

- Neuer Alarm: Geht die Haustür ohne Zugang auf und ist niemand zu Hause, kommt dieselbe laute Mitteilung wie bei verriegeltem Schloss, auch wenn die Tür nur zugezogen war. Portier nutzt dafür die Personen aus Home Assistant, denen ein Handy zugeordnet ist.
- Kein Alarm, wenn in den 30 Minuten davor jemand mit Finger, Summer oder Schloss hereinkam, oder wenn der Ort eines Bewohners unbekannt ist.
- Neu bei jedem Alarm, während niemand zu Hause ist: bis zu zwei Bilder von etwa 10 und 5 Sekunden vor dem Öffnen. Portier merkt sie sich nur im Arbeitsspeicher und speichert sie erst bei einem Alarm.
- Beides ist ab Werk an und lässt sich unter Sicherheit ausschalten. Dort steht auch, wen Portier gerade als zu Hause oder weg erkennt.

## 0.8.2 – 25.12.2026

- Behoben: Nach einem Update blieb Portier manchmal ganz weiß, weil die App noch Teile der vorigen Version im Zwischenspeicher hatte. Jede Version lädt jetzt alle ihre Dateien neu.

## 0.8.1 – 25.12.2026

- Klingelmeldung mit Vorschaubild: Ist die Kamera an der Haustür zu langsam, zeigt sie das Foto der Kamera zum Sprechen. Fehlt auch das, ergänzt Portier das Bild kurz danach ohne Ton in derselben Mitteilung.
- Neuer Knopf „Live ansehen und sprechen“, wenn du die Klingelmeldung gedrückt hältst.
- Ein Tipp auf die Klingelmeldung öffnet das Live-Bild sofort, auch wenn Portier schon offen war und die App erst wieder verbindet.
- Öffnest du Portier bis 2 Minuten nach dem Klingeln, erscheint das Live-Bild von selbst.

## 0.8.0 – 23.12.2026

- Neu: Live-Bild der Haustür mit Gegensprechen. Ein Tipp auf die Klingelmeldung öffnet es direkt, sonst unter Klingel → „Live ansehen“. Darunter: Ton, Sprechen und Tür öffnen.
- Neu bei „Neu konfigurieren“: „Kamera zum Sprechen“. Hat die Kamera an der Haustür kein Gegensprechen, läuft das Gespräch über eine zweite, etwa eine Reolink. Portier zeigt dann beide Bilder.
- Zum Sprechen nötig: Home Assistant ab 2026.11 und „Two-way audio“ unter Einstellungen → System → Labs, bei Reolink das Protokoll RTSP. Fehlt etwas, steht der Grund auf der Seite.
- Neu unter Sicherheit → Benachrichtigungen: „Laut, auch wenn stumm“ für das Klingeln. Ab Werk aus.
- Die Klingelmeldung kommt schneller: Sie wartet höchstens 2 Sekunden auf das erste Foto. Ist die Kamera langsamer, stehen die Fotos trotzdem im Protokoll.

## 0.7.0 – 22.12.2026

- Neu unter Sicherheit: „Öffnen dürfen“. Administratoren wählen, welche Benutzer von Home Assistant die Tür über Portier öffnen und entriegeln dürfen. Ohne Auswahl dürfen es weiter alle. Wer nicht darf, bekommt beim Klingeln auch keinen Knopf „Tür öffnen“. Dashboards und Schalter außerhalb von Portier sind davon nicht betroffen.
- Neu unter Sicherheit: „Auf das Schloss warten“, 5 bis 120 Sekunden (bisher fest 10). Meldet das Schloss das Entriegeln spät, gibt es mit einer längeren Wartezeit keinen Fehlalarm mehr. Ein echter Alarm kommt dann entsprechend später.
- Ist für den Alarm „Tür ohne Zugang geöffnet“ kein Handy gewählt oder keines davon mehr da, warnt Portier im Panel und unter Einstellungen → Reparaturen.

## 0.6.2 – 22.12.2026

- Die Diagnose-Datei reicht jetzt für eine Fehlersuche ohne Rückfragen: mit allen Entitäten von ESP, Schloss, Tür- und Briefkastenkontakt. Namen sind darin durch „Person 1“ und „Benutzer 1“ ersetzt.
- Dazu gehören jetzt: alle eigenen und gewählten Entitäten mit Werten, der Verlauf der letzten 48 Stunden, Tageswerte der letzten 14 Tage, Automationen, die diese Entitäten benutzen, und Warnungen und Fehler aus dem Protokoll von Home Assistant.
- Gewählte Entitäten, die es nicht mehr gibt, stehen mit ähnlich heißenden Vorschlägen darin.
- Die Datei lässt sich auch herunterladen, wenn die Einrichtung gerade scheitert. Adressen, Zugangsdaten und Standort sind geschwärzt.

## 0.6.1 – 22.12.2026

- Behoben: Fotos von Ereignissen, die nach 1000 Einträgen aus dem Protokoll fallen, werden jetzt gelöscht. Bisher blieben sie unsichtbar auf der Platte liegen.

## 0.6.0 – 20.12.2026

- Haltedauer des Türsummers einstellbar: neue ESPHome-Zahl „Summer Dauer“ (0,2–5 s), im Panel unter Sicherheit → Summer hält. Gilt für Finger, Panel und Benachrichtigung. Dafür die ESPHome-Konfiguration aus dem Repo neu flashen.
- „Leise öffnen“: Unter dem Knopf „Halten“ wählbar. Dann zieht der Summer nur kurz (ab Werk 0,5 s, unter Sicherheit einstellbar). Braucht die neue ESPHome-Aktion „oeffnen“.

## 0.5.0 – 20.12.2026

- Behoben: Im Protokoll stand manchmal der Finger, der davor aufgelegt wurde, statt des richtigen („Finger 1“ oder ein anderer Finger als der Daumen). Das ESP schickt die Nummer des Fingers manchmal einen Moment nach dem Ereignis. Portier wartet jetzt bis zu 2 Sekunden auf die neue Nummer. Zuordnungen, die nach einem falschen Eintrag gemacht wurden, bitte einmal prüfen.
- Briefkasten: Bei „Neu konfigurieren“ einen Fenster- oder Türkontakt an der Klappe wählen. Geht sie auf, kommt „Post ist da“ mit zwei Fotos der Türkamera ins Protokoll und als Benachrichtigung. Danach 10 Minuten lang keine weitere Meldung, auch wenn die Klappe noch einmal aufgeht. Die Benachrichtigung lässt sich unter Sicherheit mit „Post ist da“ ein- und ausschalten.
- Im Kopf steht, wann heute Post kam; neuer Filter „Post“.

## 0.4.1 – 19.12.2026

- Rückfragen kamen doppelt und neue Personen wurden doppelt angelegt, nachdem man Portier verlassen und wieder geöffnet hatte. Behoben; jeder Knopf wirkt nur noch einmal.
- Neu bei jedem angelernten Finger: „Nur Zuordnung lösen“. Der Finger bleibt im Sensor und öffnet weiter, steht danach unter Personen als „ohne Namen“ und lässt sich jemand anderem zuordnen. „Aus dem Sensor löschen“ löscht ihn wie bisher ganz.
- Wird ein Finger einer Person zugeordnet, zeigt das Protokoll auch die früheren Zugänge mit diesem Finger mit Namen statt „Finger 5“. Schon zugeordnete Finger werden beim Start nachgetragen.

## 0.4.0 – 19.12.2026

- Türkontakt: Bei „Neu konfigurieren“ einen Fenster- oder Türkontakt an der Haustür wählen (ohne Angabe nimmt Portier den Türsensor des Schlosses). Jedes Öffnen steht im Protokoll, mit der Dauer, wie lange die Tür offen war. Neuer Filter „Tür“.
- Portier prüft jedes Öffnen: Gab es in den 3 Minuten davor einen Finger, den Summer, ein Öffnen über Home Assistant oder hat das Schloss entriegelt, ist alles in Ordnung. Ohne Zugang davor steht „wohl von innen“ da. War dabei das Schloss verriegelt, meldet Portier „Tür ohne Zugang geöffnet“, macht ein Foto und schickt eine kritische Mitteilung, auch wenn sonst keine Nachrichten gewählt sind.
- Bei Zugängen und Klingeln steht jetzt, wann die Tür danach wirklich aufging („Tür nach 40 s auf“). Ein Klingeln, nach dem die Tür von innen geöffnet wurde, zählt nicht mehr als verpasst.
- Die Haustür-Karte zeigt „Tür offen“, solange der Kontakt offen meldet.

## 0.3.0 – 19.12.2026

- Türschloss (etwa Nuki) in Portier: Bei der Einrichtung bzw. unter „Neu konfigurieren“ das Schloss wählen. Im Protokoll erscheint eine eigene Karte mit Zustand, Türkontakt und Batterie und den Knöpfen Verriegeln, Entriegeln und Öffnen (Falle ziehen). Entriegeln und Öffnen gehen nur mit Gedrückthalten.
- Jedes Entriegeln, Öffnen, Verriegeln und Blockieren steht im Protokoll, mit dem Namen des Benutzers, wenn es über Home Assistant kam, sonst „Am Schloss“ (Nuki-App, Auto-Unlock, Keypad, Drehknauf). Neuer Filter „Schloss“.
- Foto beim Entriegeln: Standard ist „Wenn jemand da ist“. Portier wartet bis zu 3 Minuten auf den Bewegungsmelder (neu wählbar bei der Einrichtung) oder den Türkontakt des Schlosses, damit Auto-Unlock kein Foto der leeren Einfahrt macht. Umstellbar auf „Sofort“ oder „Nie“ unter Sicherheit.
- Benachrichtigung „Schloss öffnet“ wählbar; beim Verriegeln kommt keine Nachricht.
- Wird nach dem Klingeln mit dem Schloss geöffnet, zählt das Klingeln als geöffnet.

## 0.2.1 – 17.12.2026

- Die schwebende Navigationsleiste am Handy sitzt tiefer, näher am unteren Rand. Der Abstand zum Rand wurde bisher doppelt gerechnet.

## 0.2.0 – 17.12.2026

- Neues Aussehen „Anthrazit & Gold“, wie MOVA Cockpit: warmes Anthrazit, Gold nur für Gewähltes und Wichtiges, hell und dunkel nach dem Design von Home Assistant.
- Kopf im Protokoll mit Bild der Haustür: Der Ring am Fingerabdruck-Leser leuchtet gold, wenn er bereit ist, und rot bei Sperre. Daneben groß die Zugänge von heute und der Tagesverlauf.
- Die Navigation schwebt unten als Leiste; der gewählte Bereich zeigt seinen Namen.
- Das Panel nutzt die Schrift von Home Assistant und lädt keine eigenen Schriften mehr.

## 0.1.0 – 17.12.2026

- Ein Tipp auf die Klingel-Benachrichtigung öffnet Portier in der Klingel-Ansicht mit genau diesem Klingeln (Fotoserie, „Tür öffnen“). Das klappt jetzt auch, wenn Portier in der App schon offen ist.
- Andere Benachrichtigungen (unbekannter Finger, Zugang, Sperre) öffnen den Eintrag im Protokoll.

## 0.1.0b3 – 15.12.2026

- Neues Icon und Logo im Panel: runder Fingerabdruck, auch klein in der Integrationsübersicht klar zu erkennen.

## 0.1.0b2 – 15.12.2026

- Panel in der iPhone-App: Die Navigation unten wird nicht mehr abgeschnitten.

## 0.1.0b1 – 15.12.2026

- Erste Vorabversion zum Ausprobieren an der eigenen Tür.
- Panel „Portier“ mit Protokoll, Fotos, Personen, Anlernen und Sicherheit.
- Einrichtung: Fingerabdruck-ESP und Kamera wählen, die Entitäten findet Portier selbst.
- Gäste mit Ablaufdatum: danach löscht Portier ihre Finger aus dem Sensor.
- Klingel: eigener Verlauf als Fotogalerie, zu jedem Klingeln eine Serie aus drei Fotos.
- Benachrichtigungen ans Handy mit Foto, beim Klingeln mit Knopf „Tür öffnen“.
- Öffnen über App, Dashboard oder Benachrichtigung steht mit Namen im Protokoll.
- ESPHome-Konfiguration für den Nachbau im Ordner `esphome/`.
