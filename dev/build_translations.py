#!/usr/bin/env python3
"""Erzeugt strings.json, translations/de.json und translations/en.json aus einer Quelle.

Aufruf (im Hauptordner):  python dev/build_translations.py
Texte nur hier ändern; die JSON-Dateien sind generiert. Jeder Text ist (deutsch, englisch).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DOMAIN = "portier"
ROOT = Path(__file__).parents[1] / "custom_components" / DOMAIN

T = tuple[str, str]

FELDER: dict[str, dict[str, T]] = {
    "device_id": {
        "data": ("Fingerabdruck-ESP", "Fingerprint ESP"),
        "help": (
            "Das ESPHome-Gerät mit dem Fingerabdrucksensor. Portier sucht dort die Entitäten „Fingerabdruck“ und „Door Fingerprint Last Finger ID“ sowie die Aktionen zum Anlernen und Löschen.",
            "The ESPHome device with the fingerprint reader. Portier looks there for the entities “Fingerabdruck” and “Door Fingerprint Last Finger ID” and the enroll and delete actions.",
        ),
    },
    "camera": {
        "data": ("Kamera an der Haustür", "Front door camera"),
        "help": (
            "Optional. Bei Zugängen, unbekannten Fingern und Klingeln speichert Portier ein Foto, nur lokal in Home Assistant.",
            "Optional. On access, unknown fingers and doorbell rings Portier stores a photo, locally in Home Assistant only.",
        ),
    },
    "talk_camera": {
        "data": ("Kamera zum Sprechen", "Camera for talking"),
        "help": (
            "Optional, eine zweite Kamera mit Lautsprecher und Mikrofon, etwa eine Reolink. Portier zeigt beim Klingeln beide Live-Bilder und spricht über diese. Ohne Angabe spricht Portier über die Kamera an der Haustür, falls sie es kann.",
            "Optional, a second camera with speaker and microphone, for example a Reolink. On a ring Portier shows both live images and talks through this one. If empty, Portier talks through the front door camera, if it can.",
        ),
    },
    "lock": {
        "data": ("Türschloss", "Door lock"),
        "help": (
            "Optional, etwa ein Nuki. Portier bedient es im Panel (verriegeln, entriegeln, Falle ziehen) und trägt jede Änderung ins Protokoll ein.",
            "Optional, for example a Nuki. Portier controls it in the panel (lock, unlock, unlatch) and logs every change.",
        ),
    },
    "motion": {
        "data": ("Bewegungsmelder vor der Tür", "Motion sensor at the door"),
        "help": (
            "Optional. Öffnet das Schloss von selbst (Auto-Unlock), macht Portier das Foto erst, wenn hier oder am Türkontakt des Schlosses etwas passiert, höchstens 3 Minuten lang.",
            "Optional. When the lock opens by itself (auto-unlock), Portier takes the photo only once this sensor or the lock's door sensor triggers, for up to 3 minutes.",
        ),
    },
    "door_contact": {
        "data": ("Türkontakt", "Door contact"),
        "help": (
            "Optional, ein Fenster- oder Türkontakt an der Haustür. Portier trägt jedes Öffnen ein und prüft, ob kurz davor ein Finger, der Summer oder das Schloss geöffnet hat. Ohne Angabe nimmt Portier den Türsensor des Schlosses, falls es einen hat.",
            "Optional, a window or door contact on the front door. Portier logs every opening and checks whether a finger, the buzzer or the lock opened shortly before. If empty, Portier uses the lock's door sensor, if it has one.",
        ),
    },
    "mailbox": {
        "data": ("Briefkasten", "Mailbox"),
        "help": (
            "Optional, ein Fenster- oder Türkontakt an der Klappe des Briefkastens. Geht sie auf, meldet Portier „Post ist da“ mit Foto; danach 10 Minuten lang nicht noch einmal.",
            "Optional, a window or door contact on the mailbox flap. When it opens, Portier reports “mail is here” with a photo, then not again for 10 minutes.",
        ),
    },
}
CONFIG: dict[str, Any] = {
    "step": {
        "user": {
            "title": ("Portier einrichten", "Set up Portier"),
            "description": (
                "Wähle den ESP mit dem Fingerabdrucksensor und, falls vorhanden, Kamera, Türschloss, Bewegungsmelder, Türkontakt und Briefkasten.",
                "Choose the ESP with the fingerprint reader and, if available, the door camera, lock, motion sensor, door contact and mailbox.",
            ),
        },
        "reconfigure": {"title": ("Portier ändern", "Change Portier")},
    },
    "error": {
        "keine_entitaeten": (
            "An diesem Gerät fehlen die Entitäten „Fingerabdruck“ (Event) und „Door Fingerprint Last Finger ID“. Ist die ESPHome-Konfiguration aus der README geflasht?",
            "This device lacks the entities “Fingerabdruck” (event) and “Door Fingerprint Last Finger ID”. Is the ESPHome configuration from the README flashed?",
        ),
        "keine_aktionen": (
            "Die ESPHome-Aktionen „enroll“ und „delete“ fehlen. Sie müssen in der ESPHome-Konfiguration unter „api: actions:“ stehen.",
            "The ESPHome actions “enroll” and “delete” are missing. They must be defined in the device configuration.",
        ),
        "kamera_fehlt": ("Diese Kamera gibt es nicht.", "This camera does not exist."),
        "schloss_fehlt": ("Dieses Schloss gibt es nicht.", "This lock does not exist."),
        "bewegung_fehlt": ("Diesen Sensor gibt es nicht.", "This sensor does not exist."),
    },
    "abort": {
        "already_configured": ("Portier ist schon eingerichtet.", "Portier is already configured."),
        "single_instance_allowed": ("Portier ist schon eingerichtet.", "Portier is already configured."),
        "reconfigure_successful": ("Die Einstellungen wurden geändert.", "The settings were changed."),
        "unique_id_mismatch": (
            "Ein anderer ESP lässt sich nur durch Löschen und neu Einrichten wählen.",
            "A different ESP can only be chosen by removing and adding Portier again.",
        ),
    },
}
DEVICE: dict[str, T] = {"portier": ("Portier", "Portier")}
ENTITIES: dict[str, dict[str, T]] = {
    "alarm_control_panel": {"alarmanlage": ("Alarmanlage", "Alarm system")},
    "event": {"ereignis": ("Ereignis", "Event")},
    "sensor": {
        "zuletzt_von": ("Zuletzt geöffnet von", "Last opened by"),
        "zuletzt_um": ("Zuletzt geöffnet", "Last opened"),
        "fehlversuche": ("Fehlversuche", "Failed attempts"),
    },
}
EVENT_TYPEN: dict[str, T] = {
    "zugang": ("Zugang", "Access"),
    "unbekannt": ("Unbekannter Finger", "Unknown finger"),
    "abgelehnt": ("Abgelehnt", "Denied"),
    "sperre": ("Sperre", "Lockout"),
    "klingel": ("Klingel", "Doorbell"),
    "schloss": ("Türschloss", "Door lock"),
    "tuer": ("Tür geöffnet", "Door opened"),
    "post": ("Post", "Mail"),
    "anlage": ("Alarmanlage", "Alarm system"),
    "auto": ("Auto-Unlock", "Auto unlock"),
}
EXCEPTIONS: dict[str, T] = {
    "esp_fehlt": (
        "Der Fingerabdruck-ESP oder seine Entitäten sind nicht da.",
        "The fingerprint ESP or its entities are missing.",
    ),
    "esp_aktion_fehlt": (
        "Die ESPHome-Aktion „{aktion}“ fehlt am Fingerabdruck-ESP.",
        "The ESPHome action “{aktion}” is missing on the fingerprint ESP.",
    ),
    "kein_schloss": (
        "Für Portier ist kein Türschloss eingerichtet.",
        "No door lock is configured for Portier.",
    ),
    "schloss_ohne_oeffnen": (
        "Dieses Schloss kann die Falle nicht ziehen.",
        "This lock cannot unlatch.",
    ),
    "nuki_fehlt": (
        "Der Tür-ESP hat noch keine Nuki-Funktionen. Flashe die ESPHome-Datei aus dem Repo.",
        "The door ESP has no Nuki functions yet. Flash the ESPHome file from the repository.",
    ),
    "handys_fehlen": (
        "Der Tür-ESP kann noch keine Handys erkennen. Flashe die ESPHome-Datei ab Portier 0.15.0.",
        "The door ESP cannot detect phones yet. Flash the ESPHome file from Portier 0.15.0 or later.",
    ),
    "finger_nicht_geloescht": (
        "Der Sensor hat das Löschen nicht bestätigt, der Finger öffnet womöglich weiter. Bitte "
        "noch einmal versuchen. Bleibt es dabei, „Nur Zuordnung lösen“ wählen",
        "The sensor did not confirm the deletion, so the finger may still open the door. Please "
        "try again. If it keeps failing, choose “Nur Zuordnung lösen”",
    ),
    "finger_aktion_unbestaetigt": (
        "Der ESP hat die Änderung nicht bestätigt. Prüfe, ob er erreichbar ist.",
        "The ESP did not confirm the change. Check whether it is reachable.",
    ),
    "nicht_erlaubt": (
        "Du darfst die Tür nicht über Portier öffnen. Ein Administrator kann das unter Sicherheit ändern.",
        "You are not allowed to open the door with Portier. An administrator can change this under security.",
    ),
    "kein_tueroeffner": (
        "Am ESP gibt es keinen Schalter „Eingangstüre Summer“.",
        "The ESP has no switch “Eingangstüre Summer”.",
    ),
    "anlage_aus": (
        "Die Alarmanlage ist in Portier ausgeschaltet.",
        "The alarm system is turned off in Portier.",
    ),
    "anlage_erst_unscharf": (
        "Dafür muss die Alarmanlage unscharf sein.",
        "Disarm the alarm system first.",
    ),
    "anlage_ohne_melder": (
        "Es gibt nichts zu überwachen: Wähle in Portier unter Sicherheit → Alarmanlage Bewegungsmelder oder richte einen Türkontakt ein.",
        "There is nothing to monitor: select motion sensors in Portier under Sicherheit → Alarmanlage or set up a door contact.",
    ),
    "pin_falsch": ("Die PIN stimmt nicht.", "Wrong PIN."),
    "pin_gesperrt": (
        "Zu viele falsche PINs. Warte eine Minute.",
        "Too many wrong PINs. Wait one minute.",
    ),
    "pin_ungueltig": (
        "Die PIN muss aus 4 bis 8 Ziffern bestehen.",
        "The PIN must have 4 to 8 digits.",
    ),
    "test_ohne_ziel": (
        "Für diesen Test ist nichts ausgewählt.",
        "Nothing is selected for this test.",
    ),
}

ISSUES: dict[str, dict[str, T]] = {
    "kein_empfaenger": {
        "title": ("Alarm von Portier erreicht kein Handy", "Portier alarm reaches no phone"),
        "description": (
            "Geht die Haustür ohne Zugang auf, obwohl das Schloss verriegelt oder niemand zu Hause ist, oder löst die Alarmanlage aus, schickt Portier einen Alarm. Zurzeit ist kein Handy dafür gewählt, oder die gewählten Handys gibt es in Home Assistant nicht mehr. Wähle im Panel „Portier“ unter Sicherheit → Benachrichtigungen mindestens ein Handy.",
            "If the front door opens without anyone being let in while the lock is locked or nobody is home, or the alarm system is triggered, Portier sends an alarm. Currently no phone is selected for it, or the selected phones no longer exist in Home Assistant. Select at least one phone in the “Portier” panel under Sicherheit → Benachrichtigungen.",
        ),
    },
}


def pick(value: Any, lang: int) -> Any:
    """Wählt aus (deutsch, englisch) rekursiv eine Sprache."""
    if isinstance(value, tuple):
        return value[lang]
    if isinstance(value, dict):
        return {k: pick(v, lang) for k, v in value.items()}
    return value


def build(lang: int) -> dict[str, Any]:
    config = pick(CONFIG, lang)
    for step in config["step"].values():
        step["data"] = {k: v["data"][lang] for k, v in FELDER.items()}
        step["data_description"] = {k: v["help"][lang] for k, v in FELDER.items()}
    entity: dict[str, Any] = {
        p: {k: {"name": v[lang]} for k, v in e.items()} for p, e in ENTITIES.items()
    }
    entity["event"]["ereignis"]["state_attributes"] = {
        "event_type": {"state": {k: v[lang] for k, v in EVENT_TYPEN.items()}}
    }
    return {
        "config": config,
        "device": {k: {"name": v[lang]} for k, v in DEVICE.items()},
        "entity": entity,
        "exceptions": {k: {"message": v[lang]} for k, v in EXCEPTIONS.items()},
        "issues": pick(ISSUES, lang),
    }


def main() -> None:
    dump = lambda d: json.dumps(d, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "translations").mkdir(exist_ok=True)
    (ROOT / "strings.json").write_text(dump(build(1)))
    (ROOT / "translations" / "en.json").write_text(dump(build(1)))
    (ROOT / "translations" / "de.json").write_text(dump(build(0)))


if __name__ == "__main__":
    main()
