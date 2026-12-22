"""Azioni sul PC: apri un file, mostralo nella cartella, compila ed esegui un programma C."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .base import ROOT

CODICE = (".c", ".h", ".cpp", ".py", ".java", ".js")
CARTELLA_BUILD = Path(tempfile.gettempdir()) / "syllabird"  # fuori dalle cartelle degli appunti
_GCC_CANDIDATI = [
    r"C:\msys64\ucrt64\bin\gcc.exe", r"C:\msys64\mingw64\bin\gcc.exe", r"C:\msys64\clang64\bin\gcc.exe",
    r"C:\MinGW\bin\gcc.exe", r"C:\TDM-GCC-64\bin\gcc.exe", r"C:\ProgramData\mingw64\mingw64\bin\gcc.exe",
]


def apri(p: Path):
    """Apre file o cartella con l'app predefinita; il codice in un editor, perché l'app predefinita potrebbe eseguirlo."""
    codice = p.is_file() and p.suffix.lower() in CODICE
    if sys.platform == "win32":
        if codice:
            _apri_in_editor(p)
        else:
            os.startfile(str(p))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", *(["-t"] if codice else []), str(p)])
    else:
        subprocess.Popen(["xdg-open", str(p)])


def _apri_in_editor(p: Path):
    """VS Code se c'è, altrimenti l'editor associato al tipo di file, altrimenti Blocco note."""
    comando = shutil.which("code")
    vscode = Path(comando).resolve().parent.parent / "Code.exe" if comando else None
    if vscode and vscode.is_file():
        subprocess.Popen([str(vscode), str(p)])
        return
    try:
        os.startfile(str(p), "edit")
    except OSError:
        subprocess.Popen(["notepad.exe", str(p)])


def mostra(p: Path):
    """Mostra il file selezionato in Esplora file."""
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", str(p)])
    else:
        apri(p.parent)


def trova_gcc() -> str | None:
    """gcc nel PATH o nei percorsi tipici di MSYS2/MinGW (cercato ogni volta: può essere installato dopo)."""
    trovato = shutil.which("gcc")
    if trovato or sys.platform != "win32":
        return trovato
    return next((c for c in _GCC_CANDIDATI if Path(c).is_file()), None)


def sorgenti_progetto(p: Path) -> list:
    """Il file più i .c degli header locali inclusi (#include "liste.h" -> liste.c)."""
    sorgenti, da_vedere = [p], [p]
    while da_vedere:
        s = da_vedere.pop()
        try:
            testo = s.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for nome in re.findall(r'^\s*#\s*include\s*"([^"]+)\.h"', testo, re.M):
            compagno = (s.parent / (nome + ".c")).resolve()
            if compagno.is_file() and compagno not in sorgenti and ROOT in compagno.parents:
                sorgenti.append(compagno)
                da_vedere.append(compagno)
    return sorgenti


def _chi_usa(p: Path) -> list:
    """File .c della stessa cartella con un main che includono l'header di p."""
    header = re.compile(r'#\s*include\s*"' + re.escape(p.stem + ".h") + '"')
    out = []
    for s in sorted(p.parent.glob("*.c")):
        testo = s.read_text(encoding="utf-8", errors="replace")
        if s != p and header.search(testo) and re.search(r"\bmain\s*\(", testo):
            out.append(s.name)
    return out


def compila_ed_esegui(p: Path) -> dict:
    gcc = trova_gcc()
    if not gcc:
        return {"ok": False, "fase": "gcc", "errore": "Compilatore gcc non trovato su questo PC.",
                "aiuto": "Installa MSYS2 da https://www.msys2.org, poi nel terminale MSYS2 esegui "
                         "\"pacman -S mingw-w64-ucrt-x86_64-gcc\" e riavvia il portale."}
    rel = p.relative_to(ROOT).as_posix()
    build = CARTELLA_BUILD / hashlib.sha1(rel.encode("utf-8")).hexdigest()[:12]
    build.mkdir(parents=True, exist_ok=True)
    for vecchio in [*build.glob("*.exe"), *build.glob("*.bat")]:
        try:
            vecchio.unlink()
        except OSError:
            pass  # programma ancora aperto
    nome_exe = re.sub(r"[^\w-]", "_", p.stem) + "_" + str(int(time.time() * 1000) % 10 ** 9)
    exe = build / (nome_exe + (".exe" if sys.platform == "win32" else ""))
    # nomi relativi alla cartella del file, così gli errori di gcc riportano "main.c:12:5: ..."
    nomi = [os.path.relpath(s, p.parent) for s in sorgenti_progetto(p)]
    comando = [gcc, "-Wall", "-g", "-fdiagnostics-color=never", *nomi, "-o", str(exe), "-lm"]
    env = dict(os.environ, PATH=str(Path(gcc).parent) + os.pathsep + os.environ.get("PATH", ""))  # DLL di MSYS2
    try:
        r = subprocess.run(comando, cwd=str(p.parent), env=env, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return {"ok": False, "fase": "compilazione", "errore": "La compilazione ha superato i 60 secondi.", "sorgenti": nomi}
    except OSError as e:
        return {"ok": False, "fase": "gcc", "errore": "Impossibile avviare gcc: %s" % e}
    output = (r.stdout + r.stderr).decode("utf-8", errors="replace").replace("\r\n", "\n").strip()
    risultato = {"sorgenti": nomi, "output": output, "comando": "gcc " + " ".join(comando[1:-3] + ["-o", exe.name, "-lm"])}
    if r.returncode != 0 or not exe.is_file():
        risultato.update(ok=False, fase="compilazione", errore="Errori di compilazione")
        if re.search(r"undefined reference to `(?:WinMain|main)'", output):
            usato_da = _chi_usa(p)
            risultato["aiuto"] = ("Questo file non ha una funzione main: è una parte di un programma più grande. "
                                  + ("Esegui invece %s." % ", ".join(usato_da) if usato_da else "Esegui il file che contiene il main."))
            risultato["esegui_invece"] = [(p.parent / n).relative_to(ROOT).as_posix() for n in usato_da]
        return risultato
    try:
        _avvia_in_terminale(exe, p.parent, p.name, env)
    except OSError as e:
        return dict(risultato, ok=False, fase="esecuzione", errore="Compilato, ma impossibile avviarlo: %s" % e)
    return dict(risultato, ok=True)


def _avvia_in_terminale(exe: Path, cartella: Path, titolo: str, env: dict):
    """Apre il programma in una nuova finestra del terminale, che resta aperta a fine esecuzione."""
    titolo = re.sub(r'[&|<>^%"]', "_", titolo)
    env = dict(env, PORTALE_EXE=str(exe), PORTALE_TITOLO=titolo)  # passati come variabili: niente problemi di virgolette
    if sys.platform == "win32":
        bat = exe.with_suffix(".bat")
        bat.write_text(
            "@echo off\r\n"
            "chcp 65001 >nul\r\n"  # i sorgenti sono UTF-8
            "title %PORTALE_TITOLO%\r\n"
            '"%PORTALE_EXE%"\r\n'
            "echo.\r\n"
            "echo ---- Programma terminato (codice di uscita %ERRORLEVEL%) ----\r\n"
            "pause\r\n", encoding="ascii")
        subprocess.Popen(["cmd", "/c", str(bat)], cwd=str(cartella), env=env, creationflags=subprocess.CREATE_NEW_CONSOLE)
    elif sys.platform == "darwin":
        script = 'cd %s && %s; echo; read -n 1 -p "Premi un tasto per chiudere"' % (shlex.quote(str(cartella)), shlex.quote(str(exe)))
        subprocess.Popen(["osascript", "-e", 'tell application "Terminal" to do script %s' % json.dumps(script)])
    else:
        terminale = shutil.which("x-terminal-emulator") or shutil.which("gnome-terminal") or shutil.which("xterm")
        if not terminale:
            raise OSError("nessun terminale trovato")
        script = '%s; echo; read -n 1 -p "Premi un tasto per chiudere"' % shlex.quote(str(exe))
        subprocess.Popen([terminale, "-e", "bash", "-c", script], cwd=str(cartella), env=env)
