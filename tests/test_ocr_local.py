"""OCR local na captura: imagem de texto vira fonte; PDF escaneado é lido página por página."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

S = Path(__file__).resolve().parent.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
os.environ.setdefault("WIKI_CONECTORES_CONFIG", str(Path(__file__).with_name("nao-existe.json")))
import fetch_source as F  # noqa: E402
from conectores import comum as C  # noqa: E402


class TestOcrLocal(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        antes = C.ler_texto_da_imagem
        self.addCleanup(lambda: setattr(C, "ler_texto_da_imagem", antes))

    def test_imagem_de_texto_vira_fonte(self):
        C.ler_texto_da_imagem = lambda dados, idiomas="por+eng": "GROUND RULES: work only inside the folder I pointed you at."
        code, out = F._save_image(self.root, "https://ex.com/print.png", b"png", "image/png", "print", False)
        self.assertEqual(code, 0)
        fonte = Path(out["texto_da_imagem"])
        self.assertTrue(fonte.name.startswith("print-texto-da-imagem"))
        texto = fonte.read_text(encoding="utf-8")
        self.assertIn("raw/assets/print.png por OCR neste computador", texto)
        self.assertIn("GROUND RULES", texto)

    def test_foto_sem_texto_nao_vira_fonte(self):
        C.ler_texto_da_imagem = lambda dados, idiomas="por+eng": "ok"
        code, out = F._save_image(self.root, "https://ex.com/gato.jpg", b"jpg", "image/jpeg", "gato", False)
        self.assertNotIn("texto_da_imagem", out)
        self.assertFalse((self.root / "raw" / "articles").exists())


if __name__ == "__main__":
    unittest.main()
