"""Cestino degli appunti e backup in zip."""

import io
import unittest
import zipfile
from unittest import mock

from comune import APP, DATI, MATERIA, Prova
from backend import backup, base

A = MATERIA + "/Forze.md"


class Cestino(Prova):
    def elimina(self):
        return self.post("/api/appunti", {"azione": "elimina", "path": A})[1]["cestino"]

    def voci(self):
        return self.get("/api/cestino")[1]["appunti"]

    def azione(self, azione, **dati):
        return self.post("/api/cestino", dict(dati, azione=azione))

    def test_elimina_e_ripristina(self):
        voce = self.elimina()
        self.assertFalse((self.cartella / "Forze.md").exists())
        self.assertEqual([(v["id"], v["path"]) for v in self.voci()], [(voce, A)])
        albero = self.get("/api/albero")[1]
        self.assertEqual((albero["cestino"], albero["cartelle"]), (1, []))
        self.assertEqual(self.get("/api/cerca?q=testo")[1]["risultati"], [])
        self.assertEqual(self.azione("ripristina", id=voce)[1]["path"], A)
        self.assertEqual((self.cartella / "Forze.md").read_text(encoding="utf-8"), "# Forze\n\nTesto\n")
        self.assertEqual((self.voci(), list((DATI / ".dati/cestino").iterdir())), ([], []))

    def test_ripristina_senza_sovrascrivere(self):
        voce = self.elimina()
        (self.cartella / "Forze.md").write_text("nuovo", encoding="utf-8")
        self.assertEqual(self.azione("ripristina", id=voce)[1]["path"], MATERIA + "/Forze (2).md")
        self.assertEqual((self.cartella / "Forze.md").read_text(encoding="utf-8"), "nuovo")

    def test_ripristina_se_la_cartella_non_c_e_piu(self):
        voce = self.elimina()
        self.cartella.rmdir()
        self.assertTrue(self.azione("ripristina", id=voce)[1]["ok"])
        self.assertTrue((self.cartella / "Forze.md").exists())

    def test_stesso_secondo(self):
        voci = []
        for _ in range(3):
            (self.cartella / "Forze.md").write_text("x", encoding="utf-8")
            voci.append(self.elimina())
        self.assertEqual(len(set(voci)), 3)
        self.assertEqual(len(self.voci()), 3)
        self.assertTrue(self.azione("elimina", id=voci[1])[1]["ok"])
        self.assertEqual({v["id"] for v in self.voci()}, {voci[0], voci[2]})
        self.assertTrue(self.azione("svuota")[1]["ok"])
        self.assertEqual(self.voci(), [])

    def test_voci_non_valide(self):
        voce = self.elimina()
        for sbagliata in ("..", "../..", "", None, "20200101-000000", voce + "/.."):
            for azione in ("ripristina", "elimina"):
                self.assertEqual(self.azione(azione, id=sbagliata)[0], 400, sbagliata)
        info = DATI / ".dati/cestino" / voce / "info.json"
        for percorso in ("../../../Forze.md", ".dati/x/y/Forze.md", "Forze.md"):
            info.write_text('{"path": "%s"}' % percorso, encoding="utf-8")
            self.assertEqual(self.azione("ripristina", id=voce)[0], 400, percorso)
        self.assertTrue((info.parent / "Forze.md").exists())


class Backup(Prova):
    def zip(self):
        codice, r = self.post("/api/backup", {})
        self.assertEqual((codice, r["saltati"]), (200, []))
        codice, corpo, h = self.chiama("GET", "/api/backup")
        self.assertEqual((codice, len(corpo)), (200, r["size"]))
        self.assertIn("attachment", h["Content-Disposition"])
        return zipfile.ZipFile(io.BytesIO(corpo))

    def test_stessi_dati(self):
        self.scrivi_json("materie.json", {MATERIA: {"cfu": 9}})
        (DATI / ".dati/.cache-pdf.json").write_text("{}")
        (DATI / ".git").mkdir()
        (DATI / ".git/config").write_text("x")
        (self.cartella / "Vuota").mkdir()
        (self.cartella / "~$Moto.docx").write_text("x")
        (self.cartella / "slide.pdf").write_bytes(bytes(range(256)) * 9000)
        z = self.zip()
        self.assertIsNone(z.testzip())
        file = {n for n in z.namelist() if not n.endswith("/")}
        self.assertEqual(file, {".dati/materie.json", A, MATERIA + "/slide.pdf"})
        self.assertIn(MATERIA + "/Vuota/", z.namelist())
        for n in file:
            self.assertEqual(z.read(n), (DATI / n).read_bytes(), n)
        self.assertEqual(self.chiama("GET", "/api/backup")[0], 404, "si scarica una volta sola")

    def test_app_accanto_ai_dati(self):
        """La cartella dei dati può essere quella che contiene l'app: nel backup vanno solo le materie."""
        radice = APP.parent
        dati = radice / ".dati"
        dati.mkdir()
        self.addCleanup(dati.rmdir)
        with mock.patch.multiple(backup, ROOT=radice, DATI=dati), mock.patch.multiple(base, ROOT=radice):
            nomi = [n for _, n in backup._contenuto()]
        self.assertFalse([n for n in nomi if n.startswith("portale")])
        self.assertIn(".dati/", nomi)


if __name__ == "__main__":
    unittest.main()
