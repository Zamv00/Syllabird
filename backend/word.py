"""Testo degli appunti (Word e Markdown): righe, sezioni e normalizzazione."""

from __future__ import annotations

import re
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from .base import in_cache, leggi_testo
from .http_comune import ERRORI_OFFICE

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SEZIONE = re.compile(r"^(?:\d+\.\d+\s*[-–.]?\s*|–\s*)(?=[A-ZÀ-Ý])(.{3,80})$")  # "1.2-Titolo della sezione"
TITOLO_MD = re.compile(r"^#{1,2}\s+(.+?)\s*#*$")  # "# Titolo" e "## Sezione"
APPUNTI = (".docx", ".md")

_cache_righe: dict = {}
_cache_sezioni: dict = {}
_cache_norm: dict = {}


def _leggi_righe(p: Path) -> list:
    if p.suffix.lower() == ".md":
        try:
            return [r.strip() for r in leggi_testo(p)["testo"].split("\n") if r.strip()]
        except OSError:
            return []
    out = []
    try:
        with zipfile.ZipFile(p) as z:
            root = ET.fromstring(z.read("word/document.xml"))
    except (OSError,) + ERRORI_OFFICE:
        return out
    for par in root.iter(W + "p"):
        buf = ""
        for e in par.iter():
            if e.tag == W + "t":
                buf += e.text or ""
            elif e.tag in (W + "br", W + "cr"):
                buf += "\n"
            elif e.tag == W + "tab":
                buf += " "
        out.extend(r.strip() for r in buf.split("\n") if r.strip())
    return out


def righe_appunto(p: Path, mtime: float) -> list:
    """Testo di un Word o di un Markdown, una riga per paragrafo o a capo."""
    return in_cache(_cache_righe, str(p), mtime, lambda: _leggi_righe(p))


def sezioni_appunto(p: Path, mtime: float) -> list:
    """Titoli delle sezioni: numerate nei Word ("1.2-Linguaggio Assembly"), # e ## nei Markdown."""
    def calcola():
        md = p.suffix.lower() == ".md"
        out = []
        for riga in righe_appunto(p, mtime):
            m = (TITOLO_MD if md else SEZIONE).match(riga)
            if m and m.group(1).strip() not in out and normalizza(m.group(1).strip()) != normalizza(p.stem):
                out.append(m.group(1).strip())
        return out
    return in_cache(_cache_sezioni, str(p), mtime, calcola)


def _carattere_base(c: str) -> str:
    b = unicodedata.normalize("NFD", c)[0].lower()  # "È" -> "e"
    return b if len(b) == 1 else c


def normalizza(s: str) -> str:
    """Minuscolo e senza accenti. La lunghezza non cambia, così le posizioni valgono anche nel testo originale.

    Deve restare equivalente a norm() in web/js/base.js.
    """
    return "".join(_carattere_base(c) for c in s)


def righe_normalizzate(p: Path, mtime: float) -> tuple:
    """(righe originali, righe normalizzate) di un appunto."""
    def calcola():
        righe = righe_appunto(p, mtime)
        return righe, [normalizza(r) for r in righe]
    return in_cache(_cache_norm, str(p), mtime, calcola)



