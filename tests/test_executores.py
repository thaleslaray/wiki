"""O padrão dos executores: manifesto, descoberta, ligação pelo dono, o chamador e a pasta-modelo. Sem internet."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
os.environ["WIKI_SCRIPTS"] = str(S)
os.environ["WIKI_SEGREDOS_COFRE"] = "arquivo"
os.environ.setdefault("WIKI_SEGREDOS_DIR", tempfile.mkdtemp())
os.environ["WIKI_EXECUTORES_CONFIG"] = str(HERE / "nao-existe.json")
from executores import nucleo as E  # noqa: E402

MODELO = S / "executores" / "_modelo"
_spec = importlib.util.spec_from_file_location("teste_do_modelo", MODELO / "teste_executor.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
TestPastaModelo = _mod.TestExecutor  # a pasta-modelo passa nos próprios testes: o ponto de partida não apodrece
wiki = _mod.wiki


class Config:
    """Uma configuração do dono de mentira, com executores de fora copiados da pasta-modelo."""

    def __init__(self, **executores):
        self.tmp = Path(tempfile.mkdtemp())
        dados = {}
        for nome, opcoes in executores.items():
            pasta = self.tmp / nome
            shutil.copytree(MODELO, pasta, ignore=shutil.ignore_patterns("__pycache__"))
            man = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
            man.update({"nome": nome, **opcoes.pop("manifesto", {})})
            (pasta / "manifesto.json").write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")
            dados[nome] = {"pasta": str(pasta), **opcoes}
        self.arquivo = self.tmp / "executores.json"
        self.arquivo.write_text(json.dumps(dados), encoding="utf-8")

    def __enter__(self):
        self.antes = os.environ["WIKI_EXECUTORES_CONFIG"]
        os.environ["WIKI_EXECUTORES_CONFIG"] = str(self.arquivo)
        return self

    def __exit__(self, *a):
        os.environ["WIKI_EXECUTORES_CONFIG"] = self.antes

    def manifesto(self, nome, **troca):
        p = self.tmp / nome / "manifesto.json"
        man = json.loads(p.read_text(encoding="utf-8"))
        for k, v in troca.items():
            man.pop(k, None) if v is None else man.__setitem__(k, v)
        p.write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")


def script(nome, *args):
    return subprocess.run([sys.executable, str(S / "executores" / nome), *args], capture_output=True, text=True,
                          encoding="utf-8", env={**os.environ})


class TestPadrao(unittest.TestCase):
    def test_01_sem_configuracao_nao_ha_executor_ligado(self):
        self.assertEqual(E.ligados(), [])
        self.assertNotIn("_modelo", E.executores())
        self.assertEqual(script("doctor.py", "--ligados").stdout, "")

    def test_02_executor_de_fora_e_achado_pela_pasta_e_nasce_desligado(self):
        with Config(prova={}):
            self.assertEqual(E.executores(), ["prova"])
            self.assertEqual(E.validar_manifesto("prova"), [])
            self.assertFalse(E.ligado("prova"))
            r = script("rodar.py", "prova", "estado")
            self.assertEqual(r.returncode, 1)
            self.assertIn("está desligado. Quem liga é o dono", r.stderr)

    def test_03_ligado_so_com_true_de_verdade(self):
        for valor in ("true", 1, "sim", None):
            with Config(prova={"ligado": valor}):
                self.assertFalse(E.ligado("prova"), valor)
        with Config(prova={"ligado": True}):
            self.assertEqual(E.ligados(), ["prova"])
            self.assertEqual(E.da_decisao("aprofundar"), "prova")
            self.assertIsNone(E.da_decisao("testar"))

    def test_04_manifesto_fora_do_padrao_e_acusado_campo_a_campo(self):
        casos = {"decisao": ("guardar", "não é uma de"), "campo": ("decisao", "campo do dono"),
                 "secao": ("Resultado", "começando por '## '"), "custo": ("", "custo: vazio"),
                 "comandos": ({"lancar": "x", "estado": "y"}, "comandos: falta acompanhar"),
                 "age_fora": (None, "falta o campo age_fora"), "surpresa": (1, "campo desconhecido surpresa"),
                 "testes": ("testes/nao-ha.json", "não existe testes/nao-ha.json")}
        for campo, (valor, esperado) in casos.items():
            with self.subTest(campo), Config(prova={"ligado": True}) as c:
                c.manifesto("prova", **{campo: valor})
                self.assertTrue(any(esperado in e for e in E.validar_manifesto("prova")), E.validar_manifesto("prova"))
                self.assertEqual(E.ligados(), [])  # fora do padrão não roda, mesmo ligado
                self.assertEqual(script("rodar.py", "prova", "estado").returncode, 1)

    def test_05_executor_que_so_escreve_no_wiki_declara_lista_vazia(self):
        with Config(prova={}) as c:
            c.manifesto("prova", age_fora=[])
            self.assertEqual(E.validar_manifesto("prova"), [])

    def test_06_falta_o_script_ou_o_leiame(self):
        with Config(prova={}) as c:
            (c.tmp / "prova" / "executar.py").unlink()
            self.assertIn("falta o arquivo executar.py", E.validar_manifesto("prova"))

    def test_07_o_chamador_roda_o_executor_ligado(self):
        root = wiki("aprofundar")
        with Config(prova={"ligado": True}):
            r = script("rodar.py", "prova", "lancar", "--wiki", str(root), "--fonte", "fonte",
                       "--pedido", str(root / "pedido.md"), "--simular")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Simulação: faria o pedido para [[fonte]]", r.stdout)
            r = script("rodar.py", "todos", "estado", "--wiki", str(root))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Nenhum pedido lançado ainda.", r.stdout)
            self.assertEqual(script("rodar.py", "todos", "lancar").returncode, 1)
            self.assertEqual(script("rodar.py", "prova", "fechar", "--fonte", "fonte").returncode, 1)  # o modelo não tem fechar

    def test_08_falta_de_programa_ou_executor_quebrado_nao_roda(self):
        with Config(prova={"ligado": True}) as c:
            c.manifesto("prova", exige_programas=["programa-que-nao-existe-xyz"])
            r = script("rodar.py", "prova", "estado")
            self.assertEqual(r.returncode, 1)
            self.assertIn("falta o programa programa-que-nao-existe-xyz", r.stderr)
            c.manifesto("prova", exige_programas=[], quebrado="o serviço mudou em 19/12")
            self.assertIn("marcado como quebrado", script("rodar.py", "prova", "estado").stderr)

    def test_09_dois_ligados_para_a_mesma_decisao_e_conflito(self):
        with Config(a={"ligado": True}, b={"ligado": True}):
            self.assertEqual(E.conflitos(), ["aprofundar: a, b"])
            self.assertIsNone(E.da_decisao("aprofundar"))
            r = script("rodar.py", "todos", "acompanhar")
            self.assertEqual(r.returncode, 1)
            self.assertIn("mais de um executor ligado para a mesma decisão", r.stderr)
            self.assertIn("ATENÇÃO", script("doctor.py").stdout)

    def test_10_o_diagnostico_diz_custo_e_o_que_faz_fora(self):
        with Config(prova={"ligado": True, "modelo_de_pedido": "~/modelo.md"}):
            txt = script("doctor.py", "--ligados").stdout
            self.assertIn("Opções do dono: modelo_de_pedido = ~/modelo.md.", txt)
            self.assertIn("- prova (decisão aprofundar): ligado.", txt)
            self.assertIn("Custo:", txt)
            self.assertIn("Fora do wiki:", txt)
            self.assertIn("Antes de lançar:", txt)
            dados = json.loads(script("doctor.py", "--json").stdout)
            self.assertEqual(dados["executores"][0]["campo"], "modelo")

    def test_11_executor_nunca_grava_campo_do_dono(self):
        root = wiki("aprofundar")
        p = root / "sources" / "fonte.md"
        for campo in ("decisao", "resultado", "status"):
            with self.assertRaises(E.Erro):
                E.marcar(p, campo, {"estado": "pronta"})
        with self.assertRaises(E.Erro):
            E.marcar(p, "modelo", {"estado": "inventado"})

    def test_12_secao_e_trocada_e_nunca_duplicada(self):
        root = wiki("aprofundar")
        p = root / "sources" / "fonte.md"
        E.gravar_secao(p, "## Pesquisa", "## Pesquisa\n\nprimeira\n")
        E.gravar_secao(p, "## Pesquisa", "## Pesquisa\n\nsegunda\n")
        texto = p.read_text(encoding="utf-8")
        self.assertEqual(texto.count("## Pesquisa"), 1)
        self.assertIn("segunda", texto)
        self.assertNotIn("primeira", texto)
        self.assertLess(texto.index("## Pesquisa"), texto.index("## Limites e ressalvas"))
        with self.assertRaises(E.Erro):
            E.gravar_secao(p, "## Pesquisa", "texto sem título\n")

    def test_13_raw_e_imutavel_o_segundo_resultado_ganha_outro_nome(self):
        root = wiki("aprofundar")
        p = root / "sources" / "fonte.md"
        a = E.guardar_fonte(root, p, "pesquisa-fonte.md", "um", "https://example.com/1", "executor x", "2026-12-19")
        b = E.guardar_fonte(root, p, "pesquisa-fonte.md", "dois", "https://example.com/2", "executor x", "2026-12-19")
        self.assertEqual((a, b), ("raw/articles/pesquisa-fonte.md", "raw/articles/pesquisa-fonte-2.md"))
        self.assertIn("um", (root / a).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
