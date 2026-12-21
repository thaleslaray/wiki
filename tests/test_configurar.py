"""O cardápio (wiki_configurar.py): o que o wiki lê sem configurar nada e o que dá para ligar, numerado.
Sem rede e sem a configuração do dono: chaves, opções, agendamento e executores são trocados aqui."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
os.environ["WIKI_CONECTORES_CONFIG"] = str(HERE / "nao-existe.json")
os.environ["WIKI_EXECUTORES_CONFIG"] = str(HERE / "nao-existe.json")
os.environ["WIKI_SEGREDOS_COFRE"] = "arquivo"
os.environ.setdefault("WIKI_SEGREDOS_DIR", tempfile.mkdtemp())
import wiki_configurar as C  # noqa: E402
from conectores import nucleo as N  # noqa: E402

SEGREDO_FALSO = "valor-secreto-que-nunca-aparece-456"


class Troca(unittest.TestCase):
    def trocar(self, chaves=(), ligado=(), agendada=False, executores=()):
        antes = (N.segredo, N.ligado, C._agendada, C.EX.executores, C.EX.validar_manifesto, C.EX.carregar_manifesto,
                 C.EX.ligado)
        N.segredo = lambda nome: SEGREDO_FALSO if nome in chaves else None
        N.ligado = lambda conector, chave: f"{conector}:{chave}" in ligado
        C._agendada = lambda nome: agendada
        C.EX.executores = lambda: list(executores)
        C.EX.validar_manifesto = lambda nome: []
        C.EX.carregar_manifesto = lambda nome: {"decisao": "testar", "descricao": "faz uma prova", "custo": "grátis",
                                                "age_fora": ["abre um PR"]}
        C.EX.ligado = lambda nome: False

        def volta():
            (N.segredo, N.ligado, C._agendada, C.EX.executores, C.EX.validar_manifesto, C.EX.carregar_manifesto,
             C.EX.ligado) = antes
        self.addCleanup(volta)


class TestCardapio(Troca):
    def test_01_aluno_novo_ve_tudo_que_da_para_ligar_numerado(self):
        self.trocar()
        c = C.cardapio()
        nums = [p["numero"] for p in c["da_para_ligar"]]
        self.assertEqual(nums, list(range(1, len(nums) + 1)))
        conectores = {p["conector"] for p in c["da_para_ligar"]}
        for nome in ("x", "youtube", "telegram", "instagram"):
            self.assertIn(nome, conectores)
        for p in c["da_para_ligar"]:
            self.assertTrue(p["o_que"] and p["como"] and "custo" in p, p)
        self.assertEqual(len(c["pronto_sem_configurar"]), len(N.conectores()))

    def test_02_salvos_e_curtidas_do_x_sao_um_item_so(self):
        self.trocar()
        x = [p for p in C.cardapio()["da_para_ligar"] if p["conector"] == "x" and p["tipo"] == "entrada"]
        self.assertEqual(len(x), 1)
        self.assertEqual(sorted(x[0]["tipos"]), ["curtidas", "salvos"])

    def test_03_exportacao_do_instagram_e_coisa_de_uma_vez(self):
        self.trocar()
        c = C.cardapio()
        self.assertTrue(any(p["conector"] == "instagram" for p in c["uma_vez"]))
        self.assertFalse(any(p["tipo"] == "uma_vez" for p in c["da_para_ligar"]))

    def test_04_o_que_tem_chave_ou_opcao_ligada_sai_da_lista(self):
        self.trocar(chaves={"X_CLIENT_ID"}, ligado={"x:isca.ler_dm"})
        c = C.cardapio()
        ligados = {(p["conector"], p["tipo"], p["o_que"][:20]) for p in c["ja_ligado"]}
        self.assertTrue(any(k[0] == "x" and k[1] == "entrada" for k in ligados))
        self.assertTrue(any(k[0] == "x" and k[1] == "acao" and "post isca: ler a DM" in k[2] for k in ligados))
        self.assertFalse(any(p["conector"] == "x" and p["tipo"] == "entrada" for p in c["da_para_ligar"]))

    def test_05_rodada_da_noite_aparece_quando_nao_esta_agendada(self):
        self.trocar(agendada=False)
        self.assertTrue(any(p["tipo"] == "rodada" for p in C.cardapio()["da_para_ligar"]))
        self.trocar(agendada=True)
        self.assertFalse(any(p["tipo"] == "rodada" for p in C.cardapio()["da_para_ligar"]))

    def test_06_executor_desligado_vem_por_ultimo_e_diz_o_que_faz_fora(self):
        self.trocar(executores=["prova"])
        lista = C.cardapio()["da_para_ligar"]
        self.assertEqual(lista[-1]["tipo"], "executor")
        self.assertIn("Fora do wiki: abre um PR", C.em_texto(C.cardapio()))

    def test_07_nunca_mostra_o_valor_de_uma_chave(self):
        self.trocar(chaves={"X_CLIENT_ID", "SCRAPECREATORS_API_KEY", "TELEGRAM_SESSAO"})
        self.assertNotIn(SEGREDO_FALSO, C.em_texto(C.cardapio(), todos=True))

    def test_08_texto_pergunta_pelos_numeros_e_aponta_o_preparo(self):
        self.trocar()
        t = C.em_texto(C.cardapio())
        self.assertIn("diga os números", t)
        self.assertIn("está tudo pronto para usar?", t)

    def test_09_texto_sempre_mostra_o_que_ja_esta_ligado_por_conector(self):
        self.trocar(chaves={"X_CLIENT_ID"}, ligado={"x:isca.ler_dm"}, agendada=True)
        t = C.em_texto(C.cardapio())
        self.assertIn("Já ligado neste computador:", t)
        linha_x = next(linha for linha in t.splitlines() if linha.startswith("- Posts do X:") and "trazer sozinho" in linha)
        self.assertIn("salvos e curtidas", linha_x)
        self.assertIn("post isca (ler dm)", linha_x)
        self.assertIn("rodada da noite", linha_x)

    def test_10_executor_ligado_aparece_no_que_ja_esta_ligado(self):
        self.trocar(executores=["prova"])
        C.EX.ligado = lambda nome: True
        t = C.em_texto(C.cardapio())
        self.assertIn('- Executor prova: ligado, quando você decide "testar"', t)

    def test_11_sem_nada_ligado_diz_nada_ainda(self):
        self.trocar()
        antes = C.shutil.which
        C.shutil.which = lambda prog: None
        self.addCleanup(lambda: setattr(C.shutil, "which", antes))
        self.assertIn("- nada ainda", C.em_texto(C.cardapio()))


if __name__ == "__main__":
    unittest.main()
