"""Websocket-Befehle für das Panel. Verwalten dürfen nur Administratoren. Öffnen und
entriegeln dürfen alle oder die ausgewählten Benutzer (prüft der Koordinator), verriegeln alle."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
import probatio

from . import geraet as g
from .const import DOMAIN, SIGNAL_AKTUALISIERT
from .coordinator import PortierCoordinator
from .geraet import anlage as a, autounlock as u

type Befehl = Callable[
    [HomeAssistant, websocket_api.ActiveConnection, dict[str, Any], PortierCoordinator],
    Awaitable[None],
]


def _mit_portier(
    func: Befehl,
) -> Callable[[HomeAssistant, websocket_api.ActiveConnection, dict[str, Any]], Awaitable[None]]:
    """Sucht den eingerichteten Portier und wandelt Fehler in Websocket-Fehler um."""

    @wraps(func)
    async def wrapper(
        hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
    ) -> None:
        eintraege = hass.config_entries.async_loaded_entries(DOMAIN)
        if not eintraege:
            connection.send_error(msg["id"], "nicht_eingerichtet", "Portier ist nicht eingerichtet")
            return
        coordinator: PortierCoordinator = eintraege[0].runtime_data
        try:
            await func(hass, connection, msg, coordinator)
        except g.VerzeichnisFehler as err:
            connection.send_error(msg["id"], err.schluessel, err.schluessel)
        except HomeAssistantError as err:
            connection.send_error(msg["id"], err.translation_key or "ha_fehler", str(err))

    return wrapper


@websocket_api.websocket_command({probatio.Required("type"): "portier/stand"})
@websocket_api.async_response
@_mit_portier
async def ws_stand(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    stand = p.stand()
    user = conn.user
    stand["darf_oeffnen"] = await p.darf_oeffnen(user.id if user else None)
    if user and user.is_admin:
        stand["benutzer"] = await p.benutzer()
    else:
        del stand["einstellungen"]["oeffnen_nur"]
    conn.send_result(msg["id"], stand)


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/ereignisse",
        probatio.Optional("filter", default="alle"): probatio.In(g.FILTER),
        probatio.Optional("tage", default=3): probatio.All(int, probatio.Range(min=1)),
    }
)
@websocket_api.async_response
@_mit_portier
async def ws_ereignisse(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    conn.send_result(msg["id"], p.liste(msg["filter"], msg["tage"]))


@websocket_api.websocket_command(
    {probatio.Required("type"): "portier/ereignis", probatio.Required("ereignis_id"): str}
)
@websocket_api.async_response
@_mit_portier
async def ws_ereignis(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    conn.send_result(msg["id"], p.umfeld(msg["ereignis_id"]))


@websocket_api.websocket_command({probatio.Required("type"): "portier/abonnieren"})
@websocket_api.async_response
@_mit_portier
async def ws_abonnieren(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    @callback
    def senden() -> None:
        conn.send_message(websocket_api.event_message(msg["id"], {"typ": "aktualisiert"}))

    conn.subscriptions[msg["id"]] = async_dispatcher_connect(hass, SIGNAL_AKTUALISIERT, senden)
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {probatio.Required("type"): "portier/oeffnen", probatio.Optional("leise", default=False): bool}
)
@websocket_api.async_response
@_mit_portier
async def ws_oeffnen(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    await p.oeffnen(Context(user_id=conn.user.id if conn.user else None), leise=msg["leise"])
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/schloss",
        probatio.Required("befehl"): probatio.In(("verriegeln", "entriegeln", "oeffnen")),
    }
)
@websocket_api.async_response
@_mit_portier
async def ws_schloss(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    await p.schloss_befehl(msg["befehl"], Context(user_id=conn.user.id if conn.user else None))
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/person/speichern",
        probatio.Optional("person_id"): str,
        probatio.Required("name"): str,
        probatio.Optional("gueltig_bis"): probatio.Any(str, None),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_person_speichern(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    person = p.verzeichnis.person_speichern(
        msg["name"], msg.get("person_id"), msg.get("gueltig_bis") or None
    )
    p.geaendert()
    conn.send_result(msg["id"], {"person_id": person.id})


@websocket_api.websocket_command(
    {probatio.Required("type"): "portier/person/loeschen", probatio.Required("person_id"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_person_loeschen(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    await p.person_loeschen(msg["person_id"])
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/finger/zuordnen",
        probatio.Required("finger_id"): int,
        probatio.Required("person_id"): str,
        probatio.Required("finger"): probatio.In(g.FINGER),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_finger_zuordnen(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    p.verzeichnis.finger_zuordnen(msg["finger_id"], msg["person_id"], msg["finger"])
    p.geaendert()
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {probatio.Required("type"): "portier/finger/loesen", probatio.Required("finger_id"): int}
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_finger_loesen(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    p.verzeichnis.finger_loesen(msg["finger_id"])
    p.geaendert()
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {probatio.Required("type"): "portier/finger/loeschen", probatio.Required("finger_id"): int}
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_finger_loeschen(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    await p.finger_loeschen(msg["finger_id"])
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/finger/aktion",
        probatio.Required("finger_id"): probatio.All(int, probatio.Range(min=0, max=199)),
        probatio.Required("aktion"): probatio.In(g.FINGER_AKTIONEN),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_finger_aktion(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    await p.nuki.finger_setzen(msg["finger_id"], msg["aktion"])
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/nuki",
        probatio.Required("befehl"): probatio.In(
            ("koppeln", "abbrechen", "entkoppeln", "verwenden")
        ),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_nuki(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    if msg["befehl"] == "verwenden":
        p.nuki.verwenden()
    elif msg["befehl"] == "entkoppeln":
        await p.nuki.entkoppeln()
    else:
        await p.nuki.koppeln(msg["befehl"] == "koppeln")
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/auto/geraet",
        probatio.Required("befehl"): probatio.In(("koppeln", "abbrechen", "loeschen")),
        probatio.Optional("person_id"): str,
        probatio.Optional("geraet"): probatio.In(u.GERAETE),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_auto_geraet(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    if msg["befehl"] == "abbrechen":
        await p.auto.abbrechen()
    else:
        person = p.verzeichnis.personen.get(msg.get("person_id", ""))
        if person is None or "geraet" not in msg:
            raise g.VerzeichnisFehler("person_unbekannt")
        if msg["befehl"] == "koppeln":
            await p.auto.koppeln(person.id, msg["geraet"])
        else:
            await p.auto.geraet_loeschen(person, msg["geraet"])
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/auto/bewohner",
        probatio.Required("person_id"): str,
        probatio.Required("ha_person"): probatio.Any(str, None),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_auto_bewohner(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    person = p.verzeichnis.personen.get(msg["person_id"])
    if person is None or (msg["ha_person"] and not msg["ha_person"].startswith("person.")):
        raise g.VerzeichnisFehler("person_unbekannt")
    person.ha_person = msg["ha_person"]
    p.auto.neu_lesen(person)
    p.geaendert()
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/auto/einstellungen",
        probatio.Optional("aktiv"): bool,
        probatio.Optional("testmodus"): bool,
        probatio.Optional("aktion"): probatio.In(u.AKTIONEN),
        probatio.Optional("schwelle"): probatio.All(
            int, probatio.Range(min=u.SCHWELLE_MIN, max=u.SCHWELLE_MAX)
        ),
        probatio.Optional("abwesend"): probatio.All(
            int, probatio.Range(min=u.ABWESEND_MIN, max=u.ABWESEND_MAX)
        ),
        probatio.Optional("fenster"): probatio.All(
            int, probatio.Range(min=u.FENSTER_MIN, max=u.FENSTER_MAX)
        ),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_auto_einstellungen(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    p.auto.einstellen({k: v for k, v in msg.items() if k not in ("id", "type")})
    p.geaendert()
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/anlernen/start",
        probatio.Required("person_id"): str,
        probatio.Required("finger"): probatio.In(g.FINGER),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_anlernen_start(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    lauf = await p.anlernen_starten(msg["person_id"], msg["finger"])
    conn.send_result(msg["id"], {"finger_id": lauf.finger_id})


@websocket_api.websocket_command({probatio.Required("type"): "portier/anlernen/abbrechen"})
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_anlernen_abbrechen(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    await p.anlernen_abbrechen()
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/einstellungen",
        probatio.Optional("aufbewahrung_tage"): probatio.All(int, probatio.Range(min=1, max=365)),
        probatio.Optional("fotos_bei"): [probatio.In(g.ARTEN)],
        probatio.Optional("benachrichtigen"): [str],
        probatio.Optional("benachrichtigen_bei"): [probatio.In(g.ARTEN)],
        probatio.Optional("schloss_foto"): probatio.In(g.SCHLOSS_FOTO),
        probatio.Optional("post_melden"): bool,
        probatio.Optional("klingel_laut"): bool,
        probatio.Optional("leise_ms"): probatio.All(int, probatio.Range(min=100, max=2000)),
        probatio.Optional("tuer_nachlauf"): probatio.All(int, probatio.Range(min=5, max=120)),
        probatio.Optional("alarm_leer"): bool,
        probatio.Optional("vorher_fotos"): bool,
        probatio.Optional("oeffnen_nur"): probatio.Any([str], None),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_einstellungen(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    e = p.verzeichnis.einstellungen
    if "aufbewahrung_tage" in msg:
        e.aufbewahrung_tage = msg["aufbewahrung_tage"]
    if "fotos_bei" in msg:
        e.fotos_bei = list(dict.fromkeys(msg["fotos_bei"]))
    if "benachrichtigen" in msg:
        # Ein gewähltes Handy, das gerade fehlt (etwa kurz nach dem Start), bleibt gewählt
        erlaubt = {*p.notify_dienste(), *e.benachrichtigen}
        e.benachrichtigen = [d for d in dict.fromkeys(msg["benachrichtigen"]) if d in erlaubt]
    if "benachrichtigen_bei" in msg:
        e.benachrichtigen_bei = list(dict.fromkeys(msg["benachrichtigen_bei"]))
    if "schloss_foto" in msg:
        e.schloss_foto = msg["schloss_foto"]
    if "post_melden" in msg:
        e.post_melden = msg["post_melden"]
    if "klingel_laut" in msg:
        e.klingel_laut = msg["klingel_laut"]
    if "leise_ms" in msg:
        e.leise_ms = msg["leise_ms"]
    if "tuer_nachlauf" in msg:
        e.tuer_nachlauf = msg["tuer_nachlauf"]
    if "alarm_leer" in msg:
        e.alarm_leer = msg["alarm_leer"]
    if "vorher_fotos" in msg:
        e.vorher_fotos = msg["vorher_fotos"]
    if "oeffnen_nur" in msg:
        nur = msg["oeffnen_nur"]
        bekannt = {b["id"] for b in await p.benutzer()}
        e.oeffnen_nur = None if nur is None else [b for b in dict.fromkeys(nur) if b in bekannt]
    p.einstellungen_geaendert()
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/anlage/schalten",
        probatio.Required("scharf"): bool,
        probatio.Optional("pin"): str,
    }
)
@websocket_api.async_response
@_mit_portier
async def ws_anlage_schalten(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    schalten = p.anlage.scharf_schalten if msg["scharf"] else p.anlage.unscharf_schalten
    await schalten(msg.get("pin"), Context(user_id=conn.user.id if conn.user else None))
    conn.send_result(msg["id"])


@websocket_api.websocket_command({probatio.Required("type"): "portier/anlage/auswahl"})
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_anlage_auswahl(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    conn.send_result(msg["id"], p.anlage.auswahl())


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/anlage/einstellungen",
        probatio.Optional("aktiv"): bool,
        probatio.Optional("testbetrieb"): bool,
        probatio.Optional("melder"): {str: bool},
        probatio.Optional("verzoegerung"): probatio.All(
            int, probatio.Range(min=0, max=a.VERZOEGERUNG_MAX)
        ),
        probatio.Optional("automatisch"): bool,
        probatio.Optional("pin"): probatio.Any(str, None),
        probatio.Optional("pin_scharf"): bool,
        probatio.Optional("dauer"): probatio.All(
            int, probatio.Range(min=a.DAUER_MIN, max=a.DAUER_MAX)
        ),
        probatio.Optional("licht"): bool,
        probatio.Optional("licht_ohne"): [str],
        probatio.Optional("lautsprecher"): [str],
        probatio.Optional("lautstaerke"): probatio.All(int, probatio.Range(min=5, max=100)),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_anlage_einstellungen(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    p.anlage.einstellen({k: v for k, v in msg.items() if k not in ("id", "type")})
    p.einstellungen_geaendert()
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "portier/anlage/test",
        probatio.Required("was"): probatio.In(("licht", "ton")),
        probatio.Required("an"): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_anlage_test(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    p.anlage.testen(msg["was"], msg["an"])
    conn.send_result(msg["id"])


@websocket_api.websocket_command(
    {probatio.Required("type"): "portier/ereignis/loeschen", probatio.Required("ereignis_id"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
@_mit_portier
async def ws_ereignis_loeschen(
    hass: HomeAssistant,
    conn: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    p: PortierCoordinator,
) -> None:
    await p.ereignis_loeschen(msg["ereignis_id"])
    conn.send_result(msg["id"])


@callback
def async_register(hass: HomeAssistant) -> None:
    for befehl in (
        ws_stand,
        ws_ereignisse,
        ws_ereignis,
        ws_abonnieren,
        ws_oeffnen,
        ws_schloss,
        ws_person_speichern,
        ws_person_loeschen,
        ws_finger_zuordnen,
        ws_finger_loesen,
        ws_finger_loeschen,
        ws_finger_aktion,
        ws_nuki,
        ws_auto_geraet,
        ws_auto_bewohner,
        ws_auto_einstellungen,
        ws_anlernen_start,
        ws_anlernen_abbrechen,
        ws_einstellungen,
        ws_ereignis_loeschen,
        ws_anlage_schalten,
        ws_anlage_auswahl,
        ws_anlage_einstellungen,
        ws_anlage_test,
    ):
        websocket_api.async_register_command(hass, befehl)
