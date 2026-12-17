# Änderungen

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
