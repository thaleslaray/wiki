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
os.environ["WIKI_SEGREDOS_DIR"] = tempfile.mkdtemp()
import fetch_source as F  # noqa: E402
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
                self.assertFalse(N.ligado("x", "isca.responder"))
                self.assertIn("desligada", N.requisitos({"exige_opcao": ["x:isca.responder"]}))
                N.CONFIG.write_text(json.dumps({"x": {"isca": {"responder": True}}}))
                self.assertTrue(N.ligado("x", "isca.responder"))
                self.assertIsNone(N.requisitos({"exige_opcao": ["x:isca.responder"]}))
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
            linha = json.loads((Path(td) / ".wiki" / "capturas.jsonl").read_text().splitlines()[0])
            self.assertNotIn("texto", linha)  # o registro não guarda o conteúdo

    def test_06_completo_aponta_as_etapas_que_faltaram(self):
        res = N.novo_resultado("x", "u")
        N.etapa(res, "texto", "ok")
        N.etapa(res, "comentarios", "parcial", motivo="57 de 67 respostas")
        N.etapa(res, "imagens", "pulou")
        inteiro, motivo = N.completo(res)
        self.assertFalse(inteiro)
        self.assertEqual(motivo, "comentarios: parcial (57 de 67 respostas)")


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
        total = json.loads((GRAVADOS / c["gravado"]["status"]).read_text())["status"]["replies"]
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
        status = json.loads((GRAVADOS / c["gravado"]["status"]).read_text())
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
        status = json.loads((GRAVADOS / c["gravado"]["status"]).read_text())
        for v in status["status"]["media"]["videos"]:
            v["captions"] = []
        antes = (X.fala_por_whisper, N.requisitos)
        X.fala_por_whisper = lambda url, i=1: "[0:00] " + " ".join(["palavra"] * 40)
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
        status = json.loads((GRAVADOS / c["gravado"]["status"]).read_text())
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
        res, pagos = self._video_pela_reserva(lambda url, i=1: "")
        self.assertEqual(res["etapas"]["video"]["estado"], "ok")
        self.assertTrue(res["x"]["videos"][0]["sem_fala"])
        self.assertEqual(pagos, [])  # não gasta crédito com vídeo que não tem fala
        self.assertIn("Fala: não tem", X.para_markdown(res))

    def test_17_whisper_que_nao_rodou_continua_sendo_falha(self):
        res, pagos = self._video_pela_reserva(lambda url, i=1: None)
        self.assertEqual(res["etapas"]["video"]["estado"], "falhou")
        self.assertEqual(len(pagos), 1)  # aí sim tenta a reserva paga

    def test_18_gif_nao_e_video_com_fala(self):
        def so_gif(s):
            for v in s["media"]["videos"]:
                v["type"] = "gif"
        chamado = []
        res, _ = self._video_pela_reserva(lambda url, i=1: chamado.append(url) or "", so_gif)
        self.assertEqual(res["etapas"]["video"]["estado"], "pulou")
        self.assertEqual(chamado, [])

    def test_19_conversa_lida_ate_o_fim_e_completa(self):
        antes = X.conversa_fx
        c = caso("post com vídeo e legenda do X")
        resp = [{"id": str(i), "text": "oi", "replying_to": {"status": X.post_id(c["url"])}} for i in range(3)]
        status = json.loads((GRAVADOS / c["gravado"]["status"]).read_text())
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
        texto = X.vtt_para_texto((GRAVADOS / "legenda-javilopen.vtt").read_text())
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
        texto = Path(out["path"]).read_text()
        self.assertIn("## Artigo: How to make", texto)
        self.assertIn("tipo: post", texto)
        self.assertIn("completa: nao", texto)  # os comentários vieram parciais
        registro = (self.root / ".wiki" / "capturas.jsonl").read_text().splitlines()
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
        estado = json.loads((self.root / ".wiki" / "x-entrada.json").read_text())
        self.assertEqual(estado["salvos"]["ultimo_id"], "9")

    def test_31_rodada_seguinte_para_no_ultimo_visto(self):
        (self.root / ".wiki").mkdir()
        (self.root / ".wiki" / "x-entrada.json").write_text(json.dumps({"curtidas": {"ultimo_id": "8"}}))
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
        N.CONFIG.write_text(json.dumps({"x": {"isca": opcoes}}))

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

    def test_45_post_antigo_nao_recebe_resposta_e_ha_limite_por_rodada(self):
        import datetime as dt
        agora = dt.datetime.now(dt.timezone.utc)
        def post(i, dias):
            return {"id": str(i), "url": f"https://x.com/ana/status/{i}", "autor": "ana",
                    "data": (agora - dt.timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "texto": "Comment GUIDE for the link"}
        respondidos = []
        antes = (IS.responder, IS.dms_com_links, N.ligado, IS.CX.pronta)
        IS.responder = lambda pid, palavra: respondidos.append(pid) or "r" + pid
        IS.dms_com_links = lambda desde=None: []
        N.ligado = lambda c, k: True
        IS.CX.pronta = lambda: "desligada no teste"
        try:
            r = IS.rodada(self.root, [post(1, 300), post(2, 1), post(3, 1), post(4, 1), post(5, 1)])
            self.assertEqual(respondidos, ["2", "3", "4"])  # o antigo fica de fora; no máximo 3 por rodada
            self.assertEqual(r["estados"]["1"], "antigo")
            self.assertEqual(r["estados"]["5"], "promessa")
            IS.rodada(self.root, [post(1, 300), post(5, 1)])
            self.assertEqual(respondidos, ["2", "3", "4", "5"])  # a rodada seguinte responde o que ficou
        finally:
            IS.responder, IS.dms_com_links, N.ligado, IS.CX.pronta = antes

    def test_46_segue_e_curte_so_quando_o_post_exige_e_o_dono_ligou(self):
        pede = "Like + comment \"NEWS\" and I'll DM it (must be following)"
        posts = [{"id": "1", "url": "https://x.com/ana/status/1", "autor": "ana", "autor_id": "55", "texto": pede},
                 {"id": "2", "url": "https://x.com/bia/status/2", "autor": "bia", "autor_id": "66",
                  "texto": "Comment GUIDE for the link"}]
        respostas = {"/tweets": {"data": {"id": "77"}}, "/users/me": {"data": {"id": "9"}},
                     "/users/9/following": {"data": {"following": True}}, "/users/9/likes": {"data": {"liked": True}},
                     "/dm_events": {"data": []}}
        self.ligar(responder=True, ler_dm=True, seguir=True, curtir=True)
        with ApiFalsa(respostas) as api:
            IS.rodada(self.root, posts)
        feitas = [(c, corpo) for c, _, corpo in api.chamadas if corpo]
        self.assertEqual(feitas[:3], [("/users/9/following", {"target_user_id": "55"}),
                                      ("/users/9/likes", {"tweet_id": "1"}),
                                      ("/tweets", {"text": "NEWS", "reply": {"in_reply_to_tweet_id": "1"}})])
        self.assertEqual([c for c, _ in feitas[3:]], ["/tweets"])  # o post 2 não pede: só a resposta
        estado = json.loads((self.root / ".wiki" / "x-isca.json").read_text())
        self.assertEqual([a["acao"] for a in estado["1"]["acoes"]], ["seguiu", "curtiu", "respondeu"])

    def test_47_seguir_desligado_ou_recusado_nao_impede_a_resposta(self):
        pede = "Comment \"NEWS\" and I'll DM it (must be following)"
        posts = [{"id": "1", "url": "https://x.com/ana/status/1", "autor": "ana", "autor_id": "55", "texto": pede}]
        self.ligar(responder=True)
        with ApiFalsa({"/tweets": {"data": {"id": "77"}}}) as api:
            IS.rodada(self.root, posts)
        self.assertEqual([c for c, _, _ in api.chamadas], ["/tweets"])
        estado = json.loads((self.root / ".wiki" / "x-isca.json").read_text())
        self.assertIn("isca.seguir está desligada", estado["1"]["acoes"][0]["motivo"])

        self.tearDown(); self.setUp()
        self.ligar(responder=True, seguir=True)
        recusa = urllib.error.HTTPError("x", 403, "Forbidden", {}, None)
        class Api(ApiFalsa):
            def __call__(s, caminho, params=None, corpo=None):
                if caminho.endswith("/following"):
                    s.chamadas.append((caminho, params, corpo))
                    raise recusa
                return super().__call__(caminho, params, corpo)
        with Api({"/tweets": {"data": {"id": "77"}}, "/users/me": {"data": {"id": "9"}}}):
            IS.rodada(self.root, posts)
        estado = json.loads((self.root / ".wiki" / "x-isca.json").read_text())
        self.assertEqual([a["acao"] for a in estado["1"]["acoes"]], ["não seguiu", "respondeu"])
        self.assertIn("autorizar o X de novo", estado["1"]["acoes"][0]["motivo"])

    def test_41_desligado_nao_responde_e_registra_uma_vez(self):
        posts = [{"id": "1", "url": "https://x.com/ana/status/1", "autor": "ana", "texto": "Comment GUIDE for the link"}]
        with ApiFalsa({}) as api:
            IS.rodada(self.root, posts)
            IS.rodada(self.root, posts)
        self.assertEqual(api.chamadas, [])
        estado = json.loads((self.root / ".wiki" / "x-isca.json").read_text())
        self.assertEqual(estado["1"]["estado"], "promessa")
        self.assertEqual([a["acao"] for a in estado["1"]["acoes"]], ["pulou"])

    def test_42_ligado_responde_le_a_dm_e_guarda_o_material(self):
        self.ligar(responder=True, ler_dm=True)
        posts = [{"id": "1", "url": "https://x.com/ana/status/1", "autor": "ana", "texto": "Comment GUIDE for the link"}]
        respostas = {"/tweets": {"data": {"id": "77"}},
                     "/dm_events": {"data": [{"sender_id": "5", "created_at": "2099-01-01T00:00:00Z",
                                              "text": "aqui está https://exemplo.com/guia"}],
                                    "includes": {"users": [{"id": "5", "username": "Ana"}]}}}
        antes = IS.guardar_material
        IS.guardar_material = lambda root, url, post: {"ok": True, "path": "raw/articles/guia.md", "method": "x"}
        try:
            with ApiFalsa(respostas) as api:
                r = IS.rodada(self.root, posts)
        finally:
            IS.guardar_material = antes
        self.assertEqual(api.chamadas[0][2], {"text": "GUIDE", "reply": {"in_reply_to_tweet_id": "1"}})
        self.assertEqual(r["estados"]["1"], "material_guardado")
        estado = json.loads((self.root / ".wiki" / "x-isca.json").read_text())
        self.assertEqual([a["acao"] for a in estado["1"]["acoes"]], ["respondeu", "leu a DM", "baixou"])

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
        texto = Path(out["path"]).read_text()
        self.assertIn("conteúdo útil", texto)
        self.assertIn("veio_de", texto)
        code, out = F.guardar_arquivo(self.root, "plano.docx", self._docx("Plano de aula\n" + "passo importante " * 10),
                                      "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                                      "email:isca-9@d.com/plano.docx")
        self.assertEqual(code, 0, out)
        self.assertIn("passo importante", Path(out["path"]).read_text())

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
