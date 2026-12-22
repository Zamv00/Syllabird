"""Avanzamento del programma (programmi.json).

Gli argomenti di ogni materia vengono cercati negli appunti e nel codice della sua cartella.
Le fonti del programma (slide, argomentiCorso...) vanno in "escludi", altrimenti conterebbero come studiate.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .base import DATI, LOCK_SCRITTURA, ROOT, e_file_note, in_cache, leggi_testo, nascosto, numero, riga_json, scrivi_atomico
from .codice_c import STRINGA_O_COMMENTO
from .word import APPUNTI, normalizza, righe_normalizzate, sezioni_appunto

PROGRAMMI = DATI / "programmi.json"
ESTENSIONI = {".docx", ".c", ".h", ".txt", ".md"}
STATI = (None, "fatto", "ignora")
SOGLIA = 2  # punti per considerare coperto un argomento, se la materia non ne indica altri

_cache_programmi: dict = {}
_cache_sorgenti: dict = {}
_cache_punti: dict = {}


def _regex_chiave(chiave: str):
    """Parola o frase a parola intera; con "*" finale accetta un prefisso (es. "iniettiv*")."""
    k = normalizza(chiave.strip())
    prefisso = k.endswith("*")
    k = re.escape(k.rstrip("*").strip()).replace(r"\ ", r"\s+")
    return re.compile(r"(?<![a-z0-9])" + k + ("" if prefisso else r"(?![a-z0-9])"))


def _argomento(a, dove: str, n: int, avvisi: list):
    """Argomento validato e con le espressioni già compilate, oppure None."""
    if not isinstance(a, dict) or not isinstance(a.get("nome"), str) or not a["nome"].strip():
        avvisi.append("%s, argomento %d: serve almeno \"nome\"." % (dove, n))
        return None
    nome = a["nome"].strip()
    dove = "%s, \"%s\"" % (dove, nome)
    chiavi = [k for k in a.get("chiavi", []) if isinstance(k, str) and k.strip().rstrip("*")]
    codice = []
    for r in a.get("codice", []):
        try:
            codice.append(re.compile(r, re.M))
        except (re.error, TypeError):
            avvisi.append("%s: espressione \"codice\" non valida: %s" % (dove, r))
    stato = a.get("stato")
    if stato not in STATI:
        avvisi.append("%s: \"stato\" può essere solo \"fatto\" o \"ignora\"." % dove)
        stato = None
    peso = a.get("peso", 1)
    if not numero(peso) or peso <= 0:
        avvisi.append("%s: \"peso\" deve essere un numero positivo, uso 1." % dove)
        peso = 1
    if not chiavi and not codice and stato is None:
        chiavi = [nome]
    return {"area": str(a.get("area", "")), "nome": nome, "peso": peso, "stato": stato,
            "chiavi": [_regex_chiave(k) for k in chiavi], "codice": codice}


def _leggi_programmi() -> tuple:
    try:
        dati = json.loads(PROGRAMMI.read_text(encoding="utf-8"))
        if not isinstance(dati, dict):
            raise ValueError("deve contenere un oggetto { \"percorso materia\": {...} }")
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return {}, ["programmi.json non valido (%s): avanzamento non calcolato." % e]
    out, avvisi = {}, []
    for percorso, voce in dati.items():
        if percorso.startswith("_"):
            continue
        dove = "programmi.json, \"%s\"" % percorso
        if not isinstance(voce, dict) or not isinstance(voce.get("argomenti"), list):
            avvisi.append("%s: serve un oggetto con l'elenco \"argomenti\"." % dove)
            continue
        if not (ROOT / percorso).is_dir():
            avvisi.append("%s: cartella non trovata." % dove)
        soglia = voce.get("soglia", SOGLIA)
        if not numero(soglia) or soglia <= 0:
            avvisi.append("%s: \"soglia\" deve essere un numero positivo, uso %d." % (dove, SOGLIA))
            soglia = SOGLIA
        argomenti = [_argomento(a, dove, n, avvisi) for n, a in enumerate(voce["argomenti"], 1)]
        out[percorso] = {"soglia": soglia, "escludi": [e for e in voce.get("escludi", []) if isinstance(e, str)],
                         "fonti": str(voce.get("fonti", "")), "argomenti": [a for a in argomenti if a]}
    return out, avvisi


def carica_programmi() -> tuple:
    """(programmi validati per percorso materia, avvisi)."""
    try:
        mtime = PROGRAMMI.stat().st_mtime
    except OSError:
        return {}, []
    return in_cache(_cache_programmi, "programmi", mtime, _leggi_programmi)


def _svuota_codice(m) -> str:
    """Toglie commenti e contenuto delle stringhe, ma non il nome del file di #include "x.h"."""
    if not m.group(1):
        return " "
    riga = m.string[m.string.rfind("\n", 0, m.start()) + 1:m.start()]
    return m.group(1) if re.match(r"\s*#\s*include\b", riga) else '""'


def _sorgente(p: Path, mtime: float) -> tuple:
    """(testo normalizzato, codice C senza commenti né stringhe, titoli normalizzati) di un file."""
    def calcola():
        if p.suffix.lower() in APPUNTI:
            _, norm = righe_normalizzate(p, mtime)
            return "\n".join(norm), "", [normalizza(s) for s in sezioni_appunto(p, mtime)]
        try:
            testo = leggi_testo(p)["testo"]
        except OSError:
            testo = ""
        codice = STRINGA_O_COMMENTO.sub(_svuota_codice, testo) if p.suffix.lower() in (".c", ".h") else ""
        return normalizza(testo), codice, []
    return in_cache(_cache_sorgenti, str(p), mtime, calcola)


def _file_materia(percorso: str, escludi: list) -> list:
    """(percorso dalla radice, Path) dei file che contano per l'avanzamento."""
    esclusi = [normalizza(e.strip("/")) for e in escludi]
    out = []
    for cartella, dirs, files in os.walk(ROOT / percorso):
        dirs[:] = sorted(d for d in dirs if not nascosto(d))
        rel_cartella = os.path.relpath(cartella, ROOT).replace(os.sep, "/")
        for nome in sorted(files):
            rel = rel_cartella + "/" + nome
            interno = normalizza(rel[len(percorso) + 1:])
            if (os.path.splitext(nome)[1].lower() in ESTENSIONI and not nascosto(nome) and not e_file_note(rel)
                    and not any(interno == e or interno.startswith(e + "/") for e in esclusi)):
                out.append((rel, Path(cartella, nome)))
    return out


def _punti_file(percorso: str, prog: dict, p: Path, mtime: float, mtime_prog: float) -> list:
    """Punti di ogni argomento in un file: le chiavi contano 1, i titoli e il codice 2."""
    def calcola():
        testo, codice, titoli = _sorgente(p, mtime)
        punti = []
        for a in prog["argomenti"]:
            n = sum(len(r.findall(testo)) for r in a["chiavi"])
            n += 2 * sum(1 for t in titoli for r in a["chiavi"] if r.search(t))
            n += 2 * sum(1 for r in a["codice"] if codice and r.search(codice))
            punti.append(n)
        return punti
    return in_cache(_cache_punti, (percorso, str(p)), (mtime, mtime_prog), calcola)


def _stato(a: dict, punti: float, soglia: float) -> str:
    if a["stato"]:
        return a["stato"]
    return "coperto" if punti >= soglia else "mancante"


def calcola_avanzamento() -> tuple:
    """({percorso materia: avanzamento}, avvisi)."""
    programmi, avvisi = carica_programmi()
    try:
        mtime_prog = PROGRAMMI.stat().st_mtime
    except OSError:
        return {}, avvisi
    risultati = {}
    for percorso, prog in programmi.items():
        if not (ROOT / percorso).is_dir():
            continue
        per_file = []
        for rel, p in _file_materia(percorso, prog["escludi"]):
            try:
                per_file.append((rel, _punti_file(percorso, prog, p, p.stat().st_mtime, mtime_prog)))
            except OSError:
                continue
        argomenti, fatto, totale = [], 0.0, 0.0
        for i, a in enumerate(prog["argomenti"]):
            dove = [(pf[i], rel) for rel, pf in per_file if pf[i]]
            stato = _stato(a, sum(n for n, _ in dove), prog["soglia"])
            if stato != "ignora":
                totale += a["peso"]
                fatto += a["peso"] if stato in ("coperto", "fatto") else 0
            argomenti.append({"area": a["area"], "nome": a["nome"], "stato": stato,
                              "file": [rel for _, rel in sorted(dove, key=lambda x: (-x[0], x[1]))[:5]]})
        risultati[percorso] = {
            "percentuale": round(100 * fatto / totale, 1) if totale else 0,
            "coperti": sum(1 for a in argomenti if a["stato"] in ("coperto", "fatto")),
            "totale": sum(1 for a in argomenti if a["stato"] != "ignora"),
            "fonti": prog["fonti"], "argomenti": argomenti,
        }
    return risultati, avvisi


def imposta_stato_argomento(materia: str, nome: str, stato):
    """Segna un argomento come "fatto", "ignora" o automatico (None), riscrivendo solo la sua riga."""
    if stato not in STATI:
        raise ValueError("stato non valido")
    with LOCK_SCRITTURA:
        testo = PROGRAMMI.read_text(encoding="utf-8")
        dati = json.loads(testo)
        voce = dati.get(materia) if not materia.startswith("_") else None
        if not isinstance(voce, dict) or not isinstance(voce.get("argomenti"), list):
            raise ValueError("materia non trovata in programmi.json")
        indici = [i for i, a in enumerate(voce["argomenti"])
                  if isinstance(a, dict) and isinstance(a.get("nome"), str) and a["nome"].strip() == nome]
        if len(indici) != 1:
            raise ValueError("argomento non trovato in programmi.json")
        # blocco della materia nel testo: dalla sua chiave alla chiave successiva di primo livello
        inizio = testo.find("\n  " + json.dumps(materia, ensure_ascii=False) + ":")
        if inizio < 0:
            raise ValueError("formato di programmi.json non previsto")
        fine = re.compile(r'\n  "').search(testo, inizio + 4)
        fine = fine.start() if fine else len(testo)
        trovate = []
        for m in re.finditer(r"^([ \t]*)(\{.*\})(,?)[ \t]*\r?$", testo[inizio:fine], re.M):
            try:
                obj = json.loads(m.group(2))
            except ValueError:
                continue
            if isinstance(obj, dict) and isinstance(obj.get("nome"), str) and obj["nome"].strip() == nome:
                trovate.append((m, obj))
        if len(trovate) != 1:
            raise ValueError("formato di programmi.json non previsto: l'argomento deve stare su una riga")
        m, obj = trovate[0]
        obj.pop("stato", None)
        if stato:
            obj["stato"] = stato
        nuovo = testo[:inizio + m.start(2)] + riga_json(obj) + testo[inizio + m.end(2):]
        controllo = json.loads(nuovo)[materia]["argomenti"][indici[0]]
        if controllo.get("stato") != stato or controllo.get("nome", "").strip() != nome:
            raise ValueError("modifica non riuscita")
        scrivi_atomico(PROGRAMMI, nuovo)


def api_stato_argomento(data: dict) -> dict:
    """POST /api/programma/stato {materia, argomento, stato}: risponde con il nuovo avanzamento."""
    materia, nome = data.get("materia"), data.get("argomento")
    if not isinstance(materia, str) or not isinstance(nome, str):
        raise ValueError("servono \"materia\" e \"argomento\"")
    imposta_stato_argomento(materia, nome.strip(), data.get("stato"))
    risultati, avvisi = calcola_avanzamento()
    return {"ok": True, "avanzamento": risultati.get(materia), "avvisi": avvisi}
