"""Rinomina un file di una materia (POST /api/rinomina), insieme ai dati salvati con il suo percorso."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from urllib.parse import unquote

from .albero import DESCRIZIONI, carica_descrizioni
from .base import FILE_NOTE, LOCK_SCRITTURA, ROOT, TIPI, e_file_note, leggi_testo, nascosto, safe_path, scrivi_atomico
from .importa import MAX_NOME_FILE
from .materie import errore_nome
from .programma import rinomina_escluso

LINK = re.compile(r"\]\(([^)\s]+)\)")


def _file(rel) -> Path:
    if not isinstance(rel, str):
        raise ValueError("serve \"path\"")
    p = safe_path(rel)
    rel = p.relative_to(ROOT).as_posix()
    if len(rel.split("/")) < 4 or p.suffix.lower() not in TIPI or nascosto(p.name) or e_file_note(rel):
        raise ValueError("Questo file non si può rinominare dal portale")
    return p


def _nuovo(p: Path, nome) -> Path:
    """Percorso con il nome nuovo; l'estensione resta quella del file, anche se viene riscritta nel nome."""
    if not isinstance(nome, str):
        raise ValueError("serve \"nome\"")
    nome = nome.strip()
    if nome.lower().endswith(p.suffix.lower()):
        nome = nome[:-len(p.suffix)].strip()
    err = errore_nome(nome, "il nome del file", MAX_NOME_FILE - len(p.suffix))
    if err:
        raise ValueError(err)
    nuovo = p.with_name(nome + p.suffix)
    if len(p.relative_to(ROOT).parts) == 4 and nuovo.name.lower() == FILE_NOTE.lower():
        raise ValueError("Note.md è il file delle note della materia: scegli un altro nome")
    return nuovo


def _collegato_da(p: Path) -> list:
    """Appunti Markdown della stessa materia con un link o un'immagine che porta al file."""
    materia = ROOT.joinpath(*p.relative_to(ROOT).parts[:3])
    cercato, out = os.path.normcase(str(p)), []
    for md in sorted(materia.rglob("*.md")):
        if md == p or any(nascosto(x) for x in md.relative_to(ROOT).parts):
            continue
        try:
            testo = leggi_testo(md)["testo"]
        except OSError:
            continue
        if any(os.path.normcase(os.path.normpath("%s/%s" % (md.parent, unquote(link)))) == cercato for link in LINK.findall(testo)):
            out.append(md.name)
    return out


def _sposta_descrizione(vecchio: str, nuovo: str):
    descrizioni = carica_descrizioni()
    if vecchio in descrizioni:
        descrizioni.pop(nuovo, None)  # rimasta da un file che non c'è più
        dati = {nuovo if k == vecchio else k: v for k, v in descrizioni.items()}
        scrivi_atomico(DESCRIZIONI, json.dumps(dati, ensure_ascii=False, indent=2) + "\n")


def api_rinomina(data: dict) -> dict:
    """POST {path, nome, forza}: {ok, path} oppure {ok: false, collegato: true} se dei link smetterebbero di funzionare."""
    p = _file(data.get("path"))
    nuovo = _nuovo(p, data.get("nome"))
    with LOCK_SCRITTURA:
        if not p.is_file():
            raise FileNotFoundError("Il file non esiste più: è stato spostato o eliminato")
        if nuovo.exists() and not nuovo.samefile(p):  # solo maiuscole diverse: stesso file su Windows
            raise ValueError("Esiste già un file \"%s\"" % nuovo.name)
        appunti = [] if nuovo.name == p.name or data.get("forza") is True else _collegato_da(p)
        if appunti:
            return {"ok": False, "collegato": True, "errore": "C'è un link a questo file in %s%s: con un altro nome non funzionerà più"
                                                              % (", ".join(appunti[:3]), ", …" if len(appunti) > 3 else "")}
        vecchio_rel, nuovo_rel = p.relative_to(ROOT).as_posix(), nuovo.relative_to(ROOT).as_posix()
        p.rename(nuovo)
        try:
            rinomina_escluso(vecchio_rel, nuovo_rel)
            _sposta_descrizione(vecchio_rel, nuovo_rel)
        except (OSError, ValueError):
            nuovo.rename(p)  # niente a metà
            raise
    return {"ok": True, "path": nuovo_rel}
