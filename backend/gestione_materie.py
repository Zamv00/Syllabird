"""POST /api/materie: crea, modifica, riordina ed elimina materie.

Spostamento logico: anno e semestre sono campi di materie.json e la cartella non si sposta mai,
perché il suo percorso è la chiave anche negli altri file JSON.
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path

from .avanzamento import carica_programmi
from .base import FILE_NOTE, LOCK_SCRITTURA, PORTALE, ROOT, nascosto, numero, riga_json, safe_path, scrivi_atomico
from .materie import ANNI, COLORE, MATERIE, MAX_NOME, MAX_REPO, SEMESTRI, canonico, errore_nome, repo_validi, valida_scadenze
from .studio import carica_studio, salva_studio

INFO = ("Configurazione delle materie, scritta anche dal portale. Chiave = percorso della cartella della materia "
        "dalla radice della repo (Anno/Semestre/Materia). Tutti i campi sono facoltativi: nome (nome mostrato), "
        "anno (Primo..Quinto Anno) e semestre (Primo o Secondo Semestre) in cui mostrarla, se diversi dalle "
        "cartelle; colore (es. \"#2f5bd3\"), ordine (numero, ordine nel proprio anno/semestre), cfu, docente, "
        "nascosta (true per non mostrarla), repo (repository GitHub \"owner/nome\"), scadenze. Le materie non elencate qui compaiono comunque con i "
        "valori automatici.")
ORDINE_CAMPI = ["nome", "anno", "semestre", "colore", "ordine", "cfu", "docente", "nascosta", "repo", "scadenze"]
FILE_ELIMINABILI = {".gitkeep", FILE_NOTE}  # non impediscono di eliminare una materia


def formatta(dati: dict) -> str:
    """materie.json nello stile scritto a mano: un campo per riga, oggetti negli elenchi su una riga."""
    def valore(v, rientro):
        if isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
            return "[\n" + ",\n".join(rientro + "  " + riga_json(x) for x in v) + "\n" + rientro + "]"
        if isinstance(v, dict) and v:
            campi = (rientro + "  %s: %s" % (json.dumps(k, ensure_ascii=False), valore(x, rientro + "  ")) for k, x in v.items())
            return "{\n" + ",\n".join(campi) + "\n" + rientro + "}"
        return json.dumps(v, ensure_ascii=False)
    chiavi = list(dati)
    righe = []
    for i, k in enumerate(chiavi):
        ultima = i == len(chiavi) - 1
        riga = "  %s: %s%s" % (json.dumps(k, ensure_ascii=False), valore(dati[k], "  "), "" if ultima else ",")
        righe.append(riga + ("\n" if k.startswith("_") and not ultima else ""))  # riga vuota dopo _info
    return "{\n" + "\n".join(righe) + "\n}\n"


def _presenti(dati: dict) -> dict:
    """percorso -> voce di materie.json, per le cartelle Anno/Semestre/Materia e le voci del file."""
    out = {}
    cartelle = lambda d: sorted((e for e in d.iterdir() if e.is_dir() and not nascosto(e.name)), key=lambda e: e.name.lower())
    try:
        for a in cartelle(ROOT):
            if a == PORTALE:
                continue
            for s in cartelle(a):
                for m in cartelle(s):
                    out["%s/%s/%s" % (a.name, s.name, m.name)] = {}
    except OSError:
        pass
    for k, v in dati.items():
        if not k.startswith("_") and len(k.split("/")) == 3:
            out[k] = v if isinstance(v, dict) else {}
    return out


def _gruppo(percorso: str, voce: dict) -> tuple:
    """(anno, semestre) in cui si vede la materia: i campi di materie.json o, se mancano, le cartelle."""
    parti = percorso.split("/")
    return (canonico(voce.get("anno"), ANNI) or canonico(parti[0], ANNI) or parti[0],
            canonico(voce.get("semestre"), SEMESTRI) or canonico(parti[1], SEMESTRI) or parti[1])


def _nome(percorso: str, voce: dict) -> str:
    nome = voce.get("nome")
    return nome.strip() if isinstance(nome, str) and nome.strip() else percorso.split("/")[2]


def _stesso(a: str, b: str) -> bool:
    return a.casefold() == b.casefold()


def _ordine_gruppo(presenti: dict, gruppo: tuple) -> list:
    def chiave(p):
        o = presenti[p].get("ordine")
        return (o if numero(o) else float("inf"), p.lower())
    return sorted([p for p, v in presenti.items() if _gruppo(p, v) == gruppo], key=chiave)


def _imposta_gruppo(voce: dict, percorso: str, gruppo: tuple):
    """Campi anno e semestre: scritti solo se diversi dalle cartelle."""
    parti = percorso.split("/")
    for campo, valore, cartella, elenco in (("anno", gruppo[0], parti[0], ANNI), ("semestre", gruppo[1], parti[1], SEMESTRI)):
        if valore == (canonico(cartella, elenco) or cartella):
            voce.pop(campo, None)
        else:
            voce[campo] = valore


def _metti_in_fondo(dati: dict, presenti: dict, percorso: str, gruppo: tuple):
    voce = dati.setdefault(percorso, {})
    _imposta_gruppo(voce, percorso, gruppo)
    presenti[percorso] = voce
    altri = [p for p in _ordine_gruppo(presenti, gruppo) if p != percorso]
    for i, p in enumerate(altri + [percorso], 1):
        dati.setdefault(p, {})["ordine"] = i
        presenti[p] = dati[p]


def _gruppo_richiesto(data: dict, percorso: str | None = None) -> tuple:
    """(anno, semestre) scelti dal menu; per una materia esistente vale anche il gruppo delle sue cartelle."""
    attuale = _gruppo(percorso, {}) if percorso else (None, None)
    anno = canonico(data.get("anno"), ANNI) or (attuale[0] if data.get("anno") == attuale[0] else None)
    sem = canonico(data.get("semestre"), SEMESTRI) or (attuale[1] if data.get("semestre") == attuale[1] else None)
    if not anno:
        raise ValueError("Anno non valido: scegline uno tra %s" % ", ".join(ANNI))
    if not sem:
        raise ValueError("Semestre non valido: scegli %s" % " o ".join(SEMESTRI))
    return anno, sem


def _controlla_duplicato(presenti: dict, gruppo: tuple, nome: str, escludi: str | None = None):
    for p, v in presenti.items():
        if p != escludi and _gruppo(p, v) == gruppo and _stesso(_nome(p, v), nome):
            raise ValueError("Esiste già una materia \"%s\" in %s, %s" % ((_nome(p, v),) + gruppo))


def _imposta(voce: dict, campo: str, valore):
    """Scrive il campo, o lo toglie se il valore è vuoto."""
    if valore in (None, "", False):
        voce.pop(campo, None)
    else:
        voce[campo] = valore


def _applica_campi(data: dict, voce: dict, percorso: str):
    """Campi del modulo presenti nella richiesta: nome, cfu, docente, colore, nascosta, repo."""
    if "nome" in data:
        nome = data["nome"].strip() if isinstance(data["nome"], str) else ""
        if not nome or len(nome) > MAX_NOME:
            raise ValueError("Il nome non può essere vuoto né più lungo di %d caratteri" % MAX_NOME)
        _imposta(voce, "nome", None if nome == percorso.split("/")[2] else nome)
    if "cfu" in data:
        cfu = data["cfu"]
        if cfu not in (None, "") and not (numero(cfu) and 0 < cfu <= 60):
            raise ValueError("I CFU devono essere un numero tra 1 e 60")
        _imposta(voce, "cfu", int(cfu) if numero(cfu) and float(cfu).is_integer() else cfu)
    if "docente" in data:
        doc = data["docente"].strip() if isinstance(data["docente"], str) else data["docente"]
        if doc not in (None, "") and not (isinstance(doc, str) and len(doc) <= MAX_NOME):
            raise ValueError("Docente non valido")
        _imposta(voce, "docente", doc)
    if "colore" in data:
        col = data["colore"]
        if col not in (None, "") and not (isinstance(col, str) and COLORE.match(col)):
            raise ValueError("Colore non valido")
        _imposta(voce, "colore", col.lower() if col else None)
    if "nascosta" in data:
        if not isinstance(data["nascosta"], bool):
            raise ValueError("\"nascosta\" deve essere true o false")
        _imposta(voce, "nascosta", data["nascosta"])
    if "repo" in data:
        if not repo_validi(data["repo"]):
            raise ValueError("Repository non validi: scrivili come owner/nome, al massimo %d" % MAX_REPO)
        _imposta(voce, "repo", list(dict.fromkeys(data["repo"])) or None)


def _crea(dati: dict, presenti: dict, data: dict, creati: list) -> str:
    err = errore_nome(data.get("nome"), "il nome della materia")
    if err:
        raise ValueError(err)
    nome = data["nome"].strip()
    gruppo = _gruppo_richiesto(data)
    _controlla_duplicato(presenti, gruppo, nome)
    # cartella accanto alle altre materie dello stesso anno e semestre, altrimenti "Anno/Semestre"
    vicina = next((p for p in sorted(presenti, key=str.lower) if _gruppo(p, presenti[p]) == gruppo), None)
    percorso = "/".join((vicina.split("/")[:2] if vicina else list(gruppo)) + [nome])
    if any(_stesso(p, percorso) for p in presenti) or (ROOT / percorso).exists():
        raise ValueError("Esiste già una cartella \"%s\"" % percorso)
    cartella = ROOT / percorso
    for c in reversed([cartella, *list(cartella.parents)[:2]]):
        if not c.exists():
            c.mkdir()
            creati.append(c)
    (cartella / ".gitkeep").write_bytes(b"")  # git non salva le cartelle vuote
    creati.append(cartella / ".gitkeep")
    voce = dati.setdefault(percorso, {})
    _applica_campi({k: data[k] for k in ("cfu", "docente", "colore", "repo") if k in data}, voce, percorso)
    _metti_in_fondo(dati, presenti, percorso, gruppo)
    return percorso


def _modifica(dati: dict, presenti: dict, data: dict) -> str:
    percorso = data.get("materia")
    if not isinstance(percorso, str) or percorso not in presenti:
        raise ValueError("Materia non trovata")
    voce = dati.setdefault(percorso, {})
    if not isinstance(voce, dict):
        raise ValueError("La voce della materia in materie.json non è valida: correggila prima")
    attuale = _gruppo(percorso, voce)
    _applica_campi(data, voce, percorso)
    presenti[percorso] = voce
    gruppo = _gruppo_richiesto({"anno": data.get("anno", attuale[0]), "semestre": data.get("semestre", attuale[1])}, percorso)
    _controlla_duplicato(presenti, gruppo, _nome(percorso, voce), escludi=percorso)
    if gruppo != attuale:
        _metti_in_fondo(dati, presenti, percorso, gruppo)
    if not dati[percorso]:
        dati.pop(percorso)
    return percorso


def _organizza(dati: dict, presenti: dict, data: dict):
    """{materie: [{materia, anno, semestre}, ...]} nell'ordine della pagina. Le materie non elencate restano dove sono."""
    voci = data.get("materie")
    if not isinstance(voci, list):
        raise ValueError("serve \"materie\"")
    posti, nomi = {}, {}
    for v in voci:
        p = v.get("materia") if isinstance(v, dict) else None
        if not isinstance(p, str) or p not in presenti:
            raise ValueError("Materia non trovata: %s" % p)
        if p in posti:
            raise ValueError("La materia \"%s\" compare due volte" % _nome(p, presenti[p]))
        if not isinstance(dati.get(p, {}), dict):
            raise ValueError("La voce \"%s\" in materie.json non è valida: correggila prima" % p)
        gruppo = _gruppo_richiesto(v, p)
        nome = _nome(p, presenti[p])
        if any(_stesso(n, nome) for n in nomi.setdefault(gruppo, [])):
            raise ValueError("Due materie \"%s\" in %s, %s" % ((nome,) + gruppo))
        nomi[gruppo].append(nome)
        posti[p] = gruppo
    contatori = {}
    for p, gruppo in posti.items():
        contatori[gruppo] = contatori.get(gruppo, 0) + 1
        voce = dati.setdefault(p, {})
        _imposta_gruppo(voce, p, gruppo)
        voce["ordine"] = contatori[gruppo]
        presenti[p] = voce
    for p, v in presenti.items():
        gruppo = _gruppo(p, v)
        if p not in posti and any(_stesso(n, _nome(p, v)) for n in nomi.get(gruppo, [])):
            raise ValueError("Esiste già una materia \"%s\" in %s, %s" % ((_nome(p, v),) + gruppo))


def _voce_materia(dati: dict, presenti: dict, percorso) -> dict:
    if not isinstance(percorso, str) or percorso not in presenti:
        raise ValueError("Materia non trovata")
    voce = dati.setdefault(percorso, {})
    if not isinstance(voce, dict) or not isinstance(voce.get("scadenze", []), list):
        raise ValueError("La voce della materia in materie.json non è valida: correggila prima")
    return voce


ERRORI_SCADENZA = {"data": "Data non valida", "tipo": "Tipo non valido: scritto, orale, consegna o altro",
                   "ora": "Ora non valida: usa il formato HH:MM", "note": "Note non valide"}


def _aggiungi_scadenza(dati: dict, presenti: dict, data: dict) -> str:
    """{materia, data, tipo, ora?, note?}: validata come in materie.json, poi le scadenze restano in ordine di data."""
    percorso = data.get("materia")
    voce = _voce_materia(dati, presenti, percorso)
    avvisi = []
    nuova = valida_scadenze(percorso, [{k: data[k] for k in ("data", "tipo", "ora", "note") if data.get(k) not in (None, "")}], avvisi)
    if avvisi:
        campo = next((c for c in ERRORI_SCADENZA if '"%s"' % c in avvisi[0]), "data")
        raise ValueError(ERRORI_SCADENZA[campo])
    if nuova[0]["data"] < datetime.date.today().isoformat():
        raise ValueError("La data è già passata")
    esistenti = voce.get("scadenze", [])
    if nuova[0] in esistenti:
        raise ValueError("Questa scadenza c'è già")
    voce["scadenze"] = sorted(esistenti + nuova, key=lambda x: (x.get("data", ""), x.get("ora", "")))
    return percorso


def _elimina_scadenza(dati: dict, presenti: dict, data: dict) -> str:
    """{materia, scadenza: {data, tipo, ora?}}: toglie la prima scadenza uguale."""
    percorso = data.get("materia")
    voce = _voce_materia(dati, presenti, percorso)
    chiave = lambda s: (s.get("data"), s.get("tipo", "scritto"), s.get("ora")) if isinstance(s, dict) else None
    cercata = chiave(data.get("scadenza") or {})
    esistenti = voce.get("scadenze", [])
    posto = next((i for i, s in enumerate(esistenti) if chiave(s) == cercata), None)
    if posto is None:
        raise ValueError("Scadenza non trovata: forse è già stata eliminata")
    esistenti.pop(posto)
    if not esistenti:
        voce.pop("scadenze")
    if not voce:
        dati.pop(percorso)
    return percorso


def _file_della_materia(cartella: Path) -> list:
    """File che andrebbero persi eliminando la materia (esclusi .gitkeep e Note.md)."""
    if not cartella.is_dir():
        return []
    return sorted((f.relative_to(cartella).as_posix() for f in cartella.rglob("*")
                   if f.is_file() and not (f.parent == cartella and f.name in FILE_ELIMINABILI)), key=str.lower)


def _elimina(dati: dict, presenti: dict, data: dict) -> str:
    """Solo materie senza file: appunti, slide e codice non vengono mai cancellati dal portale."""
    percorso = data.get("materia")
    if not isinstance(percorso, str) or percorso not in presenti:
        raise ValueError("Materia non trovata")
    file = _file_della_materia(safe_path(percorso))
    if file:
        raise ValueError("La cartella contiene %s (%s%s): spostali o eliminali prima, oppure nascondi la materia"
                         % ("1 file" if len(file) == 1 else "%d file" % len(file), ", ".join(file[:3]), ", …" if len(file) > 3 else ""))
    if percorso in carica_programmi()[0]:
        raise ValueError("La materia ha un programma: elimina prima i suoi argomenti, da Modifica programma")
    dati.pop(percorso, None)
    return percorso


def _cancella_cartella(cartella: Path):
    """Cartella vuota della materia (con .gitkeep e Note.md), poi semestre e anno se restano vuoti."""
    if cartella.is_dir():
        for nome in FILE_ELIMINABILI:
            if (cartella / nome).exists():
                (cartella / nome).unlink()
        for d in sorted((d for d in cartella.rglob("*") if d.is_dir()), key=lambda d: len(d.parts), reverse=True):
            d.rmdir()
        cartella.rmdir()
    for c in list(cartella.parents)[:2]:
        try:
            if c != ROOT and c.is_dir() and not any(c.iterdir()):
                c.rmdir()
        except OSError:
            break


def _leggi() -> dict:
    try:
        dati = json.loads(MATERIE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"_info": INFO}
    except ValueError as e:
        raise ValueError("materie.json non è un JSON valido, correggilo prima di salvare (%s)" % e)
    if not isinstance(dati, dict):
        raise ValueError("materie.json deve contenere un oggetto: correggilo prima di salvare")
    return dati


def _salva(dati: dict):
    """_info in cima, poi le materie nell'ordine del file, ciascuna con i campi in ordine fisso."""
    dati.setdefault("_info", INFO)
    dati = {k: dati[k] for k in sorted(dati, key=lambda k: not k.startswith("_"))}
    for k, v in dati.items():
        if not k.startswith("_") and isinstance(v, dict):
            dati[k] = {c: v[c] for c in sorted(v, key=lambda c: ORDINE_CAMPI.index(c) if c in ORDINE_CAMPI else 99)}
    testo = formatta(dati)
    json.loads(testo)
    scrivi_atomico(MATERIE, testo)


def api_materie(data: dict) -> dict:
    azione = data.get("azione")
    if azione not in ("crea", "modifica", "organizza", "elimina", "aggiungi-scadenza", "elimina-scadenza"):
        raise ValueError("azione non valida")
    risposta = {"ok": True, "materia": None}
    with LOCK_SCRITTURA:
        dati = _leggi()
        presenti = _presenti(dati)
        creati = []
        try:
            if azione == "crea":
                risposta["materia"] = _crea(dati, presenti, data, creati)
            elif azione == "modifica":
                risposta["materia"] = _modifica(dati, presenti, data)
            elif azione == "elimina":
                risposta["materia"] = _elimina(dati, presenti, data)
            elif azione == "aggiungi-scadenza":
                risposta["materia"] = _aggiungi_scadenza(dati, presenti, data)
            elif azione == "elimina-scadenza":
                risposta["materia"] = _elimina_scadenza(dati, presenti, data)
            else:
                _organizza(dati, presenti, data)
            _salva(dati)
        except BaseException:
            for c in reversed(creati):  # niente a metà: via le cartelle appena create
                try:
                    c.unlink() if c.is_file() else c.rmdir()
                except OSError:
                    pass
            raise
        if azione == "elimina":
            try:
                _cancella_cartella(ROOT / risposta["materia"])
            except OSError as e:
                risposta["avviso"] = "Materia eliminata dal portale, ma la cartella non si è potuta cancellare (%s)" % e
    percorso = risposta["materia"]
    if azione == "elimina" and percorso in carica_studio()[0]["preparazione"]:
        salva_studio(lambda d: isinstance(d.get("preparazione"), dict) and d["preparazione"].pop(percorso, None))
    return risposta
