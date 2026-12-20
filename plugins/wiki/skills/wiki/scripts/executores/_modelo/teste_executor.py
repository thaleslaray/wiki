"""Testes do executor NOME. Copie para tests/test_executor_<nome>.py (executor do plugin) ou para a pasta
`testes/` do executor (de fora do plugin) e troque NOME. Sem internet: `agir` e `consultar` são trocados."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

NOME = "_modelo"  # TROQUE pelo nome da pasta do executor

HERE = Path(__file__).resolve().parent
S = Path(os.environ.get("WIKI_SCRIPTS") or HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts")
sys.path.insert(0, str(S))
os.environ["WIKI_SCRIPTS"] = str(S)
os.environ["WIKI_EXECUTORES_CONFIG"] = str(HERE / "nao-existe.json")  # os testes não leem a config do dono
os.environ["WIKI_SEGREDOS_COFRE"] = "arquivo"  # os testes nunca tocam no cofre do sistema
os.environ.setdefault("WIKI_SEGREDOS_DIR", tempfile.mkdtemp())
from executores import nucleo as E  # noqa: E402

PASTA = Path(os.environ.get("EXECUTOR_PASTA") or S / "executores" / NOME)  # executor de fora: aponte a pasta
_spec = importlib.util.spec_from_file_location(f"executor_{NOME.strip('_')}", PASTA / E.SCRIPT)
X = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(X)
MAN = json.loads((PASTA / "manifesto.json").read_text(encoding="utf-8"))
CASOS = json.loads((PASTA / MAN["testes"]).read_text(encoding="utf-8"))["casos"]
OUTRA = next(d for d in E.DECISOES if d != MAN["decisao"])


def wiki(decisao: str) -> Path:
    """Um wiki mínimo com uma fonte já decidida pelo dono."""
    root = Path(tempfile.mkdtemp())
    for d in ("sources", "raw/articles", ".wiki"):
        (root / d).mkdir(parents=True)
    (root / "log.md").write_text("# Wiki Log\n", encoding="utf-8")
    (root / "sources" / "fonte.md").write_text(
        "---\ntitle: Fonte\ncreated: 2026-12-01\nupdated: 2026-12-01\ntype: summary\ntags: [ia]\n"
        f"sources: [raw/articles/fonte.md]\nsummary: uma fonte\nstatus: revisada\ndecisao: {decisao}\n---\n"
        "## O que é, de fato\n\nUma coisa.\n\n## Limites e ressalvas\n\nNenhum.\n", encoding="utf-8")
    (root / "pedido.md").write_text("Faça isto com a fonte.\n", encoding="utf-8")
    return root


def rodar(*argv: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        rc = X.main(list(argv))
    return rc, out.getvalue()


class Fora:
    """Troca agir e consultar: o teste nunca sai do computador. Conta quantas vezes o executor agiu."""

    def __init__(self, resposta: dict | None = None):
        self.resposta, self.pedidos = resposta or {"estado": "rodando"}, []

    def __enter__(self):
        self.antes = (X.agir, X.consultar)
        X.agir = lambda pedido: (self.pedidos.append(pedido), "id-de-teste")[1]
        X.consultar = lambda identificador: dict(self.resposta)
        return self

    def __exit__(self, *a):
        X.agir, X.consultar = self.antes


class TestExecutor(unittest.TestCase):
    def lancado(self) -> Path:
        root = wiki(MAN["decisao"])
        with Fora():
            rc, saida = rodar("lancar", "--wiki", str(root), "--fonte", "fonte", "--pedido", str(root / "pedido.md"))
        self.assertEqual(rc, 0, saida)
        return root

    def test_01_manifesto_segue_o_padrao(self):
        os.environ["WIKI_EXECUTORES_CONFIG"] = str(HERE / "nao-existe.json")
        if PASTA.parent != S / "executores":  # executor de fora: o núcleo acha pela config do dono
            cfg = Path(tempfile.mkdtemp()) / "executores.json"
            cfg.write_text(json.dumps({NOME: {"pasta": str(PASTA)}}), encoding="utf-8")
            os.environ["WIKI_EXECUTORES_CONFIG"] = str(cfg)
        self.assertEqual(E.validar_manifesto(NOME), [])

    def test_02_sem_a_decisao_do_dono_nao_lanca(self):
        root = wiki(OUTRA)
        antes = (root / "sources" / "fonte.md").read_text(encoding="utf-8")
        with Fora() as fora:
            rc, saida = rodar("lancar", "--wiki", str(root), "--fonte", "fonte", "--pedido", str(root / "pedido.md"))
        self.assertEqual(rc, 1)
        self.assertIn("Quem decide é o dono", saida)
        self.assertEqual(fora.pedidos, [])
        self.assertEqual((root / "sources" / "fonte.md").read_text(encoding="utf-8"), antes)

    def test_03_simular_nao_grava_nem_age_fora(self):
        root = wiki(MAN["decisao"])
        antes = (root / "sources" / "fonte.md").read_text(encoding="utf-8")
        with Fora() as fora:
            rc, saida = rodar("lancar", "--wiki", str(root), "--fonte", "fonte", "--pedido", str(root / "pedido.md"),
                              "--simular")
        self.assertEqual(rc, 0, saida)
        self.assertEqual(fora.pedidos, [])
        self.assertEqual((root / "sources" / "fonte.md").read_text(encoding="utf-8"), antes)

    def test_04_lancar_marca_rodando_e_nao_mexe_no_que_e_do_dono(self):
        root = self.lancado()
        fm = E.cabecalho(root / "sources" / "fonte.md")
        self.assertEqual(fm[MAN["campo"]]["estado"], "rodando")
        self.assertEqual(fm["decisao"], MAN["decisao"])
        self.assertNotIn("resultado", fm)
        self.assertIn(MAN["nome"], (root / "log.md").read_text(encoding="utf-8"))

    def test_05_nao_lanca_duas_vezes_a_mesma_fonte(self):
        root = self.lancado()
        with Fora() as fora:
            rc, _ = rodar("lancar", "--wiki", str(root), "--fonte", "fonte", "--pedido", str(root / "pedido.md"))
        self.assertEqual(rc, 1)
        self.assertEqual(fora.pedidos, [])

    def test_06_casos_gravados(self):
        for c in CASOS:
            with self.subTest(c["nome"]):
                root = self.lancado()
                p = root / "sources" / "fonte.md"
                with Fora(c["resposta"]):
                    rc, saida = rodar("acompanhar", "--wiki", str(root))
                    self.assertEqual(rc, 0, saida)
                    rodar("acompanhar", "--wiki", str(root), "--fonte", "fonte")  # de novo: não pode duplicar
                texto, fm = p.read_text(encoding="utf-8"), E.cabecalho(p)
                self.assertEqual(fm[MAN["campo"]]["estado"], c["estado"])
                self.assertEqual(fm["decisao"], MAN["decisao"])
                self.assertNotIn("resultado", fm)
                if c["estado"] == "pronta":
                    self.assertEqual(texto.count(MAN["secao"] + "\n"), 1)
                    self.assertLess(texto.index(MAN["secao"]), texto.index("## Limites e ressalvas"))
                    for trecho in c["contem"]:
                        self.assertIn(trecho, texto)
                    guardada = root / fm[MAN["campo"]]["fonte"]
                    self.assertTrue(guardada.is_file())
                    self.assertIn("sha256", guardada.read_text(encoding="utf-8"))
                    self.assertIn(fm[MAN["campo"]]["fonte"], E.W.as_list(fm["sources"]))
                else:  # falhou: tem o motivo e nada foi inventado na página
                    self.assertNotIn(MAN["secao"], texto)
                    self.assertTrue(fm[MAN["campo"]].get("veredito"))

    def test_07_ainda_rodando_nao_muda_a_pagina(self):
        root = self.lancado()
        antes = (root / "sources" / "fonte.md").read_text(encoding="utf-8")
        with Fora({"estado": "rodando"}):
            rc, saida = rodar("acompanhar", "--wiki", str(root))
        self.assertEqual(rc, 0, saida)
        self.assertEqual((root / "sources" / "fonte.md").read_text(encoding="utf-8"), antes)

    def test_08_estado_lista_o_pedido(self):
        root = self.lancado()
        rc, saida = rodar("estado", "--wiki", str(root))
        self.assertEqual(rc, 0)
        self.assertIn("[[fonte]]: rodando", saida)


if __name__ == "__main__":
    unittest.main()
