"""Scelta della cartella dei dati al primo avvio e materia di esempio."""

import http.client
import json
import shutil
import subprocess
import sys
import time
import unittest

from comune import APP, DATI, TEMP, Prova

ESEMPIO = "Primo Anno/Primo Semestre/Algoritmi (esempio)"
AVVIA = "import server; server.PORTE = [0]; server.main()"


class PrimoAvvio(unittest.TestCase):
    """Copie dell'app appena clonate, avviate in un altro processo."""

    def setUp(self):
        self.base = TEMP / self.id().split(".")[-1]
        self.app = self.base / "Syllabird"
        shutil.copytree(str(APP), str(self.app), ignore=shutil.ignore_patterns("cartella-dati.txt", ".porta", "__pycache__"))
        (self.app / ".git").mkdir()
        self.scelta = self.app / "cartella-dati.txt"

    def avvia(self):
        p = subprocess.Popen([sys.executable, "-B", "-c", AVVIA, "--no-browser"], cwd=str(self.app),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        porta = self.app / ".porta"
        fine = time.time() + 20
        while time.time() < fine and p.poll() is None and not (porta.exists() and porta.read_text()):
            time.sleep(0.05)
        self.host = "127.0.0.1:" + porta.read_text()

    def chiama(self, metodo, percorso, dati=None, origine=None):
        c = http.client.HTTPConnection(self.host, timeout=20)
        try:
            c.request(metodo, percorso, json.dumps(dati) if dati is not None else None,
                      {"Origin": origine or "http://" + self.host, "Content-Type": "application/json"})
            r = c.getresponse()
            return r.status, r.read().decode("utf-8")
        finally:
            c.close()

    def scegli(self, cartella, **altro):
        codice, testo = self.chiama("POST", "/api/cartella", dict(altro, cartella=str(cartella)))
        return codice, json.loads(testo)

    def pagina(self):
        return "benvenuto" if "benvenuto.js" in self.chiama("GET", "/")[1] else "portale"

    def test_copia_appena_clonata(self):
        self.avvia()
        self.assertEqual(self.pagina(), "benvenuto")
        self.assertEqual(json.loads(self.chiama("GET", "/api/cartella")[1])["motivo"], "prima")
        self.assertEqual(self.chiama("GET", "/api/albero")[0], 200)  # la pagina, non i dati
        self.assertEqual(self.chiama("POST", "/api/cartella", {"cartella": str(self.base / "x")}, "http://esempio.it")[0], 403)
        for no in ("", "relativa", self.app, self.app / "dati", self.app / "server.py"):
            codice, r = self.scegli(no)
            self.assertEqual((codice, r["ok"]), (400, False), no)
        self.assertFalse(self.scelta.exists())
        dati = self.base / "Università" / "Appunti"
        self.assertEqual(self.scegli(dati), (200, {"ok": True}))
        self.assertEqual(self.pagina(), "portale")
        self.assertTrue((dati / ".dati").is_dir())
        self.assertEqual(self.scelta.read_text(encoding="utf-8").strip(), str(dati.resolve()))
        self.assertEqual(json.loads(self.chiama("GET", "/api/albero")[1])["cartelle"], [])
        self.assertFalse((self.app / ".dati").exists())

    def test_cartella_con_altri_file(self):
        altra = self.base / "Documenti"
        altra.mkdir()
        (altra / "x.txt").write_text("x")
        self.avvia()
        self.assertTrue(self.scegli(altra)[1]["conferma"])
        self.assertEqual(list(altra.iterdir()), [altra / "x.txt"])
        self.assertTrue(self.scegli(altra, conferma=True)[1]["ok"])

    def test_cartella_sparita(self):
        dati = self.base / "dati"
        self.scelta.write_text(str(dati), encoding="utf-8")
        self.avvia()
        self.assertEqual(self.pagina(), "benvenuto")
        r = json.loads(self.chiama("GET", "/api/cartella")[1])
        self.assertEqual((r["motivo"], r["attuale"]), ("sparita", str(dati)))
        self.assertFalse(json.loads(self.chiama("POST", "/api/cartella", {"riprova": True})[1])["ok"])
        dati.mkdir()
        self.assertTrue(json.loads(self.chiama("POST", "/api/cartella", {"riprova": True})[1])["ok"])
        self.assertEqual(self.pagina(), "portale")

    def test_materie_accanto_all_app_non_bastano(self):
        """Senza cartella-dati.txt si sceglie sempre: l'app non va a cercare i dati da sola."""
        (self.base / "Primo Anno/Primo Semestre/Fisica").mkdir(parents=True)
        (self.base / ".dati").mkdir()
        self.avvia()
        self.assertEqual(self.pagina(), "benvenuto")
        self.assertFalse(self.scelta.exists())


class Esempio(Prova):
    def setUp(self):
        super().setUp()
        shutil.rmtree(str(DATI / "Primo Anno"))

    def esempio(self, azione):
        return self.post("/api/esempio", {"azione": azione})

    def test_aggiungi_e_togli(self):
        self.assertEqual(self.esempio("aggiungi")[1], {"ok": True, "materia": ESEMPIO})
        albero = self.get("/api/albero")[1]
        a = albero["avanzamento"][ESEMPIO]
        self.assertEqual((albero["esempio"], albero["avvisi"], a["coperti"], a["totale"]), (ESEMPIO, [], 4, 7))
        self.assertEqual(len(albero["config_materie"][ESEMPIO]["scadenze"]), 2)
        self.assertEqual(self.esempio("aggiungi")[0], 400)
        self.assertEqual(self.esempio("togli")[1], {"ok": True})
        self.assertEqual([p.relative_to(DATI).as_posix() for p in DATI.rglob("*")], [".dati"])

    def test_non_toglie_file_modificati(self):
        self.esempio("aggiungi")
        nuovo = DATI / ESEMPIO / "Mio.md"
        for cosa in ("nuovo", "modificato"):
            p = nuovo if cosa == "nuovo" else DATI / ESEMPIO / "Ricerca.md"
            prima = p.read_bytes() if p.exists() else None
            p.write_text("mio", encoding="utf-8")
            codice, r = self.esempio("togli")
            self.assertEqual(codice, 400)
            self.assertIn(p.name, r["errore"])
            self.assertIn(ESEMPIO, self.get("/api/albero")[1]["avanzamento"])
            p.write_bytes(prima) if prima else p.unlink()
        self.assertTrue(self.esempio("togli")[1]["ok"])

    def test_le_altre_materie_restano(self):
        self.esempio("aggiungi")
        self.post("/api/materie", {"azione": "crea", "nome": "Mia", "anno": "Primo Anno", "semestre": "Primo Semestre"})
        self.assertTrue(self.esempio("togli")[1]["ok"])
        self.assertTrue((DATI / "Primo Anno/Primo Semestre/Mia").is_dir())
        self.assertEqual([k for k in self.leggi_json("materie.json") if k != "_info"], ["Primo Anno/Primo Semestre/Mia"])


if __name__ == "__main__":
    unittest.main()
