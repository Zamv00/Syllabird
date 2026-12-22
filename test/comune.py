"""Prepara una copia dell'app con dati inventati in una cartella temporanea: i test non vedono mai i dati veri."""

import atexit
import http.client
import json
import shutil
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

ORIGINALE = Path(__file__).resolve().parent.parent
TEMP = Path(tempfile.mkdtemp(prefix="syllabird-test-")).resolve()
atexit.register(shutil.rmtree, str(TEMP), ignore_errors=True)
APP, DATI = TEMP / "portale", TEMP / "dati"
shutil.copytree(str(ORIGINALE), str(APP), ignore=shutil.ignore_patterns(
    "cartella-dati.txt", ".porta", ".cache*", "__pycache__", "katex", ".git", ".github", "test"))
DATI.mkdir()
(APP / "cartella-dati.txt").write_text(str(DATI), encoding="utf-8")
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

import server  # noqa: E402
from backend import base, primo_avvio  # noqa: E402

assert base.ROOT == DATI, "i test devono usare solo la cartella temporanea"

MATERIA = "Primo Anno/Primo Semestre/Fisica"
WORD = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>%s</w:t></w:r></w:p></w:body></w:document>'


def word(percorso: Path, testo: str):
    with zipfile.ZipFile(str(percorso), "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", WORD % testo)


class Prova(unittest.TestCase):
    """Ogni test parte da dati nuovi; il server è uno solo per tutti."""
    server = None

    @classmethod
    def setUpClass(cls):
        if Prova.server is None:
            server.PORTE = [0]
            Prova.server = server.avvia_server()
            primo_avvio.attiva(Prova.server)
            threading.Thread(target=Prova.server.serve_forever, daemon=True).start()
        cls.porta = Prova.server.server_address[1]
        cls.host = "127.0.0.1:%d" % cls.porta

    def setUp(self):
        for x in DATI.iterdir():
            shutil.rmtree(str(x)) if x.is_dir() else x.unlink()
        self.cartella = DATI / MATERIA
        self.cartella.mkdir(parents=True)
        (DATI / ".dati").mkdir()
        (self.cartella / "Forze.md").write_text("# Forze\n\nTesto\n", encoding="utf-8")

    def chiama(self, metodo, percorso, corpo=None, togli=(), **intestazioni):
        """(codice, corpo, intestazioni) di una richiesta come la manda la pagina, salvo modifiche."""
        h = {"Host": self.host}
        if metodo == "POST":
            h.update({"Origin": "http://" + self.host, "Content-Type": "application/json", "Content-Length": str(len(corpo or b""))})
        h.update({k.replace("_", "-"): v for k, v in intestazioni.items()})
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=20)
        try:
            c.putrequest(metodo, percorso, skip_host=True)
            for k, v in h.items():
                if k not in togli:
                    c.putheader(k, v)
            c.endheaders(corpo)
            r = c.getresponse()
            return r.status, r.read(), dict(r.getheaders())
        finally:
            c.close()

    def get(self, percorso):
        codice, corpo, _ = self.chiama("GET", percorso)
        return codice, json.loads(corpo.decode("utf-8"))

    def post(self, percorso, dati, **k):
        codice, corpo, _ = self.chiama("POST", percorso, json.dumps(dati).encode("utf-8"), **k)
        return codice, json.loads(corpo.decode("utf-8"))

    def scrivi_json(self, nome, dati):
        testo = dati if isinstance(dati, str) else json.dumps(dati, ensure_ascii=False)
        (DATI / ".dati" / nome).write_text(testo, encoding="utf-8")

    def leggi_json(self, nome):
        return json.loads((DATI / ".dati" / nome).read_text(encoding="utf-8"))
