"""Lancia con Node le prove del renderer Markdown e controlla la sintassi di tutti gli script."""

import shutil
import subprocess
import unittest
from pathlib import Path

from comune import APP

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "Node non è installato")
class Pagina(unittest.TestCase):
    def lancia(self, *argomenti):
        r = subprocess.run([NODE, *map(str, argomenti)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(r.returncode, 0, r.stdout.decode("utf-8", "replace"))

    def test_markdown(self):
        self.lancia(Path(__file__).with_name("markdown.js"), APP / "web/js")

    def test_sintassi(self):
        for f in sorted((APP / "web/js").glob("*.js")):
            with self.subTest(f.name):
                self.lancia("--check", f)


if __name__ == "__main__":
    unittest.main()
