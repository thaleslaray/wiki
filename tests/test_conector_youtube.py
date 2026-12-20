"""Conector youtube: o vídeo (yt-dlp, legenda json3, whisper, ScrapeCreators de reserva) e os curtidos pela API.
Sem internet: o yt-dlp, a rede e a API são trocados por respostas gravadas ou montadas aqui."""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
os.environ.setdefault("WIKI_CONECTORES_CONFIG", str(HERE / "nao-existe.json"))
os.environ["WIKI_SEGREDOS_COFRE"] = "arquivo"
os.environ.setdefault("WIKI_SEGREDOS_DIR", tempfile.mkdtemp())
import fetch_source as F  # noqa: E402
from conectores import nucleo as N  # noqa: E402
from conectores.youtube import entrada as E  # noqa: E402
from conectores.youtube import leitores as LY  # noqa: E402
from conectores.youtube import ler as L  # noqa: E402
from conectores.youtube import rotina as R  # noqa: E402
from conectores.youtube import telas as T  # noqa: E402

PASTA = S / "conectores" / "youtube"
MAN = N.carregar_manifesto("youtube")
CASOS = json.loads((PASTA / "testes" / "casos.json").read_text(encoding="utf-8"))["casos"]
INFO = json.loads((PASTA / "testes" / "ytdlp-video.json").read_text(encoding="utf-8"))


class Troca(unittest.TestCase):
    def trocar(self, info=None, abrir=None, whisper=None, sc_video=None, sc_fala=None, chave=None):
        antes = (LY._ytdlp_info, N.abrir, LY.fala_por_whisper, LY.sc, N.segredo, N.shutil.which)
        LY._ytdlp_info = lambda url: info
        N.abrir = abrir or (lambda url, *a, **k: (_ for _ in ()).throw(AssertionError(f"pedido não gravado: {url}")))
        LY.fala_por_whisper = lambda url, info=None: whisper
        LY.sc = lambda caminho, **p: sc_video if caminho == "/v1/youtube/video" else sc_fala
        N.segredo = lambda nome: chave
        N.shutil.which = lambda prog: "/falso/" + prog

        def volta():
            LY._ytdlp_info, N.abrir, LY.fala_por_whisper, LY.sc, N.segredo, N.shutil.which = antes
        self.addCleanup(volta)


class TestVideo(Troca):
    def test_01_manifesto_segue_o_padrao(self):
        self.assertEqual(N.validar_manifesto("youtube"), [])

    def test_02_links_de_video(self):
        for u in (MAN["exemplo"], "https://youtu.be/0-QDPnEIkvw", "https://www.youtube.com/shorts/abcDEF123",
                  "https://m.youtube.com/watch?v=0-QDPnEIkvw&t=10"):
            self.assertEqual(N.escolher(u), "youtube", u)
        for u in ("https://www.youtube.com/@canal", "https://www.youtube.com/playlist?list=PL1"):
            self.assertIsNone(N.escolher(u), u)

    def test_03_casos_gravados_de_verdade(self):
        for c in CASOS:
            with self.subTest(c["nome"]):
                gravados = {u: (PASTA / "testes" / f).read_bytes() for u, f in c["gravado"].items()}
                info = json.loads((PASTA / "testes" / c["ytdlp"]).read_text(encoding="utf-8"))
                self.trocar(info=info, abrir=lambda url, *a, **k: next(v for p, v in gravados.items() if url.startswith(p)))
                res = L.ler(c["url"])
                self.assertTrue(res["ok"], res)
                md = L.para_markdown(res)
                for trecho in c["contem"]:
                    self.assertIn(trecho, md)
                for etapa, estado in c["etapas"].items():
                    self.assertEqual(res["etapas"][etapa]["estado"], estado, (etapa, res["etapas"][etapa]))
                self.assertEqual(L.subpasta(res), "transcripts")
                self.assertRegex(L.nome_do_arquivo(res), r"^youtube-[a-z0-9-]+-0-qdpneikvw$")

    def test_04_json3_nao_repete_as_falas(self):
        dados = json.loads((PASTA / "testes" / "legenda-en-orig.json3").read_text(encoding="utf-8"))
        linhas = LY.json3_para_texto(dados).splitlines()
        self.assertEqual(linhas[0], "[0:00] When most people use tools like Claude")
        self.assertEqual(linhas[1], "[0:02] Co-worker or Codex, they build a static")
        textos = [l.split("] ", 1)[1] for l in linhas]
        self.assertEqual(len(textos), len(set(textos)) + sum(1 for i, t in enumerate(textos) if t in textos[:i]))

    def test_05_legenda_do_idioma_falado_nunca_traducao(self):
        info = {"language": "pt-BR", "subtitles": {},
                "automatic_captions": {"en": [{"ext": "json3", "url": "u-en"}], "pt-orig": [{"ext": "json3", "url": "u-pt-orig"}],
                                       "pt": [{"ext": "json3", "url": "u-pt"}]}}
        self.assertEqual(LY.escolher_legenda(info), ("u-pt-orig", "legenda automática"))
        info["subtitles"] = {"pt-BR": [{"ext": "json3", "url": "u-autor"}]}
        self.assertEqual(LY.escolher_legenda(info), ("u-autor", "legenda do autor"))
        self.assertIsNone(LY.escolher_legenda({"language": "pt", "automatic_captions": {"en": [{"ext": "json3", "url": "x"}]}}))

    def test_06_sem_legenda_cai_no_whisper(self):
        info = {**INFO, "automatic_captions": {}, "subtitles": {}}
        self.trocar(info=info, whisper="[0:00] " + " ".join(["palavra"] * 400))
        res = L.ler(MAN["exemplo"])
        self.assertEqual(res["etapas"]["fala"]["caminho"], "yt-dlp+whisper")
        self.assertIn("transcrição neste computador (whisper)", L.para_markdown(res))

    def test_07_sem_fala_nenhuma_fica_falhou_e_nao_inventa(self):
        info = {**INFO, "automatic_captions": {}, "subtitles": {}}
        self.trocar(info=info, whisper=None)
        res = L.ler(MAN["exemplo"])
        self.assertTrue(res["ok"])
        self.assertEqual(res["etapas"]["fala"]["estado"], "falhou")
        self.assertNotIn("## Transcrição", L.para_markdown(res))
        self.assertEqual(L.subpasta(res), "articles")

    def test_08_scrapecreators_so_de_reserva(self):
        self.trocar(info=None, sc_video={"title": "Vídeo X", "id": "abcDEF123", "channel": {"title": "Canal"},
                                         "description": "descrição"},
                    sc_fala={"transcript": [{"startTimeText": "0:01", "text": "olá"}]}, chave="k")
        res = L.ler("https://www.youtube.com/watch?v=abcDEF123")
        self.assertTrue(res["ok"])
        self.assertEqual([(t["caminho"], t["resultado"]) for t in res["tentativas"]], [("yt-dlp", "falhou"), ("scrapecreators", "ok")])
        self.assertIn("[0:01] olá", L.para_markdown(res))

    def test_09_captura_usa_o_leitor_do_conector(self):
        self.trocar(info=None, sc_video={"title": "Vídeo X", "id": "abcDEF123", "channel": {}}, sc_fala={}, chave="k")
        md, nome, sub = F._sc_youtube("https://www.youtube.com/watch?v=abcDEF123")
        self.assertIn("# Vídeo X", md)
        self.assertEqual(sub, "articles")


class TestCurtidos(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.antes = (E.api, N.segredo)
        N.segredo = lambda nome: "x"  # app e token "no cofre"
        self.pedidos = []

    def tearDown(self):
        E.api, N.segredo = self.antes

    def paginas(self, *paginas):
        fila = list(paginas)

        def api(caminho, params):
            self.pedidos.append((caminho, dict(params)))
            p = fila.pop(0)
            if isinstance(p, Exception):
                raise p
            return p
        E.api = api

    @staticmethod
    def pag(ids, proxima=None):
        return {"items": [{"snippet": {"title": f"T {i}", "videoOwnerChannelTitle": "C", "publishedAt": "2026-12-20T10:00:00Z"},
                           "contentDetails": {"videoId": i}} for i in ids], **({"nextPageToken": proxima} if proxima else {})}

    def test_10_primeira_rodada_so_marca(self):
        self.paginas(self.pag(["v3", "v2", "v1"], "p2"))
        r = E.listar(self.root)
        self.assertEqual((r["quantos"], r["primeira"], len(self.pedidos)), (0, True, 1))
        self.assertEqual(self.pedidos[0], ("/playlistItems", {"part": "snippet,contentDetails", "playlistId": "LL", "maxResults": 50}))
        self.assertEqual(E.estado(self.root)["vistos"], ["v3", "v2", "v1"])

    def test_11_so_os_novos_e_para_no_primeiro_visto(self):
        E.marcar_vistos(self.root, ["v1"])
        self.paginas(self.pag(["v4", "v3"], "p2"), self.pag(["v2", "v1", "v0"], "p3"))
        r = E.listar(self.root)
        self.assertEqual([n["id"] for n in r["novos"]], ["v4", "v3", "v2"])
        self.assertEqual(r["novos"][0], {"id": "v4", "url": "https://www.youtube.com/watch?v=v4", "titulo": "T v4",
                                         "canal": "C", "curtido_em": "2026-12-20"})
        self.assertEqual(self.pedidos[1][1]["pageToken"], "p2")
        self.assertEqual(len(self.pedidos), 2)

    def test_12_sem_autorizar_pede_e_nao_chama_a_api(self):
        N.segredo = lambda nome: None if nome == E.TOKEN_NOME else "x"
        self.paginas()
        r = E.listar(self.root)
        self.assertEqual((r["parou"]["tipo"], self.pedidos), ("autorizar", []))

    def test_13_recusas_viram_aviso(self):
        E.marcar_vistos(self.root, ["v1"])
        for tipo in ("autorizar", "cota", "desligada"):
            with self.subTest(tipo):
                self.paginas(E.Recusa(tipo, f"motivo {tipo}"))
                r = E.listar(self.root)
                self.assertEqual(r["parou"]["tipo"], tipo)
        self.assertEqual(E.estado(self.root)["vistos"], ["v1"])

    def test_14_rodada_captura_e_avisa(self):
        E.marcar_vistos(self.root, ["v1"])
        (self.root / "raw").mkdir()
        self.paginas(self.pag(["v3", "v2", "v1"]))
        antes = (R.capturar, R._dormir, R.fazer_telas)
        R._dormir = lambda s: None
        vistos = []
        R.fazer_telas = lambda root, caps: vistos.extend(caps) or {"feitas": len(caps)}

        def cap(root, url):
            p = self.root / "raw" / f"{url[-2:]}.md"
            p.write_text("x", encoding="utf-8")
            return {"ok": True, "path": str(p), "ja_existia": False}
        R.capturar = cap
        try:
            resumo = R.rodar(self.root)
        finally:
            R.capturar, R._dormir, R.fazer_telas = antes
        self.assertEqual((resumo["novos"], resumo["capturados"]), (2, 2))
        self.assertEqual((len(vistos), resumo["telas"]["feitas"]), (2, 2))
        texto = "\n".join(R.texto_dos_avisos(R.avisos(self.root)))
        self.assertIn("## Do YouTube", texto)
        self.assertIn("2 vídeo(s) do YouTube esperando virar página", texto)

    def test_15_autorizacao_revogada_vira_tarefa_do_dono(self):
        E.marcar_vistos(self.root, ["v1"])
        self.paginas(E.Recusa("autorizar", "revogada"))
        R.rodar(self.root)
        a = R.avisos(self.root)
        self.assertEqual(a["fazer"][0]["tipo"], "autorizar")
        self.assertIn("autoriza o YouTube", "\n".join(R.texto_dos_avisos(a)))
        depois = dt.datetime.now() + dt.timedelta(hours=40)
        self.assertTrue(any(s["tipo"] == "parada" for s in R.avisos(self.root, depois)["saber"]))


class TestTelas(unittest.TestCase):
    """As telas: só num Mac com os modelos da Apple; fora dele, só legenda. O vídeo nunca fica."""
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        antes = (T.apple, T.falta, T.baixar, T.quadros, T.ler_lote, T.descrever_lote, T.falas, T.quadros_em)

        def volta():
            T.apple, T.falta, T.baixar, T.quadros, T.ler_lote, T.descrever_lote, T.falas, T.quadros_em = antes
        self.addCleanup(volta)
        T.apple = lambda: "sim"
        T.falta = lambda: []
        self.baixados, self.pedidos, self.descritos = [], [], []

        def baixar(url, pasta):
            v = pasta / "v.webm"
            v.write_bytes(b"video")
            self.baixados.append(v)
            return v
        T.baixar = baixar

        def quadros(video, pasta):
            out = []
            for i, t in enumerate((0.0, 12.5, 30.0, 61.0)):
                a = pasta / f"{i}.jpg"
                a.write_bytes(b"jpg%d" % i)
                out.append((t, a))
            return out
        T.quadros = quadros

        def quadros_em(video, tempos, pasta):
            self.pedidos += tempos
            out = []
            for i, t in enumerate(tempos):
                a = pasta / f"m{i}.jpg"
                a.write_bytes(b"fala%d" % i)
                out.append((t, a))
            return out
        T.quadros_em = quadros_em
        self.textos = {b"jpg0": "", b"jpg1": "def soma(primeiro, segundo): return primeiro + segundo",
                       b"jpg2": "def soma(primeiro, segundo): return primeiro + segundo ",
                       b"jpg3": "Terminal: python soma.py rodando com sucesso agora"}
        T.ler_lote = lambda arqs: {str(a): self.textos.get(a.read_bytes(), "Terminal: comando novo digitado na linha de baixo agora") for a in arqs}

        def descrever(arqs):
            self.descritos += arqs
            return {str(a): ("pessoa falando" if a.read_bytes() == b"jpg0" else f"Código: {a.name}") for a in arqs}
        T.descrever_lote = descrever
        T.falas = lambda info: [(1.0, "oi pessoal"), (13.0, "olha a funcao"), (62.0, "agora roda")]

    def test_16_tutorial_vira_telas_descritas(self):
        r = T.gerar("https://www.youtube.com/watch?v=abc123", self.root, info={"id": "abc123", "title": "Aula", "duration": 90})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.pedidos, [14.5])  # "olha a funcao" aponta para a tela; "oi pessoal" não
        self.assertEqual((r["quadros"], r["pela_fala"], r["telas"]), (4, 1, 3))  # repetida e "pessoa falando" saem
        md = Path(r["path"]).read_text(encoding="utf-8")
        self.assertIn("![[youtube-abc123-tela-001.jpg]]", md)
        self.assertIn("**Na tela (modelo da Apple):**", md)
        self.assertIn("## [0:14] tela 2", md)
        self.assertIn("## [1:01] tela 3", md)
        self.assertEqual(len(list((self.root / "raw" / "assets").glob("*-tela-*.jpg"))), 3)
        self.assertFalse(any(v.exists() for v in self.baixados))  # o vídeo foi apagado

    def test_16b_transicao_fica_a_tela_assentada(self):
        a, b, c = Path("a"), Path("b"), Path("c")
        ficam = T.escolher([(0.0, a, "x"), (0.5, b, "slide um completo"), (10.0, c, "slide dois diferente aqui")])
        self.assertEqual([(t, p) for t, p, _ in ficam], [(0.0, b), (10.0, c)])

    def test_16c_pessoa_falando_fica_so_com_a_legenda(self):
        T.ler_lote = lambda arqs: {str(a): "" for a in arqs}
        r = T.gerar("https://youtu.be/abc123", self.root, info={"id": "abc123", "title": "Vlog", "duration": 90})
        self.assertEqual((r["telas"], r["path"], self.pedidos, self.descritos), (0, None, [], []))

    def test_16d_sem_apple_nao_baixa_nada(self):
        T.apple = lambda: "não: só no Mac com Apple Intelligence"
        r = T.gerar("https://youtu.be/abc123", self.root, info={"id": "abc123", "duration": 90})
        self.assertTrue(r["pulou"])
        self.assertEqual(self.baixados, [])
        self.assertEqual(R.fazer_telas(self.root, [{"url": "u", "path": "p"}])["so_legenda"],
                         "não: só no Mac com Apple Intelligence")

    def test_17_video_longo_nao_baixa(self):
        r = T.gerar("https://youtu.be/abc123", self.root, info={"id": "abc123", "title": "x", "duration": 99999})
        self.assertFalse(r["ok"])
        self.assertEqual(self.baixados, [])

    def test_18_sem_programa_diz_o_que_falta(self):
        T.falta = lambda: ["ffmpeg"]
        r = T.gerar("https://youtu.be/abc123", self.root, info={"id": "abc123"})
        self.assertIn("ffmpeg", r["erro"])

if __name__ == "__main__":
    unittest.main()
