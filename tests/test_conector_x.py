"""Conector do X e o molde dos conectores. Sem internet: respostas gravadas em conectores/x/testes/."""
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
os.environ["LLM_WIKI_SEM_CRW"] = "1"  # os testes não rodam o crw de verdade (ele iria à rede)
os.environ["WIKI_SEGREDOS_DIR"] = tempfile.mkdtemp()
import fetch_source as F  # noqa: E402
from conectores import comum as CM  # noqa: E402
from conectores import nucleo as N  # noqa: E402
from conectores.x import ler as X  # noqa: E402

GRAVADOS = S / "conectores" / "x" / "testes"
CASOS = json.loads((GRAVADOS / "casos.json").read_text(encoding="utf-8"))["casos"]


class Rede:
    """Troca N.abrir por respostas gravadas; anota cada URL pedida; URL não gravada é erro (nunca vai à rede)."""

    def __init__(self, caso: dict | None = None, extra: dict | None = None):
        self.mapa, self.pedidos = {}, []
        if caso:
            g, pid = caso["gravado"], X.post_id(caso["url"])
            self.mapa[f"{X.FX}/status/{pid}"] = (GRAVADOS / g["status"]).read_bytes()
            if "conversa" in g:
                self.mapa[f"{X.FX}/conversation/{pid}"] = (GRAVADOS / g["conversa"]).read_bytes()
            if "legenda" in g:
                self.mapa["subtitles/"] = (GRAVADOS / g["legenda"]).read_bytes()
        self.mapa.update(extra or {})

    def abrir(self, url, headers=None, timeout=40, dados=None, metodo=None):
        self.pedidos.append(url)
        for chave, corpo in self.mapa.items():
            if url.startswith(chave) or (chave == "subtitles/" and "/subtitles/" in url):
                if isinstance(corpo, Exception):
                    raise corpo
                return corpo
        raise urllib.error.HTTPError(url, 404, f"não gravado: {url}", {}, None)

    def __enter__(self):
        self.antes = N.abrir
        N.abrir = self.abrir
        return self

    def __exit__(self, *a):
        N.abrir = self.antes


def caso(nome):
    return next(c for c in CASOS if c["nome"] == nome)


class TestMolde(unittest.TestCase):
    def test_01_escolhe_o_conector_pelo_link(self):
        for url, nome in {"https://x.com/ana/status/1": "x", "https://twitter.com/ana/status/22?s=20": "x",
                          "https://mobile.x.com/ana/status/3": "x", "https://x.com/ana": None,
                          "https://x.com/i/article/123": None, "https://example.com/status/1": None}.items():
            self.assertEqual(N.escolher(url), nome, url)

    def test_02_manifesto_tem_o_minimo(self):
        m = N.carregar_manifesto("x")
        for chave in ("nome", "aceita", "exemplo", "etapas", "regras", "testes"):
            self.assertIn(chave, m)
        self.assertEqual(N.escolher(m["exemplo"]), "x")
        for etapa, caminhos in m["etapas"].items():
            self.assertTrue(caminhos, etapa)

    def test_03_requisitos_dizem_o_que_falta(self):
        self.assertIn("falta a chave", N.requisitos({"exige_chaves": ["CHAVE_QUE_NAO_EXISTE_123"]}))
        self.assertIn("falta o programa", N.requisitos({"exige_programas": ["programa-que-nao-existe-123"]}))
        self.assertIsNone(N.requisitos({}))

    def test_04_acao_em_nome_do_dono_comeca_desligada(self):
        with tempfile.TemporaryDirectory() as td:
            antes = N.CONFIG
            N.CONFIG = Path(td) / "conectores.json"
            try:
                self.assertFalse(N.ligado("x", "isca.ler_dm"))
                self.assertIn("desligada", N.requisitos({"exige_opcao": ["x:isca.ler_dm"]}))
                N.CONFIG.write_text(json.dumps({"x": {"isca": {"ler_dm": True}}}), encoding="utf-8")
                self.assertTrue(N.ligado("x", "isca.ler_dm"))
                self.assertIsNone(N.requisitos({"exige_opcao": ["x:isca.ler_dm"]}))
            finally:
                N.CONFIG = antes

    def test_05_registro_e_placar_por_caminho(self):
        with tempfile.TemporaryDirectory() as td:
            res = N.novo_resultado("x", "https://x.com/a/status/1")
            N.tentativa(res, "texto", "fxtwitter", "ok")
            N.tentativa(res, "video", "legenda-do-x", "falhou", "sem fala")
            N.registrar(Path(td), res)
            N.registrar(Path(td), res)
            placar = N.acertos(Path(td))
            self.assertEqual(placar["x/texto/fxtwitter"], {"ok": 2, "total": 2})
            self.assertEqual(placar["x/video/legenda-do-x"], {"ok": 0, "total": 2})
            linha = json.loads((Path(td) / ".wiki" / "capturas.jsonl").read_text(encoding="utf-8").splitlines()[0])
            self.assertNotIn("texto", linha)  # o registro não guarda o conteúdo

    def test_06_completo_aponta_as_etapas_que_faltaram(self):
        res = N.novo_resultado("x", "u")
        N.etapa(res, "texto", "ok")
        N.etapa(res, "comentarios", "parcial", motivo="57 de 67 respostas")
        N.etapa(res, "imagens", "pulou")
        inteiro, motivo = N.completo(res)
        self.assertFalse(inteiro)
        self.assertEqual(motivo, "comentarios: parcial (57 de 67 respostas)")

    def test_07_manifestos_seguem_o_padrao(self):
        for nome in N.conectores() + ["_modelo"]:
            self.assertEqual(N.validar_manifesto(nome), [], nome)

    def test_08_validacao_aponta_cada_erro(self):
        with tempfile.TemporaryDirectory() as td:
            antes = N.AQUI
            N.AQUI = Path(td)
            try:
                (Path(td) / "ruim").mkdir()
                (Path(td) / "ruim" / "manifesto.json").write_text(json.dumps({
                    "nome": "outro", "aceita": ["^https://a\\.com/(", "^https://b\\.com/\\d+"],
                    "exemplo": "https://c.com/1", "etapas": {"texto": [], "video": [{"caminho": "v", "preco": 1}]},
                    "entrada": {"salvos": {"custo": "grátis"}}, "acoes_em_nome_do_dono": {"a.b": 1},
                    "testes": "testes/casos.json", "inventado": 1}), encoding="utf-8")
                erros = "\n".join(N.validar_manifesto("ruim"))
            finally:
                N.AQUI = antes
        for trecho in ("nome: é 'outro'", "falta o campo descricao", "aceita[0]: expressão inválida",
                       "exemplo: nenhum padrão de aceita", "etapas.texto: sem caminho",
                       "etapas.video[0]: falta custo", "etapas.video[0]: campo desconhecido preco",
                       "entrada.salvos: falta caminho", "acoes_em_nome_do_dono.a.b: a descrição",
                       "testes: não existe", "campo desconhecido inventado"):
            self.assertIn(trecho, erros)

    def test_09_pasta_modelo_fica_de_fora_e_funciona_copiada(self):
        self.assertNotIn("_modelo", N.conectores())
        self.assertIsNone(N.escolher(N.carregar_manifesto("_modelo")["exemplo"]))
        import importlib
        M = importlib.import_module("conectores._modelo.ler")
        pasta = S / "conectores" / "_modelo" / "testes"
        for c in json.loads((pasta / "casos.json").read_text(encoding="utf-8"))["casos"]:
            gravado = {url: (pasta / arq).read_bytes() for url, arq in c["gravado"].items()}
            with self.subTest(c["nome"]), Rede(extra=gravado):
                res = M.ler(c["url"])
                self.assertTrue(res["ok"], res)
                md = M.para_markdown(res)
                for trecho in c["contem"]:
                    self.assertIn(trecho, md)
                for etapa, estado in c["etapas"].items():
                    self.assertEqual(res["etapas"][etapa]["estado"], estado)
                self.assertRegex(M.nome_do_arquivo(res), r"^[a-z0-9_-]+$")


class TestLerX(unittest.TestCase):
    def test_10_casos_gravados_passam(self):
        for c in CASOS:
            with self.subTest(c["nome"]), Rede(c):
                res = X.ler(c["url"])
                self.assertTrue(res["ok"], res)
                md = X.para_markdown(res)
                for trecho in c["contem"]:
                    self.assertIn(trecho, md)
                for etapa, estado in c["etapas"].items():
                    self.assertEqual(res["etapas"][etapa]["estado"], estado, (etapa, res["etapas"][etapa]))

    def test_11_conversa_lida_ate_o_fim_vale_mesmo_abaixo_do_total_do_x(self):
        c = caso("post com vídeo e legenda do X")
        with Rede(c):
            res = X.ler(c["url"])
        e = res["etapas"]["comentarios"]
        total = json.loads((GRAVADOS / c["gravado"]["status"]).read_text(encoding="utf-8"))["status"]["replies"]
        self.assertEqual(e["numeros"]["total"], total)
        self.assertLess(e["numeros"]["lidas"], 0.9 * total)
        # o total do X conta respostas apagadas e ocultas; quem leu até o fim leu o que existe
        self.assertEqual(e["estado"], "ok")
        self.assertIn("lidas até o fim", e["numeros"]["nota"])
        md = X.para_markdown(res)
        self.assertIn("## Comentários", md)
        self.assertIn("| comentarios | ok | fxtwitter |", md)

    def test_12_artigo_vem_inteiro_e_so_o_resumo_e_parcial(self):
        c = caso("artigo longo do X")
        with Rede(c):
            res = X.ler(c["url"])
        self.assertGreater(res["etapas"]["artigo"]["numeros"]["palavras"], 2000)
        status = json.loads((GRAVADOS / c["gravado"]["status"]).read_text(encoding="utf-8"))
        status["status"]["article"]["content"]["blocks"] = status["status"]["article"]["content"]["blocks"][:1]
        with Rede(c, {f"{X.FX}/status/{X.post_id(c['url'])}": json.dumps(status).encode()}):
            res = X.ler(c["url"])
        self.assertEqual(res["etapas"]["artigo"]["estado"], "parcial")

    def test_13_sem_fxtwitter_devolve_falha_sem_inventar(self):
        with Rede(extra={X.FX: urllib.error.HTTPError(X.FX, 404, "x", {}, None)}):
            res = X.ler("https://x.com/ana/status/42")
        self.assertFalse(res["ok"])
        self.assertEqual(res["etapas"]["texto"]["estado"], "falhou")
        self.assertEqual(res["texto"], "")

    def test_14_video_sem_legenda_cai_para_a_reserva(self):
        c = caso("post com vídeo de demonstração")
        status = json.loads((GRAVADOS / c["gravado"]["status"]).read_text(encoding="utf-8"))
        for v in status["status"]["media"]["videos"]:
            v["captions"] = []
        antes = (X.fala_por_whisper, N.requisitos)
        X.fala_por_whisper = lambda url, i=1, arquivo=None: "[0:00] " + " ".join(["palavra"] * 40)
        N.requisitos = lambda cam: None
        try:
            with Rede(c, {f"{X.FX}/status/{X.post_id(c['url'])}": json.dumps(status).encode()}):
                res = X.ler(c["url"])
        finally:
            X.fala_por_whisper, N.requisitos = antes
        self.assertEqual(res["etapas"]["video"]["estado"], "ok")
        self.assertEqual(res["x"]["videos"][0]["de_onde"], "yt-dlp+whisper")
        caminhos = [t["caminho"] for t in res["tentativas"] if t["etapa"] == "video"]
        self.assertEqual(caminhos[:2], ["legenda-do-x", "yt-dlp+whisper"])

    def _video_pela_reserva(self, whisper, mexer=None):
        c = caso("post com vídeo de demonstração")
        status = json.loads((GRAVADOS / c["gravado"]["status"]).read_text(encoding="utf-8"))
        for v in status["status"]["media"]["videos"]:
            v["captions"] = []
        if mexer:
            mexer(status["status"])
        antes = (X.fala_por_whisper, X.fala_por_scrapecreators, N.requisitos)
        pagos = []
        X.fala_por_whisper = whisper
        X.fala_por_scrapecreators = lambda url: pagos.append(url) or None
        N.requisitos = lambda cam: None
        try:
            with Rede(c, {f"{X.FX}/status/{X.post_id(c['url'])}": json.dumps(status).encode()}):
                return X.ler(c["url"]), pagos
        finally:
            X.fala_por_whisper, X.fala_por_scrapecreators, N.requisitos = antes

    def test_16_video_ouvido_inteiro_sem_fala_nao_e_falha(self):
        res, pagos = self._video_pela_reserva(lambda url, i=1, arquivo=None: "")
        self.assertEqual(res["etapas"]["video"]["estado"], "ok")
        self.assertTrue(res["x"]["videos"][0]["sem_fala"])
        self.assertEqual(pagos, [])  # não gasta crédito com vídeo que não tem fala
        self.assertIn("Fala: não tem", X.para_markdown(res))

    def test_17_whisper_que_nao_rodou_continua_sendo_falha(self):
        res, pagos = self._video_pela_reserva(lambda url, i=1, arquivo=None: None)
        self.assertEqual(res["etapas"]["video"]["estado"], "falhou")
        self.assertEqual(len(pagos), 1)  # aí sim tenta a reserva paga

    def test_18_gif_nao_e_video_com_fala(self):
        def so_gif(s):
            for v in s["media"]["videos"]:
                v["type"] = "gif"
        chamado = []
        res, _ = self._video_pela_reserva(lambda url, i=1, arquivo=None: chamado.append(url) or "", so_gif)
        self.assertEqual(res["etapas"]["video"]["estado"], "pulou")
        self.assertEqual(chamado, [])

    def test_19_conversa_lida_ate_o_fim_e_completa(self):
        antes = X.conversa_fx
        c = caso("post com vídeo e legenda do X")
        resp = [{"id": str(i), "text": "oi", "replying_to": {"status": X.post_id(c["url"])}} for i in range(3)]
        status = json.loads((GRAVADOS / c["gravado"]["status"]).read_text(encoding="utf-8"))
        status["status"]["replies"] = 10
        try:
            for motivo, esperado in (("fim", "ok"), ("limite", "ok"), ("erro", "parcial")):
                X.conversa_fx = lambda pid, m=motivo: ([], resp, m)
                with Rede(c, {f"{X.FX}/status/{X.post_id(c['url'])}": json.dumps(status).encode()}):
                    res = X.ler(c["url"], video=False)
                self.assertEqual(res["etapas"]["comentarios"]["estado"], esperado, motivo)
        finally:
            X.conversa_fx = antes

    def test_15_legenda_vira_falas_com_tempo(self):
        texto = X.vtt_para_texto((GRAVADOS / "legenda-javilopen.vtt").read_text(encoding="utf-8"))
        self.assertTrue(texto.startswith("[0:01] What do you remember most about D-Day?"))
        self.assertNotIn("<X-word-ms", texto)


class TestFetchSourceComConector(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "raw" / "articles").mkdir(parents=True)
        os.environ["LLM_WIKI_NO_KEYLESS"] = "1"

    def tearDown(self):
        self.tmp.cleanup()

    def test_20_post_do_x_vai_pelo_conector_e_fica_registrado(self):
        c = caso("artigo longo do X")
        with Rede(c):
            code, out = F.fetch_one(c["url"], self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["method"], "conector-x")
        self.assertRegex(Path(out["path"]).name, r"^x-alex.*2133562302611734973\.md$")
        texto = Path(out["path"]).read_text(encoding="utf-8")
        self.assertIn("## Artigo: How to make", texto)
        self.assertIn("tipo: post", texto)
        self.assertIn("completa: nao", texto)  # os comentários vieram parciais
        registro = (self.root / ".wiki" / "capturas.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(json.loads(registro[-1])["conector"], "x")

    def test_21_sem_fxtwitter_cai_no_scrapecreators(self):
        antes = F.via_scrapecreators
        F.via_scrapecreators = lambda url: ("# Post\n\n" + "texto do scrapecreators " * 10, "x-ana-42", "articles")
        try:
            with Rede(extra={X.FX: urllib.error.HTTPError(X.FX, 404, "x", {}, None)}):
                code, out = F.fetch_one("https://x.com/ana/status/42", self.root, dry_run=True)
        finally:
            F.via_scrapecreators = antes
        self.assertEqual(code, 0, out)
        self.assertEqual(out["method"], "scrapecreators")


    def test_22_video_e_baixado_pelo_endereco_direto_antes_do_yt_dlp(self):
        antes = (N.abrir, X.subprocess.run, CM.modelo_whisper_cpp)
        chamados = []
        N.abrir = lambda url, *a, **k: b"0" * 20_000
        CM.modelo_whisper_cpp = lambda: None

        def roda(cmd, **k):
            chamados.append(cmd[0])
            if cmd[0] == "whisper":
                (Path(cmd[cmd.index("--output_dir") + 1]) / "v.vtt").write_text("WEBVTT\n\n00:00.000 --> 00:02.000\nola mundo\n", encoding="utf-8")
        X.subprocess.run = roda
        try:
            fala = X.fala_por_whisper("https://x.com/a/status/1", 1, "https://video.twimg.com/v.mp4")
            self.assertIn("ola mundo", fala)
            self.assertEqual(chamados, ["whisper"])  # o yt-dlp, que o X recusa com 403, nem foi chamado
            chamados.clear()
            N.abrir = lambda url, *a, **k: (_ for _ in ()).throw(OSError("fora do ar"))
            X.fala_por_whisper("https://x.com/a/status/1", 1, "https://video.twimg.com/v.mp4")
            self.assertEqual(chamados[0], "yt-dlp")  # sem o arquivo direto, cai no caminho antigo
        finally:
            N.abrir, X.subprocess.run, CM.modelo_whisper_cpp = antes

    def test_23_com_o_whisper_cpp_a_transcricao_vai_por_ele(self):
        import types
        antes = (X.subprocess.run, CM.modelo_whisper_cpp, X.shutil.which)
        chamados, self.sem_som, self.cpp_quebra = [], False, False

        def roda(cmd, **k):
            chamados.append(cmd[0])
            if cmd[0] == "ffmpeg":
                if self.sem_som:
                    return types.SimpleNamespace(returncode=1, stderr="Output file does not contain any stream")
                Path(cmd[-1]).write_bytes(b"wav")
                return types.SimpleNamespace(returncode=0, stderr="")
            if cmd[0] == "whisper-cli":
                if self.cpp_quebra:
                    raise OSError("quebrou")
                Path(cmd[cmd.index("-of") + 1] + ".vtt").write_text("WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nola\n", encoding="utf-8")
            if cmd[0] == "whisper":
                (Path(cmd[cmd.index("--output_dir") + 1]) / "v.vtt").write_text("WEBVTT\n\n00:00.000 --> 00:02.000\nreserva\n", encoding="utf-8")
        X.subprocess.run = roda
        CM.modelo_whisper_cpp = lambda: "/modelos/ggml-small.bin"
        X.shutil.which = lambda prog: "/bin/" + prog
        try:
            with tempfile.TemporaryDirectory() as td:
                video = Path(td) / "v.mp4"
                video.write_bytes(b"0")
                self.assertIn("ola", X._transcrever(video, Path(td)).read_text(encoding="utf-8"))
                self.assertEqual(chamados, ["ffmpeg", "whisper-cli"])
                self.sem_som = True
                self.assertIsNone(X._transcrever(video, Path(td)))  # vídeo sem trilha de som: ouvido, sem fala
                self.sem_som, self.cpp_quebra = False, True
                chamados.clear()
            with tempfile.TemporaryDirectory() as td:
                video = Path(td) / "v.mp4"
                video.write_bytes(b"0")
                self.assertIn("reserva", X._transcrever(video, Path(td)).read_text(encoding="utf-8"))
                self.assertEqual(chamados, ["ffmpeg", "whisper-cli", "whisper"])
        finally:
            X.subprocess.run, CM.modelo_whisper_cpp, X.shutil.which = antes


class TestIscaRedeEEmail(unittest.TestCase):
    """O que vem de fora (link de DM, formulário da página, e-mail) não manda o conector abrir o que quiser."""

    def rede(self, saltos: dict):
        """HTTP falso no lugar do soquete: {url: destino do 302 ou None para 200}. Devolve os pedidos feitos."""
        import email.message
        import io
        import urllib.request
        import urllib.response
        pedidos = []

        def responder(_, req):
            pedidos.append(req.full_url)
            destino = saltos.get(req.full_url)
            cab = email.message.Message()
            if destino:
                cab["Location"] = destino
            r = urllib.response.addinfourl(io.BytesIO(b"corpo"), cab, req.full_url, 302 if destino else 200)
            r.msg = "ok"
            return r

        antes = (urllib.request.HTTPHandler.http_open, urllib.request.HTTPSHandler.https_open)
        urllib.request.HTTPHandler.http_open = urllib.request.HTTPSHandler.https_open = responder
        self.addCleanup(lambda: (setattr(urllib.request.HTTPHandler, "http_open", antes[0]),
                                 setattr(urllib.request.HTTPSHandler, "https_open", antes[1])))
        return pedidos

    def test_100_nao_abre_endereco_interno_nem_arquivo_local(self):
        pedidos = self.rede({})
        for url in ("http://127.0.0.1:8080/x", "http://localhost/x", "http://192.168.0.1/", "file:///etc/hosts"):
            with self.assertRaises(urllib.error.URLError, msg=url):
                N.abrir(url)
        self.assertEqual(pedidos, [])

    def test_101_redirecionamento_para_dentro_e_recusado(self):
        pedidos = self.rede({"http://93.184.216.34/a": "http://127.0.0.1/admin"})
        with self.assertRaises(urllib.error.URLError):
            N.abrir("http://93.184.216.34/a")
        self.assertEqual(pedidos, ["http://93.184.216.34/a"])

    def test_102_formulario_e_link_curto_tambem_sao_conferidos(self):
        pedidos = self.rede({"https://bit.ly/x": "http://127.0.0.1/admin"})
        form = {"url": "http://127.0.0.1/assinar", "method": "post", "campos": {}, "email": "email"}
        self.assertFalse(IS.enviar_formulario(form, "ana@example.com"))
        self.assertEqual(IS.endereco_final("https://bit.ly/x"), "https://bit.ly/x")
        self.assertEqual(pedidos, ["https://bit.ly/x"])

    def _gmail_falso(self, remetente: str):
        """Um Gmail com um e-mail só, de `remetente`; a busca com from: não é o que protege neste falso."""
        import base64
        corpo = base64.urlsafe_b64encode(b"https://atacante.example.net/confirm?t=1").decode()

        def gmail(caminho, params=None):
            if caminho == "/messages":
                q = params["q"]
                return {"messages": [] if "from:" in q and remetente.split("@")[-1].strip(">") not in q
                        else [{"id": "1"}]}
            return {"internalDate": "0", "payload": {"mimeType": "text/plain", "body": {"data": corpo},
                                                     "headers": [{"name": "From", "value": remetente}]}}
        antes = IS._gmail
        IS._gmail = gmail
        self.addCleanup(setattr, IS, "_gmail", antes)

    def test_103_so_vale_email_do_dominio_da_pagina(self):
        import datetime as dt
        inicio = dt.datetime.now(dt.timezone.utc)
        for remetente, vale in (("Ana <ana@exemplo.com>", 1), ("ana@mail.exemplo.com", 1),
                                ('"exemplo.com" <x@atacante.example.net>', 0), ("x@falsoexemplo.com", 0)):
            self._gmail_falso(remetente)
            falso = IS._gmail  # aqui a busca devolve o e-mail de qualquer jeito: quem filtra é o código
            IS._gmail = lambda c, p=None, f=falso: {"messages": [{"id": "1"}]} if c == "/messages" else f(c, p)
            self.assertEqual(len(IS.emails_desde(inicio, "exemplo.com")), vale, remetente)

    def test_104_sem_email_do_dominio_nada_de_outro_remetente_e_clicado(self):
        self._gmail_falso("x@atacante.example.net")
        abertas = []
        antes = (CXA.pronta, N.abrir, N.segredo, IS.enviar_formulario, IS.time.sleep, IS.time.time)
        CXA.pronta = lambda: "sem caixa"
        N.abrir = lambda url, *a, **k: abertas.append(url) or b'<form method="post"><input type="email" name="email"></form>'
        N.segredo = lambda nome: "ana@example.com"
        IS.enviar_formulario = lambda form, end: True
        relogio = iter(range(0, 10_000, 5))
        IS.time.sleep, IS.time.time = (lambda s: None), (lambda: next(relogio))
        try:
            r = IS.cadastrar_e_buscar(Path("."), "https://exemplo.com/pagina", "https://x.com/a/status/1", espera=20)
        finally:
            CXA.pronta, N.abrir, N.segredo, IS.enviar_formulario, IS.time.sleep, IS.time.time = antes
        self.assertFalse(r["ok"])
        self.assertEqual(abertas, ["https://exemplo.com/pagina"])

    def test_105_dominio_de_dois_sufixos(self):
        self.assertEqual(IS.dominio_base("www.loja.com.br"), "loja.com.br")
        self.assertEqual(IS.dominio_base("news.exemplo.com"), "exemplo.com")


if __name__ == "__main__":
    unittest.main()


from conectores.x import entrada as EN  # noqa: E402
from conectores.x import isca as IS  # noqa: E402


class ApiFalsa:
    """Troca entrada.api por respostas montadas; anota cada chamada."""

    def __init__(self, respostas):
        self.respostas, self.chamadas = respostas, []

    def __call__(self, caminho, params=None, corpo=None):
        self.chamadas.append((caminho, params, corpo))
        r = self.respostas[caminho]
        return r.pop(0) if isinstance(r, list) else r

    def __enter__(self):
        self.antes = EN.api
        EN.api = self
        return self

    def __exit__(self, *a):
        EN.api = self.antes


def _tweet(i, autor="1", texto="oi"):
    return {"id": str(i), "author_id": autor, "text": texto, "created_at": "2026-12-18T10:00:00.000Z"}


class TestEntradaX(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_30_primeira_rodada_pagina_e_lembra_o_mais_novo(self):
        pag1 = {"data": [_tweet(9), _tweet(8)], "includes": {"users": [{"id": "1", "username": "ana"}]},
                "meta": {"next_token": "p2"}}
        pag2 = {"data": [_tweet(7)], "includes": {"users": [{"id": "1", "username": "ana"}]}, "meta": {}}
        with ApiFalsa({"/users/me": {"data": {"id": "42", "username": "dono"}},
                       "/users/42/bookmarks": [pag1, pag2]}) as api:
            r = EN.listar(self.root, "salvos")
        self.assertEqual([p["id"] for p in r["novos"]], ["9", "8", "7"])
        self.assertEqual(r["novos"][0]["url"], "https://x.com/ana/status/9")
        self.assertEqual(api.chamadas[2][1]["pagination_token"], "p2")
        self.assertEqual(r["custo_estimado_usd"], 0.003)
        estado = json.loads((self.root / ".wiki" / "x-entrada.json").read_text(encoding="utf-8"))
        self.assertEqual(estado["salvos"]["ultimo_id"], "9")

    def test_31_rodada_seguinte_para_no_ultimo_visto(self):
        (self.root / ".wiki").mkdir()
        (self.root / ".wiki" / "x-entrada.json").write_text(json.dumps({"curtidas": {"ultimo_id": "8"}}), encoding="utf-8")
        pag = {"data": [_tweet(10), _tweet(9), _tweet(8), _tweet(7)], "meta": {"next_token": "p2"}}
        with ApiFalsa({"/users/me": {"data": {"id": "42"}}, "/users/42/liked_tweets": [pag]}) as api:
            r = EN.listar(self.root, "curtidas")
        self.assertEqual([p["id"] for p in r["novos"]], ["10", "9"])
        self.assertEqual(len(api.chamadas), 2)  # não pediu a segunda página

    def test_32_nao_marcar_nao_mexe_no_estado(self):
        with ApiFalsa({"/users/me": {"data": {"id": "42"}}, "/users/42/bookmarks": [{"data": [_tweet(5)], "meta": {}}]}):
            EN.listar(self.root, "salvos", marcar=False)
        self.assertFalse((self.root / ".wiki" / "x-entrada.json").exists())


class TestIscaX(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config_antes = N.CONFIG
        N.CONFIG = self.root / "conectores.json"

    def tearDown(self):
        N.CONFIG = self.config_antes
        self.tmp.cleanup()

    def ligar(self, **opcoes):
        N.CONFIG.write_text(json.dumps({"x": {"isca": opcoes}}), encoding="utf-8")

    def test_40_reconhece_o_pedido(self):
        casos = {"Comment AGENT and I'll DM you the guide": "AGENT",
                 "Reply with \"PROMPTS\" to get the full list": "PROMPTS",
                 "Comenta EU-QUERO que eu te mando o material": "EU-QUERO",
                 "comente 'skills' aqui embaixo": "skills",
                 "Drop a 🔥 below": None, "Great thread, thanks for sharing": None,
                 "Comment below what you think": None}
        for texto, palavra in casos.items():
            r = IS.classificar(texto)
            self.assertEqual(r["palavra"] if r else None, palavra, texto)

    def test_44_palavra_solta_sem_promessa_nao_e_pedido(self):
        # casos reais dos salvos do dono: a rotina responderia "de", "in" e "into" em público
        falsos = ["Il détecte le type de page et génère le schema JSON-LD",
                  "Drop in your niche → and it surfaces the hooks",
                  "a structured CLAUDE.md you can drop into any project"]
        for texto in falsos:
            self.assertIsNone(IS.classificar(texto), texto)
        r = IS.classificar("Comment Goose and I'll DM you the skill.\n(must be following so I can send)")
        self.assertEqual(r["palavra"], "Goose")
        self.assertTrue(r["exige_seguir"])
        r = IS.classificar("Like + reply \"PROMPT\" for the library.")
        self.assertEqual((r["palavra"], r["exige_curtir"], r["exige_seguir"]), ("PROMPT", True, False))

    def _post(self, i, dias, texto="Comment GUIDE for the link", autor="ana"):
        import datetime as dt
        quando = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=dias)
        return {"id": str(i), "url": f"https://x.com/{autor}/status/{i}", "autor": autor,
                "data": quando.strftime("%Y-%m-%dT%H:%M:%S.000Z"), "texto": texto}

    def test_41_nunca_posta_no_x_e_diz_ao_dono_o_que_fazer(self):
        pede = "Like + comment \"NEWS\" and I'll DM it (must be following)"
        with ApiFalsa({}) as api:  # qualquer chamada à API aqui seria erro: nenhuma opção está ligada
            IS.rodada(self.root, [self._post(1, 1, pede)])
            IS.rodada(self.root, [self._post(1, 1, pede)])
        self.assertEqual(api.chamadas, [])
        estado = json.loads((self.root / ".wiki" / "x-isca.json").read_text(encoding="utf-8"))
        self.assertEqual(estado["1"]["estado"], "esperando_dm")
        self.assertEqual(estado["1"]["pede_ao_dono"], ['comentar "NEWS"', "seguir @ana", "curtir o post"])
        self.assertEqual([a["acao"] for a in estado["1"]["acoes"]], ["pediu ao dono"])  # uma vez só
        self.assertFalse(hasattr(IS, "responder"))
        for escopo in ("tweet.write", "follows.write", "like.write"):
            self.assertNotIn(escopo, EN.ESCOPOS)

    def test_42_le_a_dm_do_autor_e_guarda_o_material(self):
        self.ligar(ler_dm=True)
        conversa = [{"de_id": "5", "minha": False, "quando": "2001-01-01T00:00:00.000Z", "texto": "DM velha",
                     "links": ["https://exemplo.com/outra"]},
                    {"de_id": "9", "minha": True, "quando": "2099-01-01T00:00:00.000Z", "texto": "minha",
                     "links": ["https://exemplo.com/minha"]},
                    {"de_id": "5", "minha": False, "quando": "2099-01-01T00:00:00.000Z", "texto": "aqui está",
                     "links": ["https://exemplo.com/guia"]}]
        pedidas = []
        antes, antes_ch = IS.guardar_material, IS.CH.mensagens
        IS.guardar_material = lambda root, url, post: {"ok": True, "path": "raw/articles/guia.md", "method": "x", "url": url}
        IS.CH.mensagens = lambda pid: pedidas.append(pid) or conversa
        try:
            with ApiFalsa({"/users/by/username/ana": {"data": {"id": "5"}}}) as api:
                r = IS.rodada(self.root, [self._post(1, 1)])
        finally:
            IS.guardar_material, IS.CH.mensagens = antes, antes_ch
        self.assertEqual([c for c, _, _ in api.chamadas], ["/users/by/username/ana"])  # o id do autor, uma vez
        self.assertEqual(pedidas, ["5"])  # só a conversa com o autor do post, nunca /dm_events
        self.assertEqual(r["estados"]["1"], "material_guardado")
        estado = json.loads((self.root / ".wiki" / "x-isca.json").read_text(encoding="utf-8"))
        self.assertEqual([a["acao"] for a in estado["1"]["acoes"]], ["pediu ao dono", "leu a DM", "baixou"])
        # a DM anterior ao post e a mensagem do próprio dono não contam
        self.assertEqual(estado["1"]["dm"]["links"], ["https://exemplo.com/guia"])

    def test_47_sem_o_chat_destravado_a_rodada_avisa_e_segue(self):
        self.ligar(ler_dm=True)
        antes = IS.CH.pronto
        IS.CH.pronto = lambda: "o chat do X ainda não foi destravado"
        try:
            p = {**self._post(1, 1), "autor_id": "5"}
            with ApiFalsa({}) as api:  # com o id já no post, nem a API é chamada
                r = IS.rodada(self.root, [p])
        finally:
            IS.CH.pronto = antes
        self.assertEqual((r["estados"]["1"], api.chamadas), ("esperando_dm", []))
        estado = json.loads((self.root / ".wiki" / "x-isca.json").read_text(encoding="utf-8"))
        self.assertEqual(estado["1"]["acoes"][-1]["acao"], "não leu a DM")
        self.assertIn("destravado", estado["1"]["acoes"][-1]["motivo"])

    def test_45_post_antigo_e_ignorado_e_a_espera_pela_dm_tem_prazo(self):
        self.ligar(ler_dm=True)
        antes_ch, IS.CH.mensagens = IS.CH.mensagens, lambda pid: []
        self.addCleanup(setattr, IS.CH, "mensagens", antes_ch)
        with ApiFalsa({"/users/by/username/ana": {"data": {"id": "5"}}}) as api:
            r = IS.rodada(self.root, [self._post(1, 300), self._post(2, 1)])
            self.assertEqual((r["estados"]["1"], r["estados"]["2"]), ("antigo", "esperando_dm"))
            arq = self.root / ".wiki" / "x-isca.json"
            estado = json.loads(arq.read_text(encoding="utf-8"))
            estado["2"]["data"] = self._post(2, 9)["data"]  # passaram 9 dias sem DM
            arq.write_text(json.dumps(estado), encoding="utf-8")
            lidas = len(api.chamadas)
            r = IS.rodada(self.root, [])
        self.assertEqual(r["estados"]["2"], "sem_dm")
        self.assertEqual(len(api.chamadas), lidas)  # não gasta mais leitura de DM com quem desistiu

    def test_46_recusa_do_x_ao_ler_a_dm_nao_perde_o_estado(self):
        self.ligar(ler_dm=True)
        antes = IS.dms_com_links
        IS.dms_com_links = lambda *a, **k: (_ for _ in ()).throw(urllib.error.HTTPError("x", 403, "Forbidden", {}, None))
        try:
            r = IS.rodada(self.root, [{**self._post(1, 1), "autor_id": "5"}])
        finally:
            IS.dms_com_links = antes
        self.assertEqual(r["estados"]["1"], "esperando_dm")
        estado = json.loads((self.root / ".wiki" / "x-isca.json").read_text(encoding="utf-8"))
        self.assertEqual(estado["1"]["acoes"][-1]["acao"], "não leu a DM")

    def test_43_formulario_de_email_e_links_do_email(self):
        html = ('<form action="/inscrever" method="post"><input type="hidden" name="lista" value="9">'
                '<input type="email" name="email_address"><input type="checkbox" name="lgpd" checked>'
                '<button>Quero</button></form>')
        f = IS.formulario_de_email(html, "https://exemplo.com/guia")
        self.assertEqual(f, {"url": "https://exemplo.com/inscrever", "method": "post",
                             "campos": {"lista": "9", "lgpd": "on"}, "email": "email_address"})
        confirmar, material = IS.links_do_material([{"links": [
            "https://exemplo.com/confirm?t=1", "https://exemplo.com/download/guia.pdf",
            "https://exemplo.com/unsubscribe", "https://x.com/ana", "https://exemplo.com/logo.png"]}])
        self.assertEqual(confirmar, ["https://exemplo.com/confirm?t=1"])
        self.assertEqual(material, ["https://exemplo.com/download/guia.pdf"])


class TestAutorizarX(unittest.TestCase):
    def setUp(self):
        N.SEG._CACHE.clear()
        self.antes = (EN._pedir_token, EN.eu, N.SEG.ler_area_de_transferencia, N.SEG.limpar_area_de_transferencia)
        self.pedidos = []
        EN._pedir_token = lambda campos: self.pedidos.append(campos) or {"access_token": "a", "refresh_token": "r",
                                                                         "vence_em": 9e12}
        EN.eu = lambda: {"username": "dono", "id": "1"}
        N.SEG.limpar_area_de_transferencia = lambda: True

    def tearDown(self):
        EN._pedir_token, EN.eu, N.SEG.ler_area_de_transferencia, N.SEG.limpar_area_de_transferencia = self.antes
        for n in (EN.PENDENTE, EN.TOKEN_NOME):
            N.SEG.apagar(n)

    def test_50_concluir_le_o_endereco_da_area_de_transferencia(self):
        N.SEG.guardar(EN.PENDENTE, json.dumps({"verificador": "v123", "estado": "e9"}))
        N.SEG.ler_area_de_transferencia = lambda: "https://localhost:9876/callback?state=e9&code=COD"
        self.assertEqual(EN.autorizar_concluir(), "dono")
        self.assertEqual(self.pedidos[0]["code"], "COD")
        self.assertEqual(self.pedidos[0]["code_verifier"], "v123")
        self.assertIsNone(N.segredo(EN.PENDENTE))
        self.assertEqual(json.loads(N.segredo(EN.TOKEN_NOME))["refresh_token"], "r")

    def test_51_estado_diferente_e_recusado(self):
        N.SEG.guardar(EN.PENDENTE, json.dumps({"verificador": "v", "estado": "certo"}))
        N.SEG.ler_area_de_transferencia = lambda: "https://localhost:9876/callback?state=outro&code=COD"
        with self.assertRaises(SystemExit):
            EN.autorizar_concluir()
        self.assertEqual(self.pedidos, [])



from conectores.x import caixa as CXA  # noqa: E402


class TestCaixaX(unittest.TestCase):
    BRUTO = (b"From: Autor <autor@exemplo.com>\r\nTo: isca-9@dominio.com\r\nSubject: Seu guia\r\n"
             b"MIME-Version: 1.0\r\nContent-Type: multipart/alternative; boundary=b\r\n\r\n"
             b"--b\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nConfirme: https://exemplo.com/confirm?t=1\r\n"
             b"--b\r\nContent-Type: text/html; charset=utf-8\r\n\r\n"
             b"<p>Baixe <a href=\"https://exemplo.com/download/guia.pdf?a=1&amp;b=2\">aqui</a></p>\r\n--b--\r\n")

    def test_60_le_o_email_bruto(self):
        m = CXA.ler_bruto(self.BRUTO)
        self.assertEqual(m["assunto"], "Seu guia")
        self.assertIn("https://exemplo.com/confirm?t=1", m["links"])
        self.assertIn("https://exemplo.com/download/guia.pdf?a=1&b=2", m["links"])
        confirmar, material = IS.links_do_material([m])
        self.assertEqual(confirmar, ["https://exemplo.com/confirm?t=1"])
        self.assertEqual(material, ["https://exemplo.com/download/guia.pdf?a=1&b=2"])

    def test_61_cadastro_usa_a_caixa_e_limpa_depois(self):
        import base64
        antes = (CXA.pronta, CXA.criar, CXA.mensagens, CXA.limpar, IS.enviar_formulario, IS.guardar_material,
                 N.abrir, IS.time.sleep)
        chamadas = []
        CXA.pronta = lambda: None
        CXA.criar = lambda pid: chamadas.append(("criar", pid)) or {"endereco": f"isca-{pid}@d.com", "regra": "r1"}
        CXA.mensagens = lambda end, **k: [CXA.ler_bruto(self.BRUTO)]
        CXA.limpar = lambda end: chamadas.append(("limpar", end)) or 1
        IS.enviar_formulario = lambda form, end: chamadas.append(("form", end)) or True
        IS.guardar_material = lambda root, u, post: {"ok": True, "path": "raw/papers/guia.md"}
        N.abrir = lambda url, *a, **k: (b'<form method="post"><input type="email" name="email"></form>'
                                        if "pagina" in url else b"ok")
        IS.time.sleep = lambda s: None
        try:
            item = {}
            r = IS.cadastrar_e_buscar(Path("."), "https://exemplo.com/pagina", "https://x.com/a/status/9", 30, item, "9")
        finally:
            (CXA.pronta, CXA.criar, CXA.mensagens, CXA.limpar, IS.enviar_formulario, IS.guardar_material,
             N.abrir, IS.time.sleep) = antes
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["endereco"], "isca-9@d.com")
        self.assertEqual(chamadas, [("criar", "9"), ("form", "isca-9@d.com"), ("limpar", "isca-9@d.com")])
        self.assertEqual(item["caixa"]["regra"], "r1")

    def test_62_apaga_enderecos_vencidos(self):
        antes = (CXA.apagar, CXA.config)
        apagados = []
        CXA.apagar = lambda regra: apagados.append(regra)
        CXA.config = lambda: {"dias_do_endereco": 7}
        try:
            estado = {"1": {"caixa": {"endereco": "isca-1@d.com", "regra": "r1", "criado": 0}},
                      "2": {"caixa": {"endereco": "isca-2@d.com", "regra": "r2", "criado": 9e12}}}
            self.assertEqual(IS.apagar_enderecos_vencidos(estado), ["isca-1@d.com"])
        finally:
            CXA.apagar, CXA.config = antes
        self.assertEqual(apagados, ["r1"])
        self.assertIn("apagado", estado["1"]["caixa"])

class TestPaginaQuePedeEmail(unittest.TestCase):
    """Página que mostra só o começo e pede o e-mail para o resto (caso real: boletim no beehiiv)."""
    PORTAO = ('<p>Comeco do artigo.</p><h3>Subscribe to keep reading</h3>'
              '<form action="/create" method="post"><input type="email" name="email"></form>')

    def _pagina(self, n=8):
        blocos = ([{"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "Titulo"}]}]
                  + [{"type": "paragraph", "content": [{"type": "text", "text": f"Paragrafo {i} do artigo. "},
                                                       {"type": "text", "text": "forte", "marks": [{"type": "bold"}]}]}
                     for i in range(n)]
                  + [{"type": "subscriberBreak"},
                     {"type": "bulletList", "content": [{"type": "listItem", "content": [
                         {"type": "paragraph", "content": [{"type": "text", "text": "item"}]}]}]},
                     {"type": "button", "attrs": {"href": "https://github.com/a/kit"},
                      "content": [{"type": "text", "text": "PEGAR O KIT"}]}])
        dados = {"state": {"menu": {"type": "doc", "content": [{"type": "paragraph"}]},
                           "pagina": {"type": "doc", "content": blocos}}}
        return ("<html><title>Artigo  Teste</title>" + self.PORTAO
                + "<script>window.__remixContext = " + json.dumps(dados) + ";</script></html>")

    def test_90_reconhece_o_portao_e_nao_a_caixa_de_boletim(self):
        self.assertTrue(IS.pede_email(self.PORTAO, "https://exemplo.com/p/a"))
        rodape = '<p>Artigo inteiro.</p><form method="post"><input type="email" name="e"></form><p>Newsletter</p>'
        self.assertFalse(IS.pede_email(rodape, "https://exemplo.com/p/a"))
        self.assertFalse(IS.pede_email("<p>Subscribe to keep reading</p>", "https://exemplo.com/p/a"))

    def test_91_link_que_nao_e_encurtador_nao_e_aberto(self):
        self.assertEqual(IS.endereco_final("https://exemplo.com/guia?a=1"), "https://exemplo.com/guia?a=1")

    def test_92_tira_o_texto_inteiro_que_a_pagina_ja_traz(self):
        texto = IS.texto_embutido(self._pagina())
        self.assertIn("## Titulo", texto)
        self.assertIn("Paragrafo 7 do artigo. **forte**", texto)
        self.assertIn("- item", texto)
        self.assertIn("[PEGAR O KIT](https://github.com/a/kit)", texto)
        self.assertLess(texto.index("Paragrafo 7"), texto.index("pede o e-mail"))
        self.assertEqual(IS.texto_embutido(self._pagina(n=2)), "")  # doc pequeno é menu ou rodapé
        self.assertEqual(IS.texto_embutido("<script>var x = 1;</script><script>{quebrado</script>"), "")

    def _rodada(self, pagina, envio_ok=True):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "raw" / "articles").mkdir(parents=True)
        (root / ".wiki").mkdir()
        previa = root / "raw" / "articles" / "artigo.md"
        previa.write_text("Comeco do artigo.\n", encoding="utf-8")
        (root / ".wiki" / "x-isca.json").write_text(json.dumps({"7": {
            "url": "https://x.com/ana/status/7", "autor": "ana", "palavra": "KIT", "trecho": "", "acoes": [],
            "estado": "com_link", "data": "", "dm": {"links": ["https://exemplo.com/p/a"]}}}), encoding="utf-8")
        antes = (CXA.pronta, CXA.criar, CXA.mensagens, CXA.limpar, IS.enviar_formulario, IS.guardar_material,
                 N.abrir, IS.time.sleep, N.ligado, IS.time.time)
        self.chamadas = []
        relogio = iter(range(0, 10 ** 6, 20))
        CXA.pronta = lambda: None
        CXA.criar = lambda pid: self.chamadas.append("criar") or {"endereco": f"isca-{pid}@d.com", "regra": "r1"}
        CXA.mensagens = lambda end, **k: []
        CXA.limpar = lambda end: self.chamadas.append("limpar") or 0
        IS.enviar_formulario = lambda form, end: self.chamadas.append("form") or envio_ok
        IS.guardar_material = lambda r, u, post: {"ok": True, "path": str(previa), "method": "leitor"}
        N.abrir = lambda url, *a, **k: pagina.encode()
        N.ligado = lambda c, acao: acao == "isca.cadastrar_email"
        IS.time.sleep = lambda s: None
        IS.time.time = lambda: next(relogio)
        try:
            r = IS.rodada(root, [], espera_email=30)
            if self.segunda:
                estado = json.loads((root / ".wiki" / "x-isca.json").read_text(encoding="utf-8"))
                estado["7"]["estado"] = "com_link"
                (root / ".wiki" / "x-isca.json").write_text(json.dumps(estado), encoding="utf-8")
                r = IS.rodada(root, [], espera_email=30)
        finally:
            (CXA.pronta, CXA.criar, CXA.mensagens, CXA.limpar, IS.enviar_formulario, IS.guardar_material,
             N.abrir, IS.time.sleep, N.ligado, IS.time.time) = antes
        return r, json.loads((root / ".wiki" / "x-isca.json").read_text(encoding="utf-8"))["7"], previa

    segunda = False

    def test_93_depois_do_cadastro_guarda_o_texto_inteiro_da_pagina(self):
        r, item, previa = self._rodada(self._pagina())
        self.assertEqual(r["estados"]["7"], "material_guardado")
        self.assertNotEqual(item["material"], str(previa))
        texto = Path(item["material"]).read_text(encoding="utf-8")
        self.assertIn("# Artigo Teste", texto)
        self.assertIn("Paragrafo 7", texto)
        self.assertIn("https://github.com/a/kit", texto)
        self.assertIn("veio_de", texto)
        self.assertTrue(item["acoes"][0]["so_a_previa"])
        self.assertEqual(self.chamadas, ["criar", "form", "limpar"])

    def test_94_sem_o_resto_fica_marcado_como_so_a_previa(self):
        r, item, previa = self._rodada("<html>" + self.PORTAO + "</html>")
        self.assertEqual(r["estados"]["7"], "so_a_previa")
        self.assertEqual(item["material"], str(previa))
        self.assertIn("nenhum e-mail", item["acoes"][-1]["motivo"])

    def test_95_segunda_tentativa_usa_o_mesmo_endereco(self):
        self.segunda = True
        r, item, _ = self._rodada("<html>" + self.PORTAO + "</html>")
        self.assertEqual(self.chamadas.count("criar"), 1)
        self.assertEqual(self.chamadas.count("form"), 2)
        self.assertEqual(r["estados"]["7"], "so_a_previa")



class TestAnexosX(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "raw" / "articles").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _bruto(self, partes):
        from email.message import EmailMessage
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = "autor@exemplo.com", "isca-9@d.com", "Seu material"
        m.set_content("Segue o material em anexo.")
        for nome, tipo, dados in partes:
            principal, sub = tipo.split("/")
            m.add_attachment(dados, maintype=principal, subtype=sub, filename=nome)
        return m.as_bytes()

    def _docx(self, texto):
        import io
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", "<w:document><w:body>" + "".join(
                f"<w:p><w:r><w:t>{linha}</w:t></w:r></w:p>" for linha in texto.split("\n")) + "</w:body></w:document>")
        return buf.getvalue()

    def test_70_anexos_do_bruto_pula_icone_pequeno(self):
        bruto = self._bruto([("guia.md", "text/markdown", ("# Guia\n" + "conteúdo útil " * 20).encode()),
                             ("logo.png", "image/png", b"\x89PNG" + b"0" * 100)])
        anexos = CXA.anexos_do_bruto(bruto)
        self.assertEqual([a["nome"] for a in anexos], ["guia.md"])

    def test_71_guarda_markdown_e_word_ligados_ao_post(self):
        md = ("# Guia\n" + "conteúdo útil " * 20).encode()
        code, out = F.guardar_arquivo(self.root, "Guia Completo.md", md, "text/markdown", "email:isca-9@d.com/Guia Completo.md",
                                      veio_de="https://x.com/a/status/9")
        self.assertEqual(code, 0, out)
        texto = Path(out["path"]).read_text(encoding="utf-8")
        self.assertIn("conteúdo útil", texto)
        self.assertIn("veio_de", texto)
        code, out = F.guardar_arquivo(self.root, "plano.docx", self._docx("Plano de aula\n" + "passo importante " * 10),
                                      "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                                      "email:isca-9@d.com/plano.docx")
        self.assertEqual(code, 0, out)
        self.assertIn("passo importante", Path(out["path"]).read_text(encoding="utf-8"))

    def test_72_tipo_nao_suportado_e_recusado(self):
        code, out = F.guardar_arquivo(self.root, "pacote.zip", b"PK\x03\x04" + b"0" * 100, "application/zip", "email:x/p.zip")
        self.assertEqual(code, 3)
        self.assertIn("não suportado", out["error"])

    def test_73_post_isca_guarda_o_anexo_e_limpa_a_caixa(self):
        bruto = self._bruto([("guia.md", "text/markdown", ("# Guia\n" + "conteúdo útil " * 20).encode())])
        mensagem = {**CXA.ler_bruto(bruto), "anexos_dados": CXA.anexos_do_bruto(bruto)}
        limpou = []
        antes = CXA.limpar
        CXA.limpar = lambda end: limpou.append(end) or 1
        try:
            caminhos = IS.guardar_anexos(self.root, [mensagem], "isca-9@d.com", "https://x.com/a/status/9")
        finally:
            CXA.limpar = antes
        self.assertEqual(len(caminhos), 1)
        self.assertTrue(Path(caminhos[0]).exists())



class TestDesembrulharX(unittest.TestCase):
    def test_80_tira_o_redirecionamento_e_o_amp(self):
        casos = {"https://www.google.com/url?q=https://exemplo.com/guia.pdf&amp;source=gmail&amp;sa=E":
                 "https://exemplo.com/guia.pdf",
                 "https://l.facebook.com/l.php?u=https%3A%2F%2Fexemplo.com%2Fa&h=x": "https://exemplo.com/a",
                 "https://exemplo.com/a?x=1&amp;y=2": "https://exemplo.com/a?x=1&y=2",
                 "https://www.google.com/search?q=teste": "https://www.google.com/search?q=teste"}
        for entrada, saida in casos.items():
            self.assertEqual(CXA.desembrulhar(entrada), saida, entrada)


from conectores.x import rotina as RT  # noqa: E402


class TestRotinaX(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for pasta in ("raw/articles", "sources", ".wiki"):
            (self.root / pasta).mkdir(parents=True)
        self.antes = (EN.listar, RT.capturar, IS.rodada)
        self.baixados = []
        EN.listar = lambda root, tipo, maximo=300, marcar=True: {
            "novos": [{"id": "1", "url": "https://x.com/ana/status/1", "autor": "ana", "texto": "oi"}]
            if tipo == "salvos" else [], "custo_estimado_usd": 0.001}
        RT.capturar = self._capturar
        IS.rodada = lambda root, posts, espera=180: {"estados": {}}
        self.falha = set()

    def tearDown(self):
        EN.listar, RT.capturar, IS.rodada = self.antes
        self.tmp.cleanup()

    def _capturar(self, root, url):
        self.baixados.append(url)
        if url in self.falha:
            return {"ok": False, "erro": "fora do ar"}
        arq = self.root / "raw" / "articles" / (url.rsplit("/", 1)[-1] + ".md")
        arq.write_text("post\n", encoding="utf-8")
        return {"ok": True, "path": str(arq), "ja_existia": False}

    def _isca(self, **campos):
        item = {"url": "https://x.com/ana/status/7", "autor": "ana", "palavra": "KIT", "estado": "esperando_dm",
                "acoes": [{"quando": "2026-12-19T05:00:00", "acao": "pediu ao dono"}],
                "pede_ao_dono": ['comentar "KIT"', "seguir @ana"], **campos}
        (self.root / ".wiki" / "x-isca.json").write_text(json.dumps({"7": item}), encoding="utf-8")

    AGORA = __import__("datetime").datetime(2026, 12, 19, 8, 0)

    def test_100_rodada_guarda_o_que_e_novo_e_avisa_que_espera_pagina(self):
        r = RT.rodar(self.root)
        self.assertEqual((r["novos"], r["capturados"], r["falharam"], r["erros"]), (1, 1, 0, []))
        a = RT.avisos(self.root, self.AGORA)
        self.assertEqual(a["esperando"]["quantos"], 1)
        (self.root / "sources" / "1.md").write_text("# estudo\n", encoding="utf-8")  # a skill fez a página
        self.assertEqual(RT.avisos(self.root, self.AGORA)["esperando"]["quantos"], 0)

    def test_101_post_que_falhou_volta_nas_noites_seguintes_e_depois_para(self):
        self.falha = {"https://x.com/ana/status/1"}
        r = RT.rodar(self.root)
        self.assertEqual((r["capturados"], r["falharam"]), (0, 1))
        EN.listar = lambda *a, **k: {"novos": [], "custo_estimado_usd": 0}
        RT.rodar(self.root)
        RT.rodar(self.root)
        self.assertEqual(len(self.baixados), 3)
        r = RT.rodar(self.root)  # quarta noite: desistiu
        self.assertEqual(len(self.baixados), 3)
        self.assertEqual(r["desistiu"], ["https://x.com/ana/status/1"])
        self.assertTrue(any(i["tipo"] == "desistiu" for i in RT.avisos(self.root, self.AGORA)["saber"]))

    def test_102_x_recusou_o_acesso_vira_pedido_ao_dono_e_a_rodada_nao_cai(self):
        def recusa(*a, **k):
            raise SystemExit("o X ainda não foi autorizado")
        EN.listar = recusa
        IS.rodada = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("quebrou"))
        r = RT.rodar(self.root)
        self.assertEqual([e["onde"] for e in r["erros"]], ["salvos", "curtidas", "post isca"])
        a = RT.avisos(self.root, __import__("datetime").datetime.now())
        self.assertTrue(any(i["tipo"] == "autorizar" for i in a["fazer"]))
        self.assertTrue(any("post isca" in i["texto"] for i in a["saber"]))

    def test_103_pede_o_comentario_ate_o_dono_dizer_que_fez(self):
        self._isca()
        a = RT.avisos(self.root, self.AGORA)
        self.assertEqual([i["tipo"] for i in a["fazer"]], ["comentar"])
        self.assertIn('comentar "KIT", seguir @ana', a["fazer"][0]["texto"])
        self.assertTrue(RT.feito(self.root, "7"))
        self.assertFalse(RT.feito(self.root, "não existe"))
        self.assertEqual(RT.avisos(self.root, self.AGORA)["fazer"], [])
        self.assertEqual(json.loads((self.root / ".wiki" / "x-isca.json").read_text(encoding="utf-8"))["7"]["estado"], "esperando_dm")

    def test_104_resultado_do_post_isca_aparece_por_poucos_dias(self):
        for estado, tipo in (("so_a_previa", "so_a_previa"), ("material_guardado", "chegou"), ("sem_dm", "sem_dm"),
                             ("link_sem_material", "sem_material")):
            self._isca(estado=estado, material="raw/articles/guia.md", dm={"links": ["https://exemplo.com/p"]})
            a = RT.avisos(self.root, self.AGORA)
            self.assertEqual([i["tipo"] for i in a["saber"]], [tipo], estado)
            self.assertEqual(a["fazer"], [])
            depois = self.AGORA + __import__("datetime").timedelta(days=5)
            self.assertEqual(RT.avisos(self.root, depois)["saber"], [], estado)

    def test_105_chat_travado_e_rodada_parada_viram_aviso(self):
        self._isca(dono_fez=True, acoes=[{"quando": "2026-12-19T05:00:00", "acao": "não leu a DM"}])
        (self.root / ".wiki" / "x-rotina.json").write_text(json.dumps({"ultima": {"quando": "2026-12-15T05:00:00"}}), encoding="utf-8")
        a = RT.avisos(self.root, self.AGORA)
        self.assertEqual([i["tipo"] for i in a["fazer"]], ["chat"])
        self.assertEqual([i["tipo"] for i in a["saber"]], ["parada"])

    def test_106_a_revisao_da_manha_mostra_os_avisos_do_x(self):
        import wiki_revisao as RV
        self.assertEqual(RV.avisos_dos_conectores(self.root), {})  # wiki sem conector: nada muda na revisão
        self._isca()
        RT.rodar(self.root)
        rev = RV.montar(self.root, self.AGORA.date(), 10, False)
        saida = RV.texto(rev)
        self.assertIn("## Do X", saida)
        self.assertIn('comentar "KIT"', saida)
        self.assertIn('"já comentei no 7"', saida)
        self.assertIn("1 post(s) do X guardado(s) esperando virar página", saida)
        self.assertLess(saida.index("## Do X"), saida.index("Nada para decidir hoje."))
        self.assertEqual(RT.texto_dos_avisos({"fazer": [], "saber": [], "esperando": {"quantos": 0}}), [])


class TestConectorNovoEntraSozinho(unittest.TestCase):
    """Um conector copiado do modelo entra na captura e na revisão sem mexer em fetch_source nem em wiki_revisao."""

    ROTINA = (
        "from pathlib import Path\n"
        "def avisos(root):\n"
        "    return {'fazer': [{'tipo': 'autorizar', 'texto': 'Autorize o Falso.'}], 'saber': [],\n"
        "            'esperando': {'quantos': 0}}\n"
        "def texto_dos_avisos(a):\n"
        "    return ['## Do Falso', ''] + [f\"- {i['texto']}\" for i in a['fazer']] + ['']\n")

    def setUp(self):
        import conectores
        import shutil
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.pasta = base / "conectores" / "falso"
        shutil.copytree(S / "conectores" / "_modelo", self.pasta)
        man = json.loads((self.pasta / "manifesto.json").read_text(encoding="utf-8"))
        man["nome"] = "falso"
        (self.pasta / "manifesto.json").write_text(json.dumps(man), encoding="utf-8")
        self.root = base / "wiki"
        (self.root / "raw" / "articles").mkdir(parents=True)
        self.antes = N.AQUI
        N.AQUI = self.pasta.parent
        self.pacote = conectores
        conectores.__path__.append(str(self.pasta.parent))
        os.environ["LLM_WIKI_NO_KEYLESS"] = "1"
        self.gravado = {"https://example.com/api/item/123": (self.pasta / "testes" / "api-item-123.json").read_bytes()}

    def tearDown(self):
        N.AQUI = self.antes
        self.pacote.__path__.remove(str(self.pasta.parent))
        for m in [m for m in sys.modules if m.startswith("conectores.falso")]:
            del sys.modules[m]
        self.tmp.cleanup()

    def test_110_link_do_conector_novo_vai_por_ele_e_fica_registrado(self):
        self.assertEqual(N.validar_manifesto("falso"), [])
        self.assertEqual(N.escolher("https://example.com/item/123"), "falso")
        with Rede(extra=self.gravado):
            code, out = F.fetch_one("https://example.com/item/123", self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["method"], "conector-falso")
        self.assertEqual(Path(out["path"]).name, "falso-123.md")
        texto = Path(out["path"]).read_text(encoding="utf-8")
        self.assertIn("Texto de exemplo do item 123", texto)
        self.assertIn("tipo: post", texto)
        self.assertIn("completa: sim", texto)
        linha = json.loads((self.root / ".wiki" / "capturas.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual((linha["conector"], linha["tentativas"][0]["caminho"]), ("falso", "api-publica"))

    def test_111_conector_sem_rotina_ou_sem_uso_nao_aparece_na_revisao(self):
        import wiki_revisao as RV
        self.assertIsNone(N.modulo("falso", "rotina"))
        (self.root / ".wiki").mkdir()
        (self.root / ".wiki" / "falso-rotina.json").write_text("{}", encoding="utf-8")
        self.assertEqual(RV.avisos_dos_conectores(self.root), {})  # em uso, mas sem rotina.py
        (self.pasta / "rotina.py").write_text(self.ROTINA, encoding="utf-8")
        (self.root / ".wiki" / "falso-rotina.json").unlink()
        self.assertEqual(RV.avisos_dos_conectores(self.root), {})  # tem rotina.py, mas nunca rodou neste wiki

    def test_112_avisos_do_conector_novo_entram_na_revisao(self):
        import wiki_revisao as RV
        (self.pasta / "rotina.py").write_text(self.ROTINA, encoding="utf-8")
        (self.root / ".wiki").mkdir()
        (self.root / ".wiki" / "falso-rotina.json").write_text("{}", encoding="utf-8")
        avisos = RV.avisos_dos_conectores(self.root)
        self.assertEqual(list(avisos), ["falso"])
        saida = "\n".join(RV.texto_dos_conectores(avisos))
        self.assertIn("## Do Falso", saida)
        self.assertIn("- Autorize o Falso.", saida)

    def test_113_rotina_que_quebra_vira_aviso_e_a_revisao_nao_cai(self):
        import wiki_revisao as RV
        (self.pasta / "rotina.py").write_text("def avisos(root):\n    raise RuntimeError('quebrou')\n", encoding="utf-8")
        (self.root / ".wiki").mkdir()
        (self.root / ".wiki" / "falso-rotina.json").write_text("{}", encoding="utf-8")
        avisos = RV.avisos_dos_conectores(self.root)
        self.assertIn("RuntimeError: quebrou", avisos["falso"]["saber"][0]["texto"])
        saida = "\n".join(RV.texto_dos_conectores(avisos))
        self.assertIn("Não consegui ler os avisos do conector falso", saida)


class TestArtigoComCodigo(unittest.TestCase):
    def test_bloco_atomico_traz_o_codigo_e_marca_a_imagem(self):
        from conectores.x import ler as L
        blocos = [{"type": "unstyled", "text": "Rode isto:"},
                  {"type": "atomic", "text": " ", "entityRanges": [{"key": 8, "offset": 0, "length": 1}]},
                  {"type": "atomic", "text": " ", "entityRanges": [{"key": 12, "offset": 0, "length": 1}]}]
        mapa = [{"key": "8", "value": {"type": "MARKDOWN", "data": {"markdown": "```\nrea inspect app.apk\n```"}}},
                {"key": "12", "value": {"type": "MEDIA", "data": {"mediaItems": []}}}]
        t = L._blocos_para_texto(blocos, mapa)
        self.assertIn("```\nrea inspect app.apk\n```", t)
        self.assertIn("[imagem do artigo]", t)
