"""Parti comuni alle richieste HTTP: controlli di sicurezza, risposte, errori e file della pagina."""

from __future__ import annotations

import errno
import json
import re
import traceback
import xml.etree.ElementTree as ET
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

from .cartella import PORTALE

WEB = PORTALE / "web"
FIRMA = "portale-universita"
TIPI_WEB = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".woff2": "font/woff2",
            ".svg": "image/svg+xml"}

# Un .docx o .pptx rovinato, protetto da password o annidato all'infinito
ERRORI_OFFICE = (zipfile.BadZipFile, zlib.error, KeyError, ET.ParseError, EOFError, RuntimeError)

# La pagina esegue solo i suoi script e parla solo con il portale, GitHub e Gemini. Gli stili in linea servono
# a KaTeX e ai colori delle materie, le immagini esterne agli appunti Markdown.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https: http:; "
       "connect-src 'self' https://api.github.com https://generativelanguage.googleapis.com; "
       "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")

MAX_RICHIESTA = 8 * 1024 * 1024  # abbastanza per un appunto da MAX_TESTO in JSON


class NonTrovato(Exception):
    pass


def _messaggio(e: Exception, altrimenti: str) -> str:
    """Testo di un errore per la pagina: quelli del sistema contengono il percorso completo sul PC."""
    if isinstance(e, OSError) and e.errno:
        return {errno.ENOENT: "file non trovato", errno.EACCES: "accesso negato: il file è aperto in un altro programma?",
                errno.ENOSPC: "spazio sul disco esaurito"}.get(e.errno, e.strerror or altrimenti)
    return str(e) or altrimenti


def file_web(percorso: str):
    """File di web/ (CSS, JS e logo della pagina)."""
    p = (PORTALE / percorso.lstrip("/")).resolve()
    if WEB not in p.parents or not p.is_file() or p.suffix not in TIPI_WEB:
        raise NonTrovato
    return p


class HandlerComune(BaseHTTPRequestHandler):
    """Controlli ed errori uguali per tutte le richieste; le sottoclassi definiscono _get() e _post()."""
    da_leggere = 0  # byte del corpo della richiesta non ancora letti

    def log_message(self, *args):
        pass

    def _leggi(self, n: int) -> bytes:
        dati = self.rfile.read(n)
        self.da_leggere = self.da_leggere - len(dati) if dati else 0
        return dati

    def _send(self, code, body: bytes, ctype="application/json; charset=utf-8", extra=None):
        # Il browser legge la risposta solo dopo aver inviato tutto: un file rifiutato va comunque ricevuto
        while self.da_leggere:
            self._leggi(min(self.da_leggere, 2**20))
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _statico(self, p):
        self._send(200, p.read_bytes(), TIPI_WEB[p.suffix], {"Content-Security-Policy": CSP} if p.suffix == ".html" else None)

    def _host_valido(self) -> bool:
        """Con il DNS rebinding un altro sito può puntare a 127.0.0.1, ma il suo Host resta diverso."""
        return self.headers.get("Host") == "127.0.0.1:%d" % self.server.server_address[1]

    def _imprevisto(self, code: int, testo: str):
        traceback.print_exc()  # il dettaglio resta nella finestra del portale
        self._json({"ok": False, "errore": testo}, code)

    def do_GET(self):
        if not self._host_valido():
            return self._json({"ok": False, "errore": "apri http://127.0.0.1:%d" % self.server.server_address[1]}, 403)
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            self._get(url.path, q)
        except NonTrovato:
            self._json({"errore": "file non trovato"}, 404)
        except ERRORI_OFFICE:
            self._json({"errore": "documento vuoto, protetto o rovinato (se è aperto in Word o PowerPoint, prova a salvarlo)"}, 422)
        except ConnectionError:
            pass  # la pagina è stata chiusa prima della risposta
        except (PermissionError, FileNotFoundError, ValueError) as e:
            self._json({"ok": False, "errore": _messaggio(e, "non trovato")}, 404)
        except OSError as e:
            self._json({"ok": False, "errore": _messaggio(e, "lettura non riuscita")}, 500)
        except Exception:
            self._imprevisto(500, "errore imprevisto: il dettaglio è nella finestra del portale")

    def do_POST(self):
        url = urlparse(self.path)
        percorso = url.path
        # Solo dalla pagina del portale e con un Content-Type che un altro sito non può inviare
        # senza un preflight CORS, a cui il server non risponde
        tipo = "application/octet-stream" if percorso == "/api/importa" else "application/json"
        lunghezza = self.headers.get("Content-Length", "0")
        lunghezza = int(lunghezza) if re.match(r"\d+$", lunghezza) else None
        self.da_leggere = min(lunghezza or 0, 2**20)  # anche un rifiuto arriva solo dopo aver letto il corpo
        if (not self._host_valido() or self.headers.get("Origin") != "http://" + self.headers["Host"]
                or tipo not in self.headers.get("Content-Type", "") or lunghezza is None):
            return self._json({"ok": False, "errore": "richiesta non consentita"}, 403)
        self.da_leggere = lunghezza
        try:
            self._post(percorso, {k: v[0] for k, v in parse_qs(url.query).items()}, lunghezza)
        except ConnectionError:
            pass
        except (PermissionError, FileNotFoundError, ValueError) as e:
            self._json({"ok": False, "errore": _messaggio(e, "file non trovato")}, 400)
        except OSError as e:
            self._json({"ok": False, "errore": "operazione non riuscita: %s" % _messaggio(e, "errore del disco")}, 500)
        except (TypeError, AttributeError):  # quasi sempre un campo del tipo sbagliato
            self._imprevisto(400, "dati non validi")
        except Exception:
            self._imprevisto(500, "errore imprevisto: il dettaglio è nella finestra del portale")
