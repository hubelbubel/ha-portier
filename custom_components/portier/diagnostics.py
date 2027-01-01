"""Diagnose-Download: Zuordnung der Entitäten, Schloss, Tür, letzte Ereignisse.

Namen von Personen und Benutzern sind überall ersetzt, auch in Zuständen, Verlauf und Protokoll:
Sie heißen dort „Person 1“ und „Benutzer 1“.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.camera.helper import get_camera_from_entity_id
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import CONF_DEVICE, ROLLEN, VERSION
from .coordinator import PortierConfigEntry
from .diagnose import async_diagnose, geraete_entitaeten, nachbarn

EREIGNISSE = 100


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PortierConfigEntry
) -> dict[str, Any]:
    """Alles für Fragen zu Tür, Finger und Schloss, ohne Namen."""

    def portier() -> dict[str, Any]:
        coordinator = entry.runtime_data
        stand = coordinator.stand()
        esp = coordinator.esp
        gewaehlt = stand["einstellungen"]["benachrichtigen"]
        nur = stand["einstellungen"].pop("oeffnen_nur")
        dienste = hass.services.async_services_for_domain("notify")
        return {
            "geraet": stand["geraet"],
            "entitaeten": stand["entitaeten"],
            "rollen_fehlen": sorted(set(ROLLEN) - set(stand["entitaeten"])),
            "aktionen": esp.aktionen if esp else {},
            "kapazitaet": stand["kapazitaet"],
            "leise_moeglich": stand["leise_moeglich"],
            "schloss": stand["schloss"],
            "nuki_am_esp": coordinator.nuki.diagnose(),
            "auto_unlock": coordinator.auto.diagnose(),
            "schloss_zubehoer": coordinator.schloss_zubehoer,
            "tuerkontakt": coordinator.kontakt,
            "briefkasten": coordinator.briefkasten,
            "kamera": coordinator.kamera,
            "sprechkamera": coordinator.sprechkamera,
            "kameras": {
                k: _kamera(hass, k) for k in (coordinator.kamera, coordinator.sprechkamera) if k
            },
            "bewegung": coordinator.bewegung,
            "personen": stand["personen"],
            "ohne_namen": stand["ohne_namen"],
            "fehlversuche": stand["fehlversuche"],
            # Als Werte, denn nur dort werden Namen ersetzt
            "anwesenheit": [{"wer": n, "ort": o} for n, o in stand["anwesenheit"].items()],
            "haus_leer": coordinator.haus_leer(),
            "bilder_vorher": {
                "kamera": v.kamera,
                "laeuft": v.laeuft,
                "bilder": len(v.bilder),
                "dauer_s": v.dauer,
            }
            if (v := coordinator.vorlauf)
            else None,
            "anlage": {
                **stand["anlage"],
                "auswahl": coordinator.anlage.auswahl(),
                "wegen_saugroboter_uebergangen": coordinator.anlage.pausiert,
                "fehler_licht": coordinator.anlage.lampen.fehler,
                "fehler_ton": coordinator.anlage.ton.fehler,
            },
            "letzte_klingelmeldung": coordinator.klingelmeldung,
            "anlernen": stand["anlernen"],
            "ereignisse": coordinator.letzte_eintraege(EREIGNISSE),
            "ereignisse_gesamt": len(coordinator.verzeichnis.ereignisse),
            "einstellungen": stand["einstellungen"],
            "alarm_ohne_empfaenger": stand["alarm_ohne_empfaenger"],
            "oeffnen_duerfen": "alle" if nur is None else f"{len(nur)} gewählt und Administratoren",
            "handys": {
                "gewaehlt": len(gewaehlt),
                "vorhanden": sum(d.removeprefix("notify.") in dienste for d in gewaehlt),
            },
        }

    def quellen() -> list[str | None]:
        coordinator = entry.runtime_data
        an_der_tuer = [coordinator.schloss, coordinator.kontakt, coordinator.briefkasten]
        return [
            *(coordinator.esp.entitaeten.values() if coordinator.esp else ()),
            *an_der_tuer,
            coordinator.bewegung,
            coordinator.kamera,
            coordinator.sprechkamera,
            *coordinator.verzeichnis.anlage.melder,
            *coordinator.verzeichnis.anlage.lautsprecher,
            *(z.entity_id for z in coordinator.anlage.roboter()),
            *nachbarn(hass, an_der_tuer),
            *geraete_entitaeten(hass, entry.data.get(CONF_DEVICE)),
        ]

    return await async_diagnose(
        hass,
        entry,
        VERSION,
        {"portier": portier},
        quellen=quellen,
        protokoll=("esphome", "nuki"),
        ersetzen=_namen(hass, entry),
        geheim=("benachrichtigen", "changed_by"),
    )


def _kamera(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    """Was die Kamera für Live-Bild und Gegensprechen meldet (Gegensprechen ab HA 2026.11)."""
    try:
        kann = get_camera_from_entity_id(hass, entity_id).camera_capabilities
    except HomeAssistantError as err:
        return {"fehler": str(err)}
    return {
        "streams": sorted(str(s) for s in kann.frontend_stream_types),
        "gegensprechen": getattr(kann, "two_way_audio", None),
    }


def _namen(hass: HomeAssistant, entry: PortierConfigEntry) -> dict[str, str]:
    """Namen → Platzhalter: Personen in Portier, Bewohner und wer im Protokoll steht."""
    personen: list[str] = []
    benutzer = [s.name for s in hass.states.async_all("person")]
    if (coordinator := getattr(entry, "runtime_data", None)) is not None:
        personen = [p.name for p in coordinator.verzeichnis.personen.values()]
        benutzer += [e.wer for e in coordinator.verzeichnis.ereignisse if e.wer]
    out: dict[str, str] = {}
    for wort, namen in (("Person", personen), ("Benutzer", benutzer)):
        for i, name in enumerate(dict.fromkeys(namen), 1):
            # Auch Vor- und Nachname allein, so meldet sie etwa das Schloss
            for teil in (name, *(t for t in name.split() if len(t) > 2)):
                out.setdefault(teil, f"{wort} {i}")
    return out
