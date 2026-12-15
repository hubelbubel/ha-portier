"""Konstanten der Integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "portier"
VERSION: Final = "0.1.0b2"

CONF_DEVICE: Final = "device_id"
CONF_CAMERA: Final = "camera"
DEMO: Final = "demo"

PANEL_URL: Final = "portier"
STATIC_URL: Final = "/portier_static"
BILD_URL: Final = "/api/portier/bild"

STORE_VERSION: Final = 1
SPEICHERN_VERZOEGERUNG: Final = 2  # Sekunden
AUFRAEUMEN_INTERVALL: Final = timedelta(hours=1)
ANLERN_SCANS: Final = 2
KAPAZITAET_STANDARD: Final = 200
SIGNAL_AKTUALISIERT: Final = "portier_aktualisiert"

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
    "aktiv": ("switch", ("Fingerabdruck aktiv",)),
    "gesperrt": ("binary_sensor", ("Fingerabdruck gesperrt",)),
    "sperre_aufheben": ("button", ("Fingerabdruck-Sperre aufheben",)),
    "online": ("binary_sensor", ("Status",)),
}
PFLICHT_ROLLEN: Final = ("scan", "letzte_id")
