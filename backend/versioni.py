"""Versioni del portale e note di aggiornamento (versioni.json)."""

from __future__ import annotations

import datetime
import json
import re

from .cartella import PORTALE

VERSIONI = PORTALE / "versioni.json"
_NUMERO = re.compile(r"^\d+\.\d+\.\d+$")


def _voci(v: dict, gruppo: str, dove: str, avvisi: list) -> list:
    """Voci di "aggiunte" o "correzioni": testo oppure {testo, issue}."""
    elenco = v.get(gruppo, [])
    righe = []
    for r in elenco if isinstance(elenco, list) else [None]:
        if isinstance(r, str) and r.strip():
            righe.append({"testo": r})
        elif isinstance(r, dict) and isinstance(r.get("testo"), str) and r["testo"].strip():
            issue = r.get("issue")
            ok = isinstance(issue, int) and not isinstance(issue, bool) and issue > 0
            if issue is not None and not ok:
                avvisi.append("%s: \"issue\" deve essere un numero, ignorato." % dove)
            righe.append({"testo": r["testo"], "issue": issue} if ok else {"testo": r["testo"]})
        else:
            avvisi.append("%s: voce non valida in \"%s\" (testo o {\"testo\", \"issue\"})." % (dove, gruppo))
    return righe


def carica_versioni() -> dict:
    """{versione, beta, versioni, avvisi}: la versione attuale è la prima, le 0.x sono beta."""
    vuoto = {"versione": None, "beta": True, "versioni": [], "avvisi": []}
    try:
        dati = json.loads(VERSIONI.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return vuoto
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return dict(vuoto, avvisi=["versioni.json non leggibile o non valido: %s" % e])
    elenco = dati.get("versioni") if isinstance(dati, dict) else None
    if not isinstance(elenco, list):
        return dict(vuoto, avvisi=["versioni.json deve contenere { \"versioni\": [ ... ] }."])

    versioni, avvisi = [], []
    for n, v in enumerate(elenco, 1):
        num = v.get("versione") if isinstance(v, dict) else None
        if not (isinstance(num, str) and _NUMERO.match(num)):
            avvisi.append("versioni.json, versione %d: \"versione\" deve essere del tipo \"0.4.0\"." % n)
            continue
        dove = "versioni.json, %s" % num
        voce = {"versione": num, "titolo": v.get("titolo") if isinstance(v.get("titolo"), str) else ""}
        try:
            voce["data"] = datetime.date.fromisoformat(v.get("data", "")).isoformat()
        except (TypeError, ValueError):
            avvisi.append("%s: \"data\" deve essere una data AAAA-MM-GG valida." % dove)
            voce["data"] = None
        voce["aggiunte"] = _voci(v, "aggiunte", dove, avvisi)
        voce["correzioni"] = _voci(v, "correzioni", dove, avvisi)
        versioni.append(voce)
    attuale = versioni[0]["versione"] if versioni else None
    return {"versione": attuale, "beta": bool(attuale and attuale.startswith("0.")), "versioni": versioni, "avvisi": avvisi}
