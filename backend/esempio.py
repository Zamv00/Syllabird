"""Materia di esempio (portale/esempio/): POST /api/esempio la aggiunge o la toglie.

.dati/esempio.json ricorda i file copiati e la loro impronta: si toglie solo ciò che nessuno ha modificato.
"""

from __future__ import annotations

import datetime
import hashlib
import json

from . import gestione_materie, programma, studio
from .avanzamento import PROGRAMMI
from .base import DATI, LOCK_SCRITTURA, PORTALE, ROOT, safe_path, scrivi_atomico
from .materie import MATERIE

ORIGINE = PORTALE / "esempio"
SEGNO = DATI / "esempio.json"


def _impronta(dati: bytes) -> str:
    return hashlib.sha1(dati).hexdigest()


def _segno() -> dict | None:
    try:
        segno = json.loads(SEGNO.read_text(encoding="utf-8"))
        if isinstance(segno["file"], dict) and safe_path(segno["materia"]).is_dir() and len(segno["materia"].split("/")) == 3:
            return segno
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def materia_esempio() -> str | None:
    segno = _segno()
    return segno["materia"] if segno else None


def _aggiungi() -> str:
    if _segno():
        raise ValueError("La materia di esempio c'è già")
    dati = json.loads((ORIGINE / "esempio.json").read_text(encoding="utf-8"))
    file = {f.relative_to(ORIGINE).as_posix(): f.read_bytes() for f in ORIGINE.rglob("*") if f.is_file() and f.name != "esempio.json"}
    materia = gestione_materie.api_materie(dict(dati["materia"], azione="crea"))["materia"]
    with LOCK_SCRITTURA:
        scrivi_atomico(SEGNO, json.dumps({"materia": materia, "file": {n: _impronta(b) for n, b in file.items()}}, ensure_ascii=False, indent=2) + "\n")
    try:
        for nome, contenuto in file.items():
            p = ROOT / materia / nome
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(contenuto)
        oggi = datetime.date.today()
        for s in dati["scadenze"]:
            data = (oggi + datetime.timedelta(days=s["tra_giorni"])).isoformat()
            gestione_materie.api_materie(dict(s, azione="aggiungi-scadenza", materia=materia, data=data))
        argomenti = [{"id": None, "area": a["area"], "nome": a["nome"], "chiavi": a.get("chiavi", [])} for a in dati["argomenti"]]
        programma.api_programma({"materia": materia, "firma": programma.leggi_programma(materia)["firma"], "argomenti": argomenti})
        for a in dati["argomenti"]:
            if a.get("livello"):
                studio.api_livello({"materia": materia, "argomento": a["nome"], "livello": a["livello"]})
    except Exception:
        _togli()  # niente a metà
        raise
    return materia


def _controlla(segno: dict):
    """Solleva se nella cartella c'è un file nuovo o modificato."""
    cartella = ROOT / segno["materia"]
    cambiati = sorted(n for n in (f.relative_to(cartella).as_posix() for f in cartella.rglob("*") if f.is_file())
                      if n != ".gitkeep" and segno["file"].get(n) != _impronta((cartella / n).read_bytes()))
    if cambiati:
        raise ValueError("Nella materia di esempio ci sono file tuoi o modificati (%s%s): spostali o eliminali prima"
                         % (", ".join(cambiati[:3]), ", …" if len(cambiati) > 3 else ""))


def _togli():
    segno = _segno()
    if not segno:
        raise ValueError("La materia di esempio non c'è più")
    materia = segno["materia"]
    _controlla(segno)
    programma.api_programma({"materia": materia, "firma": programma.leggi_programma(materia)["firma"], "argomenti": []})
    with LOCK_SCRITTURA:
        _controlla(segno)
        for nome in segno["file"]:
            if (ROOT / materia / nome).is_file():
                (ROOT / materia / nome).unlink()
    gestione_materie.api_materie({"azione": "elimina", "materia": materia})
    with LOCK_SCRITTURA:
        SEGNO.unlink()
        # se non c'era altro, i file dei dati tornano a non esistere
        for p, vuoto in ((MATERIE, {"_info": gestione_materie.INFO}), (PROGRAMMI, {"_info": programma.INFO}),
                         (studio.STUDIO, {"_info": studio.INFO, "preparazione": {}})):
            if p.is_file() and json.loads(p.read_text(encoding="utf-8")) == vuoto:
                p.unlink()


def api_esempio(data: dict) -> dict:
    """POST {azione: "aggiungi" | "togli"}."""
    if data.get("azione") == "aggiungi":
        return {"ok": True, "materia": _aggiungi()}
    if data.get("azione") == "togli":
        _togli()
        return {"ok": True}
    raise ValueError("azione non valida")
