"""Conector github: catálogo do repositório (dados, README, estrutura, mapa) e aprofundar (arquivos escolhidos).
Sem internet: N.abrir é trocado por respostas gravadas ou montadas aqui; o git e o gh ficam desligados."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
os.environ["WIKI_CONECTORES_CONFIG"] = str(HERE / "nao-existe.json")  # os testes não leem a config do dono
os.environ["WIKI_SEGREDOS_COFRE"] = "arquivo"  # os testes nunca tocam no cofre do sistema
os.environ.setdefault("WIKI_SEGREDOS_DIR", tempfile.mkdtemp())
os.environ["LLM_WIKI_GITHUB_SEM_GH"] = "1"   # nem o token do gh desta máquina
os.environ["LLM_WIKI_GITHUB_SEM_GIT"] = "1"  # nem a reserva pelo git (iria à rede)
import fetch_source as F  # noqa: E402
from conectores import nucleo as N  # noqa: E402
from conectores.github import ler as L  # noqa: E402
from conectores.web import leitores as LW  # noqa: E402

PASTA = S / "conectores" / "github"
MAN = N.carregar_manifesto("github")
GRAVADOS = (PASTA / MAN["testes"]).parent
CASOS = json.loads((PASTA / MAN["testes"]).read_text(encoding="utf-8"))["casos"]
SHA = "a" * 40
URL = "https://github.com/ana/projeto"


class Rede:
    """Troca N.abrir: cada chave é o começo de uma URL (a primeira que bate vence); o valor é o corpo (bytes),
    um arquivo gravado (str) ou um código de erro HTTP (int). URL fora do mapa é 404: o teste nunca vai à rede."""

    def __init__(self, mapa: dict):
        self.mapa = mapa
        self.pedidos = []

    def abrir(self, url, headers=None, timeout=40, dados=None, metodo=None):
        self.pedidos.append((url, dict(headers or {})))
        for comeco, corpo in self.mapa.items():
            if url.startswith(comeco):
                if isinstance(corpo, int):
                    raise urllib.error.HTTPError(url, corpo, "erro", {}, None)
                return (GRAVADOS / corpo).read_bytes() if isinstance(corpo, str) else corpo
        raise urllib.error.HTTPError(url, 404, f"não gravado: {url}", {}, None)

    def __enter__(self):
        self.antes, N.abrir = N.abrir, self.abrir
        return self

    def __exit__(self, *a):
        N.abrir = self.antes


def repo(arquivos: dict[str, str], descricao: str = "Faz uma coisa útil", extra: dict | None = None) -> dict:
    """Um repositório de mentira para a Rede: {caminho: conteúdo}. O tamanho e o blob saem do conteúdo."""
    import hashlib
    arvore = {"sha": "t", "truncated": False, "tree": [
        {"path": c, "type": "blob", "size": len(t.encode()), "sha": hashlib.sha1(t.encode()).hexdigest()}
        for c, t in arquivos.items()]}
    mapa = {
        "https://api.github.com/repos/ana/projeto/commits/": SHA.encode(),
        "https://api.github.com/repos/ana/projeto/git/trees/": json.dumps(arvore).encode(),
        "https://api.github.com/repos/ana/projeto": json.dumps(
            {"full_name": "ana/projeto", "description": descricao, "default_branch": "main",
             "stargazers_count": 7, "license": {"spdx_id": "MIT"}, "pushed_at": "2026-12-01T10:00:00Z"}).encode(),
    }
    for c, t in arquivos.items():
        mapa[f"https://raw.githubusercontent.com/ana/projeto/{SHA}/{c}"] = t.encode()
    mapa.update(extra or {})
    return mapa


class TestConectorGithub(unittest.TestCase):
    def setUp(self):
        L._TOKEN[:] = [None]

    def test_01_manifesto_segue_o_padrao(self):
        self.assertEqual(N.validar_manifesto("github"), [])

    def test_02_links_que_sao_dele_e_os_que_nao_sao(self):
        for u in (MAN["exemplo"], "https://github.com/ana/projeto/", "https://github.com/ana/projeto/tree/main/docs",
                  "https://www.github.com/ana/projeto.git", "https://github.com/ana/projeto#readme"):
            self.assertEqual(N.escolher(u), "github", u)
        for u in ("https://github.com/ana", "https://github.com/ana/projeto/issues/3",
                  "https://github.com/ana/projeto/blob/main/a.md", "https://gist.github.com/ana/abc"):
            self.assertNotEqual(N.escolher(u), "github", u)
        self.assertEqual(L.alvo("https://github.com/ana/projeto.git"), ("ana", "projeto"))
        self.assertIsNone(L.alvo("https://github.com/features/copilot"))  # página do site, não repositório

    def test_03_casos_gravados_passam(self):
        for c in CASOS:
            with self.subTest(c["nome"]), Rede(c["gravado"]):
                res = L.ler(c["url"])
                self.assertTrue(res["ok"], res)
                md = L.para_markdown(res)
                for trecho in c["contem"]:
                    self.assertIn(trecho, md)
                for etapa, estado in c["etapas"].items():
                    self.assertEqual(res["etapas"][etapa]["estado"], estado, (etapa, res["etapas"][etapa]))
                self.assertIn("## Captura", md)
                self.assertRegex(L.nome_do_arquivo(res), r"^[a-z0-9_-]+$")

    def test_04_catalogo_le_so_o_readme_e_tres_pedidos_a_api(self):
        with Rede(CASOS[0]["gravado"]) as r:
            res = L.ler(CASOS[0]["url"])
        api = [u for u, _ in r.pedidos if u.startswith("https://api.github.com/")]
        raw = [u for u, _ in r.pedidos if u.startswith("https://raw.githubusercontent.com/")]
        self.assertEqual(len(api), 3)
        self.assertEqual([u.rsplit("/", 1)[1] for u in raw], ["README.md"])  # o resto não é lido
        md = L.para_markdown(res)
        self.assertNotIn("## Instruções da raiz", md)
        self.assertIn("13 documentos", md)
        self.assertIn("- Commit: 302ad270007e1bd986655d305decd33925909c27 (ramo main)", md)

    def test_05_sem_resposta_falha_com_motivo_e_nao_inventa_texto(self):
        with Rede({}):
            res = L.ler(MAN["exemplo"])
        self.assertFalse(res["ok"])
        self.assertEqual(res["texto"], "")
        self.assertIn("não existe ou é privado", res["etapas"]["texto"]["motivo"])
        caminhos = [(t["caminho"], t["resultado"]) for t in res["tentativas"]]
        self.assertEqual(caminhos, [("api-do-github", "falhou"), ("git", "pulou")])

    def test_06_limite_da_api_diz_como_subir(self):
        with Rede({"https://api.github.com/": 403}):
            res = L.ler(URL)
        self.assertFalse(res["ok"])
        self.assertIn("limite", res["etapas"]["texto"]["motivo"])
        self.assertIn("gh auth login", res["etapas"]["texto"]["motivo"])

    def test_07_readme_curto_traz_as_instrucoes_da_raiz(self):
        with Rede(repo({"README.md": "# Projeto\ncurto\n", "SKILL.md": "---\nname: x\n---\nregras da skill\n",
                        "AGENTS.md": "regras do agente\n", "docs/guia.md": "# Guia\n"})):
            res = L.ler(URL)
        md = L.para_markdown(res)
        self.assertEqual(res["etapas"]["instrucoes"]["estado"], "ok")
        self.assertIn("## Instruções da raiz (`SKILL.md`)", md)
        self.assertIn("regras do agente", md)
        self.assertNotIn("`SKILL.md` (", md)  # já lido: não volta no mapa
        self.assertIn("`docs/guia.md`", md)

    def test_08_sem_readme_fica_parcial_com_a_descricao(self):
        with Rede(repo({"app.py": "print(1)\n"})):
            res = L.ler(URL)
        self.assertTrue(res["ok"])
        self.assertEqual(res["etapas"]["texto"]["estado"], "parcial")
        self.assertIn("Faz uma coisa útil", L.para_markdown(res))
        with Rede(repo({"app.py": "print(1)\n"}, descricao="")):
            res = L.ler(URL)
        self.assertFalse(res["ok"])
        self.assertIn("nem descrição", res["etapas"]["texto"]["motivo"])

    def test_09_mapa_tira_copias_traducoes_testes_e_pastas_geradas(self):
        regra = "# Crítica\n" + "nota de 0 a 4 por heurística\n" * 40
        arquivos = {
            "README.md": "# Projeto\n" + "x" * 3000,
            "skill/reference/critique.md": regra,
            ".claude/skills/p/reference/critique.md": regra.replace("4", "5", 1),  # cópia gerada, 1 linha muda
            ".cursor/skills/p/reference/critique.md": regra,                     # cópia exata
            "plugin/skills/p/reference/critique.md": regra,                      # cópia exata fora de pasta oculta
            "skill/reference/outra.md": "# Outra\n",                             # mesmo nome de pasta, outro arquivo
            "docs/README.ja.md": "# 翻訳\n", "docs/zh-cn/guia.md": "# 指南\n",
            "tests/fixtures/caso.md": "# caso\n", "node_modules/pkg/README.md": "# pacote\n",
            "docs/guia.md": "# Guia\n",
        }
        with Rede(repo(arquivos)):
            res = L.ler(URL)
        m = res["github"]["mapa"]
        caminhos = [d["caminho"] for d in m["documentos"]]
        self.assertIn("skill/reference/critique.md", caminhos)  # o original, não a cópia em pasta oculta
        for fora in (".claude/skills/p/reference/critique.md", ".cursor/skills/p/reference/critique.md",
                     "plugin/skills/p/reference/critique.md", "docs/README.ja.md", "docs/zh-cn/guia.md",
                     "tests/fixtures/caso.md", "node_modules/pkg/README.md", "README.md"):
            self.assertNotIn(fora, caminhos, fora)
        self.assertIn("skill/reference/outra.md", caminhos)
        orig = next(d for d in m["documentos"] if d["caminho"] == "skill/reference/critique.md")
        self.assertEqual(orig["copias"], 3)
        self.assertEqual(m["fora"], {"traducoes": 2, "testes": 1, "geradas": 1, "copias": 3})
        md = L.para_markdown(res)
        self.assertIn("`skill/reference/critique.md` (", md)
        self.assertIn("mais 3 cópias", md)

    def test_10_sem_tamanho_so_as_copias_exatas_contam(self):
        itens = [{"caminho": "skill/ref/a.md", "tamanho": None, "blob": "1"},
                 {"caminho": ".claude/ref/a.md", "tamanho": None, "blob": "2"},
                 {"caminho": ".cursor/ref/a.md", "tamanho": None, "blob": "1"}]
        m = L.mapear(itens, set(), 300)
        self.assertEqual({d["caminho"] for d in m["documentos"]}, {"skill/ref/a.md", ".claude/ref/a.md"})
        self.assertIn("tamanho não informado", L._kb(None))

    def test_11_aprofundar_traz_so_os_escolhidos_e_diz_o_que_faltou(self):
        mapa = dict(CASOS[0]["gravado"])
        mapa["https://raw.githubusercontent.com/thaleslaray/mcp-creator/302ad270007e1bd986655d305decd33925909c27/references/revisao.md"] = "raw-revisao.md"
        with Rede(mapa) as r:
            res = L.ler_arquivos(MAN["exemplo"], ["references/revisao.md", "./README.md", "nao-existe.md", "../etc/passwd",
                                                  "/abs.md", "README.md"])
        self.assertTrue(res["ok"])
        self.assertEqual(res["etapas"]["arquivos"]["estado"], "parcial")
        g = res["github"]
        self.assertEqual(g["lidos"], ["references/revisao.md", "README.md"])  # repetido entra uma vez
        faltas = dict(g["faltas"])
        self.assertEqual(faltas["nao-existe.md"], "não está no repositório")
        self.assertIn("caminho inválido", faltas["../etc/passwd"])
        self.assertIn("caminho inválido", faltas["/abs.md"])
        self.assertFalse(any("passwd" in u for u, _ in r.pedidos))
        md = L.para_markdown(res)
        self.assertIn("## Arquivo: references/revisao.md", md)
        self.assertIn("## Ficou de fora", md)
        self.assertEqual(L.nome_do_arquivo(res), "repo-thaleslaray-mcp-creator-aprofundado")

    def test_12_aprofundar_respeita_os_tetos(self):
        grandes = {f"docs/{i}.md": "y" * 100 for i in range(5)}
        antes = N.carregar_manifesto
        def man(nome):
            m = antes(nome)
            m["regras"].update(aprofundar_max_arquivos=3, aprofundar_max_por_arquivo=80, aprofundar_max_caracteres=200)
            return m
        L.N.carregar_manifesto = man
        try:
            with Rede(repo(grandes)):
                res = L.ler_arquivos(URL, list(grandes))
        finally:
            L.N.carregar_manifesto = antes
        g = res["github"]
        self.assertEqual(len(g["lidos"]), 3)
        self.assertEqual(sum(len(t) for t in res["texto"].split("## Arquivo:")[1:]) > 0, True)
        self.assertTrue(all("cortado em" in c for c in g["cortados"]))
        self.assertTrue(any(m == "passou do teto do aprofundar" for _, m in g["faltas"]))

    def test_13_o_token_vai_so_para_a_api_e_nunca_aparece(self):
        L._TOKEN[:] = ["ghp_SEGREDO_DE_TESTE"]
        with Rede(CASOS[0]["gravado"]) as r:
            res = L.ler(CASOS[0]["url"])
        for u, h in r.pedidos:
            if u.startswith("https://api.github.com/"):
                self.assertEqual(h.get("Authorization"), "Bearer ghp_SEGREDO_DE_TESTE")
            else:
                self.assertNotIn("Authorization", h)
        self.assertNotIn("ghp_SEGREDO", json.dumps(res, ensure_ascii=False) + L.para_markdown(res))

    def test_14_repositorio_privado_com_login_le_pela_api_de_conteudo(self):
        L._TOKEN[:] = ["ghp_x"]
        mapa = {"https://api.github.com/repos/ana/projeto/contents/README.md": b"# Privado\nconteudo do privado\n"}
        mapa.update(repo({"README.md": "x"}))
        mapa[f"https://raw.githubusercontent.com/ana/projeto/{SHA}/README.md"] = 404  # o raw não abre privado
        with Rede(mapa):
            res = L.ler(URL)
        self.assertIn("conteudo do privado", L.para_markdown(res))


class TestReadmeAtalho(unittest.TestCase):
    def test_readme_que_e_so_um_atalho_leva_ao_texto(self):
        L._TOKEN[:] = [None]
        with Rede(repo({"README.md": "./py/README.md", "py/README.md": "# R2R\n" + "busca nos documentos. " * 200})):
            res = L.ler("https://github.com/ana/projeto")
        self.assertIn("busca nos documentos", res["texto"])
        self.assertEqual(res["github"]["readme_caminho"], "py/README.md")


class TestCapturaDeRepositorio(unittest.TestCase):
    """A captura usa o conector: o repositório vira catálogo (tipo repositorio) e nunca vai ao leitor web."""

    def setUp(self):
        L._TOKEN[:] = [None]
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "wiki"
        (self.root / "raw").mkdir(parents=True)
        self.salvo = (F.http_get, LW.via_firecrawl, LW.via_context_dev, LW.via_exa_keyless, F.host_problem)
        F.http_get = LW.via_firecrawl = LW.via_context_dev = LW.via_exa_keyless = self.sem_web
        F.host_problem = lambda url, resolve=True: None  # sem DNS nos testes

    def tearDown(self):
        (F.http_get, LW.via_firecrawl, LW.via_context_dev, LW.via_exa_keyless, F.host_problem) = self.salvo
        self.tmp.cleanup()

    def sem_web(self, *a, **kw):
        raise AssertionError("repositório do GitHub não pode ir ao leitor web")

    def test_20_catalogo_vira_fonte_do_tipo_repositorio(self):
        with Rede(repo({"README.md": "# Projeto\n" + "faz uma coisa útil. " * 200, "docs/guia.md": "# Guia\n"})):
            code, d = F.fetch_one(URL, self.root)
        self.assertEqual((code, d["method"]), (0, "conector-github"), d)
        corpo = Path(d["path"]).read_text(encoding="utf-8")
        self.assertIn("tipo: repositorio", corpo)
        self.assertIn("`docs/guia.md`", corpo)
        self.assertIn("## Captura", corpo)
        self.assertTrue((self.root / ".wiki" / "capturas.jsonl").exists())

    def test_21_falha_do_conector_recusa_com_o_motivo_e_nao_guarda_nada(self):
        with Rede({"https://api.github.com/": 403}):
            code, d = F.fetch_one(URL, self.root)
        self.assertEqual(code, 2)
        self.assertIn("não consegui ler o repositório", d["error"])
        self.assertIn("limite", d["error"])
        self.assertEqual(list((self.root / "raw").rglob("*.md")), [])

    def test_22_aprofundar_grava_a_parte_e_nao_repete(self):
        arquivos = {"README.md": "# Projeto\n" + "a" * 3000, "docs/guia.md": "# Guia\n" + "passo a passo. " * 50}
        with Rede(repo(arquivos)):
            code, d = F.fetch_aprofundar(URL, ["docs/guia.md"], self.root)
            self.assertEqual(code, 0, d)
            self.assertRegex(d["url"], r"^https://github\.com/ana/projeto#arquivos-[0-9a-f]{8}$")
            self.assertEqual(d["lidos"], ["docs/guia.md"])
            corpo = Path(d["path"]).read_text(encoding="utf-8")
            self.assertIn("## Arquivo: docs/guia.md", corpo)
            self.assertIn("tipo: repositorio", corpo)
            code, d2 = F.fetch_aprofundar(URL, ["docs/guia.md"], self.root)
            self.assertTrue(d2.get("ja_existia"), d2)
            code, d3 = F.fetch_one(URL, self.root)  # o catálogo é outra fonte
            self.assertFalse(d3.get("ja_existia"), d3)
        code, d = F.fetch_aprofundar("https://example.com/x", ["a.md"], self.root)
        self.assertEqual(code, 2)

    def test_23_lista_de_arquivos_por_virgula_ou_arquivo(self):
        self.assertEqual(F._lista_de_arquivos("a.md, docs/b.md"), ["a.md", " docs/b.md"])
        lista = Path(self.tmp.name) / "lista.txt"
        lista.write_text("# escolhidos\nSKILL.md\n\nreferences/a.md\n", encoding="utf-8")
        self.assertEqual(F._lista_de_arquivos(f"@{lista}"), ["SKILL.md", "references/a.md"])


if __name__ == "__main__":
    unittest.main()
