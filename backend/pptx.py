"""Testo delle slide PowerPoint (.pptx), slide per slide, con le note del relatore."""

from __future__ import annotations

import posixpath
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from .base import in_cache

P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"
TITOLI = ("title", "ctrTitle")
_cache: dict = {}


def _rels(z: zipfile.ZipFile, parte: str) -> dict:
    """Id -> (tipo, parte di destinazione) delle relazioni di una parte del pacchetto."""
    cartella, nome = posixpath.split(parte)
    try:
        radice = ET.fromstring(z.read(posixpath.join(cartella, "_rels", nome + ".rels")))
    except KeyError:
        return {}
    return {r.get("Id"): (r.get("Type", "").rsplit("/", 1)[-1], posixpath.normpath(posixpath.join(cartella, r.get("Target", ""))))
            for r in radice.iter(_PKG + "Relationship")}


def _paragrafi(forma) -> list:
    out = []
    for p in forma.iter(A + "p"):
        testo = "".join(" " if el.tag == A + "br" else el.text or "" for el in p.iter() if el.tag in (A + "t", A + "br"))
        if testo.strip():
            out.append(" ".join(testo.split()))
    return out


def _forme(z: zipfile.ZipFile, parte: str) -> list:
    """(tipo di segnaposto o "", paragrafi) di ogni forma con testo; anche le celle delle tabelle."""
    radice = ET.fromstring(z.read(parte))
    out = []
    for forma in radice.iter():
        if forma.tag not in (P + "sp", P + "graphicFrame"):
            continue
        ph = forma.find(".//" + P + "ph")
        out.append((ph.get("type", "body") if ph is not None else "", _paragrafi(forma)))
    return out


def _leggi(p: Path) -> list:
    with zipfile.ZipFile(p) as z:
        pres = "ppt/presentation.xml"
        rels = _rels(z, pres)
        ordine = [s.get(R + "id") for s in ET.fromstring(z.read(pres)).iter(P + "sldId")]
        slide = []
        for rid in ordine:
            if rid not in rels:
                continue
            parte = rels[rid][1]
            titolo, testo = "", []
            for tipo, par in _forme(z, parte):
                if tipo in TITOLI and not titolo:
                    titolo = " ".join(par)
                elif tipo not in ("sldNum", "dt", "ftr"):
                    testo += par
            note = []
            for tipo, dest in _rels(z, parte).values():
                if tipo == "notesSlide":
                    note += [t for ph, par in _forme(z, dest) if ph == "body" for t in par]
            slide.append({"titolo": titolo, "testo": testo, "note": note})
        return slide


def slide_pptx(p: Path) -> list:
    """[{titolo, testo: [paragrafi], note: [paragrafi]}] nell'ordine della presentazione."""
    return in_cache(_cache, str(p), p.stat().st_mtime, lambda: _leggi(p))
