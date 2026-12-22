"""Libretto (libretto.json): esiti degli esami e impostazioni per media e base di laurea."""

from __future__ import annotations

import datetime
import json

from .base import DATI, LOCK_SCRITTURA, numero, riga_json, scrivi_atomico
from .note import cartella_materia

LIBRETTO = DATI / "libretto.json"
MAX_NOME_ESAME = 80
IMPOSTAZIONI = {"lode": 30, "base": 110, "cfu_laurea": 180}
INFO = ("Libretto scritto dal portale. impostazioni: lode (valore della lode nella media), base (punti della base "
        "di laurea: media ponderata x base / 30), cfu_laurea. esami: uno per riga, con materia (percorso della cartella) "
        "oppure nome (esami fuori dal portale); voto 18-30 e lode, oppure idoneita: true; data AAAA-MM-GG; cfu.")


def _data(v) -> str:
    try:
        d = datetime.date.fromisoformat(v)
    except (TypeError, ValueError):
        raise ValueError("Data non valida")
    if d > datetime.date.today():
        raise ValueError("La data non può essere nel futuro")
    return d.isoformat()


def valida_esame(v) -> dict:
    """Esame normalizzato, oppure ValueError con un messaggio per l'utente."""
    if not isinstance(v, dict):
        raise ValueError("Esame non valido")
    if isinstance(v.get("materia"), str) == isinstance(v.get("nome"), str):
        raise ValueError("Serve la materia oppure il nome dell'esame")
    voce = {}
    if isinstance(v.get("materia"), str):
        voce["materia"] = v["materia"]
    else:
        nome = v["nome"].strip()
        if not nome or len(nome) > MAX_NOME_ESAME:
            raise ValueError("Il nome dell'esame non può essere vuoto né più lungo di %d caratteri" % MAX_NOME_ESAME)
        voce["nome"] = nome
    if v.get("idoneita") is True:
        voce["idoneita"] = True
    else:
        voto = v.get("voto")
        if not (isinstance(voto, int) and not isinstance(voto, bool) and 18 <= voto <= 30):
            raise ValueError("Il voto deve essere tra 18 e 30")
        voce["voto"] = voto
        if v.get("lode") is True:
            if voto != 30:
                raise ValueError("La lode si può avere solo con 30")
            voce["lode"] = True
    if v.get("data") not in (None, ""):
        voce["data"] = _data(v["data"])
    cfu = v.get("cfu")
    if cfu not in (None, ""):
        if not (numero(cfu) and 0 < cfu <= 60):
            raise ValueError("I CFU devono essere un numero tra 1 e 60")
        voce["cfu"] = int(cfu) if float(cfu).is_integer() else cfu
    elif "nome" in voce:
        raise ValueError("Per un esame fuori dal portale servono i CFU")
    return voce


def chiave(e: dict) -> str:
    return "m:" + e["materia"] if "materia" in e else "n:" + e["nome"].lower()


def _grezzo() -> dict:
    try:
        dati = json.loads(LIBRETTO.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(dati, dict):
        raise ValueError("deve contenere un oggetto")
    return dati


def _impostazioni(v) -> dict:
    imp = dict(IMPOSTAZIONI)
    if not isinstance(v, dict):
        return imp
    if numero(v.get("lode")) and 30 <= v["lode"] <= 35:
        imp["lode"] = v["lode"]
    if numero(v.get("base")) and 0 < v["base"] <= 1000:
        imp["base"] = v["base"]
    if v.get("cfu_laurea") is None or (numero(v.get("cfu_laurea")) and 0 < v["cfu_laurea"] <= 500):
        imp["cfu_laurea"] = v.get("cfu_laurea", IMPOSTAZIONI["cfu_laurea"])
    return imp


def carica_libretto() -> tuple:
    """({impostazioni, esami}, avvisi). Gli esami errati vengono ignorati con un avviso."""
    try:
        grezzo = _grezzo()
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return {"impostazioni": dict(IMPOSTAZIONI), "esami": []}, ["libretto.json non valido (%s): libretto vuoto." % e]
    avvisi, esami, viste = [], [], set()
    for n, v in enumerate(grezzo.get("esami", []) if isinstance(grezzo.get("esami"), list) else [], 1):
        try:
            e = valida_esame(v)
        except ValueError as err:
            avvisi.append("libretto.json, esame %d: %s." % (n, err))
            continue
        if chiave(e) in viste:
            avvisi.append("libretto.json, esame %d: compare due volte, ignorato." % n)
            continue
        viste.add(chiave(e))
        esami.append(e)
    return {"impostazioni": _impostazioni(grezzo.get("impostazioni")), "esami": esami}, avvisi


def _salva(dati: dict):
    righe = ",\n".join("    " + riga_json(e) for e in dati["esami"])
    testo = ('{\n  "_info": %s,\n  "impostazioni": %s,\n  "esami": [%s]\n}\n'
             % (json.dumps(INFO, ensure_ascii=False), riga_json(dati["impostazioni"]), "\n" + righe + "\n  " if righe else ""))
    json.loads(testo)
    scrivi_atomico(LIBRETTO, testo)


def api_libretto(data: dict) -> dict:
    """POST /api/libretto: {azione: salva, esame, prima?} | {azione: elimina, chiave} | {azione: impostazioni, impostazioni}."""
    azione = data.get("azione")
    if azione not in ("salva", "elimina", "impostazioni"):
        raise ValueError("azione non valida")
    with LOCK_SCRITTURA:
        try:
            _grezzo()  # un file rovinato non si sovrascrive
        except (UnicodeDecodeError, ValueError) as e:
            raise ValueError("libretto.json non valido, correggilo prima di salvare (%s)" % e)
        dati = carica_libretto()[0]
        if azione == "salva":
            e = valida_esame(data.get("esame"))
            if "materia" in e:
                cartella_materia(e["materia"])  # la materia deve esistere
            # prima: chiave dell'esame che si modifica; senza, è un esame nuovo (per una materia si aggiorna il suo esito)
            prima = data.get("prima") or (chiave(e) if "materia" in e else None)
            if chiave(e) != prima and any(chiave(x) == chiave(e) for x in dati["esami"]):
                raise ValueError("C'è già un esame \"%s\"" % e.get("nome", ""))
            altri = [x for x in dati["esami"] if chiave(x) != prima]
            dati["esami"] = sorted(altri + [e], key=lambda x: (x.get("data", "9999"), x.get("nome", x.get("materia", "")).lower()))
        elif azione == "elimina":
            if not any(chiave(x) == data.get("chiave") for x in dati["esami"]):
                raise ValueError("Esame non trovato: forse è già stato tolto")
            dati["esami"] = [x for x in dati["esami"] if chiave(x) != data.get("chiave")]
        else:
            nuove = data.get("impostazioni") or {}
            if not (numero(nuove.get("lode")) and 30 <= nuove["lode"] <= 35):
                raise ValueError("La lode deve valere tra 30 e 35")
            if not (numero(nuove.get("base")) and 0 < nuove["base"] <= 1000):
                raise ValueError("Base di laurea non valida")
            if nuove.get("cfu_laurea") is not None and not (numero(nuove["cfu_laurea"]) and 0 < nuove["cfu_laurea"] <= 500):
                raise ValueError("I CFU della laurea devono essere tra 1 e 500")
            dati["impostazioni"] = {k: nuove.get(k) for k in IMPOSTAZIONI}
        _salva(dati)
    return {"ok": True, "libretto": carica_libretto()[0]}
