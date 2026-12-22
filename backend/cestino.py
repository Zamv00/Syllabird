"""Cestino degli appunti Markdown eliminati: GET e POST /api/cestino.

Ogni appunto sta in .dati/cestino/<data-ora>/, con il file e un info.json che ricorda da dove viene.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import shutil
from pathlib import Path

from .base import DATI, LOCK_SCRITTURA, ROOT, nome_libero, safe_path, scrivi_atomico

CESTINO = DATI / "cestino"
ID = re.compile(r"\d{8}-\d{6}(-\d+)?")


def metti_nel_cestino(p: Path) -> str:
    """Da chiamare sotto LOCK_SCRITTURA. Prima info.json e poi il file: un'interruzione non lo lascia senza percorso."""
    adesso = datetime.datetime.now()
    base = adesso.strftime("%Y%m%d-%H%M%S")
    CESTINO.mkdir(parents=True, exist_ok=True)
    voce, n = base, 2
    while (CESTINO / voce).exists():
        voce, n = "%s-%d" % (base, n), n + 1
    cartella = CESTINO / voce
    cartella.mkdir()
    try:
        info = {"path": p.relative_to(ROOT).as_posix(), "data": adesso.isoformat(timespec="seconds")}
        scrivi_atomico(cartella / "info.json", json.dumps(info, ensure_ascii=False) + "\n")
        os.replace(p, cartella / p.name)
    except OSError:
        shutil.rmtree(cartella, ignore_errors=True)
        raise
    return voce


def _voce(voce) -> tuple:
    """(cartella, file eliminato, info) di una voce del cestino."""
    if not isinstance(voce, str) or not ID.fullmatch(voce):
        raise ValueError("voce del cestino non valida")
    cartella = CESTINO / voce
    try:
        info = json.loads((cartella / "info.json").read_text(encoding="utf-8"))
        file = cartella / info["path"].split("/")[-1]
        if file.suffix.lower() == ".md" and file.is_file():
            return cartella, file, info
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    raise FileNotFoundError("L'appunto non è più nel cestino")


def elenco_cestino() -> list:
    """Dal più recente. Una voce rovinata non compare, ma i suoi file restano nella cartella."""
    out = []
    try:
        voci = sorted(os.listdir(str(CESTINO)), reverse=True)
    except OSError:
        return out
    for v in voci:
        try:
            _, file, info = _voce(v)
            out.append({"id": v, "path": info["path"], "data": str(info.get("data", "")), "size": file.stat().st_size})
        except (OSError, ValueError):
            continue
    return out


def _ripristina(voce) -> dict:
    cartella, file, info = _voce(voce)
    p = safe_path(info["path"])
    if len(p.relative_to(ROOT).parts) < 4:
        raise ValueError("Il percorso originale dell'appunto non è valido")
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        p = nome_libero(p)
    os.replace(file, p)
    shutil.rmtree(cartella, ignore_errors=True)
    return {"ok": True, "path": p.relative_to(ROOT).as_posix()}


def api_cestino(data: dict) -> dict:
    """POST {azione: "ripristina" | "elimina", id} oppure {azione: "svuota"}."""
    azione = data.get("azione")
    with LOCK_SCRITTURA:
        if azione == "ripristina":
            return _ripristina(data.get("id"))
        if azione == "elimina":
            shutil.rmtree(_voce(data.get("id"))[0])
        elif azione == "svuota":
            for v in elenco_cestino():
                shutil.rmtree(CESTINO / v["id"])
        else:
            raise ValueError("azione non valida")
    return {"ok": True}
