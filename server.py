"""Syllabird: pagina locale per consultare appunti, slide ed esercizi.

Avvio: python server.py (oppure doppio clic su Avvia Syllabird.bat).
Il server ascolta solo su 127.0.0.1: è raggiungibile solo da questo PC.
"""

from __future__ import annotations

import json
import socket
import sys
import webbrowser
from http.server import ThreadingHTTPServer
from urllib.request import urlopen

from backend.cartella import PORTALE, da_scegliere
from backend.http_comune import FIRMA
from backend.primo_avvio import Benvenuto, attiva
from backend.versioni import carica_versioni

# 127.0.0.1 e non "localhost": alcuni browser provano prima IPv6, dove il server non ascolta
HOST = "127.0.0.1"
# Windows (Hyper-V/WSL) riserva intervalli di porte diversi su ogni PC: si provano in ordine, 0 = scelta dal sistema
PORTE = [4765, 3765, 5765, 6765, 0]
FILE_PORTA = PORTALE / ".porta"


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # la pagina chiede una trentina di file insieme: con la coda di base (5) alcuni non arrivavano
    allow_reuse_address = sys.platform != "win32"  # su Windows permetterebbe a due server di usare la stessa porta

    def server_bind(self):
        if sys.platform == "win32":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def portale_gia_attivo() -> int | None:
    try:
        porta = int(FILE_PORTA.read_text().strip())
        with urlopen("http://%s:%d/api/ping" % (HOST, porta), timeout=1) as r:
            if json.loads(r.read()).get("app") == FIRMA:
                return porta
    except (OSError, ValueError):
        pass
    return None


def avvia_server() -> ThreadingHTTPServer:
    """Parte con la pagina di benvenuto; attiva() lo fa diventare il portale."""
    errori = []
    for porta in PORTE:
        try:
            return Server((HOST, porta), Benvenuto)
        except OSError as e:
            errori.append("  porta %s: %s" % (porta or "automatica", e))
    sys.exit("\n".join(["Impossibile avviare il server, nessuna porta disponibile:"] + errori))


def main():
    apri_browser = "--no-browser" not in sys.argv

    porta = portale_gia_attivo()
    if porta:
        print("Il portale è già attivo su http://%s:%d" % (HOST, porta))
        if apri_browser:
            webbrowser.open("http://%s:%d" % (HOST, porta))
        return

    server = avvia_server()
    if not da_scegliere():
        attiva(server)
    porta = server.server_address[1]
    try:
        FILE_PORTA.write_text(str(porta))
    except OSError:
        pass
    url = "http://%s:%d" % (HOST, porta)
    if porta != PORTE[0]:
        print("(porta %d non disponibile su questo PC, uso la %d)" % (PORTE[0], porta))
    versione = carica_versioni()["versione"]
    print("Syllabird%s attivo su %s  (Ctrl+C per chiudere)" % (" v" + versione if versione else "", url))
    if apri_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        try:
            FILE_PORTA.unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()
