"""Albero dei file della repo con configurazione, avanzamento e studio (GET /api/albero)."""

from __future__ import annotations

import json
import os

from .avanzamento import calcola_avanzamento
from .base import DATI, ROOT, TIPI, del_portale, e_file_note, nascosto
from .cestino import elenco_cestino
from .codice_c import commento_iniziale, descrizione_da_codice
from .esempio import materia_esempio
from .libretto import carica_libretto
from .materie import ANNI, SEMESTRI, carica_materie
from .note import note_da_fare
from .studio import carica_studio
from .word import APPUNTI, sezioni_appunto

DESCRIZIONI = DATI / "descrizioni.json"


def carica_descrizioni() -> dict:
    try:
        return json.loads(DESCRIZIONI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _file(entry, rel: str, descrizioni: dict) -> dict:
    """Un file con la sua descrizione: descrizioni.json > commento iniziale > descrizione dal codice C."""
    p, st = ROOT / rel, entry.stat()
    ext = os.path.splitext(entry.name)[1].lower()
    desc, auto = descrizioni.get(rel, ""), False
    if not desc and TIPI[ext] == "codice":
        desc = commento_iniziale(p, st.st_mtime)
    if not desc and ext in (".c", ".h"):
        desc = descrizione_da_codice(p, st.st_mtime)
        auto = bool(desc)
    return {"nome": os.path.splitext(entry.name)[0], "ext": ext.lstrip("."), "tipo": TIPI[ext], "path": rel,
            "mtime": st.st_mtime, "size": st.st_size, "desc": desc, "desc_auto": auto,
            "sezioni": sezioni_appunto(p, st.st_mtime) if ext in APPUNTI else []}


def scan(cartella, rel: str = "", descrizioni: dict | None = None) -> dict:
    """Albero {nome, path, files[], cartelle[]}; le cartelle senza file non compaiono."""
    if descrizioni is None:
        descrizioni = carica_descrizioni()
    files, cartelle = [], []
    try:
        voci = sorted(os.scandir(cartella), key=lambda e: e.name.lower())
    except OSError:  # cartella non leggibile: le altre si vedono lo stesso
        voci = []
    for entry in voci:
        figlio = rel + "/" + entry.name if rel else entry.name
        if nascosto(entry.name) or del_portale(ROOT / figlio) or e_file_note(figlio):
            continue
        if entry.is_dir():
            sotto = scan(entry.path, figlio, descrizioni)
            if sotto["files"] or sotto["cartelle"]:
                cartelle.append(sotto)
        elif os.path.splitext(entry.name)[1].lower() in TIPI:
            try:
                files.append(_file(entry, figlio, descrizioni))
            except OSError:  # sparito o non leggibile proprio adesso
                continue
    return {"nome": os.path.basename(cartella) if rel else ROOT.name, "path": rel, "files": files, "cartelle": cartelle}


def albero() -> dict:
    out = scan(ROOT)
    out["config_materie"], out["avvisi"] = carica_materie()
    out["anni"], out["semestri"] = ANNI, SEMESTRI
    out["estensioni"] = sorted(TIPI)  # file che si possono importare
    out["avanzamento"], avvisi = calcola_avanzamento()
    studio, avvisi_studio = carica_studio()
    out["studio"] = {"preparazione": studio["preparazione"]}
    out["note_da_fare"] = note_da_fare()
    out["esempio"] = materia_esempio()
    out["cestino"] = len(elenco_cestino())
    out["libretto"], avvisi_libretto = carica_libretto()
    out["avvisi"] += avvisi_libretto
    out["avvisi"] += avvisi + avvisi_studio
    return out
