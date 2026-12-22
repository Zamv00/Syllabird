"""Descrizione dei file di codice: commento iniziale o descrizione ricavata dal codice C."""

from __future__ import annotations

import re
from pathlib import Path

from .base import in_cache

STRINGA_O_COMMENTO = re.compile(r'("(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\')|/\*.*?\*/|//[^\n]*', re.S)
_DEF_FUNZIONE = re.compile(
    r"^[ \t]*(?:static\s+|inline\s+|const\s+|unsigned\s+|signed\s+|long\s+|short\s+)*"
    r"(?:struct\s+\w+|enum\s+\w+|\w+)[\s*]+(\w+)\s*\([^;{}()]*\)\s*\{", re.M)
_PAROLE_CHIAVE = {"if", "for", "while", "switch", "return", "sizeof", "do", "else"}
_VERBI_INPUT = re.compile(
    r"\b(inserisc\w*|inserire|dammi|digita\w*|immett\w*|introduc\w*|scegli\w*|quant[ie]\b|indica\w*)", re.I)
# Algoritmi riconosciuti dal nome di funzioni o del file (minuscolo, senza _ e -)
_ALGORITMI = [
    ("selectionsort", "selection sort"), ("insertionsort", "insertion sort"),
    ("bubblesort", "bubble sort"), ("quicksort", "quicksort"), ("mergesort", "merge sort"),
    ("ricercabinaria", "ricerca binaria"), ("binarysearch", "ricerca binaria"),
    ("ricercalineare", "ricerca lineare"), ("fattoriale", "fattoriale"), ("fatt", "fattoriale"),
    ("fibonacci", "Fibonacci"), ("palindrom", "palindromi"), ("armstrong", "numeri di Armstrong"),
    ("primo", "numeri primi"), ("mcd", "MCD"), ("potenza", "potenza"),
]
# (argomento, espressione cercata nel codice senza commenti né stringhe)
_ARGOMENTI = [
    ("liste concatenate", r"struct\s+(\w+)\s*\{[^}]*struct\s+\1\s*\*|->\s*(?:next|succ|prox)\b"),
    ("memoria dinamica", r"\b(?:malloc|calloc|realloc|free)\s*\("),
    ("struct", r"\bstruct\s+\w+\s*\{|\btypedef\s+struct\b"),
    ("matrici", r"\w\s*\[[^\]\n]*\]\s*\[[^\]\n]*\]"),
    ("stringhe", r"\bchar\s+\w+\s*\[|\b(?:strlen|strcpy|strncpy|strcmp|strcat|fgets|gets|puts)\s*\("),
    ("array", r"\w\s*\[[^\]\n]*\]"),
    ("puntatori", r"(?:\bint|\bchar|\bfloat|\bdouble|\blong|\bvoid|\bstruct\s+\w+)\s*\*+\s*\w|->"),
    ("file", r"\bf(?:open|close|printf|scanf|read|write)\s*\("),
    ("switch", r"\bswitch\s*\("),
    ("cicli", r"\b(?:for|while)\s*\("),
    ("condizioni", r"\bif\s*\("),
    ("funzioni matematiche", r"#\s*include\s*<math\.h>"),
]

_cache_commenti: dict = {}
_cache_codice: dict = {}


def commento_iniziale(p: Path, mtime: float) -> str:
    """Prima riga del commento /* ... */ o // in testa al file."""
    def calcola():
        try:
            testo = p.read_text(encoding="utf-8", errors="replace")[:1500].lstrip()
        except OSError:
            return ""
        m = re.match(r"/\*+\s*(.*?)\s*\*/", testo, re.S) or re.match(r"//\s*(.*)", testo)
        return m.group(1).strip().splitlines()[0].strip()[:200] if m and m.group(1).strip() else ""
    return in_cache(_cache_commenti, str(p), mtime, calcola)


def _testo_printf(s: str) -> str:
    """Testo di una printf senza %d, \\n, spazi e punteggiatura finale."""
    s = re.sub(r"%[-+ #0]*\d*(?:\.\d+)?[hlLqjzt]*[diouxXeEfgGcspn%]", "…", s)
    s = re.sub(r"\\[ntr]", " ", s).replace('\\"', '"')
    return re.sub(r"\s+", " ", s).strip(" :=-…?!.,")


def _corpo_funzione(codice: str, inizio: int) -> str:
    """Testo dalla { che apre la funzione alla } che la chiude."""
    livello = 1
    for i in range(inizio, len(codice)):
        if codice[i] == "{":
            livello += 1
        elif codice[i] == "}":
            livello -= 1
            if livello == 0:
                return codice[inizio:i]
    return codice[inizio:]


def _senza_commenti(testo: str) -> tuple:
    """(codice senza commenti e con le stringhe vuote, testi delle printf)."""
    printf, pezzi, ultimo = [], [], 0
    for m in STRINGA_O_COMMENTO.finditer(testo):
        pezzi.append(testo[ultimo:m.start()])
        stringa = m.group(1)
        if stringa and stringa.startswith('"') and re.search(r"\bprintf\s*\(\s*$", testo[max(0, m.start() - 20):m.start()]):
            printf.append(stringa[1:-1])
        pezzi.append('""' if stringa else " ")
        ultimo = m.end()
    pezzi.append(testo[ultimo:])
    return "".join(pezzi), printf


def analizza_codice_c(testo: str, nome_file: str = "") -> str:
    """Es.: 'Chiede "Inserisci il numero di ore" · funzioni: CalcoloCosto · usa: cicli, condizioni'."""
    codice, printf = _senza_commenti(testo)
    if not re.search(r"[;{}]", codice):
        return ""
    parti = []

    testi = [_testo_printf(s) for s in printf]
    richiesta = next((t for t in testi if _VERBI_INPUT.search(t)), None)
    messaggi = [t for t in testi if len(re.findall(r"[A-Za-zÀ-ÿ]{2,}", t)) >= 2]
    if richiesta:
        parti.append('Chiede "%s"' % richiesta[:70])
    elif messaggi:
        parti.append('Stampa "%s"' % messaggi[0][:70])

    funzioni, ricorsive = [], []
    for m in _DEF_FUNZIONE.finditer(codice):
        nome = m.group(1)
        if nome == "main" or nome in _PAROLE_CHIAVE or nome in funzioni:
            continue
        funzioni.append(nome)
        if re.search(r"\b" + re.escape(nome) + r"\s*\(", _corpo_funzione(codice, m.end())):
            ricorsive.append(nome)
    if funzioni:
        parti.append("funzioni: " + ", ".join(funzioni[:4]) + ("…" if len(funzioni) > 4 else ""))

    nomi = [n.lower().replace("_", "") for n in funzioni] + [nome_file.lower().replace("_", "").replace("-", "")]
    argomenti = []
    for chiave, etichetta in _ALGORITMI:
        gia_nel_nome = etichetta.lower() in (f.lower() for f in funzioni)
        if not gia_nel_nome and etichetta not in argomenti and any(n.startswith(chiave) or (len(chiave) > 5 and chiave in n) for n in nomi):
            argomenti.append(etichetta)
    if ricorsive:
        argomenti.append("ricorsione")
    argomenti += ["libreria " + h for h in re.findall(r'#\s*include\s*"([^"]+)"', testo)]
    for etichetta, regex in _ARGOMENTI:
        if not re.search(regex, codice):
            continue
        solo_matrici_o_stringhe = ("matrici" in argomenti or "stringhe" in argomenti) \
            and not re.search(r"\b(?:int|float|double|long)\s+\w+\s*\[", codice)
        if etichetta != "array" or not solo_matrici_o_stringhe:
            argomenti.append(etichetta)
    if argomenti:
        parti.append("usa: " + ", ".join(argomenti[:6]))

    descrizione = " · ".join(parti)
    return descrizione if len(descrizione) <= 200 else descrizione[:199].rstrip() + "…"


def descrizione_da_codice(p: Path, mtime: float) -> str:
    def calcola():
        try:
            return analizza_codice_c(p.read_text(encoding="utf-8", errors="replace")[:200_000], p.stem)
        except Exception:  # un file strano non deve bloccare il portale
            return ""
    return in_cache(_cache_codice, str(p), mtime, calcola)
