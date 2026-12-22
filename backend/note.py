"""Note rapide di una materia (Note.md nella sua cartella)."""

from __future__ import annotations

import re
from pathlib import Path

from .base import FILE_NOTE, LOCK_SCRITTURA, ROOT, leggi_testo, numero, safe_path, scrivi_atomico
from .materie import carica_materie

MAX_NOTE = 200_000  # caratteri
DA_FARE = re.compile(r"^\s*[-*+]\s+\[ \]", re.M)  # stessa regola di daFare() in web/js/note.js


def note_da_fare() -> dict:
    """{percorso materia: caselle "- [ ]" non spuntate} per ogni Note.md di Anno/Semestre/Materia."""
    out = {}
    for f in ROOT.glob("*/*/*/" + FILE_NOTE):
        n = len(DA_FARE.findall(leggi_testo(f)["testo"]))
        if n:
            out[f.parent.relative_to(ROOT).as_posix()] = n
    return out


def cartella_materia(rel) -> Path:
    """Cartella Anno/Semestre/Materia; una materia di materie.json può non averla ancora."""
    if not isinstance(rel, str):
        raise ValueError("serve \"materia\"")
    p = safe_path(rel)
    rel = p.relative_to(ROOT).as_posix()
    if len(rel.split("/")) != 3 or (not p.is_dir() and rel not in carica_materie()[0]):
        raise FileNotFoundError("materia non trovata")
    return p


def leggi_note(rel) -> dict:
    """{testo, mtime}: mtime 0 se Note.md non esiste ancora."""
    f = cartella_materia(rel) / FILE_NOTE
    if not f.is_file():
        return {"ok": True, "testo": "", "mtime": 0}
    return {"ok": True, "testo": leggi_testo(f)["testo"], "mtime": f.stat().st_mtime}


def api_note(data: dict) -> dict:
    """POST /api/note {materia, testo, mtime}: mtime è quello letto, per non sovrascrivere modifiche esterne."""
    f = cartella_materia(data.get("materia")) / FILE_NOTE
    testo, base = data.get("testo"), data.get("mtime")
    if not isinstance(testo, str):
        raise ValueError("serve \"testo\"")
    if len(testo) > MAX_NOTE:
        raise ValueError("note troppo lunghe (massimo %d caratteri)" % MAX_NOTE)
    if base is not None and not numero(base):
        raise ValueError("\"mtime\" non valido")
    with LOCK_SCRITTURA:
        attuale = f.stat().st_mtime if f.is_file() else 0
        if base is not None and abs(attuale - base) > 1e-6:
            risposta = leggi_note(data.get("materia"))
            risposta.update(ok=False, conflitto=True,
                            errore="Note.md è stato modificato fuori dal portale")
            return risposta
        if not testo.strip() and not f.is_file():
            return {"ok": True, "mtime": 0}
        f.parent.mkdir(parents=True, exist_ok=True)
        scrivi_atomico(f, testo.replace("\r\n", "\n"))
        return {"ok": True, "mtime": f.stat().st_mtime}
