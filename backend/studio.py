"""Dati di studio (studio.json): livello di preparazione di ogni argomento."""

from __future__ import annotations

import datetime
import json

from .avanzamento import carica_programmi
from .base import DATI, LOCK_SCRITTURA, scrivi_atomico

STUDIO = DATI / "studio.json"
LIVELLI = ("ripassare", "ok", "sicuro")
INFO = ("Dati di studio scritti dal portale. preparazione: materia -> argomento -> "
        "{livello: ripassare|ok|sicuro, data: AAAA-MM-GG}.")


def leggi_studio() -> dict:
    try:
        dati = json.loads(STUDIO.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(dati, dict):
        raise ValueError("deve contenere un oggetto")
    return dati


def carica_studio() -> tuple:
    """({"preparazione": {materia: {argomento: {livello, data}}}}, avvisi). Le voci errate vengono ignorate."""
    vuoto = {"preparazione": {}}
    try:
        grezzo = leggi_studio().get("preparazione", {})
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return vuoto, ["studio.json non valido (%s): livelli di preparazione non mostrati." % e]
    if not isinstance(grezzo, dict):
        return vuoto, ["studio.json: \"preparazione\" deve essere un oggetto."]
    avvisi, prep = [], {}
    for materia, argomenti in grezzo.items():
        if not isinstance(argomenti, dict):
            avvisi.append("studio.json, \"%s\": deve essere un oggetto { \"argomento\": {...} }." % materia)
            continue
        for nome, v in argomenti.items():
            if not isinstance(v, dict) or v.get("livello") not in LIVELLI:
                avvisi.append("studio.json, \"%s\", \"%s\": \"livello\" deve essere uno tra %s." % (materia, nome, ", ".join(LIVELLI)))
                continue
            data = v.get("data") if isinstance(v.get("data"), str) else None
            prep.setdefault(materia, {})[nome] = {"livello": v["livello"], "data": data}
    return {"preparazione": prep}, avvisi


def salva_studio(modifica):
    """Legge studio.json, applica modifica(dati) e lo riscrive."""
    with LOCK_SCRITTURA:
        try:
            dati = leggi_studio()
        except (UnicodeDecodeError, ValueError) as e:
            raise ValueError("studio.json non valido, correggilo prima di salvare (%s)" % e)
        dati.setdefault("_info", INFO)
        modifica(dati)
        scrivi_atomico(STUDIO, json.dumps(dati, ensure_ascii=False, indent=2) + "\n")


def api_livello(data: dict) -> dict:
    """POST /api/studio/livello {materia, argomento, livello}: livello null toglie la valutazione."""
    materia, nome, livello = data.get("materia"), data.get("argomento"), data.get("livello")
    if not isinstance(materia, str) or not isinstance(nome, str):
        raise ValueError("servono \"materia\" e \"argomento\"")
    if livello not in LIVELLI + (None,):
        raise ValueError("livello non valido")
    nome = nome.strip()
    prog = carica_programmi()[0].get(materia)
    if not prog or nome not in [a["nome"] for a in prog["argomenti"]]:
        raise ValueError("argomento non trovato nel programma")

    def modifica(dati):
        if not isinstance(dati.get("preparazione"), dict):
            dati["preparazione"] = {}
        prep = dati["preparazione"]
        if not isinstance(prep.get(materia), dict):
            prep[materia] = {}
        if livello:
            prep[materia][nome] = {"livello": livello, "data": datetime.date.today().isoformat()}
        else:
            prep[materia].pop(nome, None)
            if not prep[materia]:
                prep.pop(materia)
    salva_studio(modifica)
    studio, avvisi = carica_studio()
    return {"ok": True, "preparazione": studio["preparazione"].get(materia, {}), "avvisi": avvisi}
