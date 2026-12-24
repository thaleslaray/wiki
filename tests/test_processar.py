"""O "processa" vale para todos os serviços conectados. Sem internet: as rotinas são trocadas por falsas."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

S = Path(__file__).resolve().parent.parent / "plugins/wiki/skills/wiki/scripts"
sys.path.insert(0, str(S))
from conectores import comum as C, nucleo as N, processar as P  # noqa: E402


class TestProcessar(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.root = Path(self.t.name)

    def rotina(self, caminhos, quebra=False):
        def rodar(root):
            self.rodou += 1
            if quebra:
                raise RuntimeError("caiu")
            return {"novos": len(caminhos), "capturados": len(caminhos)}
        return SimpleNamespace(rodar=rodar, avisos=lambda root: {"esperando": {"caminhos": caminhos}, "fazer": []})

    def test_01_todo_conector_com_rotina_e_considerado(self):
        com_rotina = {p.parent.name for p in (S / "conectores").glob("*/rotina.py")}
        with mock.patch.object(N, "requisitos", return_value=None):
            self.assertEqual(set(P.prontos()[0]), com_rotina)
        with mock.patch.object(N, "requisitos", return_value="falta a chave"):
            sim, nao = P.prontos()
        self.assertEqual((sim, set(nao)), ([], com_rotina))

    def test_02_puxa_todos_junta_sem_repetir_e_um_que_cai_nao_segura(self):
        self.rodou = 0
        a, b = str(self.root / "a.md"), str(self.root / "b.md")
        falsas = {"x": self.rotina([a]), "instagram": self.rotina([], True), "telegram": self.rotina([a, b])}
        with mock.patch.object(P, "prontos", return_value=(list(falsas), {"youtube": "falta"})), \
                mock.patch.object(N, "modulo", side_effect=lambda n, p: falsas[n]):
            r = P.processar(self.root)
            self.assertEqual(self.rodou, 3)
            P.processar(self.root, puxar=False)
            self.assertEqual(self.rodou, 3)
        self.assertEqual(r["quantos"], 2)
        self.assertIn("caiu", r["servicos"]["instagram"]["erro"])
        self.assertEqual(r["nao_conectados"], {"youtube": "falta"})

    def test_03_pagina_arquivada_nao_volta_para_a_fila(self):
        fonte = self.root / "raw/articles/x-1.md"
        fonte.parent.mkdir(parents=True)
        fonte.write_text("x", encoding="utf-8")
        self.assertFalse(C.tem_pagina(self.root, str(fonte)))
        arq = self.root / "_archive/sources/post.md"
        arq.parent.mkdir(parents=True)
        arq.write_text("sources: [raw/articles/x-1.md]", encoding="utf-8")
        self.assertTrue(C.tem_pagina(self.root, str(fonte)))


if __name__ == "__main__":
    unittest.main()
