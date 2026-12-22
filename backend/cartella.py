"""Dove stanno i dati: la cartella scritta in cartella-dati.txt, scelta al primo avvio."""

from __future__ import annotations

import os
from pathlib import Path

PORTALE = Path(__file__).resolve().parent.parent
FILE_CARTELLA = PORTALE / "cartella-dati.txt"  # impostazione di questo PC, fuori da git


def _scritta() -> str:
    try:
        return FILE_CARTELLA.read_text(encoding="utf-8-sig").strip().strip('"')
    except FileNotFoundError:
        return ""


def cartella_dati() -> Path:
    return (PORTALE / _scritta()).resolve()


def ha_dati(cartella: Path) -> bool:
    """C'è .dati/ oppure almeno una materia, ad esempio in "Primo Anno/Primo Semestre"."""
    try:
        return (cartella / ".dati").is_dir() or any(
            m.is_dir() for a in cartella.iterdir() if a.is_dir() and a.name.lower().endswith(" anno") for m in a.glob("*/*"))
    except OSError:
        return False


def da_scegliere() -> str:
    """"" se si può partire, "prima" al primo avvio, "sparita" se la cartella scelta non c'è più."""
    if not _scritta():
        return "prima"
    return "" if cartella_dati().is_dir() else "sparita"


def proposta() -> Path:
    documenti = Path.home() / "Documents"
    return (documenti if documenti.is_dir() else Path.home()) / "Universita"


def scegli(testo, conferma: bool) -> dict:
    """Crea la cartella se manca e la ricorda. Chiede conferma se contiene già altro."""
    if not isinstance(testo, str) or not testo.strip().strip('"'):
        raise ValueError("Scrivi il percorso della cartella")
    p = Path(testo.strip().strip('"')).expanduser()
    if not p.is_absolute():
        raise ValueError("Scrivi il percorso completo, ad esempio %s" % proposta())
    p = p.resolve()
    if p == PORTALE or PORTALE in p.parents:
        raise ValueError("Questa cartella è dentro l'app: scegline una fuori, così i tuoi appunti restano separati")
    if p.exists() and not p.is_dir():
        raise ValueError("Questo è un file, non una cartella")
    if p.is_dir() and not conferma and not ha_dati(p) and any(p.iterdir()):
        return {"ok": False, "conferma": True, "errore": "La cartella contiene già altri file. Va bene se è quella dell'università: "
                "il portale mostrerà solo le materie in Anno/Semestre/Materia e non toccherà il resto."}
    try:
        (p / ".dati").mkdir(parents=True, exist_ok=True)
        prova = p / ".dati" / ".prova.tmp"
        prova.write_bytes(b"")
        prova.unlink()
    except OSError:
        raise ValueError("Non riesco a scrivere in questa cartella: scegline un'altra")
    tmp = FILE_CARTELLA.with_name(FILE_CARTELLA.name + ".tmp")
    tmp.write_text(str(p) + "\n", encoding="utf-8")
    os.replace(str(tmp), str(FILE_CARTELLA))
    return {"ok": True}
