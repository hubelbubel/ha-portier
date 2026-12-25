"""Liefert die Fotos des Protokolls; nur mit Anmeldung (das Panel signiert die Adresse)."""

from __future__ import annotations

import re

from aiohttp import web
from homeassistant.components.http import KEY_HASS, HomeAssistantView

from .const import BILD_URL, DOMAIN

ID = re.compile(r"([0-9a-f]{12})(?:_([1-9]))?(?:\.jpg)?")


class BildView(HomeAssistantView):
    url = BILD_URL + "/{ereignis_id}"
    name = "api:portier:bild"
    requires_auth = True

    async def get(self, request: web.Request, ereignis_id: str) -> web.StreamResponse:
        hass = request.app[KEY_HASS]
        treffer = ID.fullmatch(ereignis_id)
        if treffer is None:
            raise web.HTTPNotFound
        eintraege = hass.config_entries.async_loaded_entries(DOMAIN)
        if not eintraege:
            raise web.HTTPNotFound
        pfad = eintraege[0].runtime_data.bildpfad(treffer[1], int(treffer[2] or 0))
        if not await hass.async_add_executor_job(pfad.is_file):
            raise web.HTTPNotFound
        return web.FileResponse(pfad, headers={"Cache-Control": "private, max-age=86400"})
