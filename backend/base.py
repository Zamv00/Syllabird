"""Percorsi, tipi di file e funzioni comuni a tutto il server."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path, PureWindowsPath

from .cartella import PORTALE, cartella_dati

ROOT = cartella_dati()  # contiene Anno/Semestre/Materia
DATI = ROOT / ".dati"  # materie, programmi, studio, libretto, descrizioni

# Solo questi tipi vengono mostrati e aperti (niente .exe)
TIPI = {
    ".docx": "word", ".doc": "word", ".odt": "word",
    ".pdf": "pdf",
    ".pptx": "slide", ".ppt": "slide",
    ".xlsx": "excel", ".xls": "excel", ".csv": "excel",
    ".c": "codice", ".h": "codice", ".cpp": "codice", ".py": "codice",
    ".java": "codice", ".js": "codice",
    ".txt": "testo", ".md": "testo",
    ".png": "immagine", ".jpg": "immagine", ".jpeg": "immagine",
}

FILE_NOTE = "Note.md"
MAX_TESTO = 2 * 1024 * 1024  # oltre, il visualizzatore mostra solo l'inizio e un appunto non si salva

LOCK_SCRITTURA = threading.Lock()  # il server è multi-thread: una scrittura alla volta


def nascosto(nome: str) -> bool:
    return nome.startswith((".", "~$"))


def del_portale(p: Path) -> bool:
    """Il portale può stare dentro la cartella dei dati: i suoi file non sono appunti."""
    return ROOT in PORTALE.parents and (p == PORTALE or PORTALE in p.parents)


def safe_path(rel: str) -> Path:
    """Percorso dentro la cartella dei dati, mai nel portale o in cartelle nascoste."""
    if not isinstance(rel, str):
        raise ValueError("percorso non valido")
    # Prima di resolve(): su Windows un percorso di rete (//server/cartella) farebbe contattare quel server
    if PureWindowsPath(rel).anchor:
        raise PermissionError("percorso non consentito")
    p = (ROOT / rel).resolve()
    if p != ROOT and ROOT not in p.parents:
        raise PermissionError("percorso fuori dalla cartella dei dati")
    if del_portale(p) or any(x.startswith(".") for x in p.relative_to(ROOT).parts):
        raise PermissionError("percorso non consentito")
    return p


def e_file_note(rel: str) -> bool:
    """Note.md nella cartella di una materia: rel è "Anno/Semestre/Materia/Note.md"."""
    parti = rel.split("/")
    return len(parti) == 4 and parti[3] == FILE_NOTE


def in_cache(cache: dict, chiave, versione, calcola):
    """Valore calcolato una volta per versione (di solito la data di modifica del file)."""
    voce = cache.get(chiave)
    if voce is None or voce[0] != versione:
        voce = cache[chiave] = (versione, calcola())
    return voce[1]


def scrivi_atomico(p: Path, testo: str):
    """Scrive su un file temporaneo e lo sostituisce: il file non resta mai scritto a metà."""
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(testo)
    os.replace(tmp, p)


def nome_libero(p: Path) -> Path:
    """"file (2).pdf", "file (3).pdf"… il primo che non esiste."""
    n = 2
    while True:
        q = p.with_name("%s (%d)%s" % (p.stem, n, p.suffix))
        if not q.exists():
            return q
        n += 1


def riga_json(obj) -> str:
    """Oggetto su una riga, nello stile dei file JSON del portale: { "a": 1, "b": 2 }."""
    if isinstance(obj, dict) and obj:
        return "{ " + json.dumps(obj, ensure_ascii=False)[1:-1] + " }"
    return json.dumps(obj, ensure_ascii=False)


def numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def leggi_testo(p: Path) -> dict:
    """Testo di un file: UTF-8, altrimenti Windows-1252."""
    with p.open("rb") as f:
        dati = f.read(MAX_TESTO + 1)
    troncato = len(dati) > MAX_TESTO
    dati = dati[:MAX_TESTO]
    try:
        testo, codifica = dati.decode("utf-8-sig"), "UTF-8"
    except UnicodeDecodeError as e:
        if troncato and e.start >= len(dati) - 3:  # tagliato a metà di un carattere
            testo, codifica = dati[:e.start].decode("utf-8-sig", errors="replace"), "UTF-8"
        else:
            testo, codifica = dati.decode("cp1252", errors="replace"), "Windows-1252"
    return {"testo": testo.replace("\r\n", "\n"), "codifica": codifica, "troncato": troncato}
