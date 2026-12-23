"""Programma di una materia scritto dal portale: GET e POST /api/programma, su programmi.json."""

from __future__ import annotations

import hashlib
import json

from .avanzamento import PROGRAMMI, SOGLIA, carica_programmi
from .base import LOCK_SCRITTURA, riga_json, safe_path, scrivi_atomico
from .studio import carica_studio, leggi_studio, salva_studio
from .word import normalizza

INFO = ("Programma di ogni materia, scritto anche dal portale. Chiave = cartella della materia. Per ogni argomento: nome, "
        "area, chiavi (parole cercate negli appunti; '*' finale = prefisso, es. 'iniettiv*'; se mancano si cerca il nome), "
        "codice (espressioni regolari cercate nel codice C), peso (di base 1), stato ('fatto' = contalo comunque, 'ignora' = "
        "escludilo dal calcolo). Un argomento è coperto quando i punti raggiungono la soglia della materia (di base 2): ogni "
        "occorrenza vale 1, in un titolo 2, ogni file .c che corrisponde a 'codice' 2. 'escludi' = file o cartelle da non contare.")
MAX_ARGOMENTI = 1000
MAX_LUNGHEZZA = 200
ORDINE_CAMPI = ["area", "nome", "chiavi", "codice", "peso", "stato"]


def _formatta(dati: dict) -> str:
    """Un argomento per riga, come richiede imposta_stato_argomento(), e una riga vuota tra le aree."""
    def argomenti(elenco):
        out, prima = "", None
        for i, a in enumerate(elenco):
            area = a.get("area") if isinstance(a, dict) else None
            out += (",\n" if i else "\n") + ("\n" if i and area != prima else "") + "      " + riga_json(a)
            prima = area
        return "[" + out + "\n    ]" if elenco else "[]"

    def voce(k, v):
        if not isinstance(v, dict) or not v:
            return json.dumps(v, ensure_ascii=False)
        campi = ("    %s: %s" % (json.dumps(c, ensure_ascii=False), argomenti(x) if c == "argomenti" and isinstance(x, list)
                                 else json.dumps(x, ensure_ascii=False)) for c, x in v.items())
        return "{\n" + ",\n".join(campi) + "\n  }"
    return "{\n" + ",\n\n".join("  %s: %s" % (json.dumps(k, ensure_ascii=False), voce(k, v)) for k, v in dati.items()) + "\n}\n"


def _leggi() -> dict:
    try:
        dati = json.loads(PROGRAMMI.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"_info": INFO}
    except ValueError as e:
        raise ValueError("programmi.json non è un JSON valido: correggilo prima di modificare il programma (%s)" % e)
    if not isinstance(dati, dict):
        raise ValueError("programmi.json deve contenere un oggetto: correggilo prima di modificare il programma")
    return dati


def _materia(percorso) -> str:
    if not isinstance(percorso, str) or percorso.startswith("_") or len(percorso.split("/")) != 3 or not safe_path(percorso).is_dir():
        raise ValueError("Materia non trovata")
    return percorso


def _voce(dati: dict, materia: str) -> dict:
    voce = dati.get(materia, {"argomenti": []})
    argomenti = voce.get("argomenti") if isinstance(voce, dict) else None
    if not isinstance(argomenti, list) or not all(
            isinstance(a, dict) and isinstance(a.get("nome"), str) and isinstance(a.get("chiavi", []), list) for a in argomenti):
        raise ValueError("Il programma di questa materia in programmi.json ha un errore: correggilo prima di modificarlo da qui")
    return voce


def _firma(voce: dict) -> str:
    """Cambia se il programma cambia fuori da questa finestra."""
    return hashlib.sha1(json.dumps(voce, ensure_ascii=False).encode("utf-8")).hexdigest()


def leggi_programma(materia) -> dict:
    """Argomenti con il loro posto nel file ("id"): i campi non mostrati si ritrovano da lì al salvataggio."""
    voce = _voce(_leggi(), _materia(materia))
    return {"firma": _firma(voce), "soglia": carica_programmi()[0].get(materia, {}).get("soglia", SOGLIA), "argomenti": [
        {"id": i, "area": str(a.get("area", "")), "nome": a["nome"].strip(), "chiavi": [str(k) for k in a.get("chiavi", [])],
         "codice": bool(a.get("codice"))} for i, a in enumerate(voce["argomenti"])]}


def _testo(v, cosa: str) -> str:
    if not isinstance(v, str):
        raise ValueError("%s non valido" % cosa)
    v = " ".join(v.split())
    if len(v) > MAX_LUNGHEZZA:
        raise ValueError("%s troppo lungo (massimo %d caratteri): \"%s…\"" % (cosa, MAX_LUNGHEZZA, v[:40]))
    return v


def _argomenti(richiesti, vecchi: list) -> tuple:
    """(argomenti da scrivere, {nome vecchio: nome nuovo} di quelli rinominati)."""
    if not isinstance(richiesti, list) or len(richiesti) > MAX_ARGOMENTI:
        raise ValueError("Servono da 0 a %d argomenti" % MAX_ARGOMENTI)
    out, rinominati, nomi, usati = [], {}, set(), set()
    for r in richiesti:
        if not isinstance(r, dict) or not isinstance(r.get("chiavi"), list):
            raise ValueError("argomento non valido")
        posto = r.get("id")
        if posto is not None and (type(posto) is not int or not 0 <= posto < len(vecchi) or posto in usati):
            raise ValueError("argomento non valido")
        vecchio = {} if posto is None else vecchi[posto]
        usati.add(posto)
        nome = _testo(r.get("nome"), "Nome dell'argomento")
        if not nome:
            raise ValueError("Ogni argomento deve avere un nome")
        if nome in nomi:  # la preparazione è salvata per nome
            raise ValueError("L'argomento \"%s\" compare due volte: cambia uno dei due nomi" % nome)
        nomi.add(nome)
        chiavi = [k for k in (_testo(k, "Parola da cercare") for k in r["chiavi"]) if k.rstrip("* ")]
        nuovo = dict(vecchio, area=_testo(r.get("area", ""), "Nome dell'area"), nome=nome)
        nuovo.pop("chiavi", None)
        if chiavi:
            nuovo["chiavi"] = list(dict.fromkeys(chiavi))
        out.append({k: nuovo[k] for k in sorted(nuovo, key=lambda k: ORDINE_CAMPI.index(k) if k in ORDINE_CAMPI else 99)})
        if vecchio and vecchio["nome"].strip() != nome:
            rinominati[vecchio["nome"].strip()] = nome
    return out, rinominati


def _rinomina_preparazione(materia: str, rinominati: dict):
    def modifica(dati):
        prep = dati["preparazione"][materia]
        spostati = {rinominati[k]: prep[k] for k in list(prep) if k in rinominati}
        for nome in [*rinominati, *rinominati.values()]:
            prep.pop(nome, None)
        prep.update(spostati)
    salva_studio(modifica)


def rinomina_escluso(vecchio: str, nuovo: str):
    """Un file rinominato che era in "escludi" resta escluso. Da chiamare sotto LOCK_SCRITTURA."""
    materia = "/".join(vecchio.split("/")[:3])
    vecchio, nuovo = vecchio[len(materia) + 1:], nuovo[len(materia) + 1:]
    e_lui = lambda e: isinstance(e, str) and normalizza(e.strip("/")) == normalizza(vecchio)
    if any(e_lui(e) for e in carica_programmi()[0].get(materia, {}).get("escludi", [])):
        dati = _leggi()
        dati[materia]["escludi"] = [nuovo if e_lui(e) else e for e in dati[materia]["escludi"]]
        scrivi_atomico(PROGRAMMI, _formatta(dati))


def api_programma(data: dict) -> dict:
    """POST {materia, firma, argomenti: [{id o null, area, nome, chiavi}]}: l'elenco intero, nell'ordine voluto."""
    materia = _materia(data.get("materia"))
    with LOCK_SCRITTURA:
        dati = _leggi()
        voce = _voce(dati, materia)
        if data.get("firma") != _firma(voce):
            raise ValueError("Il programma è cambiato nel frattempo: chiudi e riapri la finestra")
        argomenti, rinominati = _argomenti(data.get("argomenti"), voce["argomenti"])
        if rinominati:
            leggi_studio()  # se è rovinato ci si ferma prima di scrivere: la preparazione non si perde
        if argomenti:
            dati[materia] = dict(voce, argomenti=argomenti)
        else:
            dati.pop(materia, None)
        PROGRAMMI.parent.mkdir(exist_ok=True)
        scrivi_atomico(PROGRAMMI, _formatta(dati))
    if rinominati and materia in carica_studio()[0]["preparazione"]:
        _rinomina_preparazione(materia, rinominati)
    return {"ok": True}
