"""Busca do wiki (wiki_buscar.py), apelidos (wiki_apelidos.py) e o índice curto."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_wiki import S, W, Wiki, run  # noqa: E402

import wiki_buscar as B  # noqa: E402

AP = ["AirTag barato feito em casa", "achar bolsa perdida", "localizar sem GPS", "Bluetooth tracker DIY",
      "etiqueta que apita", "usar iPhone de estranhos"]


class Base(unittest.TestCase):
    def setUp(self):
        self.w = Wiki()
        self.addCleanup(self.w.tmp.cleanup)
        self.w.page("sources/rastreador.md", "Rastreador com ESP32", "summary", ["rag"],
                    "Liga [[alpha]] e [[beta]]. Uma placa pequena usa a rede Find My. ^[raw/articles/src.md:1-1]")
        self.w.page("sources/receita.md", "Receitas de anúncio", "summary", ["rag"],
                    "Liga [[alpha]] e [[beta]]. Gestão de campanhas no Meta. ^[raw/articles/src.md:1-1]")
        self.w.page("concepts/alpha.md", "Alpha", "concept", ["rag"],
                    "Liga [[beta]], [[gamma]] e a fonte [[rastreador]].")
        self.w.reindex()

    def buscar(self, *args):
        return run("wiki_buscar.py", *args, "--wiki", str(self.w.root))

    def gravar(self, dados, *args):
        self.w.write("ap.json", json.dumps(dados, ensure_ascii=False))
        return run("wiki_apelidos.py", "gravar", str(self.w.root / "ap.json"), *args, "--wiki", str(self.w.root))


class TestBuscar(Base):
    def test_01_acha_sem_acento_e_por_familia_de_palavra(self):
        for q in ("gestao campanha", "GESTÃO de campanhas", "anuncios"):
            self.assertIn("sources/receita.md", self.buscar(q).stdout.splitlines()[1], q)

    def test_02_apelido_acha_o_que_o_texto_nao_diz(self):
        self.assertIn("nada encontrado", self.buscar("bolsa perdida").stdout)
        self.assertEqual(self.gravar({"rastreador": AP}).returncode, 0)
        self.assertIn("sources/rastreador.md", self.buscar("bolsa perdida").stdout.splitlines()[1])

    def test_03_n_limita_e_avisa_que_ha_mais(self):
        out = self.buscar("resumo", "-n", "1").stdout.splitlines()
        self.assertEqual(len(out), 3)
        self.assertIn("use -n", out[2])

    def test_04_vizinhas_nos_dois_sentidos(self):
        self.assertIn("concepts/alpha.md", self.buscar("--vizinhas", "rastreador").stdout)
        self.assertIn("sources/rastreador.md", self.buscar("--vizinhas", "alpha").stdout)

    def test_05_pagina_que_nao_existe_e_busca_vazia_dao_erro(self):
        self.assertEqual(self.buscar("--vizinhas", "fantasma").returncode, 1)
        self.assertEqual(self.buscar().returncode, 2)

    def test_06_tema_sugere_so_temas(self):
        out = self.buscar("--tema", "rastreador").stdout.splitlines()[1:]
        self.assertTrue(out)
        self.assertTrue(all(l.startswith("concepts/") for l in out), out)
        self.assertIn("alpha", out[0])

    def test_07_mesma_busca_mesma_lista_e_nao_altera_nada(self):
        antes = {p: p.read_bytes() for p in self.w.root.rglob("*.md")}
        self.assertEqual(self.buscar("fonte rede placa").stdout, self.buscar("fonte rede placa").stdout)
        self.assertEqual(antes, {p: p.read_bytes() for p in self.w.root.rglob("*.md")})

    def test_08_wiki_vazio_e_so_palavras_vazias(self):
        self.assertIn("nada encontrado", self.buscar("de para com").stdout)
        for d in W.WIKI_DIRS:
            for p in (self.w.root / d).glob("*.md"):
                p.unlink()
        self.assertIn("nada encontrado", self.buscar("rastreador").stdout)

    def test_09_saida_antiga_do_windows_nao_derruba(self):
        self.w.page("sources/emoji.md", "Foguete 🚀 → lua", "summary", ["rag"], "[[alpha]] [[beta]]")
        env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
        r = subprocess.run([sys.executable, str(S / "wiki_buscar.py"), "foguete", "--wiki", str(self.w.root)],
                           capture_output=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("🚀", r.stdout.decode("utf-8"))

    def test_11_diz_a_pasta_do_wiki_em_todo_modo(self):
        # sem a pasta, o agente supunha ~/workspace/wiki e gravou no wiki errado (22/12/2026)
        for args in (("fonte",), ("xyzxyz",), ("--vizinhas", "alpha"), ("--tema", "rastreador")):
            self.assertEqual(self.buscar(*args).stdout.splitlines()[0], f"pasta do wiki: {self.w.root.resolve()}", args)

    def test_10_raiz_nao_encurta_palavra_curta(self):
        self.assertEqual(B.raiz("seo"), "seo")
        self.assertEqual(B.raiz("anuncios"), B.raiz("anuncio"))


class TestApelidos(Base):
    def test_11_grava_so_o_cabecalho_e_faltam_diminui(self):
        p = self.w.root / "sources/rastreador.md"
        antes = p.read_text(encoding="utf-8")
        self.gravar({"rastreador": AP})
        depois = p.read_text(encoding="utf-8")
        self.assertEqual([l for l in depois.splitlines() if not l.startswith("apelidos:")], antes.splitlines())
        self.assertEqual(W.parse_frontmatter(depois)[0]["apelidos"], AP)
        self.assertEqual(run("wiki_apelidos.py", "faltam", "--wiki", str(self.w.root)).stdout.split(), ["receita"])

    def test_12_um_erro_recusa_o_arquivo_inteiro(self):
        for ruim in ({"fantasma": AP}, {"receita": AP[:2]}, {"receita": AP[:-1] + ["x" * 90]}, {"receita": AP[0]}):
            r = self.gravar({"rastreador": AP, **ruim})
            self.assertEqual(r.returncode, 1, ruim)
            self.assertNotIn("apelidos:", W.read(self.w.root / "sources/rastreador.md"))

    def test_13_nao_troca_os_que_ja_existem_sem_pedir(self):
        self.gravar({"rastreador": AP})
        novos = [x + " dois" for x in AP]
        self.gravar({"rastreador": novos})
        ler = lambda: W.parse_frontmatter(W.read(self.w.root / "sources/rastreador.md"))[0]["apelidos"]
        self.assertEqual(ler(), AP)
        self.gravar({"rastreador": novos}, "--trocar")
        self.assertEqual(ler(), novos)

    def test_14_verificacao_avisa_uma_vez_so_e_sem_erro(self):
        self.assertTrue(self.w.has("apelidos", "2 página(s)"))
        self.assertFalse([c for c in self.w.checks() if c[1] == "error"])


class TestIndiceCurto(Base):
    def test_15_conta_as_fontes_sem_listar(self):
        idx = W.read(self.w.root / "index.md")
        self.assertIn("resumo de Alpha (1 fonte)", idx)
        self.assertIn("2 páginas de estudo em `sources/`, 1 sem tema", idx)
        self.assertNotIn("[[rastreador", idx)

    def test_16_tamanho_nao_cresce_com_as_fontes(self):
        antes = len(W.read(self.w.root / "index.md"))
        for i in range(60):
            self.w.page(f"sources/f{i}.md", f"Fonte {i}", "summary", ["rag"], "[[alpha]] [[beta]]")
        self.w.reindex()
        self.assertLess(len(W.read(self.w.root / "index.md")) - antes, 10)

    def test_17_resumo_antigo_de_pagina_de_estudo_nao_se_perde(self):
        self.w.write("index.md", "# Wiki Index\n- [[velha]] — resumo antigo que eu escrevi\n")
        self.w.write("sources/velha.md", "---\ntitle: velha\ntype: summary\n---\n[[alpha]] [[beta]]\n")
        self.w.reindex()
        self.w.reindex()
        self.assertIn("resumo antigo que eu escrevi", W.read(self.w.root / "index.md"))


if __name__ == "__main__":
    unittest.main()
