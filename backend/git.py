"""Modifiche della repo non ancora salvate su GitHub (GET /api/git, sola lettura)."""

from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

from .base import ROOT

_GIT_CANDIDATI = [r"C:\Program Files\Git\cmd\git.exe", r"C:\msys64\usr\bin\git.exe"]
_cache: dict = {}


def _git(*args) -> str | None:
    """Output di un comando git nella repo, None se git manca o il comando fallisce."""
    git = shutil.which("git") or next((g for g in _GIT_CANDIDATI if Path(g).is_file()), None)
    if not git:
        return None
    try:
        r = subprocess.run([git, "-C", str(ROOT), *args], capture_output=True, timeout=10,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.decode("utf-8", errors="replace") if r.returncode == 0 else None


def _file_modificati(status: str) -> list:
    file, voci = [], iter(status.split("\0"))
    for v in voci:
        if len(v) < 4:
            continue
        xy, path = v[:2], v[3:]
        if "R" in xy or "C" in xy:
            next(voci, None)  # il percorso di origine è la voce successiva
        stato = "nuovo" if xy == "??" or "A" in xy else "eliminato" if "D" in xy else "rinominato" if "R" in xy else "modificato"
        file.append({"path": path, "stato": stato})
    return sorted(file, key=lambda f: f["path"].lower())


def stato_git() -> dict:
    """{disponibile, file: [{path, stato}], commit: [{hash, titolo}], ramo, remoto}; in cache 5 secondi."""
    if _cache and time.monotonic() - _cache["t"] < 5:
        return _cache["dati"]
    status = _git("status", "--porcelain=v1", "-z", "--untracked-files=all")
    if status is None:
        dati = {"disponibile": False}
    else:
        log = _git("log", "@{u}..HEAD", "--format=%h%x09%s")  # None se il ramo non ha un remoto
        dati = {"disponibile": True, "file": _file_modificati(status),
                "commit": [dict(zip(("hash", "titolo"), r.split("\t", 1))) for r in (log or "").splitlines() if "\t" in r],
                "ramo": (_git("rev-parse", "--abbrev-ref", "HEAD") or "").strip(), "remoto": log is not None}
    _cache.update(t=time.monotonic(), dati=dati)
    return dati
