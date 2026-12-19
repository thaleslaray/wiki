"""Testes do conector NOME. Copie para tests/test_conector_<nome>.py e troque NOME. Sem internet."""
from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

NOME = "_modelo"  # TROQUE pelo nome da pasta do conector

HERE = Path(__file__).resolve().parent
S = HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
os.environ["WIKI_CONECTORES_CONFIG"] = str(HERE / "nao-existe.json")  # os testes não leem a config do dono
os.environ["WIKI_SEGREDOS_COFRE"] = "arquivo"  # os testes nunca tocam no cofre do sistema
os.environ.setdefault("WIKI_SEGREDOS_DIR", tempfile.mkdtemp())
from conectores import nucleo as N  # noqa: E402

LER = importlib.import_module(f"conectores.{NOME}.ler")
PASTA = S / "conectores" / NOME
MAN = N.carregar_manifesto(NOME)
GRAVADOS = (PASTA / MAN["testes"]).parent
CASOS = json.loads((PASTA / MAN["testes"]).read_text(encoding="utf-8"))["casos"]


class Rede:
    """Troca N.abrir pelas respostas gravadas do caso; URL não gravada é erro (o teste nunca vai à rede)."""

    def __init__(self, caso: dict):
        self.mapa = {url: (GRAVADOS / arq).read_bytes() for url, arq in caso.get("gravado", {}).items()}
        self.pedidos = []

    def abrir(self, url, headers=None, timeout=40, dados=None, metodo=None):
        self.pedidos.append(url)
        for comeco, corpo in self.mapa.items():
            if url.startswith(comeco):
                return corpo
        raise urllib.error.HTTPError(url, 404, f"não gravado: {url}", {}, None)

    def __enter__(self):
        self.antes, N.abrir = N.abrir, self.abrir
        return self

    def __exit__(self, *a):
        N.abrir = self.antes


class TestConector(unittest.TestCase):
    def test_01_manifesto_segue_o_padrao(self):
        self.assertEqual(N.validar_manifesto(NOME), [])

    def test_02_o_link_de_exemplo_cai_neste_conector(self):
        if NOME.startswith("_"):
            self.skipTest("a pasta-modelo não é escolhida para link nenhum")
        self.assertEqual(N.escolher(MAN["exemplo"]), NOME)

    def test_03_casos_gravados_passam(self):
        for c in CASOS:
            with self.subTest(c["nome"]), Rede(c):
                res = LER.ler(c["url"])
                self.assertTrue(res["ok"], res)
                md = LER.para_markdown(res)
                for trecho in c["contem"]:
                    self.assertIn(trecho, md)
                for etapa, estado in c["etapas"].items():
                    self.assertEqual(res["etapas"][etapa]["estado"], estado, (etapa, res["etapas"][etapa]))
                self.assertIn("## Captura", md)
                self.assertRegex(LER.nome_do_arquivo(res), r"^[a-z0-9_-]+$")

    def test_04_sem_resposta_falha_com_motivo_e_nao_inventa_texto(self):
        with Rede({}):
            res = LER.ler(MAN["exemplo"])
        self.assertFalse(res["ok"])
        self.assertEqual(res["texto"], "")
        self.assertTrue(any(e["estado"] == "falhou" and e.get("motivo") for e in res["etapas"].values()), res)

    def test_05_toda_tentativa_e_de_um_caminho_do_manifesto(self):
        conhecidos = {(etapa, c["caminho"]) for etapa, lista in MAN["etapas"].items() for c in lista}
        for c in CASOS:
            with Rede(c):
                res = LER.ler(c["url"])
            for t in res["tentativas"]:
                self.assertIn((t["etapa"], t["caminho"]), conhecidos, t)


if __name__ == "__main__":
    unittest.main()
