"""As estrelas do dono no GitHub: entrada.py e rotina.py do conector github. Sem internet: o N.abrir é trocado."""
from __future__ import annotations

import io
import json
import os
import re
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
os.environ.setdefault("WIKI_CONECTORES_CONFIG", str(HERE / "nao-existe.json"))
from conectores import nucleo as N  # noqa: E402
from conectores.github import entrada as E  # noqa: E402
from conectores.github import rotina as R  # noqa: E402


def dia(n: int) -> str:
    return f"2026-{n // 28 + 1:02d}-{n % 28 + 1:02d}T10:00:00Z"


def estrela(n: int, nome: str | None = None) -> dict:
    nome = nome or f"dono/r{n}"
    return {"starred_at": dia(n), "repo": {"id": n, "full_name": nome, "html_url": f"https://github.com/{nome}",
                                           "description": f"D {n}"}}


class TestEstrelas(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        antes = (N.abrir, E.L._token, N.shutil.which, R.capturar, R._dormir)

        def volta():
            N.abrir, E.L._token, N.shutil.which, R.capturar, R._dormir = antes
        self.addCleanup(volta)
        E.L._token = lambda: "token-falso"
        N.shutil.which = lambda prog: "/falso/" + prog
        R._dormir = lambda s: None
        self.estrelas, self.pedidos, self.erro = [], [], None

        def abrir(url, headers=None, **k):
            self.pedidos.append((url, headers))
            if self.erro:
                raise urllib.error.HTTPError(url, self.erro, "x", {}, io.BytesIO(b""))
            p = int(re.search(r"[?&]page=(\d+)", url).group(1))
            ordem = sorted(self.estrelas, key=lambda i: i["starred_at"], reverse=True)
            return json.dumps(ordem[(p - 1) * 100:p * 100]).encode()
        N.abrir = abrir

    def urls(self, r):
        return [n["url"].rsplit("/", 1)[1] for n in r["novos"]]

    def test_01_primeira_rodada_so_marca(self):
        self.estrelas = [estrela(1), estrela(2)]
        r = E.listar(self.root)
        self.assertEqual((r["quantos"], r["primeira"], E.estado(self.root)["ultima_estrela"]), (0, True, dia(2)))
        self.assertEqual(self.pedidos[0][1]["Accept"], "application/vnd.github.star+json")

    def test_02_so_as_novas_mesmo_quando_uma_antiga_perdeu_a_estrela(self):
        self.estrelas = [estrela(1), estrela(2)]
        E.listar(self.root)
        self.estrelas = [estrela(1), estrela(3), estrela(4)]  # a da marca (2) saiu
        self.assertEqual(self.urls(E.listar(self.root)), ["r4", "r3"])
        self.assertEqual(E.listar(self.root)["quantos"], 0)

    def test_03_quem_nao_tinha_estrela_nao_perde_a_primeira(self):
        self.assertTrue(E.listar(self.root)["primeira"])
        self.estrelas = [{**estrela(1), "starred_at": "2999-01-01T00:00:00Z"}]
        self.assertEqual(self.urls(E.listar(self.root)), ["r1"])

    def test_04_passou_do_limite_o_resto_vem_na_proxima(self):
        self.estrelas = [estrela(1)]
        E.listar(self.root)
        self.estrelas += [estrela(n) for n in (2, 3, 4)]
        self.assertEqual(self.urls(E.listar(self.root, maximo=2)), ["r3", "r2"])
        self.assertEqual(self.urls(E.listar(self.root, maximo=2)), ["r4"])

    def test_05_todas_passa_de_uma_pagina_e_nao_mexe_na_marca(self):
        self.estrelas = [estrela(n) for n in range(1, 151)]
        r = E.listar(self.root, todas=True)
        self.assertEqual((r["quantos"], len({n["id"] for n in r["novos"]}), E.estado(self.root)), (150, 150, {}))

    def test_06_recusa_nao_anda_a_marca_e_vira_aviso(self):
        self.estrelas = [estrela(1)]
        E.listar(self.root)
        for codigo, tipo in ((401, "autorizar"), (403, "cota"), (500, "erro")):
            with self.subTest(codigo):
                self.erro = codigo
                self.assertEqual(R.rodar(self.root)["parou"]["tipo"], tipo)
                self.assertEqual(E.estado(self.root)["ultima_estrela"], dia(1))
                self.assertIn("GitHub", "\n".join(R.texto_dos_avisos(R.avisos(self.root))))

    def test_07_sem_login_nao_pede_nada_a_rede(self):
        E.L._token = lambda: None
        self.assertEqual(E.listar(self.root)["parou"]["tipo"], "autorizar")
        self.assertEqual(self.pedidos, [])

    def test_08_rodada_cataloga_e_avisa(self):
        self.estrelas = [estrela(1)]
        R.rodar(self.root)
        self.estrelas += [estrela(2), estrela(3)]
        (self.root / "raw").mkdir()

        def cap(root, url):
            p = self.root / "raw" / f"{url[-2:]}.md"
            p.write_text("x", encoding="utf-8")
            return {"ok": True, "path": str(p), "ja_existia": False}
        R.capturar = cap
        r = R.rodar(self.root)
        self.assertEqual((r["novos"], r["capturados"]), (2, 2))
        texto = "\n".join(R.texto_dos_avisos(R.avisos(self.root)))
        self.assertIn("## Do GitHub", texto)
        self.assertIn("2 repositório(s) do GitHub esperando virar página", texto)

    def test_09_todo_endereco_de_repositorio_vai_para_este_conector(self):
        for nome in ("dono/r1", "x1xhlol/system-prompts-and-models-of-ai-tools", "a/b.js"):
            self.assertEqual(N.escolher(E._item(estrela(1, nome))["url"]), "github")


class TestMesmoEndereco(unittest.TestCase):
    """O n8n entrou duas vezes no wiki em 23/12/2026: uma por http, outra por https."""

    def test_10_o_mesmo_repositorio_nao_entra_duas_vezes(self):
        import fetch_source as F
        root = Path(tempfile.mkdtemp())
        (root / "raw" / "articles").mkdir(parents=True)
        f = root / "raw" / "articles" / "n8n.md"
        f.write_text("---\nsource_url: http://github.com/n8n-io/n8n\n---\nx\n", encoding="utf-8")
        for u in ("https://github.com/n8n-io/n8n", "https://www.github.com/N8N-io/n8n/"):
            self.assertEqual(F.already_in(root, u), f, u)
        for u in ("https://github.com/n8n-io/n8n#arquivos-1", "https://github.com/n8n-io/outro", "https://gitlab.com/n8n-io/n8n"):
            self.assertIsNone(F.already_in(root, u), u)

    def test_11_fora_do_github_maiuscula_no_caminho_conta(self):
        import fetch_source as F
        self.assertNotEqual(F.url_key("https://youtu.be/AbC"), F.url_key("https://youtu.be/abc"))
        self.assertNotEqual(F.url_key("https://a.com/p?id=1"), F.url_key("https://a.com/p?id=2"))


if __name__ == "__main__":
    unittest.main()
