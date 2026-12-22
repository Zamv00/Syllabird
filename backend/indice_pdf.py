"""Testo dei PDF della repo, salvato in .cache-pdf.json e preparato in sottofondo all'avvio del server.

Leggere tutti i PDF richiede qualche secondo: la ricerca usa solo quelli già pronti e intanto
il server legge gli altri.
"""

from __future__ import annotations

import json
import threading

from .base import DATI, ROOT, del_portale, nascosto, scrivi_atomico
from .pdf import pagine_pdf

CACHE = DATI / ".cache-pdf.json"
_lock = threading.Lock()
_indice = None  # percorso -> {"mtime": ..., "pagine": [testo di ogni pagina]}
_in_corso = False


def _carica() -> dict:
    global _indice
    if _indice is None:
        try:
            dati = json.loads(CACHE.read_text(encoding="utf-8"))
            _indice = dati if isinstance(dati, dict) else {}
        except (OSError, ValueError):
            _indice = {}
    return _indice


def file_pdf() -> list:
    """PDF della repo fuori dal portale e dalle cartelle nascoste."""
    return [p for p in ROOT.rglob("*") if p.suffix.lower() == ".pdf" and p.is_file()
            and not del_portale(p) and not any(nascosto(x) for x in p.relative_to(ROOT).parts)]


def pagine(p) -> list:
    """Testo delle pagine se il PDF è già pronto, altrimenti None."""
    with _lock:
        voce = _carica().get(p.relative_to(ROOT).as_posix())
    return voce["pagine"] if voce and voce.get("mtime") == p.stat().st_mtime else None


def da_preparare() -> int:
    with _lock:
        indice = _carica()
        return sum(1 for p in file_pdf() if (indice.get(p.relative_to(ROOT).as_posix()) or {}).get("mtime") != p.stat().st_mtime)


def _prepara():
    global _in_corso
    try:
        presenti = file_pdf()
        for p in presenti:
            rel, mtime = p.relative_to(ROOT).as_posix(), p.stat().st_mtime
            with _lock:
                if (_carica().get(rel) or {}).get("mtime") == mtime:
                    continue
            try:
                testo = pagine_pdf(p.read_bytes())
            except Exception:  # un PDF rovinato o strano non deve fermare gli altri: resta senza testo finché non cambia
                testo = []
            with _lock:
                _indice[rel] = {"mtime": mtime, "pagine": testo}
                scrivi_atomico(CACHE, json.dumps(_indice, ensure_ascii=False))
        with _lock:
            tenuti = {p.relative_to(ROOT).as_posix() for p in presenti}
            for rel in [r for r in _carica() if r not in tenuti]:  # PDF cancellati o spostati
                del _indice[rel]
            scrivi_atomico(CACHE, json.dumps(_indice, ensure_ascii=False))
    finally:
        _in_corso = False


def avvia_preparazione():
    """Legge in sottofondo i PDF nuovi o cambiati (una lettura alla volta)."""
    global _in_corso
    with _lock:
        if _in_corso:
            return
        _in_corso = True
    threading.Thread(target=_prepara, daemon=True).start()
