"""Converte un appunto Word in appunto Markdown (POST /api/converti). Il Word resta com'è.

Parte dall'HTML del visualizzatore (docx_html.py), che ha già titoli, elenchi numerati, tabelle e
immagini: qui diventa Markdown, e le immagini vengono salvate in "immagini/" accanto all'appunto.
"""

from __future__ import annotations

import os
import re
import uuid
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from .base import LOCK_SCRITTURA, ROOT, safe_path, scrivi_atomico
from .docx_html import docx_html, docx_media
from .http_comune import ERRORI_OFFICE

SE_ESISTE = ("chiedi", "sostituisci", "tieni")
_VUOTI = {"br", "img"}
_SPECIALI = re.compile(r"([\\`*_$\[\]~|])")
_INIZIO_RIGA = re.compile(r"^(\s*)(?:(#|>|[-+*](?=\s))|(\d+)(?=[.)]\s))")  # sembrerebbero titoli, citazioni o elenchi


class _Nodo:
    def __init__(self, tag, attr, padre=None):
        self.tag, self.attr, self.figli, self.padre = tag, dict(attr), [], padre

    def classi(self):
        return (self.attr.get("class") or "").split()


class _Albero(HTMLParser):
    """L'HTML del visualizzatore come albero: i tag possibili sono pochi e fissi."""
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.radice = self.cur = _Nodo("radice", {})
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        n = _Nodo(tag, attrs, self.cur)
        self.cur.figli.append(n)
        if tag not in _VUOTI:
            self.cur = n

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.radice and n.tag != tag:
            n = n.padre
        if n is not self.radice:
            self.cur = n.padre

    def handle_data(self, data):
        self.cur.figli.append(data)


def _testo_semplice(n) -> str:
    return n if isinstance(n, str) else "".join(_testo_semplice(c) for c in n.figli)


class _Markdown:
    def __init__(self, docx: Path, rel: str, cartella_md: Path, stem: str):
        self.docx, self.rel, self.cartella_md, self.stem = docx, rel, cartella_md, stem
        self.immagini = []  # (nome del file, membro nel .docx)
        self.avvisi = set()
        self.in_titolo = False  # nei titoli il grassetto del Word non serve

    # --- testo in riga ---
    def riga(self, n) -> str:
        if isinstance(n, str):
            return _SPECIALI.sub(r"\\\1", n.replace(" ", " ").replace("\t", " "))
        dentro = lambda: "".join(self.riga(c) for c in n.figli)
        cls = n.classi()
        if n.tag == "br":
            return "\n"
        if n.tag == "img":
            return self._immagine(n.attr.get("src", ""))
        if n.tag == "b" and self.in_titolo:
            return dentro()
        if n.tag in ("b", "i", "s"):
            t, segno = dentro(), {"b": "**", "i": "*", "s": "~~"}[n.tag]
            spazio = re.match(r"^(\s*)(.*?)(\s*)$", t, re.S)  # i segni vanno attaccati al testo
            return "%s%s%s%s%s" % (spazio.group(1), segno, spazio.group(2), segno, spazio.group(3)) if t.strip() else t
        if n.tag in ("sup", "sub"):
            t = _testo_semplice(n).strip()
            return "$%s{%s}$" % ("^" if n.tag == "sup" else "_", t) if t else ""
        if n.tag == "span" and "math" in cls:
            tex = n.attr.get("data-tex") or _testo_semplice(n)
            return "\u0001%s\u0001" % tex if "blocco" in cls else "$%s$" % tex
        if n.tag == "span" and "img-no" in cls:
            self.avvisi.add("alcune immagini (es. disegni vettoriali di Office) non si possono convertire")
            return "*[immagine non convertita]*"
        if n.tag == "a":
            t, href = dentro(), n.attr.get("href", "")
            return "[%s](%s)" % (t or href, href) if href else t
        return dentro()  # u, span.hl, span.num, td...: solo il contenuto

    def _immagine(self, src: str) -> str:
        membro = (parse_qs(urlparse(src).query).get("m") or [""])[0]
        if not membro:
            return ""
        nome = "%s %d%s" % (self.stem, len(self.immagini) + 1, os.path.splitext(membro)[1].lower())
        self.immagini.append((nome, membro))
        return "\n![](immagini/%s)\n" % quote(nome)  # su una riga sua

    def _righe_paragrafo(self, n) -> list:
        out = []
        for r in self.riga(n).split("\n"):
            r = r.strip()
            if r.startswith("\u0001") and r.endswith("\u0001") and r.count("\u0001") == 2:  # formula da sola: blocco
                out += ["$$", r.strip("\u0001"), "$$"]
            elif r:
                out.append(_INIZIO_RIGA.sub(lambda m: m.group(1) + ("\\" + m.group(2) if m.group(2) else m.group(3) + "\\"), r.replace("\u0001", "$")))
        return out

    # --- blocchi ---
    def blocchi(self, nodo) -> list:
        """Blocchi Markdown (liste di righe) dei figli di un nodo."""
        out = []
        for n in nodo.figli:
            if isinstance(n, str):
                if n.strip():
                    out.append(self._righe_paragrafo(n))
            elif n.tag in ("h1", "h2", "h3"):
                self.in_titolo = True
                out.append(["#" * int(n.tag[1]) + " " + " ".join(self.riga(n).split())])
                self.in_titolo = False
            elif n.tag == "p":
                righe = self._righe_paragrafo(n)
                if righe:
                    out.append(righe)
            elif n.tag in ("ul", "ol"):
                out.append(self._elenco(n, 0))
            elif n.tag == "div" and "tabella" in n.classi():
                tab = next((c for c in n.figli if not isinstance(c, str) and c.tag == "table"), None)
                if tab is not None:
                    out.append(self._tabella(tab))
            else:
                out += self.blocchi(n)
        return out

    def _elenco(self, n, rientro: int) -> list:
        righe, numero = [], int(n.attr.get("start") or 1)
        for li in (c for c in n.figli if not isinstance(c, str) and c.tag == "li"):
            segno = "%d. " % numero if n.tag == "ol" else "- "
            numero += 1
            testo = _Nodo("p", {})
            testo.figli = [c for c in li.figli if isinstance(c, str) or c.tag not in ("ul", "ol")]
            contenuto = self._righe_paragrafo(testo)
            if "vuoto" not in li.classi():
                prima = contenuto[0] if contenuto else ""
                righe.append(" " * rientro + segno + prima)
                righe += [" " * (rientro + len(segno)) + r for r in contenuto[1:]]
            for sotto in (c for c in li.figli if not isinstance(c, str) and c.tag in ("ul", "ol")):
                righe += self._elenco(sotto, rientro + len(segno))
        return righe

    def _tabella(self, tab) -> list:
        """Tabella Markdown: niente celle unite, quindi si ripetono vuote; più paragrafi in una cella diventano una riga."""
        griglia, sotto = [], {}  # sotto: colonna -> righe ancora coperte da un rowspan
        for tr in (c for c in tab.figli if not isinstance(c, str) and c.tag == "tr"):
            riga, col = [], 0
            for td in (c for c in tr.figli if not isinstance(c, str) and c.tag == "td"):
                while sotto.get(col, 0):
                    riga.append(""); sotto[col] -= 1; col += 1
                testo = " ".join(" ".join(r) for r in self.blocchi(td)).replace("$$", "$")
                span, rows = int(td.attr.get("colspan") or 1), int(td.attr.get("rowspan") or 1)
                if span > 1 or rows > 1:
                    self.avvisi.add("le celle unite delle tabelle sono state divise")
                for k in range(span):
                    riga.append(testo if k == 0 else "")
                    if rows > 1:
                        sotto[col + k] = rows - 1
                col += span
            while sotto.get(col, 0):
                riga.append(""); sotto[col] -= 1; col += 1
            griglia.append(riga)
        larghezza = max((len(r) for r in griglia), default=0)
        if not larghezza:
            return []
        righe = ["| " + " | ".join(r + [""] * (larghezza - len(r))) + " |" for r in griglia]
        return [righe[0], "|" + " --- |" * larghezza] + righe[1:]

    def testo(self) -> str:
        albero = _Albero(docx_html(self.docx, self.rel)["html"]).radice
        return "\n\n".join("\n".join(b) for b in self.blocchi(albero) if b).strip() + "\n"


def _avvisi_docx(p: Path) -> set:
    """Contenuti che il convertitore non legge e che si perderebbero."""
    with zipfile.ZipFile(p) as z:
        xml = z.read("word/document.xml")
    out = set()
    if b"txbxContent" in xml:
        out.add("il testo dentro le caselle di testo non è stato convertito")
    if b"/diagram" in xml or b"dgm:" in xml:
        out.add("gli SmartArt non sono stati convertiti")
    return out


def _nome_libero(p: Path) -> Path:
    n = 2
    while p.exists():
        p = p.with_name("%s (%d)%s" % (re.sub(r" \(\d+\)$", "", p.stem), n, p.suffix))
        n += 1
    return p


def _scrivi_byte(p: Path, dati: bytes):
    tmp = p.parent / (".converti-%s.tmp" % uuid.uuid4().hex)  # nascosto: non compare nel portale
    try:
        with open(tmp, "wb") as f:
            f.write(dati)
        os.replace(tmp, p)
    finally:
        if tmp.exists():
            tmp.unlink()


def api_converti(data: dict) -> dict:
    """POST /api/converti {path del .docx, se_esiste}: {ok, path del .md, avvisi} oppure {ok: false, esiste: true}."""
    rel, se_esiste = data.get("path"), data.get("se_esiste", "chiedi")
    if se_esiste not in SE_ESISTE:
        raise ValueError("\"se_esiste\" non valido")
    docx = safe_path(rel if isinstance(rel, str) else "")
    rel = docx.relative_to(ROOT).as_posix()
    if docx.suffix.lower() != ".docx" or not docx.is_file() or len(rel.split("/")) < 4:
        raise ValueError("Si convertono solo gli appunti Word delle materie")
    md = _Markdown(docx, rel, docx.parent, docx.stem)
    try:
        testo = md.testo()
    except ERRORI_OFFICE:
        raise ValueError("Il Word è vuoto, protetto o rovinato: non si può convertire")
    with LOCK_SCRITTURA:
        dest = docx.with_suffix(".md")
        if dest.exists():
            if se_esiste == "chiedi":
                return {"ok": False, "esiste": True, "errore": "Esiste già un appunto \"%s\"" % dest.name}
            if se_esiste == "tieni":
                dest = _nome_libero(dest)
        if md.immagini:
            cartella = docx.parent / "immagini"
            cartella.mkdir(exist_ok=True)
            for nome, membro in md.immagini:
                f = _nome_libero(cartella / nome)
                if f.name != nome:  # nome già usato da un'altra immagine: si aggiorna il link
                    testo = testo.replace("immagini/%s)" % quote(nome), "immagini/%s)" % quote(f.name))
                _scrivi_byte(f, docx_media(docx, membro)[0])
        scrivi_atomico(dest, testo)
    return {"ok": True, "path": dest.relative_to(ROOT).as_posix(), "avvisi": sorted(md.avvisi | _avvisi_docx(docx))}
