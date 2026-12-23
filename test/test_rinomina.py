"""Rinomina dei file: non deve sovrascrivere niente né perdere i dati legati al percorso."""

import unittest

from comune import DATI, MATERIA, Prova, word


class Rinomina(Prova):
    def setUp(self):
        super().setUp()
        (self.cartella / "Slides").mkdir()
        (self.cartella / "Slides/a.pdf").write_bytes(b"uno")

    def rinomina(self, file, nome, **altro):
        return self.post("/api/rinomina", dict({"path": MATERIA + "/" + file, "nome": nome}, **altro))

    def test_tiene_estensione_e_contenuto(self):
        word(self.cartella / "Moto.docx", "moto")
        for file, nome, atteso in (("Slides/a.pdf", "Lezione 1", "Slides/Lezione 1.pdf"), ("Moto.docx", "Cinematica.docx", "Cinematica.docx"),
                                   ("Forze.md", "forze", "forze.md")):
            codice, r = self.rinomina(file, nome)
            self.assertEqual((codice, r.get("path")), (200, MATERIA + "/" + atteso), r)
            self.assertIn(atteso.split("/")[-1], [x.name for x in (self.cartella / atteso).parent.iterdir()])
        self.assertEqual((self.cartella / "Slides/Lezione 1.pdf").read_bytes(), b"uno")
        self.assertFalse((self.cartella / "Slides/a.pdf").exists())

    def test_non_sovrascrive(self):
        (self.cartella / "Slides/b.pdf").write_bytes(b"due")
        codice, r = self.rinomina("Slides/a.pdf", "b", forza=True)
        self.assertEqual(codice, 400)
        self.assertIn("Esiste già", r["errore"])
        self.assertEqual((self.cartella / "Slides/b.pdf").read_bytes(), b"due")

    def test_nomi_e_file_rifiutati(self):
        for nome in ("", ".pdf", "../fuori", "a/b", "a\\b", "CON", ".nascosto", "x" * 200, None):
            self.assertEqual(self.rinomina("Slides/a.pdf", nome)[0], 400, nome)
        (self.cartella / "Note.md").write_text("note", encoding="utf-8")
        (self.cartella / "x.exe").write_bytes(b"x")
        for file in ("Note.md", "x.exe", "Slides", "manca.pdf", "../../../.dati/materie.json"):
            self.assertEqual(self.rinomina(file, "nuovo")[0], 400, file)
        (self.cartella / "Note.md").unlink()
        for nome in ("Note", "note"):
            self.assertEqual(self.rinomina("Forze.md", nome)[0], 400)
        self.assertTrue((self.cartella / "Slides/a.pdf").exists())

    def test_descrizione_ed_esclusione_seguono_il_file(self):
        altro = MATERIA + "/Forze.md"
        self.scrivi_json("descrizioni.json", {MATERIA + "/Slides/a.pdf": "Prima lezione", altro: "Le forze"})
        self.scrivi_json("programmi.json", {MATERIA: {"escludi": ["Esami", "forze.md"], "argomenti": [{"nome": "Testo", "chiavi": ["testo"]}]}})
        self.assertTrue(self.rinomina("Slides/a.pdf", "b")[1]["ok"])
        self.assertEqual(self.leggi_json("descrizioni.json"), {MATERIA + "/Slides/b.pdf": "Prima lezione", altro: "Le forze"})
        self.assertTrue(self.rinomina("Forze.md", "Argomenti")[1]["ok"])
        self.assertEqual(self.leggi_json("programmi.json")[MATERIA]["escludi"], ["Esami", "Argomenti.md"])

    def test_avvisa_dei_link(self):
        (self.cartella / "Slides/due parole.pdf").write_bytes(b"due")
        (self.cartella / "Forze.md").write_text("a.pdf\n\n[slide](Slides/due%20parole.pdf)", encoding="utf-8")
        _, r = self.rinomina("Slides/due parole.pdf", "b")
        self.assertTrue(r["collegato"])
        self.assertIn("Forze.md", r["errore"])
        self.assertTrue((self.cartella / "Slides/due parole.pdf").exists())
        self.assertTrue(self.rinomina("Slides/due parole.pdf", "b", forza=True)[1]["ok"])
        self.assertTrue(self.rinomina("Slides/a.pdf", "c")[1]["ok"])  # nominato nel testo, ma senza link


if __name__ == "__main__":
    unittest.main()
