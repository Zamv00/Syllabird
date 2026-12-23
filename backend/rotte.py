"""Richieste HTTP: pagina, file statici e API."""

from __future__ import annotations

import json
import mimetypes
import shutil
from urllib.parse import quote

from . import azioni
from .albero import albero
from .appunti import api_appunti
from .avanzamento import api_stato_argomento
from .backup import prepara_backup, scarica_backup
from .base import PORTALE, ROOT, TIPI, leggi_testo, safe_path
from .cestino import api_cestino, elenco_cestino
from .docx_html import docx_html, docx_media
from .docx_md import api_converti
from .gestione_materie import api_materie
from .libretto import api_libretto
from .http_comune import FIRMA, MAX_RICHIESTA, HandlerComune, NonTrovato, file_web
from .importa import importa
from .esempio import api_esempio
from .git import stato_git
from .note import api_note, leggi_note
from .pptx import slide_pptx
from .programma import api_programma, leggi_programma
from .studio import api_livello
from .versioni import carica_versioni
from .ricerca import cerca_nel_testo
from .rinomina import api_rinomina
from .word import APPUNTI, righe_appunto

TIPI_FILE = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
TESTO_SEMPLICE = {".c", ".h", ".cpp", ".py", ".java", ".js", ".md", ".txt", ".csv"}

# POST che scrivono file della repo: percorso -> funzione(dati) -> risposta
ENDPOINT_SCRITTURA = {
    "/api/programma": api_programma,
    "/api/programma/stato": api_stato_argomento,
    "/api/studio/livello": api_livello,
    "/api/note": api_note,
    "/api/materie": api_materie,
    "/api/libretto": api_libretto,
    "/api/converti": api_converti,
    "/api/appunti": api_appunti,
    "/api/rinomina": api_rinomina,
    "/api/cestino": api_cestino,
    "/api/backup": prepara_backup,
    "/api/esempio": api_esempio,
}


def _file_repo(rel: str, tipi=None):
    """File della repo di un tipo ammesso; tipi limita a estensioni (".docx") o categorie ("codice")."""
    try:
        p = safe_path(rel)
    except PermissionError:
        raise NonTrovato
    ext = p.suffix.lower()
    if not p.is_file() or ext not in TIPI or (tipi and ext not in tipi and TIPI[ext] not in tipi):
        raise NonTrovato
    return p


class Handler(HandlerComune):
    def _get(self, percorso: str, q: dict):
        if percorso in ("/", "/index.html"):
            return self._statico(PORTALE / "index.html")
        if percorso.startswith("/web/"):
            return self._statico(file_web(percorso))
        if percorso == "/api/ping":
            return self._json({"app": FIRMA})
        if percorso == "/api/versioni":
            return self._json(carica_versioni())
        if percorso == "/api/albero":
            return self._json(albero())
        if percorso == "/api/cerca":
            return self._json(cerca_nel_testo(q.get("q", "")[:200]))
        if percorso == "/api/git":
            return self._json(stato_git())
        if percorso == "/api/note":
            return self._json(leggi_note(q.get("materia", "")))
        if percorso == "/api/cestino":
            return self._json({"appunti": elenco_cestino()})
        if percorso == "/api/backup":
            return scarica_backup(self._scarica)
        if percorso == "/api/programma":
            return self._json(leggi_programma(q.get("materia", "")))
        if percorso == "/api/testo":
            p = _file_repo(q.get("p", ""), ("codice", "testo"))
            return self._json(dict(leggi_testo(p), mtime=p.stat().st_mtime))
        if percorso == "/api/testo-appunto":  # testo semplice di un Word o di un Markdown, per l'AI
            p = _file_repo(q.get("p", ""), APPUNTI)
            mtime = p.stat().st_mtime
            return self._json({"testo": "\n".join(righe_appunto(p, mtime)), "mtime": mtime})
        if percorso == "/api/docx":
            p = _file_repo(q.get("p", ""), (".docx",))
            return self._json(docx_html(p, p.relative_to(ROOT).as_posix()))
        if percorso == "/api/pptx":
            return self._json({"slide": slide_pptx(_file_repo(q.get("p", ""), {".pptx"}))})
        if percorso == "/api/docx-media":
            dati, ctype = docx_media(_file_repo(q.get("p", ""), (".docx",)), q.get("m", ""))
            return self._send(200, dati, ctype)
        if percorso == "/file":  # il file al browser, ad esempio per vedere un PDF
            p = _file_repo(q.get("p", ""))
            ctype = "text/plain; charset=utf-8" if p.suffix.lower() in TESTO_SEMPLICE else TIPI_FILE.get(p.suffix.lower()) or mimetypes.guess_type(p.name)[0] or "application/octet-stream"
            return self._send(200, p.read_bytes(), ctype, {"Content-Disposition": "inline; filename*=UTF-8''" + quote(p.name)})
        raise NonTrovato

    def _post(self, percorso: str, q: dict, lunghezza: int):
        if percorso == "/api/importa":
            return self._json(importa(q.get("materia"), q.get("cartella"), q.get("nome"),
                                      q.get("se_esiste", "chiedi"), self._leggi, lunghezza))
        if lunghezza > MAX_RICHIESTA:
            return self._json({"ok": False, "errore": "richiesta troppo grande"}, 413)
        data = json.loads(self._leggi(lunghezza) or b"{}")
        if not isinstance(data, dict):
            raise ValueError("richiesta non valida")
        if percorso in ENDPOINT_SCRITTURA:
            return self._json(ENDPOINT_SCRITTURA[percorso](data))
        self._json(self._azione(percorso, safe_path(data.get("path", ""))))

    def _azione(self, percorso: str, p) -> dict:
        if percorso == "/api/apri":
            if not (p.is_dir() or (p.is_file() and p.suffix.lower() in TIPI)):
                raise FileNotFoundError
            azioni.apri(p)
        elif percorso == "/api/mostra":
            if not p.exists():
                raise FileNotFoundError
            azioni.mostra(p)
        elif percorso == "/api/esegui":
            if not p.is_file() or p.suffix.lower() != ".c":
                raise FileNotFoundError("si possono eseguire solo file .c")
            return azioni.compila_ed_esegui(p)
        else:
            raise FileNotFoundError("endpoint sconosciuto")
        return {"ok": True}

    def _scarica(self, p, nome: str):
        """Un file grande, un pezzo alla volta."""
        with p.open("rb") as f:
            self.send_response(200)
            for k, v in (("Content-Type", "application/zip"), ("Content-Length", str(p.stat().st_size)), ("Cache-Control", "no-store"),
                         ("X-Content-Type-Options", "nosniff"), ("Content-Disposition", "attachment; filename*=UTF-8''" + quote(nome))):
                self.send_header(k, v)
            self.end_headers()
            shutil.copyfileobj(f, self.wfile, 2**20)
