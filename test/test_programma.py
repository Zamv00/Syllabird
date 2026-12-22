"""Programma, avanzamento e materie."""

import unittest
from urllib.parse import quote

from comune import DATI, MATERIA, Prova

ALTRA = "Primo Anno/Primo Semestre/Chimica"


class Programma(Prova):
    def leggi(self):
        return self.get("/api/programma?materia=" + quote(MATERIA))[1]

    def salva(self, *argomenti, **altro):
        dati = {"materia": MATERIA, "firma": self.leggi().get("firma"), "argomenti": [
            {"id": i, "area": area, "nome": nome, "chiavi": list(chiavi)} for i, area, nome, chiavi in argomenti]}
        return self.post("/api/programma", dict(dati, **altro))

    def avanzamento(self):
        return self.get("/api/albero")[1]["avanzamento"][MATERIA]

    def test_da_zero(self):
        (self.cartella / "Lezione 1.md").write_text("## Forze\n\nTesto", encoding="utf-8")
        self.assertEqual(self.leggi()["argomenti"], [])
        self.assertTrue(self.salva((None, "Dinamica", "Forze", []), (None, "Dinamica", "Energia", ["lavoro", " energ* ", ""]))[1]["ok"])
        self.assertEqual(self.leggi_json("programmi.json")[MATERIA]["argomenti"],
                         [{"area": "Dinamica", "nome": "Forze"}, {"area": "Dinamica", "nome": "Energia", "chiavi": ["lavoro", "energ*"]}])
        self.assertEqual([a["stato"] for a in self.avanzamento()["argomenti"]], ["coperto", "mancante"])

    def test_campi_non_mostrati_e_altre_materie(self):
        altra = {"argomenti": [{"nome": "Acidi", "chiavi": ["acido"]}], "fonti": "libro"}
        self.scrivi_json("programmi.json", {"_info": "mio", ALTRA: altra, MATERIA: {"soglia": 5, "escludi": ["Slides"], "argomenti": [
            {"area": "A", "nome": "Uno", "chiavi": ["uno"], "codice": ["for"], "peso": 3, "stato": "ignora", "mio": 1}, {"nome": "Due"}]}})
        self.assertTrue(self.salva((1, "B", "Due", []), (0, "A", "Uno bis", ["uno"]))[1]["ok"])
        dati = self.leggi_json("programmi.json")
        self.assertEqual((dati["_info"], dati[ALTRA]), ("mio", altra))
        self.assertEqual((dati[MATERIA]["soglia"], dati[MATERIA]["escludi"]), (5, ["Slides"]))
        self.assertEqual(dati[MATERIA]["argomenti"][1],
                         {"area": "A", "nome": "Uno bis", "chiavi": ["uno"], "codice": ["for"], "peso": 3, "stato": "ignora", "mio": 1})

    def test_rinominare_conserva_la_preparazione(self):
        self.salva((None, "", "Uno", []), (None, "", "Due", []))
        for nome, livello in (("Uno", "ok"), ("Due", "sicuro")):
            self.assertTrue(self.post("/api/studio/livello", {"materia": MATERIA, "argomento": nome, "livello": livello})[1]["ok"])
        self.assertTrue(self.salva((0, "", "Due", []), (1, "", "Uno", []))[1]["ok"])  # nomi scambiati
        prep = self.leggi_json("studio.json")["preparazione"][MATERIA]
        self.assertEqual({k: v["livello"] for k, v in prep.items()}, {"Due": "ok", "Uno": "sicuro"})
        self.scrivi_json("studio.json", "{ rotto")
        self.assertEqual(self.salva((0, "", "Tre", []))[0], 400)
        self.assertEqual(len(self.leggi()["argomenti"]), 2)

    def test_rifiuti(self):
        self.salva((None, "", "Uno", []))
        self.assertEqual(self.salva((0, "", "Uno", []), (None, "", "Uno", []))[0], 400)
        self.assertEqual(self.salva((0, "", " ", []))[0], 400)
        self.assertEqual(self.salva((0, "", "Uno", []), (0, "", "Due", []))[0], 400)
        self.assertEqual(self.salva((0, "", "Due", []), firma="vecchia")[0], 400)
        self.assertEqual(self.salva((None, "", "x", []), materia="../fuori/x")[0], 400)
        self.scrivi_json("programmi.json", "{ rotto")
        self.assertEqual(self.salva((None, "", "Due", []))[0], 400)
        self.assertEqual((DATI / ".dati/programmi.json").read_text(encoding="utf-8"), "{ rotto")

    def test_stato_dopo_il_salvataggio(self):
        self.salva((None, "", "Uno", []))
        _, r = self.post("/api/programma/stato", {"materia": MATERIA, "argomento": "Uno", "stato": "fatto"})
        self.assertEqual(r["avanzamento"]["percentuale"], 100)

    def test_elenco_vuoto_toglie_il_programma(self):
        self.salva((None, "", "Uno", []))
        self.assertTrue(self.salva()[1]["ok"])
        self.assertNotIn(MATERIA, self.leggi_json("programmi.json"))


class Materie(Prova):
    def test_crea_con_repository_ed_elimina_solo_se_vuota(self):
        _, r = self.post("/api/materie", {"azione": "crea", "nome": "Reti", "anno": "Primo Anno", "semestre": "Primo Semestre", "repo": ["a/b"]})
        self.assertEqual(self.leggi_json("materie.json")[r["materia"]]["repo"], ["a/b"])
        self.assertTrue(self.post("/api/materie", {"azione": "elimina", "materia": r["materia"]})[1]["ok"])
        self.assertFalse((DATI / r["materia"]).exists())
        self.assertEqual(self.post("/api/materie", {"azione": "elimina", "materia": MATERIA})[0], 400)
        self.assertTrue((self.cartella / "Forze.md").exists())


if __name__ == "__main__":
    unittest.main()
