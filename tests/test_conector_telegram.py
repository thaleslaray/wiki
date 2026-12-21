"""Conector telegram: o post público de canal (página de incorporação) e as Mensagens salvas do dono (Telethon).
Sem internet: a rede e a ponte com a Telethon são trocadas por respostas gravadas ou montadas aqui."""
from __future__ import annotations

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
from conectores import nucleo as N  # noqa: E402
from conectores.telegram import entrada as E  # noqa: E402
from conectores.telegram import ler as L  # noqa: E402
from conectores.telegram import rotina as R  # noqa: E402

PASTA = S / "conectores" / "telegram"
MAN = N.carregar_manifesto("telegram")
CASOS = json.loads((PASTA / "testes" / "casos.json").read_text(encoding="utf-8"))["casos"]


class TestPost(unittest.TestCase):
    def setUp(self):
        antes = N.abrir
        self.addCleanup(lambda: setattr(N, "abrir", antes))

    def test_01_manifesto_segue_o_padrao(self):
        self.assertEqual(N.validar_manifesto("telegram"), [])

    def test_02_links_de_post(self):
        for u in (MAN["exemplo"], "https://t.me/s/telegram/310", "https://telegram.me/durov/43"):
            self.assertEqual(N.escolher(u), "telegram", u)
        for u in ("https://t.me/telegram", "https://t.me/+AbCdEf", "https://t.me/c/123/45"):
            self.assertIsNone(N.escolher(u), u)

    def test_03_casos_gravados_de_verdade(self):
        for c in CASOS:
            with self.subTest(c["nome"]):
                gravados = {u: (PASTA / "testes" / f).read_bytes() for u, f in c["gravado"].items()}
                N.abrir = lambda url, *a, **k: next(v for p, v in gravados.items() if url.startswith(p))
                res = L.ler(c["url"])
                self.assertTrue(res["ok"], res)
                md = L.para_markdown(res)
                for trecho in c["contem"]:
                    self.assertIn(trecho, md)
                for etapa, estado in c["etapas"].items():
                    self.assertEqual(res["etapas"][etapa]["estado"], estado)
                self.assertEqual(L.nome_do_arquivo(res), "telegram-telegram-310")

    def test_04_post_de_outro_canal_nao_vale(self):
        N.abrir = lambda url, *a, **k: (PASTA / "testes" / "post-telegram-310.html").read_bytes()
        res = L.ler("https://t.me/outrocanal/999")
        self.assertFalse(res["ok"])
        self.assertEqual(res["etapas"]["texto"]["estado"], "falhou")


class TestSalvos(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        antes = (E.ponte, N.segredo, N.shutil.which)
        self.addCleanup(lambda: (setattr(E, "ponte", antes[0]), setattr(N, "segredo", antes[1]),
                                 setattr(N.shutil, "which", antes[2])))
        N.segredo = lambda nome: "x"  # app e sessão "no cofre"
        N.shutil.which = lambda prog: "/falso/" + prog
        self.pedidos = []

    def respostas(self, *rs):
        fila = list(rs)

        def ponte(*args, **k):
            self.pedidos.append(args)
            r = fila.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        E.ponte = ponte

    @staticmethod
    def msgs(*itens):
        return {"ok": True, "mensagens": [{"id": i, "data": "2026-12-20T10:00:00+00:00", "texto": f"nota {i}",
                                           "urls": urls, "encaminhada": False} for i, urls in itens]}

    def test_10_primeira_rodada_so_marca(self):
        self.respostas(self.msgs((50, ["https://x.com/a/status/1"])))
        r = E.listar(self.root)
        self.assertEqual((r["quantos"], r["primeira"]), (0, True))
        self.assertEqual(self.pedidos[0], ("ler", "--min-id", "0", "--limite", "1"))
        self.assertEqual(E.estado(self.root)["ultimo_id"], 50)

    def test_11_so_o_novo_sem_repetir_e_sem_convite(self):
        E._gravar(self.root, {"ultimo_id": 50})
        self.respostas(self.msgs((53, ["https://x.com/a/status/2", "https://t.me/+convite"]),
                                 (52, ["https://x.com/a/status/2"]), (51, ["https://github.com/a/b"])))
        r = E.listar(self.root)
        self.assertEqual([n["url"] for n in r["novos"]], ["https://x.com/a/status/2", "https://github.com/a/b"])
        self.assertEqual(r["novos"][0]["salvo_em"], "2026-12-20")
        self.assertEqual(self.pedidos[0][:3], ("ler", "--min-id", "50"))
        self.assertEqual(E.estado(self.root)["ultimo_id"], 53)

    def test_12_sem_login_pede_e_nao_chama_a_ponte(self):
        N.segredo = lambda nome: None if nome == "TELEGRAM_SESSAO" else "x"
        self.respostas()
        r = E.listar(self.root)
        self.assertEqual((r["parou"]["tipo"], self.pedidos), ("autorizar", []))

    def test_13_sessao_que_caiu_vira_aviso_e_nao_perde_o_lugar(self):
        E._gravar(self.root, {"ultimo_id": 50})
        self.respostas({"ok": False, "tipo": "autorizar", "motivo": "a sessão do Telegram não vale mais"})
        R.rodar(self.root)
        self.assertEqual(E.estado(self.root)["ultima"]["parou"]["tipo"], "autorizar")
        self.assertEqual(E.estado(self.root)["ultimo_id"], 50)
        a = R.avisos(self.root)
        self.assertIn("autoriza o Telegram", "\n".join(R.texto_dos_avisos(a)))

    def test_14_rodada_captura_e_avisa(self):
        E._gravar(self.root, {"ultimo_id": 50})
        (self.root / "raw").mkdir()
        self.respostas(self.msgs((52, ["https://x.com/a/status/2"]), (51, ["https://github.com/a/b"])))
        antes = (R.capturar, R._dormir)
        self.addCleanup(lambda: (setattr(R, "capturar", antes[0]), setattr(R, "_dormir", antes[1])))
        R._dormir = lambda s: None

        def cap(root, url):
            p = self.root / "raw" / f"{len(url)}.md"
            p.write_text("x", encoding="utf-8")
            return {"ok": True, "path": str(p), "ja_existia": False}
        R.capturar = cap
        resumo = R.rodar(self.root)
        self.assertEqual((resumo["novos"], resumo["capturados"]), (2, 2))
        texto = "\n".join(R.texto_dos_avisos(R.avisos(self.root)))
        self.assertIn("## Do Telegram", texto)
        self.assertIn("2 link(s) do Telegram esperando virar página", texto)

    def test_15_importar_do_grid_guarda_no_cofre_sem_imprimir(self):
        pasta = Path(tempfile.mkdtemp())
        (pasta / "captura_telegram.py").write_text('API_ID = 123\nAPI_HASH = "abc"\n', encoding="utf-8")
        guardados = {}
        antes = E._guardar
        self.addCleanup(lambda: setattr(E, "_guardar", antes))
        E._guardar = lambda nome, valor: guardados.__setitem__(nome, valor)
        self.respostas({"ok": True, "sessao": "SESSAO"})
        self.assertEqual(E.importar_do_grid(pasta), {"ok": True})
        self.assertEqual(guardados, {"TELEGRAM_API_ID": "123", "TELEGRAM_API_HASH": "abc", "TELEGRAM_SESSAO": "SESSAO"})
        self.assertEqual(self.pedidos[0][0], "importar")


    def test_16_preparo_diz_o_que_falta_sem_rede(self):
        from conectores.telegram import preparo as PR
        N.segredo = lambda nome: None
        self.assertEqual(PR.conferir(ao_vivo=True)[0]["estado"], "falta")
        N.segredo = lambda nome: "x"
        self.respostas({"ok": False})
        self.assertEqual(PR.conferir(ao_vivo=True)[0]["estado"], "vencida")
        self.assertEqual(PR.conferir(ao_vivo=False)[0]["estado"], "ok")


if __name__ == "__main__":
    unittest.main()
