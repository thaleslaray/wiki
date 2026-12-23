"""Temas propostos (wiki_temas.py), a revisão e a decisão sobre eles, e a nota e a contagem da verificação.
O agente propõe; o dono aprova, junta, renomeia ou corta. Tema aprovado nasce como lista, não como síntese."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
import wikilib as W  # noqa: E402
import wiki_temas as T  # noqa: E402

HOJE = "2026-12-21"


def rodar(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


class Base(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()) / "w"
        r = rodar(str(S / "wiki_init.py"), "--wiki", str(self.root))
        self.assertEqual(r.returncode, 0, r.stderr)
        for f, tag in (("a", "video"), ("b", "video"), ("c", "design")):
            (self.root / "sources" / f"{f}.md").write_text(
                f"---\ntitle: Fonte {f}\ncreated: {HOJE}\nupdated: {HOJE}\ntype: summary\ntags: [{tag}]\n"
                f"sources: [raw/articles/{f}.md]\nsummary: resumo {f}\n---\n# {f}\n", encoding="utf-8")

    def propor(self, nome, fontes, porque="o que elas ensinam"):
        return T.propor(self.root, nome, fontes, porque, HOJE)


class TestPropor(Base):
    def test_01_precisa_do_porque_de_duas_fontes_e_de_pagina_de_estudo(self):
        with self.assertRaises(SystemExit):
            self.propor("Vídeo", ["a", "b"], porque="")
        with self.assertRaises(SystemExit):
            self.propor("Vídeo", ["a"])
        with self.assertRaises(SystemExit):
            self.propor("Vídeo", ["a", "nao-existe"])

    def test_02_proposta_nao_cria_pagina(self):
        s = self.propor("Edição de vídeo vertical", ["a", "b"])
        self.assertEqual(s, "edicao-de-video-vertical")
        self.assertFalse((self.root / "concepts" / f"{s}.md").exists())
        self.assertEqual([p["slug"] for p in T.pendentes(self.root)], [s])

    def test_03_tema_que_ja_existe_nao_e_proposto_de_novo(self):
        s = self.propor("Vídeo", ["a", "b"])
        T.aprovar(self.root, s, HOJE)
        with self.assertRaises(SystemExit):
            self.propor("Vídeo", ["b", "c"])


class TestDecidirSobreTema(Base):
    def test_10_aprovar_cria_lista_com_fontes_tags_e_indice(self):
        s = self.propor("Vídeo vertical", ["a", "b"])
        p = T.aprovar(self.root, s, HOJE)
        fm, body, _ = W.parse_frontmatter(W.read(p))
        self.assertEqual(fm["sintese"], "pendente")
        self.assertEqual(W.as_list(fm["sources"]), ["raw/articles/a.md", "raw/articles/b.md"])
        self.assertEqual(W.as_list(fm["tags"]), ["video"])
        self.assertIn("A explicação (definição, o que se sabe hoje", body)
        self.assertIn("[[a]]", body)
        self.assertIn("video-vertical", W.read(self.root / "index.md"))
        self.assertEqual(T.pendentes(self.root), [])

    def test_10b_aprovar_liga_as_paginas_de_estudo_de_volta(self):
        s = self.propor("Vídeo vertical", ["a", "b"])
        T.aprovar(self.root, s, HOJE)
        for f in ("a", "b"):
            texto = W.read(self.root / "sources" / f"{f}.md")
            self.assertIn("## Temas", texto)
            self.assertEqual(texto.count("[[video-vertical]]"), 1)
        self.assertNotIn("[[video-vertical]]", W.read(self.root / "sources" / "c.md"))
        c = self.propor("Corte", ["b", "c"])
        T.juntar(self.root, c, "video-vertical", HOJE)
        self.assertEqual(W.read(self.root / "sources" / "b.md").count("[[video-vertical]]"), 1)
        self.assertIn("[[video-vertical]]", W.read(self.root / "sources" / "c.md"))

    def test_11_aprovar_com_outro_nome(self):
        s = self.propor("Skills como produto", ["a", "b"])
        p = T.aprovar(self.root, s, HOJE, nome="Edição de vídeo com skills")
        self.assertEqual(p.stem, "edicao-de-video-com-skills")

    def test_12_juntar_em_proposta_e_em_tema_existente(self):
        a = self.propor("Vídeo", ["a", "b"])
        b = self.propor("Legenda", ["b", "c"])
        T.juntar(self.root, b, a, HOJE)
        self.assertEqual(T.pendentes(self.root)[0]["fontes"], ["a", "b", "c"])
        T.aprovar(self.root, a, HOJE)
        c = self.propor("Corte", ["a", "c"])
        T.juntar(self.root, c, a, HOJE)
        self.assertEqual(T.pendentes(self.root), [])

    def test_13_cortar(self):
        s = self.propor("Isca", ["a", "b"])
        T.cortar(self.root, s, HOJE)
        self.assertEqual(T.pendentes(self.root), [])
        self.assertFalse((self.root / "concepts" / f"{s}.md").exists())
        self.assertIn("cortada pelo dono", W.read(self.root / "log.md"))

    def test_14_revisao_mostra_e_decidir_grava_pelo_numero(self):
        self.propor("Vídeo vertical", ["a", "b"])
        self.propor("Isca", ["b", "c"])
        r = rodar(str(S / "wiki_revisao.py"), "--wiki", str(self.root), "--today", HOJE)
        self.assertIn("## Temas propostos", r.stdout)
        self.assertIn("Só vira página de tema o que você aprovar", r.stdout)
        rev = json.loads(sorted((self.root / ".wiki").glob("revisao-*.json"))[-1].read_text(encoding="utf-8"))
        ids = {t["slug"]: t["id"] for t in rev["temas_propostos"]}
        r = rodar(str(S / "wiki_decidir.py"), "--wiki", str(self.root), "--today", HOJE, "--lote",
                  f"{ids['video-vertical']} aprovar; {ids['isca']} cortar")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.root / "concepts" / "video-vertical.md").exists())
        self.assertFalse((self.root / "concepts" / "isca.md").exists())

    def test_15_decidir_recusa_acao_errada_e_juntar_sem_destino(self):
        self.propor("Vídeo vertical", ["a", "b"])
        for lote in ("video-vertical guardar", "video-vertical juntar"):
            r = rodar(str(S / "wiki_decidir.py"), "--wiki", str(self.root), "--today", HOJE, "--lote", lote)
            self.assertEqual(r.returncode, 1, lote)
            self.assertIn("Nada foi gravado", r.stdout)


class TestEncaixar(Base):
    def tema_explicado(self):
        (self.root / "concepts" / "video.md").write_text(
            f"---\ntitle: Vídeo\ntype: concept\nsources: [raw/articles/a.md]\nsummary: s\nsintese: conceito\n---\n"
            "# Vídeo\n\n## Definição\n\nCortar vídeo.\n\n## Fontes\n\n- [[a]]: resumo a\n\n[^1]: raw/articles/a.md:1\n",
            encoding="utf-8")

    def test_30_encaixar_poe_a_pagina_na_lista_antes_das_notas_e_marca_revisar(self):
        self.tema_explicado()
        self.assertEqual(T.encaixar(self.root, "video", ["b"], HOJE), 1)
        s = (self.root / "concepts" / "video.md").read_text(encoding="utf-8")
        self.assertLess(s.index("- [[b]]: resumo b"), s.index("[^1]: raw/articles/a.md:1"))
        fm, _, _ = W.parse_frontmatter(s)
        self.assertEqual(fm["revisar"], "sim")
        self.assertIn("raw/articles/b.md", W.as_list(fm["sources"]))
        self.assertIn("[[video]]", (self.root / "sources" / "b.md").read_text(encoding="utf-8"))
        self.assertEqual(T.encaixar(self.root, "video", ["b"], HOJE), 0)  # de novo não repete

    def test_33_link_do_tema_entra_na_secao_temas_e_nao_depois_das_notas(self):
        self.tema_explicado()
        p = self.root / "sources" / "b.md"
        p.write_text(p.read_text(encoding="utf-8").rstrip("\n")
                     + "\n\n## Temas\n\n- [[outro]]\n\n[^1]: raw/articles/b.md:1\n[^2]: raw/articles/b.md:2\n", encoding="utf-8")
        T.encaixar(self.root, "video", ["b"], HOJE)
        s = p.read_text(encoding="utf-8")
        self.assertLess(s.index("- [[outro]]"), s.index("- [[video]]"))
        self.assertLess(s.index("- [[video]]"), s.index("[^1]:"))
        self.assertTrue(s.rstrip().endswith("[^2]: raw/articles/b.md:2"))

    def test_31_encaixar_recusa_tema_que_nao_existe(self):
        with self.assertRaises(SystemExit):
            T.encaixar(self.root, "nao-existe", ["a"], HOJE)

    def test_32_juntar_em_tema_explicado_nao_escreve_depois_das_notas(self):
        self.tema_explicado()
        T.juntar(self.root, self.propor("Corte", ["b", "c"]), "video", HOJE)
        s = (self.root / "concepts" / "video.md").read_text(encoding="utf-8")
        self.assertTrue(s.rstrip().endswith("[^1]: raw/articles/a.md:1"))


class TestVerificacaoERevisao(Base):
    def conceito(self, slug, fontes_cabecalho, corpo):
        (self.root / "concepts" / f"{slug}.md").write_text(
            f"---\ntitle: {slug}\ncreated: {HOJE}\nupdated: {HOJE}\ntype: concept\ntags: [video]\n"
            f"sources: [{', '.join(fontes_cabecalho)}]\nsummary: tema {slug}\nconfidence: low\n---\n{corpo}\n",
            encoding="utf-8")

    def lint(self) -> dict:
        rodar(str(S / "wiki_index.py"), "--wiki", str(self.root))
        r = rodar(str(S / "wiki_lint.py"), "--wiki", str(self.root), "--json")
        return json.loads(r.stdout)

    def test_19_grafo_sem_cores_avisa(self):
        self.assertFalse([f for f in self.lint()["findings"] if f["check"] == "obsidian"])
        gj = self.root / ".obsidian" / "graph.json"
        d = json.loads(gj.read_text(encoding="utf-8"))
        d["colorGroups"] = []
        gj.write_text(json.dumps(d), encoding="utf-8")
        avisos = [f for f in self.lint()["findings"] if f["check"] == "obsidian"]
        self.assertEqual(len(avisos), 1)
        self.assertIn("--grafo-padrao", avisos[0]["fix"])

    def test_20_o_que_pede_decisao_nao_tira_nota(self):
        self.conceito("tema", ["raw/articles/a.md"], "# tema\n\n[[a]] e [[b]]")
        d = self.lint()
        self.assertGreater(d["counts"]["review"], 0)
        pesado = {"broken-link", "citation", "duplicate-name"}
        esperado = max(0, 100 - sum(4 if f["check"] in pesado else 1 for f in d["findings"]
                                    if f["severity"] in ("error", "warn")))
        self.assertEqual(d["health"], esperado)

    def test_21_tema_sem_fontes_no_cabecalho_que_aponta_para_estudos_e_avisado(self):
        self.conceito("tema", [], "# tema\n\n- [[a]]\n- [[b]]")
        d = self.lint()
        avisos = [f for f in d["findings"] if f["check"] == "sintese" and f["severity"] == "warn"]
        self.assertTrue(any("sem fontes no cabeçalho" in f["message"] for f in avisos), avisos)

    def test_22_revisao_conta_as_paginas_de_estudo_ligadas_ao_tema(self):
        self.conceito("tema", [], "# tema\n\n- [[a]]\n- [[b]]\n- [[c]]")
        import wiki_revisao as R
        c = {x["slug"]: x for x in R.conceitos(self.root)}
        self.assertEqual(c["tema"]["n"], 3)


if __name__ == "__main__":
    unittest.main()
