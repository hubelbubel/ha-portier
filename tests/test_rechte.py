"""Wer darf was: Jeder Befehl des Panels, die PIN, das Öffnen und die Fotos."""

from __future__ import annotations

from typing import Any

from homeassistant.components.websocket_api.const import DOMAIN as WEBSOCKET
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.portier import geraet as g
from custom_components.portier.coordinator import PortierCoordinator
from custom_components.portier.geraet import anlage as a

from .conftest import Esp
from .test_anlage import Uhr, nachrichten, p, uhr  # noqa: F401
from .test_auto_unlock import (  # noqa: F401
    esp_handy,
    heimkommen,
    p as p_auto,
    schloss_aufrufe,
    weg,
)
from .test_schloss import mit_kontakt, nuki, ohne_warten, portier  # noqa: F401

# Was auch Benutzer ohne Administratorrechte dürfen. Alles andere muss abgelehnt werden;
# ein neuer Befehl ohne `require_admin` fällt hier auf.
FUER_ALLE = {
    "portier/stand",
    "portier/ereignisse",
    "portier/ereignis",
    "portier/abonnieren",
    "portier/oeffnen",
    "portier/schloss",
    "portier/anlage/schalten",
}
# Pflichtangaben der Befehle nur für Administratoren
ANGABEN: dict[str, dict[str, Any]] = {
    "portier/person/speichern": {"name": "Eindringling"},
    "portier/person/loeschen": {"person_id": "x"},
    "portier/finger/zuordnen": {"finger_id": 1, "person_id": "x", "finger": "links_zeige"},
    "portier/finger/loesen": {"finger_id": 1},
    "portier/finger/loeschen": {"finger_id": 1},
    "portier/finger/aktion": {"finger_id": 1, "aktion": "nuki_oeffnen"},
    "portier/nuki": {"befehl": "koppeln"},
    "portier/auto/geraet": {"befehl": "koppeln", "person_id": "x", "geraet": "iphone"},
    "portier/auto/bewohner": {"person_id": "x", "ha_person": None},
    "portier/auto/einstellungen": {"aktiv": True, "testmodus": False},
    "portier/anlernen/start": {"person_id": "x", "finger": "links_zeige"},
    "portier/anlernen/abbrechen": {},
    "portier/einstellungen": {"oeffnen_nur": None, "alarm_leer": False},
    "portier/ereignis/loeschen": {"ereignis_id": "x"},
    "portier/anlage/auswahl": {},
    "portier/anlage/einstellungen": {"aktiv": False},
    "portier/anlage/test": {"was": "ton", "an": True},
}


async def test_jeder_befehl_zum_verwalten_nur_fuer_administratoren(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    befehle = {b for b in hass.data[WEBSOCKET] if b.startswith("portier/")}
    assert befehle == FUER_ALLE | set(ANGABEN)
    vorher = portier(loaded).verzeichnis.als_dict()
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    for befehl, angaben in ANGABEN.items():
        await ws.send_json_auto_id({"type": befehl, **angaben})
        antwort = await ws.receive_json()
        assert antwort["error"]["code"] == "unauthorized", befehl
    assert portier(loaded).verzeichnis.als_dict() == vorher


async def test_stand_verraet_keine_pin_und_ohne_admin_keine_benutzer(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    p.anlage.einstellen({"pin": "4711"})
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    await ws.send_json_auto_id({"type": "portier/stand"})
    stand = (await ws.receive_json())["result"]
    assert stand["anlage"]["pin_gesetzt"] is True
    assert p.verzeichnis.anlage.pin not in str(stand) and "4711" not in str(stand)
    assert "benutzer" not in stand and "oeffnen_nur" not in stand["einstellungen"]


async def test_pin_im_panel_mit_sperre(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    uhr: Uhr,  # noqa: F811
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    p.anlage.einstellen({"pin": "4711"})
    await p.anlage.scharf_schalten(None)
    ws = await hass_ws_client(hass, hass_read_only_access_token)

    async def unscharf(**pin: str) -> str | None:
        await ws.send_json_auto_id({"type": "portier/anlage/schalten", "scharf": False, **pin})
        antwort = await ws.receive_json()
        return None if antwort["success"] else antwort["error"]["code"]

    for pin in ({}, {"pin": ""}, {"pin": "0000"}, {"pin": "47110"}, {"pin": "471"}):
        assert await unscharf(**pin) == "pin_falsch"
    assert await unscharf(pin="4711") == "pin_gesperrt"  # auch die richtige
    await uhr(61)
    assert await unscharf(pin="4711") is None
    assert p.anlage.zustand == a.UNSCHARF


async def test_knopf_ohne_recht_oder_aus_alter_nachricht(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, freezer: Any
) -> None:
    p = portier(loaded)  # noqa: F811
    eintrag = p.ereignis_eintragen(g.KLINGEL)
    p.verzeichnis.einstellungen.oeffnen_nur = []
    ereignis = {"action": f"PORTIER_OEFFNEN_{eintrag.id}"}
    hass.bus.async_fire("mobile_app_notification_action", ereignis)  # ohne Benutzer
    await hass.async_block_till_done()
    assert esp.aufrufe["switch"] == []
    p.verzeichnis.einstellungen.oeffnen_nur = None
    for fremd in ("PORTIER_OEFFNEN_gibtesnicht", "ETWAS_ANDERES"):
        hass.bus.async_fire("mobile_app_notification_action", {"action": fremd})
    freezer.tick(601)
    hass.bus.async_fire("mobile_app_notification_action", ereignis)
    await hass.async_block_till_done()
    assert esp.aufrufe["switch"] == []


async def test_fotos_nur_mit_gueltiger_nummer(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_client: Any
) -> None:
    client = await hass_client()
    for name in ("x", "..%2f..%2fsecrets.yaml", "0123456789ab", "0123456789ab_99.jpg"):
        assert (await client.get(f"/api/portier/bild/{name}")).status in (400, 404)
    assert await hass.config_entries.async_unload(loaded.entry_id)
    assert (await client.get("/api/portier/bild/0123456789ab.jpg")).status == 404


async def test_befehle_ohne_eingerichteten_portier(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client: Any
) -> None:
    assert await hass.config_entries.async_unload(loaded.entry_id)
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "portier/oeffnen"})
    assert (await ws.receive_json())["error"]["code"] == "nicht_eingerichtet"


# --- Auto-Unlock und Alarmanlage ----------------------------------------------------------


async def test_auto_unlock_schaltet_unscharf_und_nach_neustart_oeffnet_nichts(
    hass: HomeAssistant,
    p_auto: PortierCoordinator,  # noqa: F811
    esp_handy: Esp,  # noqa: F811
    schloss_aufrufe: list[str],  # noqa: F811
    freezer: Any,
) -> None:
    p_auto.auto.einstellen({"testmodus": False})
    p_auto.anlage.einstellen({"aktiv": True, "verzoegerung": 0, "licht": False})
    await p_auto.anlage.scharf_schalten(None)
    await weg(hass, freezer)
    await heimkommen(hass, esp_handy)
    assert schloss_aufrufe == ["open"]
    assert p_auto.anlage.zustand == a.UNSCHARF

    # Startet Home Assistant neu, während jemand weg ist, zählt erst die Zeit danach: Wer kurz
    # darauf kommt, nimmt den Finger
    esp_handy.setzen(hass, "handy_signal", "keins")
    await weg(hass, freezer)
    assert await hass.config_entries.async_reload(p_auto.config_entry.entry_id)
    await hass.async_block_till_done()
    freezer.tick(240)
    await heimkommen(hass, esp_handy)
    assert schloss_aufrufe == ["open"]


async def test_koppeln_ohne_platz_und_ohne_person(
    p_auto: PortierCoordinator,  # noqa: F811
    esp_handy: Esp,  # noqa: F811
) -> None:
    with pytest.raises(g.VerzeichnisFehler, match="person_unbekannt"):
        await p_auto.auto.koppeln("gibtesnicht", "iphone")
    for n in range(2, 7):
        p_auto.verzeichnis.person_speichern(f"Person {n}").geraete["iphone"] = n
    sam = p_auto.verzeichnis.person_speichern("Sam")
    with pytest.raises(g.VerzeichnisFehler, match="handys_voll"):
        await p_auto.auto.koppeln(sam.id, "iphone")
    assert esp_handy.aufrufe["handy_koppeln"] == []


async def test_koppeln_wenn_der_esp_nicht_antwortet(
    hass: HomeAssistant,
    p_auto: PortierCoordinator,  # noqa: F811
    esp_handy: Esp,  # noqa: F811
) -> None:
    async def weg_(_call: ServiceCall) -> None:
        raise HomeAssistantError("nicht verbunden")

    for aktion in ("handy_koppeln", "handy_loeschen"):
        hass.services.async_register("esphome", p_auto.esp.aktionen[aktion], weg_)
    (alex,) = p_auto.verzeichnis.personen.values()
    with pytest.raises(HomeAssistantError):
        await p_auto.auto.koppeln(alex.id, "watch")
    assert p_auto.auto.kopplung is None
    # Der Schlüssel liegt noch am ESP: Die Person bleibt, damit man es noch einmal versucht
    with pytest.raises(HomeAssistantError):
        await p_auto.person_loeschen(alex.id)
    assert alex.id in p_auto.verzeichnis.personen
    async_mock_service(hass, "esphome", p_auto.esp.aktionen["handy_loeschen"])
    await p_auto.person_loeschen(alex.id)
    assert alex.id not in p_auto.verzeichnis.personen
