"""Configurazione delle materie (materie.json): lettura e validazione."""

from __future__ import annotations

import datetime
import json
import re

from .base import DATI, numero

MATERIE = DATI / "materie.json"
ANNI = ["Primo Anno", "Secondo Anno", "Terzo Anno", "Quarto Anno", "Quinto Anno"]
SEMESTRI = ["Primo Semestre", "Secondo Semestre"]
MAX_NOME = 80
TIPI_SCADENZA = ("scritto", "orale", "consegna", "altro")

COLORE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
REPO = re.compile(r"^[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$")  # repository GitHub "owner/nome"
MAX_REPO = 10
_ORA = re.compile(r"^([01]?\d|2[0-3]):[0-5]\d$")
_CARATTERI_VIETATI = set('<>:"/\\|?*')
_NOMI_RISERVATI = {"CON", "PRN", "AUX", "NUL", *("COM%d" % i for i in range(1, 10)), *("LPT%d" % i for i in range(1, 10))}

# campo -> (controllo, cosa deve essere)
_CAMPI = {
    "nome": (lambda v: isinstance(v, str) and v.strip(), "un testo non vuoto"),
    "anno": (lambda v: canonico(v, ANNI), "uno tra \"Primo Anno\" e \"Quinto Anno\""),
    "semestre": (lambda v: canonico(v, SEMESTRI), "\"Primo Semestre\" o \"Secondo Semestre\""),
    "colore": (lambda v: isinstance(v, str) and COLORE.match(v), "un colore esadecimale, es. \"#2f5bd3\""),
    "ordine": (numero, "un numero"),
    "cfu": (numero, "un numero"),
    "docente": (lambda v: isinstance(v, str), "un testo"),
    "nascosta": (lambda v: isinstance(v, bool), "true o false"),
    "scadenze": (lambda v: isinstance(v, list), "un elenco [ {\"data\": \"AAAA-MM-GG\", ...} ]"),
    "repo": (lambda v: repo_validi(v), "un elenco di al massimo %d repository GitHub \"owner/nome\"" % MAX_REPO),
}


def repo_validi(v) -> bool:
    return isinstance(v, list) and len(v) <= MAX_REPO and all(isinstance(r, str) and REPO.match(r) for r in v)


def canonico(valore, elenco: list) -> str | None:
    """"secondo anno" -> "Secondo Anno" se è nell'elenco, altrimenti None."""
    if not isinstance(valore, str):
        return None
    return next((x for x in elenco if x.casefold() == valore.strip().casefold()), None)


def errore_nome(nome, cosa: str = "il nome", massimo: int = MAX_NOME) -> str | None:
    """Perché un nome non può essere una cartella su Windows; None se va bene."""
    Cosa = cosa.capitalize()
    if not isinstance(nome, str) or not nome.strip():
        return "%s non può essere vuoto" % Cosa
    nome = nome.strip()
    if len(nome) > massimo:
        return "%s è troppo lungo (massimo %d caratteri)" % (Cosa, massimo)
    vietati = sorted({c for c in nome if c in _CARATTERI_VIETATI or ord(c) < 32})
    if vietati:
        return "%s non può contenere %s" % (Cosa, " ".join(c if ord(c) >= 32 else "caratteri di controllo" for c in vietati))
    if nome.startswith((".", "~$")) or nome.endswith("."):
        return "%s non può iniziare o finire con un punto" % Cosa
    if nome.split(".")[0].strip().upper() in _NOMI_RISERVATI:
        return "\"%s\" è un nome riservato da Windows" % nome
    return None


def valida_scadenze(percorso: str, voci: list, avvisi: list) -> list:
    """Scadenze valide in ordine di data; quelle errate vengono scartate con un avviso."""
    out = []
    for n, v in enumerate(voci, 1):
        dove = "materie.json, \"%s\", scadenza %d" % (percorso, n)
        if not isinstance(v, dict):
            avvisi.append("%s: deve essere un oggetto con almeno \"data\"." % dove)
            continue
        try:
            data = datetime.date.fromisoformat(v.get("data", "")).isoformat()
        except (TypeError, ValueError):
            avvisi.append("%s: \"data\" deve essere una data AAAA-MM-GG valida." % dove)
            continue
        tipo = v.get("tipo", "scritto")
        if tipo not in TIPI_SCADENZA:
            avvisi.append("%s: \"tipo\" deve essere uno tra %s." % (dove, ", ".join(TIPI_SCADENZA)))
            continue
        voce = {"data": data, "tipo": tipo}
        for campo in ("ora", "note"):
            if campo not in v:
                continue
            if isinstance(v[campo], str) and (campo != "ora" or _ORA.match(v[campo])):
                voce[campo] = v[campo]
            else:
                avvisi.append("%s: \"%s\" non valido, ignorato%s." % (dove, campo, " (formato HH:MM)" if campo == "ora" else ""))
        for campo in [c for c in v if c not in ("data", "tipo", "ora", "note")]:
            avvisi.append("%s: campo sconosciuto \"%s\"." % (dove, campo))
        out.append(voce)
    return sorted(out, key=lambda x: (x["data"], x.get("ora", "")))


def carica_materie() -> tuple:
    """(configurazione valida per percorso, avvisi). Un errore non blocca mai il portale."""
    if not MATERIE.exists():
        return {}, []
    try:
        dati = json.loads(MATERIE.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        return {}, ["materie.json non leggibile: %s" % e]
    except ValueError as e:
        return {}, ["materie.json non è un JSON valido (%s): uso i valori automatici." % e]
    if not isinstance(dati, dict):
        return {}, ["materie.json deve contenere un oggetto { \"percorso materia\": {...} }."]

    config, avvisi = {}, []
    for percorso, voce in dati.items():
        if percorso.startswith("_"):
            continue
        if not isinstance(voce, dict):
            avvisi.append("materie.json, \"%s\": la voce deve essere un oggetto." % percorso)
            continue
        parti = percorso.split("/")
        if len(parti) != 3 or any(errore_nome(p) for p in parti):
            avvisi.append("materie.json, \"%s\": il percorso deve essere Anno/Semestre/Materia." % percorso)
            continue
        valida = {}
        for campo, valore in voce.items():
            if campo not in _CAMPI:
                avvisi.append("materie.json, \"%s\": campo sconosciuto \"%s\"." % (percorso, campo))
                continue
            controllo, attesi = _CAMPI[campo]
            if not controllo(valore):
                avvisi.append("materie.json, \"%s\": \"%s\" deve essere %s." % (percorso, campo, attesi))
            elif campo == "scadenze":
                valida[campo] = valida_scadenze(percorso, valore, avvisi)
            elif campo in ("anno", "semestre"):
                valida[campo] = canonico(valore, ANNI if campo == "anno" else SEMESTRI)
            else:
                valida[campo] = valore
        config[percorso] = valida
    return config, avvisi
