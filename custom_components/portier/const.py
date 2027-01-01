"""Konstanten der Integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "portier"
VERSION: Final = "0.15.0"

CONF_DEVICE: Final = "device_id"
CONF_CAMERA: Final = "camera"
CONF_TALK: Final = "talk_camera"
CONF_LOCK: Final = "lock"
CONF_MOTION: Final = "motion"
CONF_DOOR: Final = "door_contact"
CONF_MAILBOX: Final = "mailbox"
DEMO: Final = "demo"

PANEL_URL: Final = "portier"
# Mit Version im Pfad: Das Panel lädt seine Teile (logik.js, live.js …) relativ nach. Ohne Version
# mischte der Browser nach einem Update neue mit alten Dateien, und die Seite blieb weiß.
STATIC_URL: Final = f"/portier_static/{VERSION}"
BILD_URL: Final = "/api/portier/bild"

STORE_VERSION: Final = 1
SPEICHERN_VERZOEGERUNG: Final = 2  # Sekunden
AUFRAEUMEN_INTERVALL: Final = timedelta(hours=1)
ANLERN_SCANS: Final = 2
KAPAZITAET_STANDARD: Final = 200
SIGNAL_AKTUALISIERT: Final = "portier_aktualisiert"

# Türschloss (etwa Nuki): Foto erst, wenn sich vor der Tür etwas regt
SCHLOSS_WARTEN: Final = 180  # Sekunden nach dem Entriegeln auf Bewegung oder Türkontakt warten
SCHLOSS_BEWEGUNG_VORHER: Final = 60  # Sekunden: so frische Bewegung zählt als „jemand ist da“
SCHLOSS_SERIE: Final = (0, 2)  # Sekunden nach dem Auslösen, zu denen ein Foto entsteht
# Reparaturhinweis: ein Alarm an der Tür erreicht kein Handy
ISSUE_KEIN_EMPFAENGER: Final = "kein_empfaenger"

# Rollen der ESPHome-Entitäten am Fingerabdruck-ESP: Plattform und mögliche Namen
# (so wie in der ESPHome-Konfiguration benannt). Erforderlich sind `scan` und `letzte_id`.
ROLLEN: Final[dict[str, tuple[str, tuple[str, ...]]]] = {
    "scan": ("event", ("Fingerabdruck",)),
    "letzte_id": ("sensor", ("Door Fingerprint Last Finger ID",)),
    "konfidenz": ("sensor", ("Door Fingerprint Last Confidence",)),
    "anzahl": ("sensor", ("Door Fingerprint Count",)),
    "kapazitaet": ("sensor", ("Door Fingerprint Capacity",)),
    "stufe": ("sensor", ("Door Fingerprint Security Level",)),
    "zustand": ("sensor", ("Door Fingerprint State",)),
    "klingel": ("event", ("Klingel",)),
    "tueroeffner": ("switch", ("Eingangstüre Summer",)),
    "summer_dauer": ("number", ("Summer Dauer",)),
    "aktiv": ("switch", ("Fingerabdruck aktiv",)),
    "gesperrt": ("binary_sensor", ("Fingerabdruck gesperrt",)),
    "sperre_aufheben": ("button", ("Fingerabdruck-Sperre aufheben",)),
    "online": ("binary_sensor", ("Status",)),
    # Nuki über Bluetooth direkt am ESP (ab Portier 0.14.0)
    "nuki": ("lock", ("Nuki",)),
    "nuki_koppeln": ("switch", ("Nuki koppeln",)),
    "nuki_gekoppelt": ("binary_sensor", ("Nuki gekoppelt",)),
    "nuki_verbunden": ("binary_sensor", ("Nuki verbunden",)),
    "nuki_entkoppeln": ("button", ("Nuki entkoppeln",)),
    "nuki_batterie": ("sensor", ("Nuki Batterie",)),
    "nuki_signal": ("sensor", ("Nuki Signal",)),
    "finger_aktionen": ("sensor", ("Finger Aktionen",)),
    # Handys und Uhren für Auto-Unlock (ab Portier 0.15.0)
    "handy_signal": ("sensor", ("Handy Signal",)),
    "handy_gekoppelt": ("sensor", ("Handys gekoppelt",)),
    "handy_kopplung": ("sensor", ("Handy Kopplung",)),
    # Arbeitsspeicher des ESP in Byte und warum er zuletzt neu gestartet ist
    "speicher_frei": ("sensor", ("Speicher frei",)),
    "speicher_tief": ("sensor", ("Speicher Tiefststand",)),
    "speicher_block": ("sensor", ("Speicher größter Block",)),
    "neustartgrund": ("sensor", ("Neustartgrund",)),
    "laufzeit": ("sensor", ("Uptime",)),
}
PFLICHT_ROLLEN: Final = ("scan", "letzte_id")
