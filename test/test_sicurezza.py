"""Percorsi, controlli sulle richieste ed errori del server."""

import contextlib
import io
import os
import socket
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from unittest import mock
from urllib.parse import quote

from comune import DATI, MATERIA, Prova, server
from backend import azioni, base, rotte


class Percorsi(Prova):
    VIETATI = ("//10.255.255.1/a/x.pdf", "\\\\10.255.255.1\\a\\x.pdf", "C:/Windows/win.ini", "/etc/passwd", "../x.md",
               ".dati/materie.json", MATERIA + "/../../../../x.md", "x\0.pdf")

    def test_percorsi_vietati(self):
        for p in self.VIETATI:
            with self.subTest(p):
                inizio = time.time()
                self.assertEqual(self.get("/file?p=" + quote(p))[0], 404)
                self.assertEqual(self.post("/api/apri", {"path": p})[0], 400)
                self.assertLess(time.time() - inizio, 2, "un percorso di rete non va contattato")

    def test_app_dentro_la_cartella_dei_dati(self):
        with mock.patch.object(base, "PORTALE", DATI / "portale"):
            with self.assertRaises(PermissionError):
                base.safe_path("portale/server.py")

    def test_file_statici_solo_da_web(self):
        self.assertEqual(self.chiama("GET", "/web/js/base.js")[0], 200)
        for p in ("/web/../server.py", "/web/../../dati/x.md", "/web/js/niente.js"):
            self.assertEqual(self.chiama("GET", p)[0], 404, p)

    def test_logo_e_icona(self):
        for p in ("/web/logo.svg", "/web/icona.svg"):
            codice, _, intestazioni = self.chiama("GET", p)
            self.assertEqual((codice, intestazioni["Content-Type"]), (200, "image/svg+xml"), p)


class Richieste(Prova):
    def test_host_diverso(self):
        for host in ("evil.example:%d" % self.porta, "localhost:%d" % self.porta, "127.0.0.1"):
            self.assertEqual(self.chiama("GET", "/api/albero", Host=host)[0], 403, host)
            self.assertEqual(self.chiama("POST", "/api/note", b"{}", Host=host, Origin="http://" + host)[0], 403, host)

    def test_post_solo_dalla_pagina(self):
        with mock.patch.object(azioni, "apri") as apri, mock.patch.object(azioni, "mostra") as mostra, \
                mock.patch.object(azioni, "compila_ed_esegui") as esegui:
            for p in [*rotte.ENDPOINT_SCRITTURA, "/api/apri", "/api/mostra", "/api/esegui", "/api/importa"]:
                self.assertEqual(self.chiama("POST", p, b"{}", togli=["Origin"])[0], 403, p)
                self.assertEqual(self.chiama("POST", p, b"{}", Origin="http://evil.example")[0], 403, p)
                self.assertEqual(self.chiama("POST", p, b"{}", Content_Type="text/plain")[0], 403, p)
            for azione in (apri, mostra, esegui):
                azione.assert_not_called()

    def test_intestazioni(self):
        pagina = self.chiama("GET", "/")[2]
        self.assertIn("script-src 'self'", pagina["Content-Security-Policy"])
        self.assertEqual(self.chiama("GET", "/file?p=" + quote(MATERIA + "/Forze.md"))[2]["X-Content-Type-Options"], "nosniff")

    def test_dati_del_tipo_sbagliato(self):
        richieste = (("/api/apri", {"path": 5}), ("/api/appunti", {"azione": ["x"]}), ("/api/note", {"materia": 4}),
                     ("/api/materie", {"azione": {}}), ("/api/materie", {"azione": "organizza", "materie": [1]}),
                     ("/api/programma", {"materia": 3}), ("/api/converti", {"path": {}}))
        with contextlib.redirect_stderr(io.StringIO()):
            for percorso, dati in richieste:
                with self.subTest(percorso):
                    codice, r = self.post(percorso, dati)
                    self.assertEqual(codice, 400)
                    self.assertIn("errore", r)
            self.assertEqual(self.chiama("POST", "/api/note", b"{rotto")[0], 400)
        self.assertEqual(self.chiama("POST", "/api/note", b"", Content_Length="-5")[0], 403)

    def test_errore_imprevisto_senza_percorsi(self):
        with mock.patch.object(rotte, "albero", side_effect=RuntimeError(str(DATI))), contextlib.redirect_stderr(io.StringIO()):
            codice, r = self.get("/api/albero")
        self.assertIn(codice, (422, 500))
        self.assertNotIn(DATI.name, r["errore"])

    def test_molte_richieste_insieme(self):
        falliti = []

        def chiedi():
            try:
                if self.chiama("GET", "/web/js/base.js")[0] != 200:
                    falliti.append("codice")
            except OSError as e:
                falliti.append(e)
        fili = [threading.Thread(target=chiedi) for _ in range(40)]
        for f in fili:
            f.start()
        for f in fili:
            f.join()
        self.assertEqual(falliti, [])


class Avvio(Prova):
    def test_seconda_copia_su_un_altra_porta(self):
        with mock.patch.object(server, "PORTE", [self.porta, 0]):
            secondo = server.avvia_server()
        self.addCleanup(secondo.server_close)
        self.assertNotEqual(secondo.server_address[1], self.porta)

    @unittest.skipUnless(hasattr(socket, "SO_EXCLUSIVEADDRUSE"), "solo Windows")
    def test_porta_non_condivisa(self):
        with self.assertRaises(OSError):
            ThreadingHTTPServer(("127.0.0.1", self.porta), rotte.Handler)


class Codice(Prova):
    @unittest.skipUnless(os.name == "nt", "solo Windows")
    def test_il_codice_si_apre_in_un_editor(self):
        (self.cartella / "prova.py").write_text("print(1)", encoding="utf-8")
        with mock.patch.object(azioni.os, "startfile") as avvia, mock.patch.object(azioni.shutil, "which", return_value=None), \
                mock.patch.object(azioni.subprocess, "Popen"):
            self.assertEqual(self.post("/api/apri", {"path": MATERIA + "/prova.py"})[0], 200)
        avvia.assert_called_once_with(str(self.cartella / "prova.py"), "edit")


if __name__ == "__main__":
    unittest.main()
