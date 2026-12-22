"""Pagina di benvenuto, quando la cartella dei dati va ancora scelta.

Gli altri moduli leggono la cartella appena vengono importati: qui si importano solo dopo la scelta, in attiva().
"""

from __future__ import annotations

import json
import threading

from . import cartella
from .http_comune import FIRMA, MAX_RICHIESTA, HandlerComune, file_web

_lock = threading.Lock()


def attiva(server):
    """Da qui in poi il server risponde come portale, sulla stessa porta."""
    from .base import DATI
    from .indice_pdf import avvia_preparazione
    from .rotte import Handler
    DATI.mkdir(exist_ok=True)
    server.RequestHandlerClass = Handler
    avvia_preparazione()  # testo dei PDF per la ricerca, in sottofondo


class Benvenuto(HandlerComune):
    def _get(self, percorso: str, q: dict):
        if percorso == "/api/ping":
            return self._json({"app": FIRMA})
        if percorso == "/api/cartella":
            return self._json({"motivo": cartella.da_scegliere(), "attuale": str(cartella.cartella_dati()), "proposta": str(cartella.proposta())})
        if percorso.startswith("/web/"):
            return self._statico(file_web(percorso))
        self._statico(cartella.PORTALE / "benvenuto.html")

    def _post(self, percorso: str, q: dict, lunghezza: int):
        if percorso != "/api/cartella" or lunghezza > MAX_RICHIESTA:
            raise ValueError("richiesta non valida")
        data = json.loads(self._leggi(lunghezza) or b"{}")
        with _lock:
            if data.get("riprova") is True:
                risposta = {"ok": not cartella.da_scegliere(), "errore": "La cartella non si trova ancora"}
            else:
                risposta = cartella.scegli(data.get("cartella"), data.get("conferma") is True)
            if risposta["ok"] and self.server.RequestHandlerClass is Benvenuto:
                attiva(self.server)
        self._json(risposta)
