"""Conector instagram: o post (ScrapeCreators), os salvos pelo Chrome do dono e a exportação oficial.
Sem internet e sem Chrome: o pedido de página, o opencli, a pausa e o ScrapeCreators são trocados aqui."""
from __future__ import annotations

import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
os.environ.setdefault("WIKI_CONECTORES_CONFIG", str(HERE / "nao-existe.json"))
os.environ["WIKI_SEGREDOS_COFRE"] = "arquivo"
os.environ.setdefault("WIKI_SEGREDOS_DIR", tempfile.mkdtemp())
import fetch_source as F  # noqa: E402
from conectores import nucleo as N  # noqa: E402
from conectores.instagram import entrada as E  # noqa: E402
from conectores.instagram import exportacao as X  # noqa: E402
from conectores.instagram import leitores as LI  # noqa: E402
from conectores.instagram import ler as L  # noqa: E402
from conectores.instagram import rotina as R  # noqa: E402

PASTA = S / "conectores" / "instagram"
MAN = N.carregar_manifesto("instagram")
CONFIG = Path(tempfile.mkdtemp()) / "conectores.json"  # o núcleo lê este durante os testes daqui


def usar_config():
    """Aponta o núcleo para a configuração destes testes (outro módulo de teste pode ter carregado outra)."""
    antes = N.CONFIG
    N.CONFIG = CONFIG
    return antes


def ligar(colecao: str | None = None):
    cfg = {"instagram": {"salvos": {"ler_pelo_chrome": True, **({"colecao_id": colecao} if colecao else {})}}}
    CONFIG.write_text(json.dumps(cfg), encoding="utf-8")


def desligar():
    CONFIG.unlink(missing_ok=True)


def item(cod: str, autor: str = "ana") -> dict:
    return {"codigo": cod, "autor": autor, "tipo": 1, "publicado": 1796594405, "legenda": f"legenda {cod}"}


def pagina(codigos: list[str], mais: bool = True, proximo: str | None = "cursor") -> dict:
    return {"status": 200, "mais": mais, "proximo": proximo if mais else None, "itens": [item(c) for c in codigos]}


class Chrome:
    """Troca o Chrome: cada chamada de pedir_pagina devolve a próxima resposta da lista."""

    def __init__(self, respostas: list[dict], ponte_ok: bool = True):
        self.respostas, self.pedidos, self.abriu, self.fechou, self.pausas = list(respostas), [], 0, 0, []
        self.ponte_ok = ponte_ok

    def __enter__(self):
        self.antes = (E.pedir_pagina, E.abrir, E.fechar, E._dormir, E.shutil.which, E.ponte)
        E.ponte = lambda: {"ok": self.ponte_ok, "motivo": "a extensão OpenCLI não está ligada no Chrome"}
        E.pedir_pagina = lambda col, max_id: (self.pedidos.append((col, max_id)), self.respostas.pop(0))[1]
        E.abrir = lambda: setattr(self, "abriu", self.abriu + 1)
        E.fechar = lambda: setattr(self, "fechou", self.fechou + 1)
        E._dormir = lambda s: self.pausas.append(s)
        E.shutil.which = lambda prog: "/falso/" + prog  # o opencli "instalado"
        return self

    def __exit__(self, *a):
        E.pedir_pagina, E.abrir, E.fechar, E._dormir, E.shutil.which, E.ponte = self.antes


class TestPost(unittest.TestCase):
    ORIGINAL_INCORPORACAO = LI.imagens_por_incorporacao

    def test_01_manifesto_segue_o_padrao(self):
        self.assertEqual(N.validar_manifesto("instagram"), [])

    def test_02_links_de_post_e_reel_sao_dele(self):
        for u in (MAN["exemplo"], "https://instagram.com/reel/ABC123/", "https://www.instagram.com/tv/X_1-a/?igsh=1"):
            self.assertEqual(N.escolher(u), "instagram", u)
        for u in ("https://www.instagram.com/ana/", "https://www.instagram.com/ana/saved/"):
            self.assertIsNone(N.escolher(u), u)

    INFO_REEL = {"_type": "video", "description": "Três jeitos de organizar o que você salva.", "uploader": "Ana Exemplo",
                 "channel": "ana.exemplo", "timestamp": 1796594405, "like_count": 340, "comment_count": 12}
    INFO_CARROSSEL = {"_type": "playlist", "entries": None, "playlist_count": 6, "description": "Salve este carrossel.",
                      "uploader": "Bia", "channel": "bia", "timestamp": 1796594405}

    def trocar(self, info=None, fala=None, sc=None, chave=None, imagens=None, textos=None, ocr=True):
        antes = (LI._ytdlp_info, LI.fala_por_whisper, LI.sc, N.segredo, N.shutil.which,
                 LI.imagens_por_incorporacao, LI.baixar_imagem, LI.ler_texto_da_imagem)
        LI._ytdlp_info = lambda url: info
        LI.fala_por_whisper = lambda url: fala
        LI.imagens_por_incorporacao = lambda url: imagens and [
            i if isinstance(i, dict) else {"url": i, "video": False} for i in imagens]
        LI.baixar_imagem = lambda u: u.encode()
        LI.ler_texto_da_imagem = lambda dados, idiomas: (textos or {}).get(dados.decode())
        self.addCleanup(lambda: setattr(LI, "imagens_por_incorporacao", antes[5]) or setattr(LI, "baixar_imagem", antes[6])
                        or setattr(LI, "ler_texto_da_imagem", antes[7]))
        LI.sc = lambda caminho, **p: sc if caminho == "/v1/instagram/post" else None
        N.segredo = lambda nome: chave
        N.shutil.which = (lambda prog: "/falso/" + prog) if ocr else \
            (lambda prog: None if prog in ("tesseract", "swift") else "/falso/" + prog)  # sem OCR: nem tesseract nem Swift
        self.addCleanup(lambda: setattr(LI, "_ytdlp_info", antes[0]) or setattr(LI, "fala_por_whisper", antes[1])
                        or setattr(LI, "sc", antes[2]) or setattr(N, "segredo", antes[3]) or setattr(N.shutil, "which", antes[4]))

    def test_03_reel_de_graca_pelo_ytdlp_e_whisper(self):
        self.trocar(info=self.INFO_REEL, fala="[0:00] Primeiro, crie uma coleção.")
        res = L.ler("https://www.instagram.com/reel/ABC123/")
        self.assertTrue(res["ok"], res)
        md = L.para_markdown(res)
        self.assertIn("Três jeitos de organizar", md)
        self.assertIn("## Transcrição", md)
        self.assertIn("Ana Exemplo (@ana.exemplo)", md)
        self.assertEqual((res["etapas"]["texto"]["caminho"], res["etapas"]["fala"]["caminho"]), ("yt-dlp", "yt-dlp+whisper"))
        self.assertEqual((L.subpasta(res), L.nome_do_arquivo(res)), ("transcripts", "instagram-ana-exemplo-abc123"))

    def test_04_carrossel_traz_as_imagens_e_o_texto_de_cada_uma(self):
        self.trocar(info=self.INFO_CARROSSEL, imagens=["https://cdn/1.jpg", "https://cdn/2.jpg", "https://cdn/3.jpg"],
                    textos={"https://cdn/1.jpg": "1/3 COMO ORGANIZAR", "https://cdn/3.jpg": "3/3 COMENTE EU QUERO"})
        res = L.ler("https://www.instagram.com/p/XYZ789/")
        self.assertTrue(res["ok"])
        self.assertEqual(res["etapas"]["fala"]["estado"], "pulou")
        self.assertEqual((res["etapas"]["imagens"]["estado"], res["etapas"]["imagens"]["numeros"]),
                         ("ok", {"imagens": 3, "com_texto": 2}))
        md = L.para_markdown(res)
        self.assertIn("## Imagens", md)
        self.assertIn("## Texto das imagens", md)
        self.assertIn("### Imagem 1 de 3\n\n1/3 COMO ORGANIZAR", md)
        self.assertIn("### Imagem 3 de 3\n\n3/3 COMENTE EU QUERO", md)
        self.assertNotIn("### Imagem 2 de 3", md)  # sem texto na imagem: não inventa
        self.assertEqual(L.subpasta(res), "articles")

    def test_04b_sem_tesseract_lista_as_imagens_e_diz_o_que_falta(self):
        self.trocar(info=self.INFO_CARROSSEL, imagens=["https://cdn/1.jpg"], ocr=False)
        res = L.ler("https://www.instagram.com/p/XYZ789/")
        self.assertEqual(res["etapas"]["imagens"]["estado"], "parcial")
        self.assertIn("tesseract", res["etapas"]["imagens"]["motivo"])
        self.assertNotIn("## Texto das imagens", L.para_markdown(res))

    def test_04c_imagens_da_pagina_de_incorporacao(self):
        # trecho no formato da página real: JSON escapado dentro do HTML, um slide de vídeo no meio
        html_ = ('<script>{\\"edge_sidecar_to_children\\":{\\"edges\\":['
                 '{\\"node\\":{\\"is_video\\":false,\\"display_url\\":\\"https:\\\\/\\\\/cdn.net\\\\/a.jpg?k=A\\\\u00253D\\"}},'
                 '{\\"node\\":{\\"is_video\\":true,\\"display_url\\":\\"https:\\\\/\\\\/cdn.net\\\\/v.jpg\\"}},'
                 '{\\"node\\":{\\"is_video\\":false,\\"display_url\\":\\"https:\\\\/\\\\/cdn.net\\\\/b.jpg\\"}}]}}</script>')
        antes = N.abrir
        pedidos = []
        N.abrir = lambda url, *a, **k: (pedidos.append(url), html_.encode())[1]
        try:
            urls = LI.imagens_por_incorporacao("https://www.instagram.com/p/XYZ789/")
        finally:
            N.abrir = antes
        self.assertEqual(pedidos, ["https://www.instagram.com/p/XYZ789/embed/captioned/"])
        self.assertEqual(urls, [{"url": "https://cdn.net/a.jpg?k=A%3D", "video": False},
                                {"url": "https://cdn.net/v.jpg", "video": True},
                                {"url": "https://cdn.net/b.jpg", "video": False}])

    def misto(self, acodec):
        """Como o yt-dlp devolve o carrossel misto: foto vem como None, vídeo com os codecs."""
        return {**self.INFO_CARROSSEL, "playlist_count": 3,
                "entries": [None, {"id": "v", "vcodec": "vp09", "acodec": acodec}, None]}

    SLIDES = [{"url": "https://cdn/1.jpg", "video": False}, {"url": "https://cdn/2.jpg", "video": True},
              {"url": "https://cdn/3.jpg", "video": False}]
    TEXTOS = {"https://cdn/1.jpg": "CAPA", "https://cdn/2.jpg": "PASSO UM", "https://cdn/3.jpg": "FIM"}

    def ouvir(self, resposta):
        antes, pedidos = LI.C.fala_por_whisper, []
        LI.C.fala_por_whisper = lambda url, indice=1, arquivo=None: (pedidos.append(indice), resposta)[1]
        self.addCleanup(lambda: setattr(LI.C, "fala_por_whisper", antes))
        return pedidos

    def test_04e_carrossel_misto_mudo_traz_todos_os_slides(self):
        self.trocar(info=self.misto("none"), imagens=self.SLIDES, textos=self.TEXTOS)
        pedidos = self.ouvir("não era para ouvir")
        res = L.ler("https://www.instagram.com/p/XYZ789/")
        md = L.para_markdown(res)
        self.assertIn("### Imagem 1 de 3\n\nCAPA", md)
        self.assertIn("### Imagem 2 de 3 (capa do vídeo)\n\nPASSO UM", md)
        self.assertIn("### Imagem 3 de 3\n\nFIM", md)
        self.assertEqual((res["etapas"]["imagens"]["estado"], res["etapas"]["fala"]["estado"]), ("ok", "pulou"))
        self.assertEqual((pedidos, L.subpasta(res)), ([], "articles"))

    def test_04f_carrossel_misto_com_som_ouve_o_slide_certo(self):
        self.trocar(info=self.misto("mp4a.40.2"), imagens=self.SLIDES, textos=self.TEXTOS)
        pedidos = self.ouvir("[0:00] Olá.")
        res = L.ler("https://www.instagram.com/p/XYZ789/")
        md = L.para_markdown(res)
        self.assertEqual(pedidos, [2])
        self.assertIn("Slide 2:", md)
        self.assertIn("[0:00] Olá.", md)
        self.assertIn("### Imagem 3 de 3", md)

    def test_04g_carrossel_so_com_musica_nao_e_falha_nem_gasta_credito(self):
        self.trocar(info=self.misto("mp4a.40.2"), imagens=self.SLIDES, textos=self.TEXTOS, chave="chave-de-teste")
        self.ouvir("")
        res = L.ler("https://www.instagram.com/p/XYZ789/")
        self.assertEqual(res["etapas"]["fala"]["estado"], "pulou")
        self.assertNotIn("scrapecreators", [t["caminho"] for t in res["tentativas"]])

    def test_04h_scrapecreators_traz_a_capa_do_slide_em_video(self):
        nos = [{"node": {"is_video": s["video"], "display_url": s["url"]}} for s in self.SLIDES]
        self.trocar(sc={"data": {"xdt_shortcode_media": {"is_video": False, "display_url": "https://cdn/1.jpg",
                                                          "edge_sidecar_to_children": {"edges": nos}}}})
        self.assertEqual(LI.imagens_por_scrapecreators("https://www.instagram.com/p/XYZ789/"), self.SLIDES)

    def test_04d_casos_gravados_de_verdade(self):
        casos = json.loads((PASTA / "testes" / "casos.json").read_text(encoding="utf-8"))["casos"]
        for c in casos:
            with self.subTest(c["nome"]):
                info = json.loads((PASTA / "testes" / c["ytdlp"]).read_text(encoding="utf-8")) if c.get("ytdlp") else None
                gravados = {u: (PASTA / "testes" / f).read_bytes() for u, f in c["gravado"].items()}
                sc = json.loads(gravados.get("https://api.scrapecreators.com/v1/instagram/post", b"null") or b"null")
                self.trocar(info=info, sc=sc, chave="chave-de-teste" if sc else None)
                LI.imagens_por_incorporacao = TestPost.ORIGINAL_INCORPORACAO
                antes = N.abrir
                N.abrir = lambda url, *a, **k: next((v for p, v in gravados.items() if url.startswith(p)), None) or \
                    (_ for _ in ()).throw(AssertionError(f"pedido não gravado: {url}"))
                try:
                    res = L.ler(c["url"])
                finally:
                    N.abrir = antes
                self.assertTrue(res["ok"], res)
                md = L.para_markdown(res)
                for trecho in c["contem"]:
                    self.assertIn(trecho, md)
                for etapa, estado in c["etapas"].items():
                    self.assertEqual(res["etapas"][etapa]["estado"], estado, (etapa, res["etapas"][etapa]))
                if c.get("ytdlp"):
                    self.assertEqual(res["etapas"]["imagens"]["numeros"]["imagens"], 6)

    def test_05_scrapecreators_so_de_reserva(self):
        corpo = json.loads((PASTA / "testes" / "sc-post.json").read_text(encoding="utf-8"))
        self.trocar(info=None, sc=corpo, chave="chave-de-teste")
        res = L.ler(MAN["exemplo"])
        self.assertTrue(res["ok"], res)
        self.assertEqual([(t["caminho"], t["resultado"]) for t in res["tentativas"]],
                         [("yt-dlp", "falhou"), ("scrapecreators", "ok")])
        md = L.para_markdown(res)
        caso = next(c for c in json.loads((PASTA / "testes" / "casos.json").read_text(encoding="utf-8"))["casos"]
                    if "ScrapeCreators" in c["nome"])
        for trecho in caso["contem"]:
            self.assertIn(trecho, md)

    def test_06_fala_que_falha_fica_parcial_sem_inventar(self):
        self.trocar(info=self.INFO_REEL, fala=None)
        res = L.ler("https://www.instagram.com/reel/ABC123/")
        self.assertTrue(res["ok"])
        self.assertEqual(res["etapas"]["fala"]["estado"], "falhou")
        self.assertNotIn("## Transcrição", L.para_markdown(res))

    def test_07_nada_veio_falha_com_motivo(self):
        self.trocar(info=None, chave=None)
        res = L.ler(MAN["exemplo"])
        self.assertFalse(res["ok"])
        self.assertEqual(res["texto"], "")


class TestSalvos(unittest.TestCase):
    def setUp(self):
        self.config_antes = usar_config()
        self.root = Path(tempfile.mkdtemp())
        ligar()

    def tearDown(self):
        desligar()
        N.CONFIG = self.config_antes

    def test_10_desligado_nao_abre_o_chrome(self):
        desligar()
        with Chrome([pagina(["a"])]) as c:
            r = E.listar(self.root)
        self.assertEqual((r["parou"]["tipo"], c.abriu, c.pedidos), ("desligado", 0, []))
        self.assertFalse((self.root / ".wiki" / "instagram-entrada.json").exists())

    def test_11_primeira_rodada_so_marca_o_que_ja_esta_salvo(self):
        with Chrome([pagina(["c3", "c2", "c1"])]) as c:
            r = E.listar(self.root)
        self.assertEqual((r["quantos"], r["primeira"], len(c.pedidos)), (0, True, 1))
        self.assertEqual(E.estado(self.root)["vistos"], ["c3", "c2", "c1"])
        self.assertEqual(c.fechou, 1)

    def test_12_traz_so_os_novos_e_para_no_primeiro_visto(self):
        E.marcar_vistos(self.root, ["c2", "c1"])
        with Chrome([pagina(["c5", "c4", "c3", "c2", "c1"])]) as c:
            r = E.listar(self.root)
        self.assertEqual([n["codigo"] for n in r["novos"]], ["c5", "c4", "c3"])
        self.assertEqual(r["novos"][0]["url"], "https://www.instagram.com/p/c5/")
        self.assertEqual(len(c.pedidos), 1)  # achou um visto: não pede a próxima página
        self.assertEqual(E.estado(self.root)["vistos"][:3], ["c5", "c4", "c3"])

    def test_13_no_maximo_3_paginas_com_pausa_entre_elas(self):
        E.marcar_vistos(self.root, ["velho"])
        paginas = [pagina([f"p{i}a", f"p{i}b"]) for i in range(5)]
        with Chrome(paginas) as c:
            r = E.listar(self.root)
        self.assertEqual(len(c.pedidos), 3)
        self.assertEqual(c.pedidos[1][1], "cursor")
        pausas = c.pausas[1:]  # a primeira é a espera depois de abrir a página
        self.assertEqual(len(pausas), 2)
        self.assertTrue(all(3 <= p <= 6.5 for p in pausas), pausas)
        self.assertEqual(r["quantos"], 6)

    def test_14_aviso_do_instagram_para_e_pausa_dobrando(self):
        E.marcar_vistos(self.root, ["velho"])
        with Chrome([{"status": 429, "erro": "Please wait a few minutes before you try again."}]):
            r = E.listar(self.root)
        self.assertEqual((r["parou"]["tipo"], r["parou"]["pausa_horas"]), ("limite", 12))
        with Chrome([pagina(["novo"])]) as c:  # ainda em pausa: nem abre o Chrome
            r2 = E.listar(self.root)
        self.assertEqual((r2["parou"]["tipo"], c.abriu), ("pausa", 0))
        e = E.estado(self.root)
        e["pausado_ate"] = "2000-01-01T00:00:00"
        E._gravar(self.root, e)
        with Chrome([{"status": 200, "status_ig": "fail", "erro": "checkpoint_required"}]):
            r3 = E.listar(self.root)
        self.assertEqual((r3["parou"]["tipo"], r3["parou"]["pausa_horas"]), ("confirmar", 24))
        self.assertEqual(E.estado(self.root)["vistos"], ["velho"])  # nada novo marcado num bloqueio

    def test_15_login_e_pausa_maxima(self):
        E.marcar_vistos(self.root, ["velho"])
        e = E.estado(self.root)
        e["avisos_seguidos"] = 5
        E._gravar(self.root, e)
        with Chrome([{"status": 200, "erro": "", "final": "https://www.instagram.com/accounts/login/"}]):
            r = E.listar(self.root)
        self.assertEqual((r["parou"]["tipo"], r["parou"]["pausa_horas"]), ("login", 72))

    def test_16_colecao_vem_da_configuracao_e_do_link(self):
        self.assertEqual(E.colecao_da_url("https://www.instagram.com/thales/saved/wiki/18012345678901234/"),
                         "18012345678901234")
        self.assertIsNone(E.colecao_da_url("https://www.instagram.com/thales/saved/"))
        ligar("18012345678901234")
        with Chrome([pagina(["x"])]) as c:
            E.listar(self.root)
        self.assertEqual(c.pedidos[0], ("18012345678901234", None))
        js = E._js_pagina("18012345678901234", "abc")
        self.assertIn('"/api/v1/feed/collection/18012345678901234/posts/"', js)
        self.assertIn('"abc"', js)
        self.assertIn('"/api/v1/feed/saved/posts/"', E._js_pagina(None, None))

    def test_16b_sem_a_extensao_nao_abre_e_avisa_sem_pausar(self):
        E.marcar_vistos(self.root, ["velho"])
        with Chrome([pagina(["novo"])], ponte_ok=False) as c:
            r = E.listar(self.root)
        self.assertEqual((r["parou"]["tipo"], c.abriu, c.pedidos), ("extensao", 0, []))
        self.assertIsNone(E.estado(self.root).get("pausado_ate"))  # não é aviso do Instagram: não pausa
        self.assertIn("OpenCLI", r["parou"]["motivo"])

    def test_17_o_js_so_le(self):
        js = E._js_pagina(None, None)
        self.assertNotIn("POST", js.upper().replace("POSTS", ""))
        for proibido in ("unsave", "like", "follow", "comment"):
            self.assertNotIn(proibido, js.lower())


class TestExportacao(unittest.TestCase):
    ANTIGO = {"saved_saved_media": [
        {"title": "ana", "string_map_data": {"Saved on": {"href": "https://www.instagram.com/p/AAA111/", "timestamp": 1700000000}}},
        {"title": "bia", "string_map_data": {"Salvo em": {"href": "https://www.instagram.com/reel/BBB222/", "timestamp": 1790000000}}},
        {"title": "ana", "string_map_data": {"Saved on": {"href": "https://www.instagram.com/p/AAA111/", "timestamp": 1700000000}}}]}
    NOVO = [{"timestamp": 1795000000, "label_values": [{"label": "URL", "href": "https://www.instagram.com/p/CCC333/"},
                                                       {"label": "Username", "value": "caio"}]}]

    def test_20_formato_antigo_em_qualquer_idioma_sem_repetir(self):
        arq = Path(tempfile.mkdtemp()) / "saved_posts.json"
        arq.write_text(json.dumps(self.ANTIGO), encoding="utf-8")
        posts = X.ler(arq)
        self.assertEqual([p["codigo"] for p in posts], ["BBB222", "AAA111"])  # o salvo mais recente primeiro
        self.assertEqual(posts[0]["autor"], "bia")
        self.assertRegex(posts[0]["salvo_em"], r"^\d{4}-\d{2}-\d{2}$")

    def test_21_formato_novo_e_zip(self):
        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w") as z:
            z.writestr("your_instagram_activity/saved/saved_posts.json", json.dumps(self.NOVO))
        arq = Path(tempfile.mkdtemp()) / "instagram.zip"
        arq.write_bytes(zbuf.getvalue())
        posts = X.ler(arq)
        self.assertEqual([(p["codigo"], p["autor"]) for p in posts], [("CCC333", "caio")])

    def test_22_zip_sem_salvos_explica(self):
        arq = Path(tempfile.mkdtemp()) / "x.zip"
        with zipfile.ZipFile(arq, "w") as z:
            z.writestr("outra/coisa.json", "{}")
        with self.assertRaises(FileNotFoundError) as e:
            X.ler(arq)
        self.assertIn("Salvos", str(e.exception))


class TestRotina(unittest.TestCase):
    def setUp(self):
        self.config_antes = usar_config()
        self.root = Path(tempfile.mkdtemp())
        (self.root / "raw" / "articles").mkdir(parents=True)
        ligar()
        self.antes = R.capturar

    def tearDown(self):
        R.capturar = self.antes
        desligar()
        N.CONFIG = self.config_antes

    def test_30_rodada_captura_os_novos_e_avisa(self):
        E.marcar_vistos(self.root, ["velho"])
        capturados = []

        def cap(root, url):
            capturados.append(url)
            p = self.root / "raw" / "articles" / f"{url.rstrip('/').rsplit('/', 1)[-1]}.md"
            p.write_text("x", encoding="utf-8")
            return {"ok": True, "path": str(p), "ja_existia": False}
        R.capturar = cap
        R._dormir = lambda s: None
        with Chrome([pagina(["n2", "n1", "velho"])]):
            resumo = R.rodar(self.root)
        self.assertEqual((resumo["novos"], resumo["capturados"]), (2, 2))
        self.assertEqual(capturados, ["https://www.instagram.com/p/n2/", "https://www.instagram.com/p/n1/"])
        texto = "\n".join(R.texto_dos_avisos(R.avisos(self.root)))
        self.assertIn("## Do Instagram", texto)
        self.assertIn("2 salvo(s) do Instagram esperando virar página", texto)

    def test_31_aviso_de_confirmar_vira_tarefa_do_dono(self):
        E.marcar_vistos(self.root, ["velho"])
        R.capturar = lambda root, url: self.fail("bloqueado: não captura nada")
        with Chrome([{"status": 400, "erro": "challenge_required"}]):
            R.rodar(self.root)
        a = R.avisos(self.root)
        self.assertEqual(a["fazer"][0]["tipo"], "confirmar")
        self.assertIn("confirme", "\n".join(R.texto_dos_avisos(a)))

    def test_32_revisao_so_mostra_quando_ja_rodou(self):
        self.assertFalse(N.em_uso(self.root, "instagram"))
        with Chrome([pagina(["a"])]):
            R.rodar(self.root)
        self.assertTrue(N.em_uso(self.root, "instagram"))
        self.assertIn("Primeira rodada", "\n".join(R.texto_dos_avisos(R.avisos(self.root))))

    def test_33_parada_ha_mais_de_36_horas(self):
        with Chrome([pagina(["a"])]):
            R.rodar(self.root)
        depois = dt.datetime.now() + dt.timedelta(hours=40)
        self.assertTrue(any(s["tipo"] == "parada" for s in R.avisos(self.root, depois)["saber"]))


if __name__ == "__main__":
    unittest.main()
