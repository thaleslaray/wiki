"""Arquivar páginas e trazer de volta (wiki_arquivar.py), e o aviso quando um link arquivado reaparece."""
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
import fetch_source as F  # noqa: E402
import wiki_arquivar as A  # noqa: E402
import wiki_temas as T  # noqa: E402
import wikilib as W  # noqa: E402

HOJE = "2026-12-22"
TEMA = """---
title: Tema
created: 2026-12-20
updated: 2026-12-20
type: concept
tags: [video]
sources: [raw/articles/a.md, raw/articles/b.md, raw/articles/c.md]
summary: resumo do tema
sintese: conceito
---
# Tema

## O que se sabe hoje

- **Só de A.** Frase.[^1]
  continuação do item
- **De A e de B.** Frase.[^1] Outra.[^2]
- **Item pai só de A.**[^1]
  - filho de B.[^2]
- Sem nota, compare com [[a]] e [[a|o texto de A]].

| Quer | Use |
|---|---|
| linha de A | x[^3] |
| linha de B | y[^2] |

```
[[a]] em código fica
```

## Fontes

- [[a]]: resumo a
- [[b]]: resumo b
- [[c]]: resumo c

[^1]: raw/articles/a.md:1-2
[^2]: raw/articles/b.md:1
[^3]: raw/articles/a.md:5
"""


def rodar(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


class Base(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()) / "w"
        r = rodar(str(S / "wiki_init.py"), "--wiki", str(self.root))
        self.assertEqual(r.returncode, 0, r.stderr)
        for f in "abc":
            self.escrever(f"raw/articles/{f}.md", f"---\nsource_url: https://example.com/{f}\n---\ntexto {f}\n")
            self.escrever(f"sources/{f}.md",
                          f"---\ntitle: 'Fonte \"{f}\"'\ncreated: 2026-12-20\nupdated: 2026-12-20\ntype: summary\n"
                          f"tags: [video]\nsources: [raw/articles/{f}.md]\nsummary: resumo {f}\n---\n# {f}\n\n"
                          + ("Veja [[a]].\n\n" if f == "b" else "") + "## Temas\n\n- [[tema]]\n")
        self.escrever("concepts/tema.md", TEMA)

    def escrever(self, rel, texto):
        (self.root / rel).write_text(texto, encoding="utf-8", newline="\n")

    def ler(self, rel):
        return W.read(self.root / rel)

    def tudo(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*")
                if p.is_file() and ".git" not in p.parts}

    def quebrados(self):
        r = rodar(str(S / "wiki_lint.py"), "--wiki", str(self.root), "--json")
        d = json.loads(r.stdout)
        return [f for f in d["findings"] if f["severity"] == "error" and f["check"] != "citation"], d["findings"]


class TestTirar(Base):
    def test_01_ver_nao_muda_nada(self):
        antes = self.tudo()
        r = A.tirar(self.root, ["a"], HOJE, so_ver=True)
        self.assertEqual(self.tudo(), antes)
        self.assertEqual(len(r["temas"]["tema"]["trechos"]), 2)

    def test_02_nome_errado_nao_faz_nada(self):
        antes = self.tudo()
        with self.assertRaises(SystemExit):
            A.tirar(self.root, ["a", "nao-existe"], HOJE, trechos=True)
        self.assertEqual(self.tudo(), antes)

    def test_03_move_troca_links_e_mantem_a_fonte(self):
        A.tirar(self.root, ["sources/a.md"], HOJE, motivo="não uso mais")
        self.assertFalse((self.root / "sources/a.md").exists())
        fm, _, _ = W.parse_frontmatter(self.ler("_archive/sources/a.md"))
        self.assertEqual((str(fm["arquivada_em"]), fm["motivo_arquivo"]), (HOJE, "não uso mais"))
        self.assertTrue((self.root / "raw/articles/a.md").exists())
        self.assertIn('Veja "Fonte "a"" (arquivada).', self.ler("sources/b.md"))
        t = self.ler("concepts/tema.md")
        self.assertNotIn("- [[a]]: resumo a", t)
        self.assertIn("[[a]] em código fica", t)
        self.assertIn("**Só de A.**", t)  # sem --trechos o texto fica, com a nota e a fonte
        self.assertIn("raw/articles/a.md", t.split("---")[1])
        self.assertIn("archive | 1 página(s)", self.ler("log.md"))
        self.assertEqual(self.quebrados()[0], [])

    def test_04_trechos_so_sai_o_que_vem_so_do_arquivado(self):
        A.tirar(self.root, ["a"], HOJE, trechos=True)
        t = self.ler("concepts/tema.md")
        for fora in ("Só de A", "continuação do item", "linha de A", "[^3]"):
            self.assertNotIn(fora, t)
        for fica in ("De A e de B", "Item pai só de A", "filho de B", "linha de B", "[^1]: raw/articles/a.md"):
            self.assertIn(fica, t)
        g = self.ler("_archive/trechos/trechos-tema.md")
        self.assertIn("**Só de A.** Frase.[^1]\n  continuação do item", g)
        self.assertIn("[^3]: raw/articles/a.md:5", g)

    def test_05_fonte_que_outra_pagina_usa_nao_conta_como_arquivada(self):
        self.escrever("sources/c.md", self.ler("sources/c.md").replace("raw/articles/c.md", "raw/articles/a.md"))
        r = A.tirar(self.root, ["a"], HOJE, so_ver=True)
        self.assertEqual(r["temas"]["tema"]["trechos"], [])

    def test_06_fonte_sai_do_cabecalho_do_tema_quando_ninguem_mais_cita(self):
        A.tirar(self.root, ["c"], HOJE, trechos=True)
        fm, _, _ = W.parse_frontmatter(self.ler("concepts/tema.md"))
        self.assertEqual(W.as_list(fm["sources"]), ["raw/articles/a.md", "raw/articles/b.md"])

    def test_07_sai_da_proposta_de_tema(self):
        T.propor(self.root, "Outro", ["a", "b", "c"], "ensinam", HOJE)
        A.tirar(self.root, ["a"], HOJE)
        self.assertEqual(T.pendentes(self.root)[0]["fontes"], ["b", "c"])


    def test_08_avisa_so_quando_o_cabecalho_cita_a_pagina_e_nao_a_fonte(self):
        self.assertEqual(A.tirar(self.root, ["a"], HOJE, so_ver=True)["no_cabecalho"], [])
        self.escrever("sources/c.md", self.ler("sources/c.md").replace("type: summary", "type: summary\ncontradictions: [b]"))
        self.assertEqual(A.tirar(self.root, ["b"], HOJE, so_ver=True)["no_cabecalho"], ["sources/c.md"])


class TestVoltar(Base):
    def test_10_volta_com_links_e_tema(self):
        A.tirar(self.root, ["a"], HOJE)
        r = A.voltar(self.root, ["a"], HOJE)
        self.assertEqual(r["temas"], ["tema"])
        self.assertIn("Veja [[a]].", self.ler("sources/b.md"))
        self.assertIn("- [[a]]: resumo a", self.ler("concepts/tema.md"))
        self.assertNotIn("(arquivada)", self.ler("concepts/tema.md"))
        self.assertNotIn("arquivada_em", self.ler("sources/a.md"))
        self.assertFalse((self.root / "_archive/sources/a.md").exists())
        self.assertEqual(self.quebrados()[0], [])

    def test_11_arquivada_a_mao_sem_registro_tambem_volta(self):
        d = self.root / "_archive/sources"
        d.mkdir(parents=True, exist_ok=True)
        (self.root / "sources/a.md").rename(d / "a.md")
        self.escrever("sources/b.md", self.ler("sources/b.md").replace("[[a]]", 'Fonte "a" (arquivada)'))
        r = A.voltar(self.root, ["a"], HOJE)
        self.assertEqual(r["sem_registro_de_tema"], ["a"])
        self.assertIn("Veja [[a]].", self.ler("sources/b.md"))

    def test_12_nao_volta_por_cima_de_outra(self):
        A.tirar(self.root, ["a"], HOJE)
        self.escrever("sources/a.md", "---\ntitle: nova\n---\n# nova\n")
        with self.assertRaises(SystemExit):
            A.voltar(self.root, ["a"], HOJE)
        self.assertIn("nova", self.ler("sources/a.md"))


class TestReaparece(Base):
    def test_20_link_arquivado_volta_com_aviso_e_sem_baixar(self):
        code, r = F.fetch_one("https://example.com/a", self.root)
        self.assertNotIn("arquivada", r)
        A.tirar(self.root, ["a"], HOJE)
        code, r = F.fetch_one("https://example.com/a", self.root)
        self.assertEqual((code, r["ja_existia"], r["arquivada"]), (0, True, ["a"]))

    def test_21_verificacao_nao_chama_fonte_arquivada_de_sem_uso(self):
        self.escrever("raw/articles/d.md", "---\nsource_url: https://example.com/d\n---\nd\n")
        A.tirar(self.root, ["a"], HOJE, trechos=True)
        A.tirar(self.root, ["c"], HOJE, trechos=True)
        sem_uso = [f["path"] for f in self.quebrados()[1] if f["check"] == "uncited-source"]
        self.assertEqual(sem_uso, ["raw/articles/d.md"])

    def test_22_comando_pela_linha(self):
        lista = self.root.parent / "lista.txt"
        lista.write_text("a\nsources/c.md\n", encoding="utf-8")
        w = ("--wiki", str(self.root))
        r = rodar(str(S / "wiki_arquivar.py"), "tirar", "--lista", str(lista), "--trechos", *w)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("2 página(s) no arquivo", r.stdout)
        r = rodar(str(S / "wiki_arquivar.py"), "listar", *w)
        self.assertIn("2 página(s) no arquivo.", r.stdout)


if __name__ == "__main__":
    unittest.main()
