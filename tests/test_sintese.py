"""A prova da síntese (wiki_sintese.py): origens independentes, estrutura, perguntas-gabarito, os testes dos
agentes e a avaliação do dono. Só a síntese que passou nos cinco vai ao dono."""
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
import wiki_sintese as Y  # noqa: E402

HOJE = "2026-12-21"

SINTESE = """# Vídeo vertical

## Entendimento atual

Cortar e legendar vídeo curto com agentes já funciona com duas ferramentas grátis.[^1]

| Ferramenta | O que faz | Custo |
|---|---|---|
| arcads-cut | 15 estilos de corte por comando[^1] | grátis |
| reels-skill | legenda dinâmica e texto atrás da cabeça[^2] | R$ 113 |

## Por fonte

### Acréscimos de 2026-12-21
- [[a]]: trouxe o arcads-cut (aprofunda).

## Convergências e divergências

As duas fontes concordam que a legenda animada é o que mais pesa no resultado final do vídeo.[^1][^2]

## Contradições e alertas

Nenhuma contradição entre as fontes até agora; as duas são de quem vende a ferramenta.[^2]

## Lacunas

Ninguém mediu o tempo de edição.

## Fontes

- [[a]]
- [[b]]

[^1]: raw/articles/a.md:1-3
[^2]: raw/articles/b.md:1-3
"""


def rodar(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(S / "wiki_sintese.py"), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


class Base(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()) / "w"
        r = subprocess.run([sys.executable, str(S / "wiki_init.py"), "--wiki", str(self.root)], capture_output=True,
                           text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    def raw(self, nome, url, corpo="texto", **ficha):
        extra = "".join(f"{k}: {v}\n" for k, v in ficha.items())
        p = self.root / "raw" / "articles" / f"{nome}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"---\nsource_url: {url}\n{extra}---\n{corpo}\n", encoding="utf-8")
        return f"raw/articles/{nome}.md"

    def tema(self, raws, corpo=SINTESE):
        (self.root / "concepts" / "video.md").write_text(
            f"---\ntitle: Vídeo\ntype: concept\nsources: [{', '.join(raws)}]\nsummary: s\nsintese: completa\n---\n"
            + corpo, encoding="utf-8")


class TestOrigens(Base):
    def test_01_mesmo_autor_conta_como_uma(self):
        a = self.raw("a", "https://x.com/fulano/status/1")
        b = self.raw("b", "https://x.com/Fulano/status/2")
        self.tema([a, b])
        o = Y.origens(self.root, "video")
        self.assertEqual((o["fontes"], o["origens"], o["passou"]), (2, 1, False))

    def test_02_destino_anunciado_conta_com_o_post(self):
        a = self.raw("a", "https://x.com/fulano/status/1")
        b = self.raw("b", "https://github.com/outro/repo", veio_de="https://x.com/fulano/status/1")
        self.tema([a, b])
        self.assertEqual(Y.origens(self.root, "video")["origens"], 1)

    def test_03_duas_origens_passam_e_redes_sociais_sao_marcadas(self):
        a = self.raw("a", "https://x.com/fulano/status/1")
        b = self.raw("b", "https://example.com/artigo")
        self.tema([a, b])
        o = Y.origens(self.root, "video")
        self.assertTrue(o["passou"])
        self.assertFalse(o["so_redes_sociais"])


class TestEstrutura(Base):
    def setUp(self):
        super().setUp()
        self.raws = [self.raw("a", "https://x.com/fulano/status/1"), self.raw("b", "https://example.com/b")]

    def falhas(self, corpo):
        self.tema(self.raws, corpo)
        return Y.estrutura(self.root, "video")["falhas"]

    def test_10_sintese_completa_passa(self):
        self.assertEqual(self.falhas(SINTESE), [])

    def test_11_secao_faltando(self):
        self.assertTrue(any("Lacunas" in f for f in self.falhas(SINTESE.replace("## Lacunas", "## Outra"))))

    def test_12_afirmacao_sem_nota(self):
        corpo = SINTESE.replace("resultado final do vídeo.[^1][^2]", "resultado final do vídeo.")
        self.assertTrue(any("sem nota de rodapé" in f for f in self.falhas(corpo)))

    def test_13_nota_nao_definida_e_contradicoes_vazias(self):
        corpo = SINTESE.replace("[^2]: raw/articles/b.md:1-3\n", "")
        self.assertTrue(any("não definidas" in f for f in self.falhas(corpo)))
        corpo = SINTESE.replace("Nenhuma contradição entre as fontes até agora; as duas são de quem vende a ferramenta.[^2]", "")
        self.assertTrue(any("Contradições e alertas está vazia" in f for f in self.falhas(corpo)))

    def test_14_sem_quadro_atual(self):
        i = SINTESE.index("| Ferramenta")
        j = SINTESE.index("## Por fonte")
        self.assertTrue(any("quadro atual" in f for f in self.falhas(SINTESE[:i] + SINTESE[j:])))


class TestProva(Base):
    def setUp(self):
        super().setUp()
        self.tema([self.raw("a", "https://x.com/fulano/status/1"), self.raw("b", "https://example.com/b")])
        self.perg = Path(tempfile.mkdtemp()) / "p.json"
        self.perg.write_text(json.dumps([{"pergunta": f"p{i}", "resposta": f"r{i}", "fonte": "raw/articles/a.md:1-3"} for i in range(3)]),
                             encoding="utf-8")

    def test_20_sem_testes_dos_agentes_nao_passa(self):
        r = rodar("prova", "video", "--wiki", str(self.root))
        self.assertEqual(r.returncode, 1)
        self.assertIn("NÃO PASSOU", r.stdout)

    def test_21_gabarito_precisa_das_perguntas_antes(self):
        r = rodar("registrar", "video", "--teste", "gabarito", "--passou", "sim", "--wiki", str(self.root))
        self.assertNotEqual(r.returncode, 0)
        poucas = Path(tempfile.mkdtemp()) / "p.json"
        poucas.write_text(json.dumps([{"pergunta": "p", "resposta": "r"}]), encoding="utf-8")
        self.assertNotEqual(rodar("gabarito", "video", "--perguntas", str(poucas), "--wiki", str(self.root)).returncode, 0)

    def test_22_cinco_testes_passam_e_a_prova_libera(self):
        self.assertEqual(rodar("gabarito", "video", "--perguntas", str(self.perg), "--wiki", str(self.root)).returncode, 0)
        for t in ("gabarito", "citacoes", "revisor", "verificador"):
            self.assertEqual(rodar("registrar", "video", "--teste", t, "--passou", "sim", "--wiki", str(self.root)).returncode, 0)
        r = rodar("prova", "video", "--wiki", str(self.root))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("PASSOU, pode mostrar ao dono", r.stdout)

    def test_23_um_teste_falho_segura(self):
        rodar("gabarito", "video", "--perguntas", str(self.perg), "--wiki", str(self.root))
        for t, p in (("gabarito", "sim"), ("citacoes", "nao"), ("revisor", "sim")):
            rodar("registrar", "video", "--teste", t, "--passou", p, "--detalhe", "a nota 2 não diz isso",
                  "--wiki", str(self.root))
        r = rodar("prova", "video", "--wiki", str(self.root))
        self.assertEqual(r.returncode, 1)
        self.assertIn("citacoes: falhou: a nota 2 não diz isso", r.stdout)

    def test_24_avaliacao_do_dono_vai_ao_log_e_avisa_quando_discorda(self):
        rodar("prova", "video", "--wiki", str(self.root))  # não passou
        r = rodar("avaliacao", "video", "--dono", "sim", "--motivo", "entendi tudo", "--wiki", str(self.root))
        self.assertIn("discordam", r.stdout)
        log = W.read(self.root / "log.md")
        self.assertIn("avaliação do dono: video: ensina (entendi tudo); a prova não passou; DISCORDAM", log)


CONCEITO = """# Vídeo vertical

## Definição

Cortar, legendar e pôr efeito em vídeo curto pedindo ao agente, sem abrir editor.

## O que se sabe hoje

- **arcads-cut:** 15 estilos de corte por comando, de graça.[^1]
- **Skills de Reels:** legenda dinâmica e texto atrás da cabeça, a R$ 113 cada.[^2]

## Questões em aberto

Ninguém mediu quanto tempo se ganha.

## Temas ligados

- [[edicao]]

## Fontes

- [[a]]

[^1]: raw/articles/a.md:1-3
[^2]: raw/articles/b.md:1-3
"""


class TestConceito(Base):
    def setUp(self):
        super().setUp()
        self.raws = [self.raw("a", "https://x.com/fulano/status/1"), self.raw("b", "https://example.com/b")]

    def test_30_conceito_no_formato_do_hermes_passa(self):
        self.tema(self.raws, CONCEITO)
        self.assertEqual(Y.estrutura_conceito(self.root, "video")["falhas"], [])

    def test_31_lista_de_fontes_nao_passa(self):
        self.tema(self.raws, "# Vídeo\n\n## Fontes\n\n- [[a]]: resumo\n- [[b]]: resumo\n")
        falhas = Y.estrutura_conceito(self.root, "video")["falhas"]
        self.assertTrue(any("Definição" in f for f in falhas))
        self.assertTrue(any("O que se sabe hoje" in f for f in falhas))

    def test_32_ideia_sem_nota_nao_passa(self):
        self.tema(self.raws, CONCEITO.replace("de graça.[^1]", "de graça."))
        self.assertTrue(any("sem nota" in f for f in Y.estrutura_conceito(self.root, "video")["falhas"]))

    def test_33_prova_do_conceito_diz_conceito(self):
        self.tema(self.raws, CONCEITO)
        r = rodar("prova", "video", "--conceito", "--wiki", str(self.root))
        self.assertIn("Prova do conceito de video", r.stdout)
        self.assertIn("estrutura: ok", r.stdout)


ESQUELETO = """# Vídeo vertical

> Tema aprovado pelo dono em 2026-12-21. A explicação vem a seguir.

**O que estas fontes ensinam em comum:** cortar vídeo com agente.

## Fontes

- [[a]]
"""

TEXTO = """## Definição

Cortar, legendar e pôr efeito em vídeo curto pedindo ao agente, sem abrir editor.

## O que se sabe hoje

- **Skills de Reels:** legenda dinâmica e texto atrás da cabeça, a R$ 113 cada.[^2]
- **arcads-cut:** 15 estilos de corte por comando, de graça.[^1]

## Questões em aberto

Ninguém mediu quanto tempo se ganha.

## Temas ligados

- [[edicao]]

[^1]: raw/articles/a.md:1-3
[^2]: raw/articles/b.md:1-3
"""


class TestGabaritoComFonte(Base):
    def test_40_fonte_que_nao_existe_e_recusada(self):
        self.tema([self.raw("a", "https://x.com/f/status/1")])
        perg = Path(tempfile.mkdtemp()) / "p.json"
        for fonte in ("muse-gadget-sdk", "raw/articles/zz.md:1-2", "raw/articles/a.md:1-999"):
            perg.write_text(json.dumps([{"pergunta": "p", "resposta": "r", "fonte": fonte}] * 3), encoding="utf-8")
            r = rodar("gabarito", "video", "--perguntas", str(perg), "--wiki", str(self.root))
            self.assertNotEqual(r.returncode, 0, fonte)
            self.assertIn("nada foi guardado", r.stderr)


class TestNotas(unittest.TestCase):
    def test_50_renumera_na_ordem_do_texto(self):
        t = "a.[^3] b.[^1] c.[^3]\n\n[^1]: raw/x.md:1\n[^2]: raw/y.md:2\n[^3]: raw/z.md:3\n"
        self.assertEqual(Y.renumerar_notas(t), "a.[^1] b.[^2] c.[^1]\n\n[^1]: raw/z.md:3\n[^2]: raw/x.md:1\n")


class TestAplicar(Base):
    def setUp(self):
        super().setUp()
        self.raws = [self.raw("a", "https://x.com/fulano/status/1"), self.raw("b", "https://example.com/b")]
        self.tema(self.raws, ESQUELETO)
        self.txt = Path(tempfile.mkdtemp()) / "t.md"
        self.txt.write_text(TEXTO, encoding="utf-8")
        perg = Path(tempfile.mkdtemp()) / "p.json"
        perg.write_text(json.dumps([{"pergunta": f"p{i}", "resposta": "r", "fonte": "raw/articles/a.md:1-3"}
                                    for i in range(3)]), encoding="utf-8")
        rodar("gabarito", "video", "--perguntas", str(perg), "--wiki", str(self.root))

    def test_60_sem_os_testes_a_pagina_volta_como_estava(self):
        antes = (self.root / "concepts" / "video.md").read_text(encoding="utf-8")
        r = rodar("aplicar", "video", "--texto", str(self.txt), "--wiki", str(self.root))
        self.assertEqual(r.returncode, 1)
        self.assertEqual((self.root / "concepts" / "video.md").read_text(encoding="utf-8"), antes)

    def test_61_com_os_testes_troca_o_esqueleto_e_marca(self):
        for t in ("gabarito", "citacoes", "revisor", "verificador"):
            rodar("registrar", "video", "--teste", t, "--passou", "sim", "--wiki", str(self.root))
        r = rodar("aplicar", "video", "--texto", str(self.txt), "--wiki", str(self.root))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        s = (self.root / "concepts" / "video.md").read_text(encoding="utf-8")
        self.assertIn("sintese: conceito", s)
        self.assertNotIn("Tema aprovado pelo dono", s)
        self.assertNotIn("ensinam em comum", s)
        self.assertLess(s.index("## Definição"), s.index("## Fontes"))
        self.assertIn("texto atrás da cabeça, a R$ 113 cada.[^1]", s)
        self.assertTrue(s.rstrip().endswith("[^2]: raw/articles/a.md:1-3"))
        # aplicar de novo troca a explicação, não duplica
        rodar("aplicar", "video", "--texto", str(self.txt), "--wiki", str(self.root))
        self.assertEqual((self.root / "concepts" / "video.md").read_text(encoding="utf-8").count("## Definição"), 1)


class TestHistorico(Base):
    def test_70_provas_entram_no_historico(self):
        gi = self.root / ".gitignore"
        self.assertIn("!.wiki/provas-sintese/", gi.read_text(encoding="utf-8"))
        gi.write_text(gi.read_text(encoding="utf-8").replace(".wiki/*\n!.wiki/provas-sintese/", ".wiki/"), encoding="utf-8")
        subprocess.run([sys.executable, str(S / "wiki_init.py"), "--completar", "--wiki", str(self.root)],
                       capture_output=True, text=True, encoding="utf-8")
        self.assertIn("!.wiki/provas-sintese/", gi.read_text(encoding="utf-8"))


class TestVerificador(Base):
    def test_80_sem_o_verificador_nao_passa(self):
        self.tema([self.raw("a", "https://x.com/fulano/status/1"), self.raw("b", "https://example.com/b")])
        perg = Path(tempfile.mkdtemp()) / "p.json"
        perg.write_text(json.dumps([{"pergunta": f"p{i}", "resposta": "r", "fonte": "raw/articles/a.md:1-3"}
                                    for i in range(3)]), encoding="utf-8")
        rodar("gabarito", "video", "--perguntas", str(perg), "--wiki", str(self.root))
        for t in ("gabarito", "citacoes", "revisor"):
            rodar("registrar", "video", "--teste", t, "--passou", "sim", "--wiki", str(self.root))
        r = rodar("prova", "video", "--wiki", str(self.root))
        self.assertEqual(r.returncode, 1)
        self.assertIn("verificador: falhou", r.stdout)


if __name__ == "__main__":
    unittest.main()
