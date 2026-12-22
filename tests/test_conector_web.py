"""Conector web (o conector geral): crw primeiro, leitores de fora de reserva. Sem internet e sem rodar o crw."""
from __future__ import annotations

import json
import os
import subprocess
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
os.environ["LLM_WIKI_SEM_CRW"] = "1"
os.environ["LLM_WIKI_SEM_DEFUDDLE"] = "1"  # nem o defuddle instalado nesta máquina
os.environ["LLM_WIKI_NO_KEYLESS"] = "1"
import fetch_source as F  # noqa: E402
from conectores import nucleo as N  # noqa: E402
from conectores.web import ler as WEB  # noqa: E402
from conectores.web import leitores as LW  # noqa: E402  (os leitores do conector)

PASTA = S / "conectores" / "web"
MAN = N.carregar_manifesto("web")
CASOS = json.loads((PASTA / MAN["testes"]).read_text(encoding="utf-8"))["casos"]
URL = "https://blog.example.com/artigo"


def prosa(n: int, palavra: str = "palavra") -> str:
    """n palavras de texto corrido, em parágrafos, com cara de artigo."""
    return "# Artigo\n\n" + "\n\n".join(" ".join(f"{palavra}{i}" for i in range(k, min(k + 40, n))) + "."
                                         for k in range(0, n, 40)) + "\n"


def pagina(n: int) -> bytes:
    return ("<html><head><title>Artigo</title></head><body><p>"
            + " ".join(f"palavra{i}" for i in range(n)) + "</p></body></html>").encode()


def crw(texto: str, status: int = 200, avisos=(), renderizado: str = "http") -> dict:
    return {"texto": texto, "status": status, "avisos": list(avisos), "renderizado": renderizado, "titulo": "Artigo"}


def programa(pasta: Path, nome: str, fonte: str) -> Path:
    """Um programa de mentira (script em Python) que o sistema consegue rodar pelo nome.
    No Mac basta a primeira linha e a permissão; no Windows vai um `.cmd` que chama o Python."""
    if os.name == "nt":
        (pasta / f"{nome}.py").write_text(fonte, encoding="utf-8")
        cmd = pasta / f"{nome}.cmd"
        cmd.write_text(f'@"{sys.executable}" "%~dp0{nome}.py" %*\r\n', encoding="utf-8")
        return cmd
    prog = pasta / nome
    prog.write_text(fonte, encoding="utf-8")
    prog.chmod(0o755)
    return prog


class Leitores:
    """Troca os leitores da captura; anota quem foi chamado, na ordem. Nada vai à rede."""

    NOMES = ("via_crw", "via_crw_leituras", "via_exa_keyless", "via_context_dev", "via_firecrawl", "http_get", "host_problem",
             "via_scrapecreators", "via_defuddle", "defuddle_disponivel")
    SEM_DEFUDDLE = object()  # o programa não está instalado

    def __init__(self, crw=None, crw_inteira=None, exa=None, context=None, firecrawl=None, html=None, duas=None,
                 defuddle=SEM_DEFUDDLE):
        self.chamados = []
        self.defuddle = defuddle  # o que o defuddle devolve (None = instalado, mas não tirou texto)
        self.duas = duas  # o que o modo de duas leituras devolve; None = crw sem esse modo
        self.respostas = {"crw": crw, "crw-inteira": crw_inteira, "exa": exa, "context-dev": context,
                          "firecrawl": firecrawl}
        self.html = html

    @staticmethod
    def _dono(nome):
        """O módulo onde o nome mora: os leitores, em `conectores/web/leitores.py`; o resto, na captura."""
        return LW if hasattr(LW, nome) else F

    def _de(self, nome):
        def leitor(url, *a, **k):
            chave = "crw-inteira" if nome == "crw" and k.get("raw") else nome
            self.chamados.append(chave)
            return self.respostas[chave]
        return leitor

    def _http_get(self, url):
        if self.html is None:
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        return self.html, "text/html; charset=utf-8", url

    def __enter__(self):
        self.antes = {n: getattr(self._dono(n), n) for n in self.NOMES}
        self.which = N.shutil.which  # o crw aqui é de mentira: o teste não depende de ele estar instalado
        N.shutil.which = lambda prog, *a, **k: "/falso/crw" if prog == "crw" else self.which(prog, *a, **k)
        LW.via_crw, LW.via_exa_keyless = self._de("crw"), self._de("exa")
        LW.via_crw_leituras = lambda url, **k: (self.chamados.append("crw-duas"), self.duas)[1] if self.duas else None
        LW.via_context_dev, LW.via_firecrawl = self._de("context-dev"), self._de("firecrawl")
        F.http_get = self._http_get
        F.host_problem = lambda url, resolve=True: None
        F.via_scrapecreators = lambda url: None
        LW.defuddle_disponivel = lambda: self.defuddle is not self.SEM_DEFUDDLE
        LW.via_defuddle = lambda html, url, **k: (self.chamados.append("defuddle"), self.defuddle)[1]
        return self

    def __exit__(self, *a):
        for n, f in self.antes.items():
            setattr(self._dono(n), n, f)
        N.shutil.which = self.which


class TestManifesto(unittest.TestCase):
    def test_01_manifesto_segue_o_padrao(self):
        self.assertEqual(N.validar_manifesto("web"), [])

    def test_05_os_leitores_moram_na_pasta_do_conector_nao_na_captura(self):
        leitores = ("via_crw", "via_crw_leituras", "via_defuddle", "defuddle_disponivel", "via_exa_keyless",
                    "via_context_dev", "via_firecrawl", "_exa_call", "parse_mcp_text", "CRW_FORA")
        for nome in leitores:
            self.assertTrue(hasattr(LW, nome), nome)
            self.assertFalse(hasattr(F, nome), f"{nome} voltou para o fetch_source.py")
        self.assertEqual({p.name for p in (S / "conectores" / "web").glob("*.cjs")}, {"defuddle_extrair.cjs"})
        self.assertEqual(list(S.glob("*.cjs")), [])
        self.assertNotIn("fetch_source", (S / "conectores" / "web" / "leitores.py").read_text(encoding="utf-8").split('"""', 2)[2])
        self.assertIs(F.exa_cortado, LW.exa_cortado)  # a captura usa a régua do corte daqui

    def test_06_a_apresentacao_diz_o_que_esta_pronto_e_o_que_da_para_ligar(self):
        from conectores import doctor as D
        which, segredo = N.shutil.which, N.SEG.segredo
        try:
            N.shutil.which, N.SEG.segredo = (lambda prog: None), (lambda nome: None)  # instalação nova: nada
            a = D.apresentacao()
            texto = a["dizer_ao_dono"]
            self.assertIn("- Páginas comuns da web: texto por exa (grátis)", texto)
            self.assertIn("video por legenda-do-x", texto)
            nomes = [" e ".join(i["nomes"]) for i in a["da_para_ligar"]]
            pagos = {"SCRAPECREATORS_API_KEY", "X_CLIENT_ID", "GMAIL_CLIENT_ID e GMAIL_CLIENT_SECRET e YOUTUBE_OAUTH_TOKEN"}
            self.assertEqual(set(nomes[-len(pagos):]), pagos)  # grátis antes de pago
            self.assertEqual(set(nomes[:-len(pagos)]), {"gh", "yt-dlp", "tesseract", "yt-dlp e whisper", "yt-dlp e ffmpeg e swift", "uv", "crw", "defuddle"})
            self.assertNotIn("firecrawl", texto)  # caminho sem `ganho` escrito não entra na lista
            N.shutil.which = lambda prog: "/falso/" + prog  # tudo instalado: some da lista
            a = D.apresentacao()
            self.assertIn("- Páginas comuns da web: texto por crw", a["dizer_ao_dono"])
            self.assertEqual([i["tipo"] for i in a["da_para_ligar"]], ["chave", "chave", "chave", "chave"])
        finally:
            N.shutil.which, N.SEG.segredo = which, segredo

    def test_07_a_apresentacao_aparece_uma_vez_por_wiki_na_primeira_captura(self):
        from conectores import doctor as D
        antes = os.environ.pop("LLM_WIKI_SEM_APRESENTACAO", None)
        try:
            with tempfile.TemporaryDirectory() as td:
                saida = {}
                F._apresentar(Path(td), saida)
                self.assertTrue(saida["conectores"]["dizer_ao_dono"].startswith("Pronto neste computador"))
                self.assertTrue((Path(td) / ".wiki" / D.MARCA).is_file())
                self.assertFalse(N.em_uso(Path(td), "web") or N.em_uso(Path(td), "x"))  # a marca não liga rotina
                depois = {}
                F._apresentar(Path(td), depois)
                self.assertEqual(depois, {})
            with tempfile.TemporaryDirectory() as td:
                os.environ["LLM_WIKI_SEM_APRESENTACAO"] = "1"
                self.assertIsNone(D.primeira_vez(Path(td)))
                self.assertFalse((Path(td) / ".wiki").exists())
        finally:
            os.environ.pop("LLM_WIKI_SEM_APRESENTACAO", None)
            if antes is not None:
                os.environ["LLM_WIKI_SEM_APRESENTACAO"] = antes

    def test_08_ganho_e_campo_do_padrao_e_tem_tipo(self):
        self.assertEqual(N._erros_do_caminho("x", {"caminho": "a", "custo": "grátis", "ganho": "lê mais",
                                                   "ganho_com": {"prog": "limpa"}}), [])
        self.assertEqual(N._erros_do_caminho("x", {"caminho": "a", "custo": "grátis", "ganho": ["lê mais"]}),
                         ["x.ganho: tipo errado"])

    def test_02_e_o_conector_geral_e_nunca_passa_na_frente_de_um_proprio(self):
        self.assertEqual(N.geral(), "web")
        self.assertEqual(N.geral(MAN["exemplo"]), "web")
        self.assertIsNone(N.geral("ftp://example.com/a"))
        self.assertIsNone(N.escolher(MAN["exemplo"]))  # escolher() só devolve conector próprio
        self.assertEqual(N.escolher("https://x.com/ana/status/1"), "x")

    def test_04_o_defuddle_e_opcional_o_crw_roda_sem_ele(self):
        c = next(c for c in MAN["etapas"]["texto"] if c["caminho"] == "crw")
        self.assertEqual((c["exige_programas"], c["melhora_com_programas"]), (["crw"], ["defuddle"]))
        antes = N.shutil.which
        try:
            N.shutil.which = lambda nome: "/x/crw" if nome == "crw" else None
            self.assertIsNone(N.requisitos(c))  # falta o defuddle e o caminho continua pronto
            self.assertEqual(N.opcionais(c), {"defuddle": False})
            N.shutil.which = lambda nome: "/x/" + nome
            self.assertEqual(N.opcionais(c), {"defuddle": True})
        finally:
            N.shutil.which = antes
        self.assertEqual(N._erros_do_caminho("x", {"caminho": "a", "custo": "grátis", "melhora_com_programas": "defuddle"}),
                         ["x.melhora_com_programas: tipo errado"])
        self.assertTrue((S / "conectores" / "web" / "defuddle_extrair.cjs").is_file())

    def test_03_gratis_vem_antes_de_pago(self):
        custos = [c["custo"] for c in MAN["etapas"]["texto"] if c["caminho"] != "stdlib-html"]
        self.assertEqual(custos, sorted(custos, key=lambda c: c != "grátis"))
        self.assertEqual(MAN["etapas"]["texto"][0]["caminho"], "crw")
        for c in MAN["etapas"]["texto"]:
            self.assertIn(c["caminho"], WEB.LEITORES)
            self.assertIn(c["caminho"], F.WEB_READERS)


class ProgramaFalso:
    """O que o subprocess.Popen devolve; `saida` None = programa que não termina até pedirem."""
    stdin = stdout = None

    def __init__(self, saida, codigo):
        self.saida, self.codigo, self.pedidos = saida, codigo, []
        self.returncode = None

    def communicate(self, timeout=None):
        if self.saida is None:
            raise subprocess.TimeoutExpired("crw", timeout)
        self.returncode = self.codigo
        return self.saida, None

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode

    def terminate(self):
        self.pedidos.append("terminate")
        self.returncode = -15

    def kill(self):
        self.pedidos.append("kill")
        self.returncode = -9


class TestViaCrw(unittest.TestCase):
    """A função que roda o programa: aqui o programa é trocado pela resposta real gravada."""

    def setUp(self):
        self.antes = (subprocess.Popen, F.shutil.which, os.environ.pop("LLM_WIKI_SEM_CRW", None))
        self.gravado = (PASTA / "testes" / "crw-simonwillison.json").read_text(encoding="utf-8")
        self.pedidos = []
        F.shutil.which = lambda prog: "/falso/crw" if prog == "crw" else None

    def tearDown(self):
        subprocess.Popen, F.shutil.which = self.antes[0], self.antes[1]
        os.environ["LLM_WIKI_SEM_CRW"] = "1"

    def _programa(self, saida, codigo=0):
        def abrir(args, **k):
            self.pedidos.append(args)
            return ProgramaFalso(saida, codigo)
        subprocess.Popen = abrir

    def test_10_le_a_resposta_real_do_crw(self):
        self._programa(self.gravado)
        d = LW.via_crw("https://simonwillison.net/2024/Dec/19/one-shot-python-tools/")
        self.assertIn("inline script dependencies", d["texto"])
        self.assertEqual((d["status"], d["renderizado"], d["avisos"]), (200, "http", []))
        self.assertEqual(self.pedidos[0][:2] + self.pedidos[0][3:], ["/falso/crw", "scrape", "--format", "json"])
        LW.via_crw("https://a.example.com/", raw=True)
        self.assertEqual(self.pedidos[1][-1], "--raw")

    def test_11_aviso_e_status_do_site_chegam_inteiros(self):
        self._programa(json.dumps({"markdown": "Forbidden", "warning": "Target returned 403 Forbidden",
                                   "metadata": {"statusCode": 403, "renderedWith": "http"}}))
        d = LW.via_crw(URL)
        self.assertEqual((d["status"], d["avisos"]), (403, ["Target returned 403 Forbidden"]))
        self.assertTrue(LW._CRW_BLOQUEIO_RE.search(d["avisos"][0]))

    def test_12_sem_programa_desligado_ou_resposta_ruim_e_none(self):
        for saida, codigo in (("error: Blocked by anti-bot", 1), ("não é json", 0), ('{"sem": "markdown"}', 0)):
            self._programa(saida, codigo)
            self.assertIsNone(LW.via_crw(URL), saida)
        self._programa(self.gravado)
        os.environ["LLM_WIKI_SEM_CRW"] = "1"
        self.assertIsNone(LW.via_crw(URL))
        os.environ.pop("LLM_WIKI_SEM_CRW")
        F.shutil.which = lambda prog: None
        self.assertIsNone(LW.via_crw(URL))

    def test_13_demora_demais_vira_none(self):
        p = ProgramaFalso(None, 0)
        subprocess.Popen = lambda args, **k: p
        self.assertIsNone(LW.via_crw(URL, espera=1))
        self.assertEqual(p.pedidos, ["terminate"])  # pede para sair; não mata direto


FALSO_CRW = r'''#!/usr/bin/env python3
import json, os, sys
modo = os.environ.get("FALSO_CRW", "ok")
for linha in sys.stdin:
    d = json.loads(linha)
    if d.get("method") != "tools/call":
        continue
    a = d["params"]["arguments"]
    assert a["maxLength"] == 0
    if modo == "barrado":
        r = {"isError": True, "content": [{"type": "text", "text": "Blocked by anti-bot (cloudflare): challenge"}]}
    elif modo == "quebrado":
        r = {"isError": True, "content": [{"type": "text", "text": "internal error"}]}
    else:
        inteira = a.get("onlyMainContent") is False and "nav" in a.get("excludeTags", [])
        corpo = {"markdown": "pagina inteira sem menus" if inteira else "conteudo principal",
                 "metadata": {"statusCode": 200, "renderedWith": "http", "title": "T"}, "warning": "aviso um"}
        if "rawHtml" in a.get("formats", []):
            corpo["rawHtml"] = "<html><body>html cru</body></html>"
        r = {"content": [{"type": "text", "text": json.dumps(corpo)}]}
    if modo == "so-uma" and d["id"] == 3:
        continue
    print("log que nao e json"); print(json.dumps({"jsonrpc": "2.0", "id": d["id"], "result": r}), flush=True)
'''


class TestViaCrwLeituras(unittest.TestCase):
    """As duas leituras numa conversa só com o programa: aqui o programa é um script que fala o mesmo protocolo."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        prog = programa(Path(self.tmp.name), "crw", FALSO_CRW)
        self.antes = (F.shutil.which, os.environ.pop("LLM_WIKI_SEM_CRW", None))
        F.shutil.which = lambda nome: str(prog) if nome == "crw" else None

    def tearDown(self):
        F.shutil.which = self.antes[0]
        os.environ["LLM_WIKI_SEM_CRW"] = "1"
        os.environ.pop("FALSO_CRW", None)
        self.tmp.cleanup()

    def test_14_as_duas_leituras_voltam_cada_uma_com_o_seu_texto(self):
        d = LW.via_crw_leituras(URL, espera=20)
        self.assertEqual((d["principal"]["texto"], d["limpa"]["texto"]), ("conteudo principal", "pagina inteira sem menus"))
        self.assertEqual((d["principal"]["status"], d["principal"]["avisos"], d["principal"]["renderizado"]),
                         (200, ["aviso um"], "http"))

    def test_15_site_que_barra_volta_como_bloqueio_e_erro_qualquer_como_none(self):
        os.environ["FALSO_CRW"] = "barrado"
        self.assertIn("anti-bot", LW.via_crw_leituras(URL, espera=20)["bloqueio"])
        os.environ["FALSO_CRW"] = "quebrado"
        self.assertIsNone(LW.via_crw_leituras(URL, espera=20))

    def test_16_so_a_primeira_veio_no_tempo_a_segunda_fica_none(self):
        os.environ["FALSO_CRW"] = "so-uma"
        d = LW.via_crw_leituras(URL, espera=2)
        self.assertEqual((d["principal"]["texto"], d["limpa"]), ("conteudo principal", None))

    def test_17_desligado_ou_sem_programa_e_none(self):
        os.environ["LLM_WIKI_SEM_CRW"] = "1"
        self.assertIsNone(LW.via_crw_leituras(URL))
        os.environ.pop("LLM_WIKI_SEM_CRW")
        F.shutil.which = lambda nome: None
        self.assertIsNone(LW.via_crw_leituras(URL))

    def test_19_com_html_a_segunda_leitura_traz_o_html_cru_na_mesma_busca(self):
        self.assertEqual(LW.via_crw_leituras(URL, espera=20)["html"], "")  # sem pedir, não vem
        d = LW.via_crw_leituras(URL, espera=20, com_html=True)
        self.assertEqual(d["html"], "<html><body>html cru</body></html>")
        self.assertEqual((d["principal"]["texto"], d["limpa"]["texto"]), ("conteudo principal", "pagina inteira sem menus"))
        os.environ["FALSO_CRW"] = "so-uma"
        self.assertEqual(LW.via_crw_leituras(URL, espera=2, com_html=True)["html"], "")

    def test_18_bloco_de_dados_embutido_no_html_nao_conta_como_texto_da_pagina(self):
        dados = "<div>" + json.dumps({"docsConfig": {f"chave{i}": f"valor numero {i}" for i in range(3000)}}) + "</div>"
        html = ("<html><body><article>" + "".join(f"<p>palavra{i} do artigo</p>" for i in range(400))
                + "</article>" + dados + "</body></html>").encode()
        texto = "\n\n".join(f"palavra{i} do artigo" for i in range(400))
        self.assertTrue(F.conferir_tamanho(texto, html)["completa"])
        self.assertFalse(F.conferir_tamanho("\n\n".join(f"palavra{i} do artigo" for i in range(100)), html)["completa"])


FALSO_NODE = r'''#!/usr/bin/env python3
import json, os, sys
js, pasta, url = sys.argv[1:4]
assert js.endswith("defuddle_extrair.cjs") and os.path.isfile(os.path.join(pasta, "package.json")), sys.argv
html = sys.stdin.read()
modo = os.environ.get("FALSO_DEFUDDLE", "ok")
if modo == "quebrado":
    sys.stderr.write("Cannot find module linkedom"); sys.exit(1)
if modo == "lixo":
    print("isto nao e json"); sys.exit(0)
texto = "" if modo == "vazio" else "corpo extraido de " + url + " com " + str(len(html)) + " caracteres"
if modo == "com-titulo":
    texto = "# Ja tem titulo\n\n" + texto
print(json.dumps({"texto": texto, "titulo": "  Titulo da\npagina ", "autor": "Fulana", "publicado": "2026-12-01",
                  "site": "Blog", "regra": "reddit" if "reddit" in url else "", "palavras": 7}))
'''


class TestViaDefuddle(unittest.TestCase):
    """O extrator opcional: aqui o node é um script que responde como o `defuddle_extrair.cjs`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        raiz = Path(self.tmp.name)
        pacote = raiz / "lib" / "node_modules" / "defuddle"
        (pacote / "dist").mkdir(parents=True)
        (pacote / "package.json").write_text('{"name": "defuddle"}', encoding="utf-8")
        (pacote / "dist" / "node.js").write_text("", encoding="utf-8")
        (pacote / "dist" / "cli.js").write_text("", encoding="utf-8")
        (raiz / "bin").mkdir()
        self.prog = raiz / "bin" / "defuddle"
        self.prog.symlink_to(pacote / "dist" / "cli.js")  # como o npm instala no Mac
        self.node = programa(raiz / "bin", "node", FALSO_NODE)
        self.pacote = pacote
        self.antes = F.shutil.which
        os.environ.pop("LLM_WIKI_SEM_DEFUDDLE", None)
        F.shutil.which = lambda nome: {"defuddle": str(self.prog), "node": str(self.node)}.get(nome)

    def tearDown(self):
        F.shutil.which = self.antes
        os.environ["LLM_WIKI_SEM_DEFUDDLE"] = "1"
        os.environ.pop("FALSO_DEFUDDLE", None)
        self.tmp.cleanup()

    def test_50_extrai_do_html_recebido_com_o_endereco_e_a_ficha(self):
        self.assertTrue(LW.defuddle_disponivel())
        d = LW.via_defuddle("<html>oi</html>", "https://www.reddit.com/r/x/1", espera=20)
        self.assertEqual(d["texto"], "# Titulo da pagina\n\ncorpo extraido de https://www.reddit.com/r/x/1 com 15 caracteres\n")
        self.assertEqual((d["titulo"], d["autor"], d["data"], d["site"], d["regra"]),
                         ("Titulo da pagina", "Fulana", "2026-12-01", "Blog", "reddit"))
        os.environ["FALSO_DEFUDDLE"] = "com-titulo"  # texto que já abre com título não ganha outro
        self.assertTrue(LW.via_defuddle("<html>oi</html>", URL, espera=20)["texto"].startswith("# Ja tem titulo\n"))

    def test_51_quebrou_veio_lixo_ou_vazio_e_none(self):
        for modo in ("quebrado", "lixo", "vazio"):
            os.environ["FALSO_DEFUDDLE"] = modo
            self.assertIsNone(LW.via_defuddle("<html>oi</html>", URL, espera=20), modo)
        os.environ.pop("FALSO_DEFUDDLE")
        self.assertIsNone(LW.via_defuddle("   ", URL))  # sem HTML não há o que extrair

    def test_52_desligado_ou_sem_o_programa_ou_sem_o_node_e_none(self):
        os.environ["LLM_WIKI_SEM_DEFUDDLE"] = "1"
        self.assertFalse(LW.defuddle_disponivel())
        self.assertIsNone(LW.via_defuddle("<html>oi</html>", URL))
        os.environ.pop("LLM_WIKI_SEM_DEFUDDLE")
        for falta in ("defuddle", "node"):
            F.shutil.which = lambda nome, falta=falta: None if nome == falta else str(self.prog if nome == "defuddle" else self.node)
            self.assertFalse(LW.defuddle_disponivel(), falta)
            self.assertIsNone(LW.via_defuddle("<html>oi</html>", URL), falta)

    def test_53_no_windows_o_comando_fica_ao_lado_da_pasta_do_pacote(self):
        raiz = Path(self.tmp.name) / "Roaming" / "x" / "npm"
        (raiz / "node_modules" / "defuddle" / "dist").mkdir(parents=True)
        (raiz / "node_modules" / "defuddle" / "package.json").write_text("{}", encoding="utf-8")
        (raiz / "node_modules" / "defuddle" / "dist" / "node.js").write_text("", encoding="utf-8")
        cmd = raiz / "defuddle.cmd"
        cmd.write_text("@echo off", encoding="utf-8")
        F.shutil.which = lambda nome: {"defuddle": str(cmd), "node": str(self.node)}.get(nome)
        self.assertEqual(LW._defuddle()[1], str(raiz / "node_modules" / "defuddle"))
        (raiz / "node_modules" / "defuddle" / "dist" / "node.js").unlink()  # pacote de outra forma: não arrisca
        self.assertIsNone(LW._defuddle())


class TestLer(unittest.TestCase):
    def test_20_caso_gravado_passa(self):
        c = next(c for c in CASOS if c.get("gravado"))
        d = json.loads((PASTA / "testes" / c["gravado"]["crw"]).read_text(encoding="utf-8"))
        with Leitores(crw=crw(d["markdown"])) as L:
            res = WEB.ler(c["url"], html=False)
        self.assertTrue(res["ok"], res["etapas"])
        self.assertEqual((res["de_onde"], L.chamados), ("crw", ["crw"]))
        md = WEB.para_markdown(res)
        for trecho in c["contem"]:
            self.assertIn(trecho, md)
        self.assertIn("| texto | ok | crw |", md)

    def test_21_crw_bom_nao_chama_ninguem_mais(self):
        with Leitores(crw=crw(prosa(600)), exa=prosa(600), context=prosa(600), firecrawl=prosa(600), html=pagina(600)) as L:
            res = WEB.ler(URL)
        self.assertEqual((res["ok"], res["de_onde"], L.chamados), (True, "crw", ["crw"]))
        self.assertEqual(res["titulo"], "Artigo")
        self.assertEqual(res["etapas"]["texto"]["numeros"]["modo"], "conteúdo principal")

    def test_22_sem_crw_o_exa_gratis_vem_antes_dos_pagos(self):
        with Leitores(exa=prosa(600), context=prosa(600), firecrawl=prosa(600), html=pagina(600)) as L:
            res = WEB.ler(URL)
        self.assertEqual((res["de_onde"], L.chamados), ("exa (grátis)", ["crw", "exa"]))
        self.assertEqual([t["caminho"] for t in res["tentativas"]], ["crw", "exa (grátis)"])
        self.assertIn(res["tentativas"][0]["resultado"], ("pulou", "falhou"))  # pulou quando o programa não existe
        self.assertEqual(res["tentativas"][1]["resultado"], "ok")

    def test_23_pagos_so_entram_quando_os_gratis_falham(self):
        with Leitores(firecrawl=prosa(600), html=pagina(600)) as L:
            res = WEB.ler(URL)
        self.assertEqual((res["de_onde"], L.chamados), ("firecrawl", ["crw", "exa", "context-dev", "firecrawl"]))

    def test_24_pagina_que_nao_existe_para_ali_sem_gastar(self):
        for status in (404, 410):
            with Leitores(crw=crw("# Não encontrada\n\n" + prosa(600), status=status), exa=prosa(600), firecrawl=prosa(600)) as L:
                res = WEB.ler(URL, html=False)
            self.assertFalse(res["ok"])
            self.assertEqual(L.chamados, ["crw"])
            self.assertIn(f"não existe (o site respondeu {status})", res["etapas"]["texto"]["motivo"])
            self.assertTrue(res["web"]["nao_existe"])

    def test_25_site_que_barra_o_crw_passa_para_o_proximo(self):
        for resposta in (crw("Forbidden", status=403), crw(prosa(600), avisos=["Blocked by anti-bot protection"]),
                         crw(prosa(600), status=429)):
            with Leitores(crw=resposta, exa=prosa(600)) as L:
                res = WEB.ler(URL, html=False)
            self.assertEqual((res["de_onde"], L.chamados), ("exa (grátis)", ["crw", "exa"]))
            self.assertEqual(res["tentativas"][0]["resultado"], "falhou")

    def test_26_leitura_que_nao_e_leitura_e_recusada_e_passa_adiante(self):
        login = "# Entrar\n\nFazer login para continuar. Criar conta. Continuar com Google.\n" + "x" * 150
        erro = "# 404\n\nPage not found. The page you are looking for does not exist.\n" + "[Voltar](/) " * 20
        with Leitores(crw=crw(login), exa=erro, firecrawl=prosa(600)) as L:
            res = WEB.ler(URL, html=False)
        self.assertEqual((res["de_onde"], L.chamados), ("firecrawl", ["crw", "exa", "context-dev", "firecrawl"]))
        self.assertIn("login", res["tentativas"][0]["motivo"])
        self.assertIn("erro", res["tentativas"][1]["motivo"])

    def test_27_tudo_recusado_guarda_a_primeira_recusa_para_a_captura_decidir(self):
        login = "# Entrar\n\nFazer login para continuar. Criar conta. Continuar com Google.\n" + "x" * 150
        with Leitores(crw=crw(login)):
            res = WEB.ler(URL, html=False)
            texto, metodo, _ = F.via_leitor_web(URL, False)
        self.assertFalse(res["ok"])
        self.assertEqual(res["texto"], "")
        self.assertEqual(res["web"]["recusada"]["caminho"], "crw")
        self.assertEqual((texto, metodo), (login, "crw"))

    def test_28_corte_que_levou_o_corpo_pede_a_pagina_inteira(self):
        so_links = "# Discussão\n\n" + "\n".join(f"[usuario{i}](https://e.com/u{i}) | [responder](https://e.com/r{i})"
                                                 for i in range(120)) + "\n\numa frase curta de texto corrido aqui.\n"
        with Leitores(crw=crw(so_links), crw_inteira=crw(prosa(900)), exa=prosa(900), html=pagina(1000)) as L:
            res = WEB.ler(URL)
        self.assertEqual(L.chamados, ["crw", "crw-inteira"])
        self.assertEqual((res["etapas"]["texto"]["estado"], res["etapas"]["texto"]["numeros"]["modo"]),
                         ("ok", "página inteira"))
        self.assertIn("palavra899", res["texto"])

    def test_29_html_com_menu_demais_fica_o_corte_dito_como_parcial_sem_chamar_os_pagos(self):
        with Leitores(crw=crw(prosa(300)), crw_inteira=crw(prosa(330)), exa=prosa(5000), firecrawl=prosa(5000),
                      html=pagina(5000)) as L:
            res = WEB.ler(URL)
        self.assertEqual(L.chamados, ["crw", "crw-inteira"])  # a inteira não trouxe o dobro: fica o corte
        e = res["etapas"]["texto"]
        self.assertEqual((res["ok"], res["de_onde"], e["estado"], e["numeros"]["modo"]), (True, "crw", "parcial", "conteúdo principal"))
        self.assertIn("% do texto da página", e["motivo"])

    def test_34_duas_leituras_fica_a_inteira_sem_menus_quando_o_corte_levou_o_corpo(self):
        duas = {"principal": crw(prosa(300)), "limpa": crw(prosa(900))}  # respostas, notas, comentários
        with Leitores(duas=duas, exa=prosa(900), html=pagina(1000)) as L:
            res = WEB.ler(URL)
        e = res["etapas"]["texto"]
        self.assertEqual(L.chamados, ["crw-duas"])
        self.assertEqual((e["estado"], e["numeros"]["modo"]), ("ok", "página inteira, sem os menus"))
        self.assertIn("palavra899", res["texto"])

    def test_35_duas_leituras_parecidas_fica_o_corte_e_o_html_inchado_nao_vira_alarme(self):
        duas = {"principal": crw(prosa(300)), "limpa": crw(prosa(330))}
        with Leitores(duas=duas, exa=prosa(5000), html=pagina(5000)) as L:
            res = WEB.ler(URL)
        e = res["etapas"]["texto"]
        self.assertEqual(L.chamados, ["crw-duas"])
        self.assertEqual((e["estado"], e["numeros"]["modo"]), ("ok", "conteúdo principal"))
        self.assertNotIn("palavra320", res["texto"])

    def test_36_duas_leituras_site_que_barra_passa_para_o_proximo(self):
        with Leitores(duas={"bloqueio": "Blocked by anti-bot (datadome): DataDome captcha"}, exa=prosa(400)) as L:
            res = WEB.ler(URL)
        self.assertEqual((L.chamados, res["de_onde"]), (["crw-duas", "exa"], "exa (grátis)"))
        self.assertIn("barrou", res["tentativas"][0]["motivo"])

    def test_37_duas_leituras_pagina_que_nao_existe_para_ali(self):
        duas = {"principal": crw(prosa(300), status=404), "limpa": crw(prosa(300), status=404)}
        with Leitores(duas=duas, exa=prosa(400), firecrawl=prosa(400)) as L:
            res = WEB.ler(URL)
        self.assertEqual((L.chamados, res["ok"], res["web"].get("nao_existe")), (["crw-duas"], False, True))

    def test_38_so_a_primeira_leitura_veio_vale_a_regra_do_html(self):
        with Leitores(duas={"principal": crw(prosa(300)), "limpa": None}, html=pagina(5000)) as L:
            res = WEB.ler(URL)
        self.assertEqual(res["etapas"]["texto"]["estado"], "parcial")

    def test_54_defuddle_instalado_e_com_quase_todo_o_texto_fica_a_leitura_dele(self):
        limpo = {"texto": prosa(580, "termo"), "titulo": "Título certo", "autor": "Fulana", "data": "2026-12-01",
                 "site": "Blog", "regra": "reddit"}
        duas = {"principal": crw(prosa(600)), "limpa": crw(prosa(620)), "html": "<html>cru</html>"}
        with Leitores(duas=duas, defuddle=limpo, exa=prosa(600), html=pagina(600)) as L:
            res = WEB.ler(URL)
        e = res["etapas"]["texto"]
        self.assertEqual(L.chamados, ["crw-duas", "defuddle"])
        self.assertEqual((res["ok"], res["de_onde"], e["estado"]), (True, "crw", "ok"))  # quem buscou foi o crw
        self.assertIn("termo579", res["texto"])
        self.assertEqual((e["numeros"]["extrator"], e["numeros"]["modo"]),
                         ("defuddle, regra do site: reddit", "extraído do HTML pelo defuddle"))
        self.assertNotIn("_ficha", e["numeros"])
        self.assertEqual((res["titulo"], res["autor"], res["data"]), ("Artigo", "Fulana", "2026-12-01"))  # o título do HTML fica
        self.assertIn("extrator: defuddle", WEB.para_markdown(res))

    def test_55_defuddle_que_perdeu_texto_nao_substitui_a_leitura_do_crw(self):
        so_o_comeco = {"texto": prosa(200, "termo"), "titulo": "", "autor": "", "data": "", "site": "", "regra": ""}
        duas = {"principal": crw(prosa(300)), "limpa": crw(prosa(900)), "html": "<html>cru</html>"}  # fórum: todas as respostas
        with Leitores(duas=duas, defuddle=so_o_comeco, html=pagina(1000)) as L:
            res = WEB.ler(URL)
        e = res["etapas"]["texto"]
        self.assertEqual(L.chamados, ["crw-duas", "defuddle"])
        self.assertIn("palavra899", res["texto"])
        self.assertEqual((e["numeros"]["modo"], e["numeros"]["extrator"]),
                         ("página inteira, sem os menus", "crw (o defuddle trouxe menos texto)"))

    def test_56_defuddle_sem_texto_ou_com_leitura_ruim_fica_o_crw(self):
        duas = {"principal": crw(prosa(600)), "limpa": crw(prosa(620)), "html": "<html>cru</html>"}
        with Leitores(duas=duas, defuddle=None, html=pagina(600)):
            res = WEB.ler(URL)
        self.assertIn("palavra599", res["texto"])
        self.assertEqual(res["etapas"]["texto"]["numeros"]["extrator"], "crw (o defuddle não devolveu texto)")
        julgar = WEB.julgar  # a leitura do defuddle é julgada como qualquer outra: reprovada, fica o crw
        WEB.julgar = lambda texto, html, minimo=200: ("recusada", "login") if "termo" in texto else julgar(texto, html, minimo)
        try:
            with Leitores(duas=duas, defuddle={"texto": prosa(600, "termo"), "titulo": "", "autor": "", "data": "",
                                               "site": "", "regra": ""}, html=pagina(600)):
                res = WEB.ler(URL)
        finally:
            WEB.julgar = julgar
        self.assertIn("palavra599", res["texto"])
        self.assertEqual(res["etapas"]["texto"]["numeros"]["extrator"], "crw (a leitura do defuddle não passou)")

    def test_57_sem_o_defuddle_ou_sem_o_html_nada_muda(self):
        duas = {"principal": crw(prosa(600)), "limpa": crw(prosa(620)), "html": "<html>cru</html>"}
        with Leitores(duas=duas, html=pagina(600)) as L:  # defuddle não instalado
            res = WEB.ler(URL)
        self.assertEqual(L.chamados, ["crw-duas"])
        self.assertNotIn("extrator", res["etapas"]["texto"]["numeros"])
        duas["html"] = ""  # crw antigo, que não devolve o HTML cru
        limpo = {"texto": prosa(600, "termo"), "titulo": "", "autor": "", "data": "", "site": "", "regra": ""}
        with Leitores(duas=duas, defuddle=limpo, html=pagina(600)) as L:
            res = WEB.ler(URL)
        self.assertEqual(L.chamados, ["crw-duas"])
        self.assertIn("palavra599", res["texto"])

    def test_58_o_crw_so_pede_o_html_cru_quando_o_defuddle_esta_instalado(self):
        pedidos = []
        duas = {"principal": crw(prosa(600)), "limpa": crw(prosa(620)), "html": ""}
        for defuddle in (Leitores.SEM_DEFUDDLE, None):
            with Leitores(duas=duas, defuddle=defuddle, html=pagina(600)):
                LW.via_crw_leituras = lambda url, **k: (pedidos.append(k.get("com_html")), duas)[1]
                WEB.ler(URL)
        self.assertEqual(pedidos, [False, True])

    def test_39_leitura_que_termina_no_meio_da_frase_fica_dita_como_parcial(self):
        chamada = ("# Matéria atrás de assinatura\n\nPor Fulano de Tal\n\n" + prosa(60).replace("\n\n", " ")
                   + " e assim a empresa virou o assunto de todo o setor de tecnologia naquele ano.\n\nAgora a comp\n")
        with Leitores(exa=chamada, firecrawl=prosa(900)) as L:
            res = WEB.ler(URL)
        e = res["etapas"]["texto"]
        self.assertEqual((res["ok"], res["de_onde"], e["estado"]), (True, "exa (grátis)", "parcial"))
        self.assertIn("termina no meio de uma frase", e["motivo"])
        self.assertIn("Agora a comp", e["motivo"])
        self.assertEqual(L.chamados, ["crw", "exa"])  # é uma leitura: não vai aos pagos

    def test_39b_fim_comum_de_pagina_nao_e_corte(self):
        corpo = prosa(80).replace("\n\n", " ") + " e assim termina o parágrafo de um artigo comum, com ponto final."
        longo = prosa(600) + "\n\n" + corpo
        self.assertIsNone(F.termina_no_meio(longo + "\n\nArtigos relacionados\n"))  # página inteira: é rodapé
        for fim in ("Obrigado por ler até aqui.", "© 2026 Fulano de Tal", "## Comentários",
                    "- item de lista sem ponto", "[Próximo artigo](https://e.com/proximo)", "| a | b |"):
            self.assertIsNone(F.termina_no_meio(corpo + "\n\n" + fim + "\n"), fim)
        self.assertEqual(F.termina_no_meio(corpo + "\n\nAgora a comp\n"), "Agora a comp")
        self.assertIsNone(F.termina_no_meio("Agora a comp"))  # sem o parágrafo anterior não dá para dizer

    def test_30_endereco_interno_e_recusado_antes_de_qualquer_leitor(self):
        with Leitores(crw=crw(prosa(600))) as L:
            F.host_problem = L.antes["host_problem"]
            for url in ("http://127.0.0.1:8799/", "http://169.254.169.254/latest/meta-data/", "http://localhost/admin"):
                res = WEB.ler(url, html=False)
                self.assertFalse(res["ok"], url)
                self.assertIn("URL recusada", res["etapas"]["texto"]["motivo"])
        self.assertEqual(L.chamados, [])

    def test_31_conversor_proprio_so_quando_nenhum_leitor_devolveu_texto(self):
        html = ("<html><head><title>T</title></head><body><p>" + " ".join(f"termo{i}" for i in range(400))
                + "</p></body></html>").encode()
        with Leitores(html=html):
            res = WEB.ler(URL)
        self.assertEqual((res["ok"], res["de_onde"]), (True, "stdlib-html"))
        login = "# Entrar\n\nFazer login para continuar. Criar conta. Continuar com Google.\n" + "x" * 150
        with Leitores(crw=crw(login), html=html):
            res = WEB.ler(URL)
        self.assertFalse(res["ok"])  # um leitor respondeu (com login): o HTML cru não é tentado, como antes
        self.assertEqual(res["tentativas"][-1], {"etapa": "texto", "caminho": "stdlib-html", "resultado": "pulou",
                                                 "motivo": "um leitor já tinha devolvido texto"})

    def test_32_leitor_que_quebra_nao_derruba_os_outros(self):
        with Leitores(exa=prosa(600)) as L:
            LW.via_crw = lambda url, **k: (_ for _ in ()).throw(RuntimeError("quebrou"))
            res = WEB.ler(URL, html=False)
        self.assertEqual(res["de_onde"], "exa (grátis)")
        self.assertIn("RuntimeError: quebrou", res["tentativas"][0]["motivo"])

    def test_33_toda_tentativa_e_de_um_caminho_do_manifesto(self):
        conhecidos = {c["caminho"] for c in MAN["etapas"]["texto"]}
        with Leitores(firecrawl=prosa(600), html=pagina(600)):
            res = WEB.ler(URL)
        self.assertTrue({t["caminho"] for t in res["tentativas"]} <= conhecidos)


class TestNaCaptura(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "raw" / "articles").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_40_pagina_comum_vai_pelo_crw_e_fica_no_placar(self):
        with Leitores(crw=crw(prosa(600)), firecrawl=prosa(600), html=pagina(600)) as L:
            code, out = F.fetch_one(URL, self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual((out["method"], L.chamados), ("crw", ["crw"]))
        texto = Path(out["path"]).read_text(encoding="utf-8")
        self.assertIn("palavra599", texto)
        self.assertIn("completa: sim", texto)
        linha = json.loads((self.root / ".wiki" / "capturas.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual((linha["conector"], linha["de_onde"]), ("web", "crw"))
        self.assertEqual(N.acertos(self.root)["web/texto/crw"], {"ok": 1, "total": 1})

    def test_41_site_que_recusa_o_pedido_direto_ainda_e_lido_pelo_crw(self):
        with Leitores(crw=crw(prosa(600), renderizado="chrome")) as L:  # html=None: o http_get devolve 403
            code, out = F.fetch_one(URL, self.root)
        self.assertEqual((code, out["method"], L.chamados), (0, "crw", ["crw"]))

    def test_42_pagina_que_nao_existe_nao_e_guardada_nem_vai_aos_pagos(self):
        with Leitores(crw=crw("# 404\n\n" + prosa(600), status=404), firecrawl=prosa(600)) as L:
            code, out = F.fetch_one(URL, self.root)
        self.assertEqual((code, L.chamados), (3, ["crw"]))
        self.assertIn("não existe", out["error"])
        self.assertEqual(list((self.root / "raw").rglob("*.md")), [])
        self.assertEqual(N.acertos(self.root)["web/texto/crw"], {"ok": 0, "total": 1})  # a falha entra no placar

    def test_43_leitura_parcial_fica_marcada_no_cabecalho(self):
        with Leitores(crw=crw(prosa(300)), crw_inteira=crw(prosa(330)), html=pagina(5000)):
            code, out = F.fetch_one(URL, self.root)
        self.assertEqual(code, 0, out)
        self.assertIn("completa: nao", Path(out["path"]).read_text(encoding="utf-8"))

    def test_44_tudo_recusado_a_captura_diz_o_motivo_e_o_leitor(self):
        login = "# Entrar\n\nFazer login para continuar. Criar conta. Continuar com Google.\n" + "x" * 150
        with Leitores(crw=crw(login), html=pagina(600)):
            code, out = F.fetch_one(URL, self.root)
        self.assertEqual((code, out["method"]), (3, "crw"))
        self.assertIn("login", out["error"])

    def test_45_sem_leitor_nenhum_o_conversor_proprio_ainda_guarda(self):
        with Leitores(html=pagina(600)):
            code, out = F.fetch_one(URL, self.root)
        self.assertEqual((code, out["method"]), (0, "stdlib-html"))


if __name__ == "__main__":
    unittest.main()
