"""Testo dei PDF pagina per pagina, solo con la standard library.

Legge gli oggetti (anche quelli compressi negli object stream), segue l'albero delle pagine e interpreta
gli operatori di testo (Tj, TJ, ', ") con le mappe ToUnicode dei font. Non legge i PDF scansionati
(solo immagini) né quelli cifrati: per quelli le pagine restano vuote.
"""

from __future__ import annotations

import re
import zlib

_OBJ = re.compile(rb"(\d+)\s+(\d+)\s+obj\b")
_RIF = re.compile(rb"(\d+)\s+\d+\s+R")
_NOME = re.compile(rb"/[^\s()<>\[\]{}/%]*")
_PAROLA = re.compile(rb"[^\s()<>\[\]{}/%]+")
_ESCAPE = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}
_SENZA_FONT = {"byte": 1, "codici": None}


def pagine_pdf(dati: bytes) -> list:
    """Testo di ogni pagina, nell'ordine del documento."""
    return _Pdf(dati).testo_pagine()


class _Pdf:
    def __init__(self, dati: bytes):
        self.dati, self.obj, self.mappe = dati, {}, {}  # obj: numero -> (dizionario, flusso grezzo o None)
        self._leggi_oggetti()

    # --- oggetti ---
    def _leggi_oggetti(self):
        d = self.dati
        for m in _OBJ.finditer(d):
            inizio, fine = m.end(), d.find(b"endobj", m.end())
            if fine < 0:
                continue
            s = d.find(b"stream", inizio, fine)
            if s < 0 or d[s - 3:s] == b"end":
                self.obj[int(m.group(1))] = (d[inizio:fine], None)
                continue
            diz, p = d[inizio:s], s + 6
            p += 2 if d[p:p + 2] == b"\r\n" else 1 if d[p:p + 1] in (b"\n", b"\r") else 0
            lung = re.search(rb"/Length\s+(\d+)\b(?!\s+\d+\s+R)", diz)
            if lung and d[p + int(lung.group(1)):p + int(lung.group(1)) + 12].strip().startswith(b"endstream"):
                corpo = d[p:p + int(lung.group(1))]
            else:  # lunghezza indiretta o sbagliata: fino a endstream
                corpo = d[p:d.find(b"endstream", p)].rstrip(b"\r\n")
            self.obj[int(m.group(1))] = (diz, corpo)
        for num, (diz, corpo) in list(self.obj.items()):  # oggetti compressi negli object stream (PDF 1.5+)
            if corpo is not None and re.search(rb"/Type\s*/ObjStm", diz):
                self._leggi_object_stream(num, diz)

    def _leggi_object_stream(self, num, diz):
        dati, n, primo = self.flusso(num), re.search(rb"/N\s+(\d+)", diz), re.search(rb"/First\s+(\d+)", diz)
        if dati is None or not n or not primo:
            return
        primo = int(primo.group(1))
        numeri = list(map(int, dati[:primo].split()))[:2 * int(n.group(1))]
        posti = [(numeri[i], primo + numeri[i + 1]) for i in range(0, len(numeri) - 1, 2)]
        for i, (k, a) in enumerate(posti):
            b = posti[i + 1][1] if i + 1 < len(posti) else len(dati)
            self.obj.setdefault(k, (dati[a:b], None))

    def flusso(self, num):
        """Flusso decompresso; None per i filtri che non contengono testo (immagini) o per i dati rovinati."""
        diz, corpo = self.obj.get(num, (b"", None))
        if corpo is None:
            return None
        for filtro in re.findall(rb"/(\w+Decode)", diz.split(b"/DecodeParms")[0]):
            if filtro != b"FlateDecode":
                return None
            try:
                corpo = zlib.decompressobj().decompress(corpo)
            except zlib.error:
                return None
        return corpo

    def diz(self, num) -> bytes:
        return self.obj.get(num, (b"", None))[0]

    def valore(self, diz: bytes, chiave: bytes):
        """Valore di /chiave: il numero dell'oggetto se è un riferimento, altrimenti i byte del valore."""
        m = re.search(rb"/" + chiave + rb"(?![A-Za-z0-9])\s*", diz or b"")
        if not m:
            return None
        resto = diz[m.end():]
        r = re.match(rb"(\d+)\s+\d+\s+R", resto)
        if r:
            return int(r.group(1))
        if resto.startswith(b"<<"):
            livello = 0
            for i in range(len(resto) - 1):
                coppia = resto[i:i + 2]
                livello += 1 if coppia == b"<<" else -1 if coppia == b">>" else 0
                if coppia == b">>" and livello == 0:
                    return resto[:i + 2]
            return resto
        if resto.startswith(b"["):
            return resto[:resto.find(b"]") + 1]
        return re.match(rb"[^/>\]\s]*", resto).group(0)

    def risolvi(self, v) -> bytes:
        return self.diz(v) if isinstance(v, int) else (v or b"")

    # --- pagine ---
    def pagine(self) -> list:
        """(numero dell'oggetto pagina, risorse) in ordine, con le risorse ereditate dai nodi padre."""
        catalogo = next((n for n, (d, _) in self.obj.items() if re.search(rb"/Type\s*/Catalog", d)), None)
        out, visti = [], set()

        def visita(num, risorse):
            if num in visti:
                return
            visti.add(num)
            d = self.diz(num)
            r = self.valore(d, b"Resources")
            risorse = self.risolvi(r) if r is not None else risorse
            figli = self.valore(d, b"Kids")
            if figli is not None:
                for k in _RIF.findall(self.risolvi(figli)):
                    visita(int(k), risorse)
            elif re.search(rb"/Type\s*/Page\b", d):
                out.append((num, risorse))
        if catalogo is not None:
            visita(self.valore(self.diz(catalogo), b"Pages"), b"")
        return out

    def testo_pagine(self) -> list:
        testi = []
        for num, risorse in self.pagine():
            c = self.valore(self.diz(num), b"Contents")
            nums = [c] if isinstance(c, int) else [int(x) for x in _RIF.findall(c or b"")]
            if len(nums) == 1 and self.obj.get(nums[0], (b"", None))[1] is None:  # elenco di flussi in un oggetto a parte
                nums = [int(x) for x in _RIF.findall(self.diz(nums[0]))]
            testi.append(self._testo(b"\n".join(self.flusso(n) or b"" for n in nums), risorse, 0))
        return testi

    # --- font ---
    def _font(self, risorse: bytes) -> dict:
        f = self.risolvi(self.valore(risorse, b"Font"))
        return {nome: self._mappa(int(num)) for nome, num in re.findall(rb"/([^\s/<>\[\]()]+)\s+(\d+)\s+\d+\s+R", f)}

    def _mappa(self, num) -> dict:
        """{byte per carattere, codici -> testo dalla ToUnicode (None se manca)}."""
        if num not in self.mappe:
            d = self.diz(num)
            mappa = {"byte": 2 if re.search(rb"/Subtype\s*/Type0", d) else 1, "codici": None}
            tu = self.valore(d, b"ToUnicode")
            cmap = self.flusso(tu) if isinstance(tu, int) else None
            if cmap:
                spazio = re.search(rb"begincodespacerange\s*<([0-9A-Fa-f]+)>", cmap)
                if spazio:
                    mappa["byte"] = len(spazio.group(1)) // 2
                mappa["codici"] = _leggi_cmap(cmap)
            self.mappe[num] = mappa
        return self.mappe[num]

    # --- contenuto ---
    def _testo(self, contenuto: bytes, risorse: bytes, profondita: int) -> str:
        fonts, font, out, pila = self._font(risorse), _SENZA_FONT, [], []
        xobject = self.risolvi(self.valore(risorse, b"XObject"))
        for tok in _token(contenuto):
            if not isinstance(tok, str) or tok.startswith("/"):
                pila.append(tok)
                continue
            if tok == "Tf" and len(pila) >= 2 and isinstance(pila[-2], str):
                font = fonts.get(pila[-2][1:].encode(), _SENZA_FONT)
            elif tok in ("Tj", "'", '"') and pila and isinstance(pila[-1], bytes):
                out.append(("\n" if tok != "Tj" else "") + _decodifica(pila[-1], font))
            elif tok == "TJ" and pila and isinstance(pila[-1], list):
                for x in pila[-1]:  # gli spostamenti grandi tra un pezzo e l'altro sono spazi
                    out.append(_decodifica(x, font) if isinstance(x, bytes) else " " if x < -180 else "")
            elif tok in ("T*", "ET"):
                out.append("\n")
            elif tok in ("Td", "TD") and len(pila) >= 2 and isinstance(pila[-1], float):
                out.append("\n" if abs(pila[-1]) > 0.1 else " ")
            elif tok == "Tm":
                out.append(" ")
            elif tok == "Do" and pila and isinstance(pila[-1], str) and profondita < 5:  # form con altro testo dentro
                num = self.valore(xobject, pila[-1][1:].encode())
                if isinstance(num, int) and re.search(rb"/Subtype\s*/Form", self.diz(num)):
                    r = self.valore(self.diz(num), b"Resources")
                    out.append("\n" + self._testo(self.flusso(num) or b"", self.risolvi(r) if r is not None else risorse, profondita + 1))
            pila = []
        testo = re.sub(r"[ \t]+", " ", "".join(out))
        return re.sub(r"\s*\n\s*", "\n", testo).strip()


def _utf16(esadecimale: bytes) -> str:
    try:
        return bytes.fromhex(esadecimale.decode()).decode("utf-16-be", "replace")
    except ValueError:
        return ""


def _leggi_cmap(cmap: bytes) -> dict:
    codici = {}
    for blocco in re.findall(rb"beginbfchar(.*?)endbfchar", cmap, re.S):
        for a, b in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]*)>", blocco):
            codici[int(a, 16)] = _utf16(b)
    for blocco in re.findall(rb"beginbfrange(.*?)endbfrange", cmap, re.S):
        for a, b, c in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(<[0-9A-Fa-f]*>|\[[^\]]*\])", blocco):
            a, b = int(a, 16), int(b, 16)
            if c.startswith(b"["):
                for i, x in enumerate(re.findall(rb"<([0-9A-Fa-f]*)>", c)):
                    codici[a + i] = _utf16(x)
            else:
                base, cifre = int(c[1:-1] or b"0", 16), max(4, len(c) - 2)
                for i in range(min(b - a, 65535) + 1):
                    codici[a + i] = _utf16(("%0*X" % (cifre, base + i)).encode())
    return codici


def _decodifica(s: bytes, font: dict) -> str:
    codici, n = font["codici"], font["byte"]
    if codici is None:  # font semplice senza ToUnicode: quasi sempre WinAnsi
        return s.decode("cp1252", "replace") if n == 1 else ""
    return "".join(codici.get(int.from_bytes(s[i:i + n], "big"), "") for i in range(0, len(s) - n + 1, n))


def _stringa(d: bytes, i: int) -> tuple:
    """(byte della stringa letterale che inizia in d[i] == "(", posizione dopo la chiusa)."""
    livello, j, buf = 1, i + 1, bytearray()
    while j < len(d):
        ch = d[j]
        if ch == 0x5C:  # barra rovesciata
            e = d[j + 1:j + 2]
            ottale = re.match(rb"[0-7]{1,3}", d[j + 1:j + 4])
            if e in _ESCAPE:
                buf += _ESCAPE[e]; j += 2
            elif ottale:
                buf.append(int(ottale.group(0), 8) & 255); j += 1 + len(ottale.group(0))
            else:
                buf += b"" if e in (b"\r", b"\n") else e; j += 2
            continue
        livello += 1 if ch == 0x28 else -1 if ch == 0x29 else 0
        if livello == 0:
            return bytes(buf), j + 1
        buf.append(ch); j += 1
    return bytes(buf), j


def _token(d: bytes):
    """Token del contenuto: bytes (stringhe), list (array), float, "/Nome" e operatori (str)."""
    i, n, array = 0, len(d), []  # array: pila degli array aperti

    def dai(t):
        if array:
            array[-1].append(t)
            return None
        return t
    while i < n:
        c = d[i:i + 1]
        t = None
        if c in b" \t\r\n\x00\x0c" or d[i:i + 2] in (b"<<", b">>"):
            i += 1 if c in b" \t\r\n\x00\x0c" else 2
            continue
        if c == b"%":
            j = d.find(b"\n", i)
            i = n if j < 0 else j
            continue
        if c == b"(":
            s, i = _stringa(d, i)
            t = dai(s)
        elif c == b"<":
            j = d.find(b">", i)
            h = re.sub(rb"\s", b"", d[i + 1:j if j >= 0 else n])
            t = dai(bytes.fromhex((h + b"0" * (len(h) % 2)).decode()) if re.fullmatch(rb"[0-9A-Fa-f]*", h) else b"")
            i = n if j < 0 else j + 1
        elif c == b"[":
            array.append([]); i += 1
        elif c == b"]":
            i += 1
            t = dai(array.pop()) if array else None
        elif c == b"/":
            nome = _NOME.match(d, i).group(0)
            i += len(nome)
            t = dai(nome.decode("latin-1"))
        else:
            m = _PAROLA.match(d, i)
            if not m:
                i += 1
                continue
            parola, i = m.group(0), m.end()
            try:
                t = dai(float(parola))
            except ValueError:
                if parola == b"ID":  # immagine in linea: si salta fino a EI
                    j = d.find(b"EI", i)
                    i = n if j < 0 else j + 2
                elif not array:
                    t = parola.decode("latin-1")
        if t is not None:
            yield t
