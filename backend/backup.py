"""Backup dei dati in un file zip: POST /api/backup lo prepara, GET /api/backup lo scarica.

Lo zip si scrive in un file temporaneo: non occupa memoria e se qualcosa va storto si sa prima di scaricare.
"""

from __future__ import annotations

import atexit
import datetime
import os
import shutil
import tempfile
import threading
import time
import zipfile
from pathlib import Path

from .base import DATI, PORTALE, ROOT, del_portale, nascosto
from .materie import carica_materie

GIA_COMPRESSI = {".docx", ".pptx", ".xlsx", ".odt", ".pdf", ".png", ".jpg", ".jpeg"}

_lock = threading.Lock()  # un backup alla volta
_pronto = None  # Path dello zip da scaricare


def _cartelle() -> list:
    """Le cartelle da salvare. Se l'app sta accanto ai dati si prendono solo quelle con delle materie."""
    if ROOT not in PORTALE.parents:
        return [ROOT]
    prime = {p.split("/")[0] for p in carica_materie()[0]} | {
        c.name for c in ROOT.iterdir() if c.is_dir() and not nascosto(c.name) and not del_portale(c) and any(x.is_dir() for x in c.glob("*/*"))}
    return [ROOT / c for c in sorted(prime) if (ROOT / c).is_dir()] + ([DATI] if DATI.is_dir() else [])


def _contenuto():
    """(percorso, nome nello zip) di file e cartelle, senza cache, file temporanei e cartelle nascoste (.git…)."""
    for inizio in _cartelle():
        for cartella, sotto, file in os.walk(str(inizio)):
            qui = Path(cartella)
            sotto[:] = sorted(d for d in sotto if (not nascosto(d) or qui / d == DATI) and not del_portale(qui / d))
            if qui != ROOT:
                yield qui, qui.relative_to(ROOT).as_posix() + "/"
            for nome in sorted(file):
                if nome == ".gitkeep" or not (nascosto(nome) or nome.endswith(".tmp")):
                    yield qui / nome, (qui / nome).relative_to(ROOT).as_posix()


def _elimina_pronto():
    global _pronto
    if _pronto:
        try:
            _pronto.unlink()
        except OSError:
            pass
        _pronto = None


atexit.register(_elimina_pronto)


def prepara_backup(data: dict) -> dict:
    global _pronto
    saltati, n = [], 0
    with _lock:
        _elimina_pronto()
        fd, tmp = tempfile.mkstemp(prefix="syllabird-", suffix=".zip")
        try:
            with os.fdopen(fd, "wb") as f, zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
                for p, nome in _contenuto():
                    if nome.endswith("/"):
                        z.writestr(zipfile.ZipInfo(nome), b"")
                        continue
                    try:
                        origine = p.open("rb")
                    except OSError:
                        saltati.append(nome)
                        continue
                    with origine:
                        st = os.fstat(origine.fileno())
                        info = zipfile.ZipInfo(nome, max(time.localtime(st.st_mtime)[:6], (1980, 1, 1, 0, 0, 0)))
                        info.compress_type = zipfile.ZIP_STORED if p.suffix.lower() in GIA_COMPRESSI else zipfile.ZIP_DEFLATED
                        info.file_size = st.st_size  # oltre 2 GB serve il formato zip64
                        with z.open(info, "w") as dentro:
                            shutil.copyfileobj(origine, dentro, 2**20)
                    n += 1
        except BaseException:
            os.unlink(tmp)
            raise
        _pronto = Path(tmp)
    return {"ok": True, "file": n, "size": _pronto.stat().st_size, "saltati": saltati}


def scarica_backup(invia):
    """invia(percorso, nome del file) con lo zip preparato, che poi si elimina."""
    with _lock:
        if not _pronto:
            raise FileNotFoundError("Il backup non è pronto: riprova dalla home")
        try:
            invia(_pronto, "Syllabird %s.zip" % datetime.date.today().isoformat())
        finally:
            _elimina_pronto()
