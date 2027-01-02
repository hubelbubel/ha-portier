"""Ausfälle und Randfälle: Kamera, Handy, Ortung, ESP, Zeitumstellung. Der Alarm kommt trotzdem."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
import contextlib
from datetime import datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from homeassistant.components.camera import Image
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.network import NoURLAvailableError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.portier import geraet as g
from custom_components.portier.coordinator import PortierCoordinator
from custom_components.portier.geraet import anlage as a
from custom_components.portier.vorlauf import Vorlauf

from .conftest import Esp
from .test_anlage import FLUR, Uhr, aktionen, nachrichten, p, uhr  # noqa: F401
from .test_leeres_haus import person
from .test_schloss import BILD, KONTAKT, SCHLOSS, mit_kontakt, nuki, ohne_warten, portier, setzen  # noqa: F401

BERLIN = ZoneInfo("Europe/Berlin")
KAMERA = "custom_components.portier.coordinator.async_get_image"


@pytest.fixture
def kurz() -> Iterator[None]:
    with patch("custom_components.portier.coordinator.LOESCHEN_WARTEN", 0.05):
        yield


# --- Der Alarm kommt, auch wenn etwas anderes ausfällt ----------------------------------


@pytest.mark.parametrize("fehler", [RuntimeError("Kamera"), OSError("kaputt"), HomeAssistantError("weg")])
async def test_alarm_trotz_defekter_kamera(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    nachrichten: list[ServiceCall],  # noqa: F811
    fehler: Exception,
) -> None:
    await p.anlage.scharf_schalten(None)
    with patch(KAMERA, AsyncMock(side_effect=fehler)):
        await setzen(hass, KONTAKT, "on")
    assert p.anlage.zustand == a.ALARM
    assert nachrichten[-1].data["title"] == "Haustür geöffnet – ohne Zugang!"


async def test_alarm_trotz_voller_festplatte(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    nachrichten: list[ServiceCall],  # noqa: F811
) -> None:
    await p.anlage.scharf_schalten(None)
    p.vorlauf.bilder.append((hass.loop.time() - 10, b"vorher"))
    with (
        patch(KAMERA, AsyncMock(return_value=BILD)),
        patch("pathlib.Path.write_bytes", side_effect=OSError(28, "No space left on device")),
    ):
        await setzen(hass, KONTAKT, "on")
    assert p.anlage.zustand == a.ALARM
    assert len(nachrichten) == 1
    assert p.verzeichnis.ereignisse[0].bilder == 0


async def test_ein_handy_haelt_die_anderen_nicht_auf(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    nachrichten: list[ServiceCall],  # noqa: F811
) -> None:
    haengt = asyncio.Event()

    async def defekt(_call: ServiceCall) -> None:
        raise ValueError("Antwort nicht lesbar")

    async def langsam(_call: ServiceCall) -> None:
        await haengt.wait()

    hass.services.async_register("notify", "mobile_app_defekt", defekt)
    hass.services.async_register("notify", "mobile_app_langsam", langsam)
    p.verzeichnis.einstellungen.benachrichtigen = [
        "mobile_app_defekt",
        "mobile_app_langsam",
        "mobile_app_iphone",
    ]
    await p.anlage.scharf_schalten(None)
    hass.states.async_set(KONTAKT, "on")
    for _ in range(20):
        await asyncio.sleep(0.01)
    assert len(nachrichten) == 1
    assert p.anlage.zustand == a.ALARM
    haengt.set()
    await hass.async_block_till_done()


async def test_geloeschter_eintrag_verhindert_den_alarm_nicht(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    nachrichten: list[ServiceCall],  # noqa: F811
) -> None:
    weiter = asyncio.Event()
    await p.anlage.scharf_schalten(None)

    async def foto(*_a: Any) -> bool:
        return await weiter.wait()

    with patch.object(p, "_foto", foto):
        hass.states.async_set(KONTAKT, "on")
        await asyncio.sleep(0)
        tuer = next(e for e in p.verzeichnis.ereignisse if e.art == g.TUER)
        await p.ereignis_loeschen(tuer.id)
        weiter.set()
        await hass.async_block_till_done()
    assert p.anlage.zustand == a.ALARM
    assert len(nachrichten) == 1


async def test_ohne_bewertung_kommt_auch_die_nachricht(
    p: PortierCoordinator,  # noqa: F811
    uhr: Uhr,  # noqa: F811
    nachrichten: list[ServiceCall],  # noqa: F811
) -> None:
    await p.anlage.scharf_schalten(None)
    p.anlage.tuer_offen(10)
    await uhr(26)
    assert p.anlage.zustand == a.ALARM
    assert aktionen(p) == [a.AN_SCHARF, a.AN_ALARM]
    assert nachrichten[-1].data["message"].startswith("Haustür")


async def test_ohne_adresse_kein_ton_aber_alarm(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    nachrichten: list[ServiceCall],  # noqa: F811
) -> None:
    p.anlage.einstellen({"lautsprecher": ["media_player.flur"]})
    await p.anlage.scharf_schalten(None)
    with patch("custom_components.portier.signale.get_url", side_effect=NoURLAvailableError):
        await setzen(hass, KONTAKT, "on")
    assert p.anlage.zustand == a.ALARM and len(nachrichten) == 1
    assert p.anlage.ton.fehler == {"url": "keine Adresse"}


async def test_foto_eines_geloeschten_eintrags_bleibt_nicht_liegen(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
) -> None:
    eintrag = p.verzeichnis.ereignis(g.KLINGEL, dt_util.now())

    async def holen(*_a: Any, **_k: Any) -> Image:
        p.verzeichnis.ereignis_loeschen(eintrag.id)
        return BILD

    with patch(KAMERA, holen):
        assert not await p._foto(eintrag, 0)
    assert not p.bildpfad(eintrag.id).exists()


# --- ESP weg ------------------------------------------------------------------------------


async def test_scharf_ohne_esp_wird_gemeldet(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    esp: Esp,
    nachrichten: list[ServiceCall],  # noqa: F811
) -> None:
    esp.setzen(hass, "scan", "unavailable")
    await p.anlage.scharf_schalten(None)
    await hass.async_block_till_done()
    assert p.anlage.probleme() == ["Fingerabdruck-ESP nicht erreichbar"]
    assert "Fingerabdruck-ESP" in nachrichten[0].data["message"]


async def test_finger_erst_weg_wenn_der_sensor_es_bestaetigt(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, kurz: None
) -> None:
    p = portier(loaded)  # noqa: F811
    sam = p.verzeichnis.person_speichern("Sam")
    p.verzeichnis.finger_zuordnen(5, sam.id, "rechts_zeige")
    esp.loescht = False
    for loeschen in (p.finger_loeschen(5), p.person_loeschen(sam.id)):
        with pytest.raises(HomeAssistantError) as err:
            await loeschen
        assert err.value.translation_key == "finger_nicht_geloescht"
    assert sam.finger == {"rechts_zeige": 5}
    assert sam.id in p.verzeichnis.personen
    # Die Bestätigung kam verspätet: Der nächste Versuch gelingt, obwohl sich nichts mehr ändert
    esp.setzen(hass, "anzahl", "1")
    await p.finger_loeschen(5)
    assert sam.finger == {}


async def test_bestaetigung_fuer_einen_finger_gilt_nicht_fuer_den_anderen(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp, kurz: None
) -> None:
    p = portier(loaded)  # noqa: F811
    sam = p.verzeichnis.person_speichern("Sam")
    p.verzeichnis.finger_zuordnen(5, sam.id, "rechts_zeige")
    p.verzeichnis.finger_zuordnen(6, sam.id, "links_zeige")
    esp.loescht = False
    with pytest.raises(HomeAssistantError):
        await p.finger_loeschen(5)
    esp.loescht = True
    await p.finger_loeschen(6)
    esp.loescht = False
    with pytest.raises(HomeAssistantError):
        await p.finger_loeschen(5)
    assert sam.finger == {"rechts_zeige": 5}


async def test_gast_bleibt_sichtbar_bis_der_sensor_bestaetigt(
    loaded: MockConfigEntry, esp: Esp, kurz: None
) -> None:
    p = portier(loaded)  # noqa: F811
    gestern = (dt_util.now().date() - timedelta(days=1)).isoformat()
    gast = p.verzeichnis.person_speichern("Gast", gueltig_bis=gestern)
    p.verzeichnis.finger_zuordnen(5, gast.id, "rechts_zeige")
    esp.loescht = False
    await p._aufraeumen()
    assert gast.finger == {"rechts_zeige": 5}
    esp.loescht = True
    await p._aufraeumen()
    assert gast.finger == {}


async def test_anlernen_ohne_rueckmeldung_bricht_am_esp_ab(
    loaded: MockConfigEntry,
    esp: Esp,
    uhr: Uhr,  # noqa: F811
) -> None:
    p = portier(loaded)  # noqa: F811
    sam = p.verzeichnis.person_speichern("Sam")
    await p.anlernen_starten(sam.id, "rechts_zeige")
    await uhr(95)
    assert p.anlernen.status == "fehler"
    assert len(esp.aufrufe["cancel_enroll"]) == 1


async def test_anlernen_belegter_finger_und_geloeschte_person(
    hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp
) -> None:
    p = portier(loaded)  # noqa: F811
    sam = p.verzeichnis.person_speichern("Sam")
    p.verzeichnis.finger_zuordnen(5, sam.id, "rechts_zeige")
    with pytest.raises(g.VerzeichnisFehler, match="finger_belegt"):
        await p.anlernen_starten(sam.id, "rechts_zeige")
    assert esp.aufrufe["enroll"] == []
    lauf = await p.anlernen_starten(sam.id, "links_zeige")
    p.verzeichnis.person_loeschen(sam.id)
    esp.setzen(hass, "zustand", f"Finger {lauf.finger_id} angelernt")
    await hass.async_block_till_done()
    assert p.anlernen.status == "fehler"
    assert p.verzeichnis.ohne_namen() == [lauf.finger_id]  # öffnet, also sichtbar


async def test_summer_mehrmals_gedrueckt_schaltet_rechtzeitig_unscharf(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    esp: Esp,
    uhr: Uhr,  # noqa: F811
) -> None:
    await p.anlage.scharf_schalten(None)
    for _ in range(2):
        esp.setzen(hass, "tueroeffner", "on")
        esp.setzen(hass, "tueroeffner", "off")
        await uhr(2)
    assert p.anlage.zustand == a.UNSCHARF


# --- Ortung, Bilder, Speicher ----------------------------------------------------------------


async def test_aussetzer_der_ortung_schaltet_nicht_noch_einmal_scharf(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    uhr: Uhr,  # noqa: F811
) -> None:
    p.anlage.einstellen({"automatisch": True})
    person(hass, "alex", "home")
    await hass.async_block_till_done()
    person(hass, "alex", "not_home")
    await uhr(301)
    assert p.anlage.zustand == a.SCHARF
    p.ereignis_eintragen(g.ZUGANG, 1)  # die Putzhilfe
    assert p.anlage.zustand == a.UNSCHARF
    person(hass, "alex", "unknown")
    await hass.async_block_till_done()
    person(hass, "alex", "not_home")
    await uhr(301)
    assert p.anlage.zustand == a.UNSCHARF


async def test_vorlauf_endet_auch_mitten_in_einem_bild(
    hass: HomeAssistant,
    mit_kontakt: MockConfigEntry,  # noqa: F811
) -> None:
    """Home Assistant verschluckt das Abbrechen in `async_get_image` und wirft stattdessen."""
    anfragen = 0

    async def holen(*_a: Any, **_k: Any) -> Image:
        nonlocal anfragen
        anfragen += 1
        with contextlib.suppress(asyncio.CancelledError):
            await asyncio.Event().wait()
        raise HomeAssistantError("Unable to get image")

    vorlauf = Vorlauf(hass, mit_kontakt, "camera.hof")
    with (
        patch("custom_components.portier.vorlauf.async_get_image", holen),
        patch.object(Vorlauf, "_warten", AsyncMock()),
    ):
        vorlauf.setzen(True)
        lauf = vorlauf._lauf
        await asyncio.sleep(0)
        vorlauf.setzen(False)
        vorlauf.setzen(True)
        await asyncio.wait({lauf}, timeout=1)
        assert lauf.done()
        assert anfragen == 2  # der alte Lauf fragt nicht weiter
        vorlauf.setzen(False)


async def test_vorlauf_ueberlebt_fremde_fehler(
    hass: HomeAssistant,
    mit_kontakt: MockConfigEntry,  # noqa: F811
) -> None:
    da = asyncio.Event()

    async def warten(_self: Vorlauf, _sekunden: float) -> None:
        if vorlauf.bilder:
            da.set()
            await asyncio.Event().wait()

    vorlauf = Vorlauf(hass, mit_kontakt, "camera.hof")
    with (
        patch(
            "custom_components.portier.vorlauf.async_get_image",
            AsyncMock(side_effect=[RuntimeError("Kamera"), BILD]),
        ),
        patch.object(Vorlauf, "_warten", warten),
    ):
        vorlauf.setzen(True)
        async with asyncio.timeout(1):
            await da.wait()
        vorlauf.setzen(False)


def test_daten_einer_neueren_version_laden() -> None:
    v = g.demo(dt_util.now())
    daten = v.als_dict()
    for teil in (daten["personen"][0], daten["ereignisse"][0], daten["einstellungen"], daten["anlage"], daten["auto"]):
        teil["aus_der_zukunft"] = 1
    assert g.Verzeichnis.aus_dict(daten) == v


async def test_gewaehltes_handy_bleibt_wenn_es_gerade_fehlt(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client: Any
) -> None:
    p = portier(loaded)  # noqa: F811
    async_mock_service(hass, "notify", "mobile_app_neu")
    p.verzeichnis.einstellungen.benachrichtigen = ["mobile_app_iphone"]
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(
        {
            "type": "portier/einstellungen",
            "benachrichtigen": ["mobile_app_iphone", "mobile_app_neu", "mobile_app_fremd"],
        }
    )
    assert (await ws.receive_json())["success"]
    assert p.verzeichnis.einstellungen.benachrichtigen == ["mobile_app_iphone", "mobile_app_neu"]


# --- Zeitumstellung -------------------------------------------------------------------------


@pytest.mark.parametrize("utc", ["2027-03-28T01:01:00+00:00", "2027-10-31T01:01:00+00:00"])
def test_zugang_zaehlt_ueber_die_zeitumstellung(utc: str) -> None:
    """Zwei Minuten nach dem Finger geht die Tür auf, dazwischen wird die Uhr umgestellt."""
    jetzt = datetime.fromisoformat(utc).astimezone(BERLIN)
    vorher = (datetime.fromisoformat(utc) - timedelta(minutes=2)).astimezone(BERLIN)
    v = g.Verzeichnis()
    v.ereignis(g.ZUGANG, vorher, 1)
    assert v.tuer_geoeffnet(jetzt, verriegelt=True).bewertung == g.TUER_OK
    # Länger her als das Fenster, auch wenn die Ortszeit es anders aussehen lässt
    v = g.Verzeichnis()
    v.ereignis(g.ZUGANG, vorher - timedelta(minutes=5), 1)
    assert v.tuer_geoeffnet(jetzt, verriegelt=True).bewertung == g.TUER_EINBRUCH


async def test_zweite_bewegung_nach_der_zeitumstellung_ist_alarm(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    freezer: Any,
) -> None:
    for utc in ("2027-03-28T00:59:00+00:00", "2027-10-31T00:59:00+00:00"):
        freezer.move_to(utc)
        await p.anlage.scharf_schalten(None)
        p.anlage._bewegung(FLUR)
        freezer.tick(120)
        p.anlage._bewegung(FLUR)
        assert p.anlage.zustand == a.ALARM
        await p.anlage.unscharf_schalten(None)


def test_demo_haengt_nicht_von_der_uhrzeit_ab() -> None:
    """Der gemeinsame Test scheiterte sonst morgens zwischen 07:57 und 08:08 Uhr."""
    for minute in range(24 * 60):
        jetzt = datetime(2027, 1, 2, minute // 60, minute % 60, tzinfo=BERLIN)
        assert g.demo(jetzt).fehlversuche(jetzt) == 0


# --- Türkontakt oder Melder fällt aus ---------------------------------------------------------


async def test_tuer_waehrend_des_ausfalls_geoeffnet(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    nachrichten: list[ServiceCall],  # noqa: F811
) -> None:
    await p.anlage.scharf_schalten(None)
    await setzen(hass, KONTAKT, "unavailable")
    await setzen(hass, KONTAKT, "off")
    assert p.anlage.zustand == a.SCHARF  # nur ein Aussetzer
    await setzen(hass, KONTAKT, "unavailable")
    await setzen(hass, KONTAKT, "unknown")
    await setzen(hass, KONTAKT, "on")
    assert p.anlage.zustand == a.ALARM
    assert len(nachrichten) == 1


async def test_offene_tuer_ist_nach_dem_ausfall_nicht_neu_offen(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
) -> None:
    await setzen(hass, KONTAKT, "on")
    await p.anlage.scharf_schalten(None)
    await setzen(hass, KONTAKT, "unavailable")
    await setzen(hass, KONTAKT, "on")
    assert p.anlage.zustand == a.SCHARF
    await setzen(hass, KONTAKT, "unavailable")
    await setzen(hass, KONTAKT, "off")
    assert next(e for e in p.verzeichnis.ereignisse if e.art == g.TUER).dauer is not None


async def test_zugang_waehrend_des_ausfalls_zaehlt(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    uhr: Uhr,  # noqa: F811
    nachrichten: list[ServiceCall],  # noqa: F811
) -> None:
    await setzen(hass, SCHLOSS, "locked")
    await setzen(hass, KONTAKT, "unavailable")
    p.ereignis_eintragen(g.ZUGANG, 1)
    await uhr(1200)
    await setzen(hass, KONTAKT, "on")
    assert next(e for e in p.verzeichnis.ereignisse if e.art == g.TUER).bewertung == g.TUER_OK
    assert nachrichten == []


async def test_kontakt_nach_dem_neustart_zuerst_unbekannt(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    uhr: Uhr,  # noqa: F811
    nachrichten: list[ServiceCall],  # noqa: F811
) -> None:
    """Ob die Tür schon vorher offen war, weiß dann niemand: kein Alarm, aber nach 5 min ein Hinweis."""
    await p.anlage.scharf_schalten(None)
    hass.states.async_set(KONTAKT, "unavailable")
    assert await hass.config_entries.async_reload(p.config_entry.entry_id)
    await hass.async_block_till_done()
    neu = p.config_entry.runtime_data
    await setzen(hass, KONTAKT, "on")
    assert neu.anlage.zustand == a.SCHARF
    for _ in range(7):
        await uhr(60)
    assert [n.data["title"] for n in nachrichten] == ["Alarmanlage überwacht nicht alles"]
    assert nachrichten[0].data["message"].startswith("Haustür offen")


async def test_ausfall_eines_melders_einmal_melden(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    uhr: Uhr,  # noqa: F811
    nachrichten: list[ServiceCall],  # noqa: F811
) -> None:
    async def minuten(anzahl: int) -> None:
        for _ in range(anzahl):
            await uhr(60)

    hass.states.async_set(FLUR, "unavailable")
    await minuten(10)
    assert nachrichten == []  # unscharf: egal
    await p.anlage.scharf_schalten(None)
    await hass.async_block_till_done()
    assert len(nachrichten) == 1  # steht schon in der Nachricht beim Scharfschalten
    await minuten(10)
    assert len(nachrichten) == 1
    hass.states.async_set(FLUR, "off")
    await minuten(1)
    hass.states.async_set(FLUR, "unavailable")
    await minuten(4)
    assert len(nachrichten) == 1
    await minuten(10)
    assert len(nachrichten) == 2
    assert nachrichten[1].data["title"] == "Alarmanlage überwacht nicht alles"
    assert p.anlage.zustand == a.SCHARF


# --- Stromausfall --------------------------------------------------------------------------------


async def test_scharf_ist_nach_zwei_sekunden_gespeichert_auch_wenn_viel_passiert(
    hass: HomeAssistant,
    p: PortierCoordinator,  # noqa: F811
    uhr: Uhr,  # noqa: F811
    hass_storage: dict[str, Any],
) -> None:
    await uhr(5)
    schluessel = f"portier.{p.config_entry.entry_id}"
    assert hass_storage[schluessel]["data"]["anlage"]["scharf"] is False
    await p.anlage.scharf_schalten(None)
    for _ in range(3):
        await uhr(1)
        p.geaendert()
    assert hass_storage[schluessel]["data"]["anlage"]["scharf"] is True


async def test_unsinnige_zahlen_vom_esp(hass: HomeAssistant, loaded: MockConfigEntry, esp: Esp) -> None:
    for wert in ("nan", "inf", "-inf", "unknown", "abc"):
        esp.setzen(hass, "kapazitaet", wert)
        assert portier(loaded).stand()["kapazitaet"] == 200
