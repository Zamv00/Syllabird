"""Importa un file in una materia (POST /api/importa: il corpo è il file)."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from .base import FILE_NOTE, LOCK_SCRITTURA, ROOT, TIPI, nome_libero
from .materie import MAX_NOME, errore_nome
from .note import cartella_materia

MAX_FILE = 200 * 1024 * 1024
MAX_NOME_FILE = 150
MAX_SOTTOCARTELLE = 4
SE_ESISTE = ("chiedi", "sostituisci", "tieni")


def _controlla(nome, cosa, massimo=MAX_NOME):
    err = errore_nome(nome, cosa, massimo)
    if err:
        raise ValueError(err)
    return nome.strip()


def destinazione(materia, cartella, nome) -> Path:
    """Percorso del file nella materia; cartella è relativa alla materia, es. "Esercizi/Liste"."""
    base = cartella_materia(materia)
    parti = [x for x in (cartella or "").replace("\\", "/").split("/") if x.strip()]
    if len(parti) > MAX_SOTTOCARTELLE:
        raise ValueError("Troppe sottocartelle (massimo %d)" % MAX_SOTTOCARTELLE)
    parti = [_controlla(x, "il nome della cartella") for x in parti]
    nome = _controlla(nome, "il nome del file", MAX_NOME_FILE)
    if Path(nome).suffix.lower() not in TIPI:
        raise ValueError("Tipo di file non ammesso: %s" % (Path(nome).suffix or "senza estensione"))
    if not parti and nome.lower() == FILE_NOTE.lower():
        raise ValueError("%s è il file delle note della materia: rinomina il file" % FILE_NOTE)
    return base.joinpath(*parti, nome)


def importa(materia, cartella, nome, se_esiste, leggi, lunghezza: int) -> dict:
    """Scrive il file letto con leggi(n) in un temporaneo, poi lo mette al suo posto."""
    if se_esiste not in SE_ESISTE:
        raise ValueError("\"se_esiste\" non valido")
    if lunghezza > MAX_FILE:
        raise ValueError("File troppo grande (massimo %d MB)" % (MAX_FILE // 2**20))
    p = destinazione(materia, cartella, nome)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.parent / (".importa-%s.tmp" % uuid.uuid4().hex)  # nascosto: non compare nel portale
    try:
        with open(tmp, "wb") as f:
            resto = lunghezza
            while resto:
                dati = leggi(min(resto, 2**20))
                if not dati:
                    raise ValueError("Caricamento interrotto")
                f.write(dati)
                resto -= len(dati)
        with LOCK_SCRITTURA:
            if p.exists():
                if se_esiste == "chiedi":
                    return {"ok": False, "esiste": True, "errore": "Esiste già un file \"%s\"" % p.name}
                if se_esiste == "tieni" or not p.is_file():
                    p = nome_libero(p)
            os.replace(tmp, p)
    finally:
        if tmp.exists():
            tmp.unlink()
    return {"ok": True, "path": p.relative_to(ROOT).as_posix()}
