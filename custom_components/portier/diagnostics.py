"""Diagnose-Download: Zuordnung der Entitäten, Personen ohne Namen, letzte Ereignisse."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import PortierConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PortierConfigEntry
) -> dict[str, Any]:
    stand = entry.runtime_data.stand()
    return {
        "entry": dict(entry.data),
        "geraet": stand["geraet"],
        "entitaeten": stand["entitaeten"],
        "aktionen": entry.runtime_data.esp.aktionen if entry.runtime_data.esp else {},
        "kapazitaet": stand["kapazitaet"],
        "schloss": stand["schloss"],
        "tuerkontakt": _zustand(hass, entry.runtime_data.kontakt),
        "briefkasten": _zustand(hass, entry.runtime_data.briefkasten),
        "schloss_zustand": _zustand(hass, entry.runtime_data.schloss),
        "personen": [
            {"id": p["id"], "finger": p["finger"], "gueltig_bis": p["gueltig_bis"]}
            for p in stand["personen"]
        ],
        "ohne_namen": stand["ohne_namen"],
        "ereignisse": [
            {
                k: e[k]
                for k in (
                    "zeit",
                    "art",
                    "finger_id",
                    "konfidenz",
                    "bild",
                    "aktion",
                    "quelle",
                    "bewertung",
                    "dauer",
                )
            }
            for e in stand["ereignisse"][:50]
        ],
        "einstellungen": stand["einstellungen"],
    }


def _zustand(hass: HomeAssistant, entity_id: str | None) -> dict[str, Any] | None:
    """Zustand und Attribute des Schlosses, damit sich Nuki-Varianten nachbauen lassen."""
    zustand = hass.states.get(entity_id) if entity_id else None
    if zustand is None:
        return None
    return {"state": zustand.state, "attributes": dict(zustand.attributes)}
