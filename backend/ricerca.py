"""Ricerca nel testo degli appunti (Word, Markdown), dei PDF e delle slide .pptx (GET /api/cerca)."""

from __future__ import annotations

from .base import ROOT, del_portale, e_file_note, in_cache, nascosto
from .indice_pdf import avvia_preparazione, da_preparare, file_pdf, pagine
from .pptx import slide_pptx
from .word import APPUNTI, normalizza, righe_normalizzate

MAX_FRAMMENTI = 3
CONTESTO = 70  # caratteri attorno al termine trovato
_cache_pdf: dict = {}


def _frammento(riga: str, inizio: int, fine: int) -> str:
    """Pezzo di riga attorno a [inizio, fine), tagliato a confine di parola."""
    a, b = max(0, inizio - CONTESTO), min(len(riga), fine + CONTESTO)
    if a > 0:
        sp = riga.find(" ", a, inizio)
        a = sp + 1 if sp >= 0 else a
    if b < len(riga):
        sp = riga.rfind(" ", fine, b)
        b = sp if sp >= 0 else b
    return ("…" if a > 0 else "") + riga[a:b] + ("…" if b < len(riga) else "")


def _righe_pdf(p, testo_pagine: list) -> tuple:
    """(righe, righe normalizzate, pagina di ogni riga) di un PDF già pronto."""
    def calcola():
        righe = [(n, r.strip()) for n, t in enumerate(testo_pagine, 1) for r in t.split("\n") if r.strip()]
        return [r for _, r in righe], [normalizza(r) for _, r in righe], [n for n, _ in righe]
    return in_cache(_cache_pdf, str(p), p.stat().st_mtime, calcola)


def _righe_pptx(p) -> tuple:
    """(righe, righe normalizzate, slide di ogni riga) di un .pptx."""
    righe = [(n, r) for n, s in enumerate(slide_pptx(p), 1) for r in ([s["titolo"]] if s["titolo"] else []) + s["testo"] + s["note"]]
    return [r for _, r in righe], [normalizza(r) for _, r in righe], [n for n, _ in righe]


def _file(*estensioni):
    """File della repo con quelle estensioni, fuori dal portale, dalle cartelle nascoste e dalle note."""
    for p in (f for ext in estensioni for f in ROOT.rglob("*" + ext)):
        parti = p.relative_to(ROOT).parts
        if not del_portale(p) and not any(nascosto(x) for x in parti) and not e_file_note("/".join(parti)):
            yield p


def _fonti():
    """(percorso, righe, righe normalizzate, pagina o slide di ogni riga, o None) di appunti, PDF pronti e .pptx."""
    for p in _file(*APPUNTI):
        righe, norm = righe_normalizzate(p, p.stat().st_mtime)
        yield p.relative_to(ROOT).as_posix(), righe, norm, None
    for p in _file(".pptx"):
        try:
            yield (p.relative_to(ROOT).as_posix(),) + _righe_pptx(p)
        except Exception:  # un .pptx rovinato o aperto in PowerPoint non deve fermare la ricerca
            continue
    for p in file_pdf():
        testo = pagine(p)
        if testo:
            yield (p.relative_to(ROOT).as_posix(),) + _righe_pdf(p, testo)


def cerca_nel_testo(query: str) -> dict:
    """{risultati, pdf_in_preparazione}: file che contengono tutte le parole, prima quelli con la frase esatta."""
    q = " ".join(normalizza(query).split())
    in_attesa = da_preparare()
    if in_attesa:
        avvia_preparazione()  # PDF aggiunti o cambiati dopo l'avvio
    if len(q) < 2:
        return {"risultati": [], "pdf_in_preparazione": in_attesa}
    termini = sorted(set(q.split()), key=len, reverse=True)
    risultati = []
    for path, righe, norm, pagine_righe in _fonti():
        testo = "\n".join(norm)
        if not all(t in testo for t in termini):
            continue
        cercati = [q] if q in testo else termini
        occorrenze, trovate = 0, []
        for n, (riga, rn) in enumerate(zip(righe, norm)):
            posizioni = [(i, t) for t in cercati for i in [rn.find(t)] if i >= 0]
            if posizioni:
                occorrenze += sum(rn.count(t) for t in cercati)
                i, t = min(posizioni)
                trovate.append((-len(posizioni), n, _frammento(riga, i, i + len(t))))  # prima le righe con più termini
        scelte = sorted(trovate)[:MAX_FRAMMENTI]
        voce = {"path": path, "frase": cercati == [q], "occorrenze": occorrenze, "frammenti": [f for _, _, f in scelte]}
        if pagine_righe:
            voce["pagine"] = [pagine_righe[n] for _, n, _ in scelte]
        risultati.append(voce)
    risultati.sort(key=lambda r: (not r["frase"], -r["occorrenze"], r["path"]))
    return {"risultati": risultati, "pdf_in_preparazione": in_attesa}
