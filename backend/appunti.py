"""Appunti Markdown scritti nel portale: crea, salva, rinomina, elimina (POST /api/appunti)."""

from __future__ import annotations

from pathlib import Path

from .base import LOCK_SCRITTURA, MAX_TESTO, ROOT, e_file_note, numero, safe_path, scrivi_atomico
from .cestino import metti_nel_cestino
from .importa import MAX_NOME_FILE, destinazione
from .materie import errore_nome


def _appunto(rel) -> Path:
    """Un .md dentro una materia, ma non Note.md (le note rapide hanno /api/note)."""
    if not isinstance(rel, str):
        raise ValueError("serve \"path\"")
    p = safe_path(rel)
    rel = p.relative_to(ROOT).as_posix()
    if p.suffix.lower() != ".md" or len(rel.split("/")) < 4 or e_file_note(rel):
        raise ValueError("non è un appunto Markdown")
    return p


def _nome(data) -> str:
    """Nome dell'appunto senza ".md"."""
    nome = data.get("nome")
    if not isinstance(nome, str):
        raise ValueError("serve \"nome\"")
    nome = nome.strip()
    if nome.lower().endswith(".md"):
        nome = nome[:-3].strip()
    err = errore_nome(nome, "il nome dell'appunto", MAX_NOME_FILE - 3)
    if err:
        raise ValueError(err)
    return nome


def _rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def _crea(data) -> dict:
    nome = _nome(data)
    p = destinazione(data.get("materia"), data.get("cartella"), nome + ".md")
    with LOCK_SCRITTURA:
        if p.exists():
            raise ValueError("Esiste già un file \"%s\"" % p.name)
        p.parent.mkdir(parents=True, exist_ok=True)
        scrivi_atomico(p, "# %s\n\n" % nome)
        return {"ok": True, "path": _rel(p), "mtime": p.stat().st_mtime}


def _salva(data) -> dict:
    """mtime è quello letto: se il file è cambiato fuori dal portale non si sovrascrive, salvo "forza"."""
    p = _appunto(data.get("path"))
    testo, base = data.get("testo"), data.get("mtime")
    if not isinstance(testo, str):
        raise ValueError("serve \"testo\"")
    if len(testo.encode("utf-8")) > MAX_TESTO:
        raise ValueError("Appunto troppo grande (massimo %d MB): dividilo in più appunti" % (MAX_TESTO // 2**20))
    if not numero(base):
        raise ValueError("\"mtime\" non valido")
    with LOCK_SCRITTURA:
        if not p.is_file():
            raise FileNotFoundError("L'appunto non esiste più: è stato spostato o eliminato")
        if abs(p.stat().st_mtime - base) > 1e-6 and data.get("forza") is not True:
            return {"ok": False, "conflitto": True, "errore": "%s è stato modificato fuori dal portale" % p.name}
        scrivi_atomico(p, testo.replace("\r\n", "\n"))
        return {"ok": True, "mtime": p.stat().st_mtime}


def _rinomina(data) -> dict:
    p = _appunto(data.get("path"))
    nuovo = p.with_name(_nome(data) + ".md")
    with LOCK_SCRITTURA:
        if not p.is_file():
            raise FileNotFoundError("L'appunto non esiste più")
        if nuovo.exists() and nuovo.name.lower() != p.name.lower():  # solo maiuscole diverse: stesso file su Windows
            raise ValueError("Esiste già un file \"%s\"" % nuovo.name)
        p.rename(nuovo)
        return {"ok": True, "path": _rel(nuovo)}


def _elimina(data) -> dict:
    """Nel cestino va solo il file .md: le immagini incollate restano nella loro cartella."""
    p = _appunto(data.get("path"))
    with LOCK_SCRITTURA:
        return {"ok": True, "cestino": metti_nel_cestino(p) if p.is_file() else None}


AZIONI = {"crea": _crea, "salva": _salva, "rinomina": _rinomina, "elimina": _elimina}


def api_appunti(data: dict) -> dict:
    azione = AZIONI.get(data.get("azione"))
    if not azione:
        raise ValueError("azione non valida")
    return azione(data)
