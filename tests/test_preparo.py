"""O preparo (wiki_preparar.py): confere programas, chaves e autorizações de cada conector antes de usar.
Sem internet e sem o cofre do dono: as chaves, as APIs e o Chrome são trocados aqui."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
os.environ["WIKI_CONECTORES_CONFIG"] = str(HERE / "nao-existe.json")
os.environ["WIKI_EXECUTORES_CONFIG"] = str(HERE / "nao-existe.json")
os.environ["WIKI_SEGREDOS_COFRE"] = "arquivo"
os.environ.setdefault("WIKI_SEGREDOS_DIR", tempfile.mkdtemp())
import wiki_preparar as WP  # noqa: E402
from conectores import nucleo as N  # noqa: E402
from conectores import preparo as P  # noqa: E402
from conectores.instagram import entrada as IE  # noqa: E402
from conectores.instagram import preparo as IP  # noqa: E402
from conectores.x import entrada as XE  # noqa: E402
from conectores.x import preparo as XP  # noqa: E402
from conectores.youtube import entrada as YE  # noqa: E402
from conectores.youtube import preparo as YP  # noqa: E402

SEGREDO_FALSO = "valor-secreto-que-nunca-aparece-123"


def http(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://api.example.com", code, "recusado", {}, None)


class Troca(unittest.TestCase):
    def trocar(self, chaves=(), ligado=()):
        antes = (N.segredo, N.ligado, XE.eu, YE.api, IE.ponte, WP.agendamento)
        WP.agendamento = lambda nome, wiki: []  # não lê o agendamento de verdade deste Mac
        N.segredo = lambda nome: SEGREDO_FALSO if nome in chaves else None
        N.ligado = lambda conector, chave: f"{conector}:{chave}" in ligado

        def volta():
            N.segredo, N.ligado, XE.eu, YE.api, IE.ponte, WP.agendamento = antes
        self.addCleanup(volta)


class TestPreparoGeral(Troca):
    def test_01_passa_por_todos_os_conectores_sem_rede(self):
        self.trocar(chaves={"X_CLIENT_ID", "X_OAUTH_TOKEN"})
        r = WP.preparar(ao_vivo=False)
        for nome in N.conectores():
            self.assertIn(f"conector {nome}", r["grupos"])
        self.assertIn("executores", r["grupos"])
        for itens in r["grupos"].values():
            for i in itens:
                self.assertEqual(set(i), {"item", "estado", "detalhe", "como"})
                self.assertIn(i["estado"], ("ok", "falta", "vencida", "opcional", "sem_teste"))

    def test_02_nunca_mostra_o_valor_de_uma_chave(self):
        self.trocar(chaves={"X_CLIENT_ID", "X_OAUTH_TOKEN", "SCRAPECREATORS_API_KEY", "GMAIL_OAUTH_TOKEN"})
        texto = WP.em_texto(WP.preparar(ao_vivo=False))
        self.assertNotIn(SEGREDO_FALSO, texto)

    def test_03_o_que_precisa_do_dono_vai_para_a_lista_e_muda_a_saida(self):
        self.trocar(chaves={"X_CLIENT_ID"})  # app sem autorização: precisa do dono
        r = WP.preparar(ao_vivo=False, so="x")
        nomes = [i["item"] for i in r["precisa_de_voce"]]
        self.assertIn(XP.ITEM_X, nomes)
        self.assertIn("Precisa de você", WP.em_texto(r))

    def test_04_preparo_de_conector_que_quebra_vira_item(self):
        self.trocar()
        antes = XP.conferir
        XP.conferir = lambda ao_vivo=True: 1 / 0
        self.addCleanup(lambda: setattr(XP, "conferir", antes))
        itens = P.conferir("x", ao_vivo=False)
        self.assertTrue(any(i["estado"] == "sem_teste" and "falhou" in i["detalhe"] for i in itens))


class TestX(Troca):
    def estado(self, **kw) -> str:
        return XP._autorizacao(kw.pop("ao_vivo", True))["estado"]

    def test_10_sem_app_e_opcional(self):
        self.trocar()
        self.assertEqual(self.estado(), "opcional")

    def test_11_app_sem_autorizacao_falta(self):
        self.trocar(chaves={"X_CLIENT_ID"})
        self.assertEqual(self.estado(), "falta")

    def test_12_autorizacao_recusada_esta_vencida(self):
        self.trocar(chaves={"X_CLIENT_ID", "X_OAUTH_TOKEN"})
        XE.eu = lambda: (_ for _ in ()).throw(http(401))
        self.assertEqual(self.estado(), "vencida")

    def test_13_sem_rede_nao_vira_falta(self):
        self.trocar(chaves={"X_CLIENT_ID", "X_OAUTH_TOKEN"})
        XE.eu = lambda: (_ for _ in ()).throw(urllib.error.URLError("sem rede"))
        self.assertEqual(self.estado(), "sem_teste")

    def test_14_funcionando_diz_a_conta(self):
        self.trocar(chaves={"X_CLIENT_ID", "X_OAUTH_TOKEN"})
        XE.eu = lambda: {"username": "exemplo"}
        i = XP._autorizacao(True)
        self.assertEqual((i["estado"], i["detalhe"]), ("ok", "funcionando, como @exemplo"))

    def test_15_gmail_so_falta_quando_o_cadastro_de_email_esta_ligado(self):
        self.trocar()
        self.assertEqual(XP._gmail(True)["estado"], "opcional")
        self.trocar(ligado={"x:isca.cadastrar_email"})
        self.assertEqual(XP._gmail(True)["estado"], "falta")


class TestYoutube(Troca):
    def test_20_recusas_da_api(self):
        self.trocar(chaves={"GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "YOUTUBE_OAUTH_TOKEN"})
        for tipo, esperado in (("autorizar", "vencida"), ("desligada", "falta"), ("cota", "sem_teste")):
            YE.api = lambda c, p, t=tipo: (_ for _ in ()).throw(YE.Recusa(t, "motivo"))
            self.assertEqual(YP.conferir(True)[0]["estado"], esperado, tipo)

    def test_21_funcionando(self):
        self.trocar(chaves={"GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "YOUTUBE_OAUTH_TOKEN"})
        YE.api = lambda c, p: {"items": [{"id": "UC1"}]}
        self.assertEqual(YP.conferir(True)[0]["estado"], "ok")

    def test_22_sem_token_falta(self):
        self.trocar(chaves={"GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET"})
        self.assertEqual(YP.conferir(True)[0]["estado"], "falta")


class TestInstagram(Troca):
    def test_30_desligado_e_opcional(self):
        self.trocar()
        self.assertEqual(IP.conferir(True)[0]["estado"], "opcional")

    def test_31_ligado_sem_chrome_falta(self):
        self.trocar(ligado={"instagram:salvos.ler_pelo_chrome"})
        IE.ponte = lambda: {"ok": False, "motivo": "a extensão OpenCLI não está ligada no Chrome"}
        self.assertEqual(IP.conferir(True)[0]["estado"], "falta")

    def test_32_ligado_e_pronto(self):
        self.trocar(ligado={"instagram:salvos.ler_pelo_chrome"})
        IE.ponte = lambda: {"ok": True, "motivo": ""}
        self.assertEqual(IP.conferir(True)[0]["estado"], "ok")


if __name__ == "__main__":
    unittest.main()
