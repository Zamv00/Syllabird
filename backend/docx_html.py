"""Visualizzatore Word: conversione .docx -> HTML sicuro.

L'HTML è generato solo qui: il testo del documento viene sempre escapato e i tag possibili
sono pochi e fissi, quindi niente del documento può essere eseguito nella pagina.
"""

from __future__ import annotations

import html as html_mod
import posixpath
import re
import zipfile
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree as ET

from .base import in_cache
from .omml import formula
from .word import SEZIONE, W

_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_V = "{urn:schemas-microsoft-com:vml}"
_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
_PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"
IMMAGINI_DOCX = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                 ".gif": "image/gif", ".bmp": "image/bmp", ".webp": "image/webp"}
_FORMATI_OL = {"decimal": "1", "decimalZero": "1", "lowerLetter": "a", "upperLetter": "A",
               "lowerRoman": "i", "upperRoman": "I"}
_STILE_TITOLO = re.compile(r"^(?:heading|titolo|berschrift)\s*(\d)$", re.I)
# Carattere "Symbol" di Word (w:sym): solo i simboli più usati negli appunti di matematica
_SYMBOL = dict(zip(
    "abgdezhqiklmnxoprstufcyw" "ABGDEZHQIKLMNXOPRSTUFCYW",
    "αβγδεζηθικλμνξοπρστυφχψω" "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"))
_SYMBOL.update({"\x22": "∀", "\x24": "∃", "\xa3": "≤", "\xb3": "≥", "\xb9": "≠", "\xae": "→",
                "\xde": "⇒", "\xdb": "⇔", "\xce": "∈", "\xcf": "∉", "\xc6": "∅", "\xa5": "∞",
                "\xd7": "×", "\xb1": "±", "\xc7": "∩", "\xc8": "∪", "\xcc": "⊂", "\xcd": "⊆",
                "\xc9": "⊃", "\xca": "⊇", "\xd8": "¬", "\xd9": "∧", "\xda": "∨", "\xb6": "∂",
                "\xe5": "∑", "\xd5": "∏", "\xf2": "∫", "\xd6": "√", "\xbb": "≈", "\xba": "≡"})
_cache_html: dict = {}


def _romano(n: int) -> str:
    out = ""
    for v, s in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
                 (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            out, n = out + s, n - v
    return out


def _attivo(el) -> bool:
    """Proprietà on/off di Word (<w:b/>, <w:b w:val="0"/>...)."""
    return el is not None and el.get(W + "val", "true") not in ("0", "false", "none")


class _ConvertitoreDocx:
    def __init__(self, z: zipfile.ZipFile, rel: str):
        self.z, self.rel = z, rel
        self.titoli, self.n_titoli = [], 0
        self.rels = {}
        try:
            for r in ET.fromstring(z.read("word/_rels/document.xml.rels")).iter(_PKG + "Relationship"):
                esterno = r.get("TargetMode") == "External"
                dest = r.get("Target", "")
                self.rels[r.get("Id")] = (dest if esterno else posixpath.normpath("word/" + dest), esterno)
        except (KeyError, ET.ParseError):
            pass
        self.formati = {}  # (numId, livello) -> (numFmt, lvlText, inizio)
        try:
            num = ET.fromstring(z.read("word/numbering.xml"))
            astratti = {}
            for a in num.iter(W + "abstractNum"):
                livelli = {}
                for l in a.iter(W + "lvl"):
                    val = lambda n, d: (l.find(W + n).get(W + "val", d) if l.find(W + n) is not None else d)
                    inizio = val("start", "1")
                    livelli[int(l.get(W + "ilvl", "0"))] = (val("numFmt", "bullet"), val("lvlText", ""),
                                                             int(inizio) if inizio.isdigit() else 1)
                astratti[a.get(W + "abstractNumId")] = livelli
            for n in num.iter(W + "num"):
                a = n.find(W + "abstractNumId")
                for lv, f in astratti.get(a.get(W + "val") if a is not None else None, {}).items():
                    self.formati[(n.get(W + "numId"), lv)] = f
        except (KeyError, ET.ParseError, ValueError):
            pass
        self.contatori = {}  # (numId, livello) -> numero dell'ultima voce, per continuare gli elenchi
        self.ha_h1 = False

    def _formato(self, nid: str, lv: int) -> tuple:
        return self.formati.get((nid, lv), ("bullet", "", 1))

    def _numera(self, nid: str, lv: int) -> str:
        """Avanza la numerazione di una voce d'elenco e ne restituisce l'etichetta (es. "1.2")."""
        self.contatori[(nid, lv)] = self.contatori.get((nid, lv), self._formato(nid, lv)[2] - 1) + 1
        for k in [k for k in self.contatori if k[0] == nid and k[1] > lv]:
            del self.contatori[k]  # un sotto-elenco ricomincia dopo una voce di livello superiore
        fmt, testo, _ = self._formato(nid, lv)
        if fmt in ("bullet", "none"):
            return ""

        def valore(m):
            k = int(m.group(1)) - 1
            f, _, inizio = self._formato(nid, k)
            n = self.contatori.get((nid, k), inizio)
            if f in ("lowerLetter", "upperLetter"):
                s = chr(ord("a") + (n - 1) % 26)
                return s.upper() if f == "upperLetter" else s
            if f in ("lowerRoman", "upperRoman"):
                s = _romano(n)
                return s if f == "upperRoman" else s.lower()
            return str(n)
        return re.sub(r"%(\d)", valore, testo).strip()

    def _immagine(self, el) -> str:
        """<img> per un w:drawing / w:pict / mc:AlternateContent."""
        rid = None
        for b in el.iter(_A + "blip"):
            rid = b.get(_R + "embed") or b.get(_R + "link")
            break
        if rid is None:
            for v in el.iter(_V + "imagedata"):
                rid = v.get(_R + "id")
                break
        dest = self.rels.get(rid)
        if not dest or dest[1]:
            return ""
        ext = posixpath.splitext(dest[0])[1].lower()
        if ext not in IMMAGINI_DOCX:
            return '<span class="img-no">[immagine non visualizzabile: %s]</span>' % html_mod.escape(ext or "?")
        larg = ""
        for e in el.iter(_WP + "extent"):
            try:
                larg = ' width="%d"' % max(1, int(e.get("cx", "0")) // 9525)
            except ValueError:
                pass
            break
        src = "/api/docx-media?p=%s&m=%s" % (quote(self.rel), quote(dest[0]))
        return '<img src="%s"%s loading="lazy" alt="">' % (html_mod.escape(src), larg)

    def _run(self, r, pezzi: list):
        rpr = r.find(W + "rPr")
        g = lambda n: rpr.find(W + n) if rpr is not None else None
        fmt = {"b": _attivo(g("b")), "i": _attivo(g("i")), "u": _attivo(g("u")),
               "s": _attivo(g("strike")) or _attivo(g("dstrike")), "hl": _attivo(g("highlight"))}
        va = g("vertAlign")
        fmt["va"] = va.get(W + "val") if va is not None else ""
        sz = g("sz")
        try:
            fmt["sz"] = int(sz.get(W + "val")) if sz is not None else 0
        except (TypeError, ValueError):
            fmt["sz"] = 0
        for c in r:
            if c.tag == W + "t":
                pezzi.append(("t", c.text or "", fmt))
            elif c.tag == W + "tab":
                pezzi.append(("t", "\t", fmt))
            elif c.tag in (W + "br", W + "cr"):
                if c.get(W + "type") != "page":
                    pezzi.append(("br",))
            elif c.tag == W + "noBreakHyphen":
                pezzi.append(("t", "‑", fmt))
            elif c.tag == W + "sym":
                try:
                    codice = int(c.get(W + "char", "0"), 16)
                except ValueError:
                    continue
                ch = chr(codice - 0xF000) if codice >= 0xF000 else chr(codice)
                pezzi.append(("t", _SYMBOL.get(ch, ch) if "symbol" in (c.get(W + "font") or "").lower() else ch, fmt))
            elif c.tag in (W + "drawing", W + "pict", W + "object"):
                pezzi.append(("img", self._immagine(c)))
            elif c.tag == _MC + "AlternateContent":
                scelta = c.find(_MC + "Choice")
                img = self._immagine(scelta) if scelta is not None else ""
                if not img and c.find(_MC + "Fallback") is not None:
                    img = self._immagine(c.find(_MC + "Fallback"))
                pezzi.append(("img", img))

    def _contenuto(self, el, pezzi: list):
        """Pezzi di testo/immagini di un paragrafo, scendendo nei contenitori."""
        for c in el:
            if c.tag == W + "r":
                self._run(c, pezzi)
            elif c.tag == W + "hyperlink":
                dest = self.rels.get(c.get(_R + "id"))
                url = dest[0] if dest and dest[1] and re.match(r"(?i)^(https?|mailto):", dest[0]) else ""
                pezzi.append(("a", url))
                self._contenuto(c, pezzi)
                pezzi.append(("/a", url))
            elif c.tag in (_M + "oMath", _M + "oMathPara"):
                testo = "".join(t.text or "" for t in c.iter(_M + "t"))
                pezzi.append(("math", testo, formula(c), c.tag == _M + "oMathPara"))
            elif c.tag == W + "sdt":
                cont = c.find(W + "sdtContent")
                if cont is not None:
                    self._contenuto(cont, pezzi)
            elif c.tag in (W + "ins", W + "smartTag", W + "customXml", W + "fldSimple", W + "dir", W + "bdo"):
                self._contenuto(c, pezzi)
            # w:del (testo cancellato con revisioni), w:pPr, segnalibri...: ignorati

    @staticmethod
    def _html_pezzi(pezzi: list) -> str:
        out = []
        for p in pezzi:
            if p[0] == "t":
                testo, f = p[1], p[2]
                s = html_mod.escape(testo).replace("\t", "&emsp;")
                if f["va"] == "superscript":
                    s = "<sup>%s</sup>" % s
                elif f["va"] == "subscript":
                    s = "<sub>%s</sub>" % s
                for k, tag in (("s", "s"), ("u", "u"), ("i", "i"), ("b", "b")):
                    if f[k]:
                        s = "<%s>%s</%s>" % (tag, s, tag)
                if f["hl"]:
                    s = '<span class="hl">%s</span>' % s
                out.append(s)
            elif p[0] == "img":
                out.append(p[1])
            elif p[0] == "math":  # data-tex serve alla conversione in Markdown
                out.append('<span class="math%s" data-tex="%s">%s</span>' % (" blocco" if p[3] else "", html_mod.escape(p[2]), html_mod.escape(p[1])))
            elif p[0] == "a" and p[1]:
                out.append('<a href="%s" target="_blank" rel="noopener noreferrer">' % html_mod.escape(p[1]))
            elif p[0] == "/a" and p[1]:
                out.append("</a>")
        return "".join(out)

    def _titolo(self, livello: int, pezzi: list, etichetta: str = "") -> str:
        self.n_titoli += 1
        ident = "t%d" % self.n_titoli
        testo = " ".join((etichetta + " " + "".join(p[1] for p in pezzi if p[0] == "t")).split())
        self.titoli.append({"id": ident, "livello": livello, "testo": testo})
        if livello == 1:
            self.ha_h1 = True
        et = '<span class="num">%s</span> ' % html_mod.escape(etichetta) if etichetta else ""
        return '<h%d id="%s">%s%s</h%d>' % (livello, ident, et, self._html_pezzi(pezzi), livello)

    def _paragrafo(self, p, in_tabella: bool) -> tuple:
        """(html, info elenco o None) di un w:p."""
        ppr = p.find(W + "pPr")
        stile = livello_stile = None
        allinea, elenco = "", None
        if ppr is not None:
            ps = ppr.find(W + "pStyle")
            stile = ps.get(W + "val", "") if ps is not None else ""
            m = _STILE_TITOLO.match(stile or "")
            livello_stile = min(int(m.group(1)), 3) if m else (1 if (stile or "").lower() in ("title", "titolo") else None)
            jc = ppr.find(W + "jc")
            if jc is not None and jc.get(W + "val") in ("center", "right", "both"):
                allinea = {"center": "c", "right": "r", "both": "j"}[jc.get(W + "val")]
            num = ppr.find(W + "numPr")
            if num is not None:
                ilvl, nid = num.find(W + "ilvl"), num.find(W + "numId")
                nid = nid.get(W + "val") if nid is not None else None
                lv = ilvl.get(W + "val", "0") if ilvl is not None else "0"
                if nid and nid != "0":
                    elenco = (nid, int(lv) if lv.isdigit() else 0)
        pezzi = []
        self._contenuto(p, pezzi)

        # righe separate da a capo: negli appunti un titolo "1.2-..." è spesso la prima riga del paragrafo
        righe, cur = [], []
        for x in pezzi:
            if x[0] == "br":
                righe.append(cur)
                cur = []
            else:
                cur.append(x)
        righe.append(cur)

        out, corpo = [], []
        cls = ' class="%s"' % allinea if allinea else ""

        def chiudi_corpo():
            if corpo and any(r for r in corpo):
                out.append("<p%s>%s</p>" % (cls, "<br>".join(self._html_pezzi(r) for r in corpo)))
            corpo.clear()

        def livello_titolo(riga) -> int:
            testo = "".join(x[1] for x in riga if x[0] == "t").strip()
            runs = [x for x in riga if x[0] == "t" and x[1].strip()]
            if in_tabella or not testo:
                return 0
            tutto_b = bool(runs) and all(x[2]["b"] for x in runs)
            sz = max((x[2]["sz"] for x in runs), default=0)
            if livello_stile:
                return livello_stile
            if len(righe) == 1 and sz >= 32 and len(testo) <= 100 and (tutto_b or allinea == "c"):
                return 2 if self.ha_h1 else 1  # titolo del capitolo: grande, in grassetto o centrato
            if SEZIONE.match(testo):
                return 2  # "1.2-Titolo della sezione"
            if tutto_b and sz >= 28 and len(testo) <= 80 and not testo.endswith((".", ":", ";")):
                return 3
            return 0

        etichetta = ""
        if elenco is not None:
            etichetta = self._numera(*elenco)
            # voce d'elenco usata come titolo di sezione (numerazione automatica di Word):
            # prima riga breve, in grassetto e grande
            if livello_titolo(righe[0]) >= 2 or (etichetta and livello_titolo(righe[0]) == 3):
                elenco = None
            else:
                return "<br>".join(self._html_pezzi(r) for r in righe), elenco

        for i, riga in enumerate(righe):
            liv = livello_titolo(riga)
            if liv:
                chiudi_corpo()
                out.append(self._titolo(2 if etichetta and i == 0 else liv, riga, etichetta if i == 0 else ""))
            else:
                corpo.append(riga)
        chiudi_corpo()
        return "".join(out), None

    def _tabella(self, t) -> str:
        righe = []
        for tr in t.findall(W + "tr"):
            celle, col = [], 0
            for tc in tr.findall(W + "tc"):
                pr = tc.find(W + "tcPr")
                span, vm = 1, None
                if pr is not None:
                    gs = pr.find(W + "gridSpan")
                    if gs is not None and (gs.get(W + "val") or "").isdigit():
                        span = max(1, int(gs.get(W + "val")))
                    v = pr.find(W + "vMerge")
                    if v is not None:
                        vm = v.get(W + "val", "continue")
                celle.append({"col": col, "span": span, "vm": vm, "html": self.blocchi(tc, True), "rows": 1})
                col += span
            righe.append(celle)
        # celle unite in verticale: rowspan sulla prima, le altre non vengono scritte
        for i, riga in enumerate(righe):
            for c in riga:
                if c["vm"] == "restart":
                    for succ in righe[i + 1:]:
                        sotto = next((x for x in succ if x["col"] == c["col"]), None)
                        if sotto is None or sotto["vm"] != "continue":
                            break
                        c["rows"] += 1
        html = ['<div class="tabella"><table>']
        for riga in righe:
            html.append("<tr>")
            for c in riga:
                if c["vm"] == "continue":
                    continue
                attr = (' colspan="%d"' % c["span"] if c["span"] > 1 else "") + (' rowspan="%d"' % c["rows"] if c["rows"] > 1 else "")
                html.append("<td%s>%s</td>" % (attr, c["html"]))
            html.append("</tr>")
        html.append("</table></div>")
        return "".join(html)

    def blocchi(self, contenitore, in_tabella: bool = False) -> str:
        """HTML di paragrafi, elenchi e tabelle di un contenitore (corpo o cella)."""
        out, pila = [], []  # pila degli elenchi aperti: (tag, numId) per livello

        def chiudi_elenchi(fino_a=0):
            while len(pila) > fino_a:
                out.append("</li></%s>" % pila.pop()[0])

        def figli(el):
            for c in el:
                if c.tag == W + "sdt":
                    cont = c.find(W + "sdtContent")
                    if cont is not None:
                        yield from figli(cont)
                else:
                    yield c

        for c in figli(contenitore):
            if c.tag == W + "p":
                html, elenco = self._paragrafo(c, in_tabella)
                if elenco is None:
                    chiudi_elenchi()
                    out.append(html)
                    continue
                nid, lv = elenco
                lv = min(lv, 8)
                chiudi_elenchi(lv + 1)
                if len(pila) == lv + 1 and pila[lv][1] != nid:
                    chiudi_elenchi(lv)  # un altro elenco di Word allo stesso livello non continua questo
                if len(pila) == lv + 1:
                    out.append("</li>")
                while len(pila) < lv + 1:
                    l = len(pila)
                    fmt = self._formato(nid, l)[0]
                    if fmt not in ("bullet", "none"):
                        inizio = self.contatori.get((nid, l), 1)
                        out.append('<ol type="%s"%s>' % (_FORMATI_OL.get(fmt, "1"), ' start="%d"' % inizio if inizio != 1 else ""))
                        pila.append(("ol", nid))
                    else:
                        out.append("<ul>")
                        pila.append(("ul", nid))
                    if len(pila) < lv + 1:
                        out.append('<li class="vuoto">')
                out.append("<li>" + html)
            elif c.tag == W + "tbl":
                chiudi_elenchi()
                out.append(self._tabella(c))
        chiudi_elenchi()
        return "".join(out)


def docx_html(p: Path, rel: str) -> dict:
    """{html, titoli} di un Word, in cache per data di modifica."""
    def calcola():
        with zipfile.ZipFile(p) as z:
            conv = _ConvertitoreDocx(z, rel)
            body = ET.fromstring(z.read("word/document.xml")).find(W + "body")
            return {"html": conv.blocchi(body) if body is not None else "", "titoli": conv.titoli}
    return in_cache(_cache_html, str(p), p.stat().st_mtime, calcola)


def docx_media(p: Path, membro: str) -> tuple:
    """(byte, content-type) di un'immagine dentro un .docx, solo da word/media/."""
    ext = posixpath.splitext(membro)[1].lower()
    if not membro.startswith("word/media/") or ".." in membro or ext not in IMMAGINI_DOCX:
        raise FileNotFoundError
    with zipfile.ZipFile(p) as z:
        try:
            info = z.getinfo(membro)
        except KeyError:
            raise FileNotFoundError
        if info.file_size > 32 * 1024 * 1024:
            raise FileNotFoundError
        return z.read(info), IMMAGINI_DOCX[ext]
