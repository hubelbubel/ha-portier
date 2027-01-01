"""Findet am gewählten ESPHome-Gerät die Entitäten und Aktionen des Fingerabdrucksensors."""

from __future__ import annotations

from dataclasses import dataclass, field

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import slugify

from .const import PFLICHT_ROLLEN, ROLLEN


@dataclass
class EspGeraet:
    """Entitäten nach Rolle und die Namen der ESPHome-Aktionen (ohne Domain)."""

    name: str
    entitaeten: dict[str, str] = field(default_factory=dict)
    aktionen: dict[str, str] = field(default_factory=dict)

    @property
    def vollstaendig(self) -> bool:
        return all(rolle in self.entitaeten for rolle in PFLICHT_ROLLEN)


def _passt(eintrag: er.RegistryEntry, namen: tuple[str, ...]) -> bool:
    original = (eintrag.original_name or "").casefold()
    objekt = eintrag.entity_id.split(".", 1)[1]
    return any(
        original == name.casefold() or objekt.endswith("_" + slugify(name)) for name in namen
    )


def finde(hass: HomeAssistant, device_id: str) -> EspGeraet | None:
    """Liest Gerät, Entitäten und Aktionen; None, wenn das Gerät fehlt."""
    geraet = dr.async_get(hass).async_get(device_id)
    if geraet is None:
        return None
    eintraege = er.async_entries_for_device(er.async_get(hass), device_id)
    ergebnis = EspGeraet(name=geraet.name_by_user or geraet.name or device_id)
    for rolle, (plattform, namen) in ROLLEN.items():
        for eintrag in eintraege:
            if eintrag.domain == plattform and _passt(eintrag, namen):
                ergebnis.entitaeten[rolle] = eintrag.entity_id
                break
    knoten = slugify(geraet.name or "")
    dienste = hass.services.async_services_for_domain("esphome")
    for aktion in (
        "enroll",
        "cancel_enroll",
        "delete",
        "oeffnen",
        "finger_aktion",
        "handy_koppeln",
        "handy_loeschen",
    ):
        name = f"{knoten}_{aktion}"
        if name in dienste:
            ergebnis.aktionen[aktion] = name
        else:
            treffer = [
                d
                for d in dienste
                if d.endswith(f"_{aktion}") and not d.endswith(f"_cancel_{aktion}")
            ]
            if aktion == "cancel_enroll":
                treffer = [d for d in dienste if d.endswith("_cancel_enroll")]
            if len(treffer) == 1:
                ergebnis.aktionen[aktion] = treffer[0]
    return ergebnis
