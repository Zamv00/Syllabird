"""Appunti, note, import e file rovinati: qui un errore fa perdere dati."""

import json
import unittest
from urllib.parse import urlencode, quote

from comune import DATI, MATERIA, Prova, word
from backend import base

A = MATERIA + "/Forze.md"


class Appunti(Prova):
    def leggi(self, nome="Forze.md"):
        return (self.cartella / nome).read_text(encoding="utf-8")

    def salva(self, testo, mtime, **altro):
        return self.post("/api/appunti", dict({"azione": "salva", "path": A, "testo": testo, "mtime": mtime}, **altro))

    def test_salva_e_conflitto(self):
        mtime = self.get("/api/testo?p=" + quote(A))[1]["mtime"]
        codice, r = self.salva("uno", mtime)
        self.assertTrue(r["ok"])
        self.assertEqual(self.leggi(), "uno")
        _, r = self.salva("due", mtime - 10)
        self.assertTrue(r["conflitto"])
        self.assertEqual(self.leggi(), "uno")
        self.assertTrue(self.salva("due", mtime - 10, forza=True)[1]["ok"])
        self.assertEqual(self.leggi(), "due")

    def test_dimensione_massima(self):
        mtime = (self.cartella / "Forze.md").stat().st_mtime
        self.assertTrue(self.salva("x" * (base.MAX_TESTO - 1), mtime)[1]["ok"])
        codice, r = self.salva("x" * (base.MAX_TESTO + 1), 0, forza=True)
        self.assertEqual(codice, 400)
        self.assertIn("troppo grande", r["errore"])

    def test_crea_e_rinomina_non_sovrascrivono(self):
        dati = {"azione": "crea", "materia": MATERIA, "cartella": "", "nome": "Forze"}
        self.assertEqual(self.post("/api/appunti", dati)[0], 400)
        self.assertTrue(self.post("/api/appunti", dict(dati, nome="Energia"))[1]["ok"])
        self.assertEqual(self.post("/api/appunti", {"azione": "rinomina", "path": MATERIA + "/Energia.md", "nome": "Forze"})[0], 400)
        self.assertEqual(self.leggi(), "# Forze\n\nTesto\n")

    def test_solo_markdown_dentro_una_materia(self):
        word(self.cartella / "Moto.docx", "moto")
        (self.cartella / "Note.md").write_text("note", encoding="utf-8")
        for nome in ("Moto.docx", "Note.md"):
            self.assertEqual(self.post("/api/appunti", {"azione": "elimina", "path": MATERIA + "/" + nome})[0], 400)
            self.assertTrue((self.cartella / nome).exists())

    def test_note_con_conflitto(self):
        _, r = self.post("/api/note", {"materia": MATERIA, "testo": "- [ ] a", "mtime": None})
        self.assertTrue(r["ok"])
        _, r = self.post("/api/note", {"materia": MATERIA, "testo": "altro", "mtime": r["mtime"] - 10})
        self.assertFalse(r["ok"])
        self.assertEqual(self.leggi("Note.md").strip(), "- [ ] a")


class Import(Prova):
    def importa(self, nome, corpo, se_esiste="chiedi"):
        q = urlencode({"materia": MATERIA, "cartella": "Slides", "nome": nome, "se_esiste": se_esiste})
        codice, r, _ = self.chiama("POST", "/api/importa?" + q, corpo, Content_Type="application/octet-stream")
        return codice, json.loads(r.decode("utf-8"))

    def test_non_sovrascrive_senza_conferma(self):
        self.assertTrue(self.importa("a.pdf", b"uno")[1]["ok"])
        self.assertTrue(self.importa("a.pdf", b"due")[1].get("esiste"))
        self.assertEqual((self.cartella / "Slides/a.pdf").read_bytes(), b"uno")
        self.assertTrue(self.importa("a.pdf", b"due", "tieni")[1]["ok"])
        self.assertEqual((self.cartella / "Slides/a.pdf").read_bytes(), b"uno")
        self.assertEqual(len(list((self.cartella / "Slides").iterdir())), 2)
        self.assertTrue(self.importa("a.pdf", b"tre", "sostituisci")[1]["ok"])
        self.assertEqual((self.cartella / "Slides/a.pdf").read_bytes(), b"tre")

    def test_rifiuto_con_il_motivo(self):
        codice, r = self.importa("x.exe", b"x" * 5000000)
        self.assertEqual(codice, 400)
        self.assertTrue(r["errore"])
        self.assertFalse((self.cartella / "Slides").exists())


class FileRovinati(Prova):
    def test_word_rovinato_non_blocca_gli_altri(self):
        word(self.cartella / "Buono.docx", "moto rettilineo")
        dati = bytearray((self.cartella / "Buono.docx").read_bytes())
        dati[47:60] = b"\xff" * 13
        (self.cartella / "Rotto.docx").write_bytes(bytes(dati))
        (self.cartella / "Finto.docx").write_bytes(b"non sono un Word")
        codice, albero = self.get("/api/albero")
        self.assertEqual(codice, 200)
        file = albero["cartelle"][0]["cartelle"][0]["cartelle"][0]["files"]
        self.assertEqual({f["nome"] for f in file}, {"Forze", "Buono", "Rotto", "Finto"})
        self.assertEqual([x["path"] for x in self.get("/api/cerca?q=rettilineo")[1]["risultati"]], [MATERIA + "/Buono.docx"])
        for nome in ("Rotto", "Finto"):
            codice, r = self.get("/api/docx?p=" + quote(MATERIA + "/%s.docx" % nome))
            self.assertEqual(codice, 422)
            self.assertIn("rovinato", r["errore"])
            self.assertEqual(self.post("/api/converti", {"path": MATERIA + "/%s.docx" % nome})[0], 400)

    def test_json_rovinati(self):
        for nome in ("materie.json", "programmi.json", "studio.json", "libretto.json"):
            self.scrivi_json(nome, "{ rotto")
        codice, albero = self.get("/api/albero")
        self.assertEqual(codice, 200)
        self.assertGreaterEqual(len(albero["avvisi"]), 4)
        scadenza = {"azione": "aggiungi-scadenza", "materia": MATERIA, "data": "2999-01-01", "tipo": "scritto"}
        self.assertEqual(self.post("/api/materie", scadenza)[0], 400)
        self.assertEqual((DATI / ".dati/materie.json").read_text(encoding="utf-8"), "{ rotto")


if __name__ == "__main__":
    unittest.main()
