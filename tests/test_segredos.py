"""O cofre do wiki (wiki_segredos.py). Sempre com o arquivo de reserva numa pasta temporária: os testes
nunca tocam no cofre do sistema."""
from __future__ import annotations

import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
os.environ["WIKI_SEGREDOS_COFRE"] = "arquivo"
import wiki_segredos as SEG  # noqa: E402


class TestCofre(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.antes = os.environ.get("WIKI_SEGREDOS_DIR")
        os.environ["WIKI_SEGREDOS_DIR"] = self.tmp.name
        os.environ["WIKI_SEGREDOS_COFRE"] = "arquivo"
        SEG._CACHE.clear()
        os.environ.pop("WIKI_TESTE_CHAVE", None)

    def tearDown(self):
        SEG._CACHE.clear()
        if self.antes is None:
            os.environ.pop("WIKI_SEGREDOS_DIR", None)
        else:
            os.environ["WIKI_SEGREDOS_DIR"] = self.antes
        self.tmp.cleanup()

    def test_01_guarda_le_e_apaga(self):
        valor = 'com "aspas", \\barra, $dolar e ção'
        self.assertEqual(SEG.guardar("WIKI_TESTE_CHAVE", valor), "arquivo protegido")
        SEG._CACHE.clear()
        self.assertEqual(SEG.segredo("WIKI_TESTE_CHAVE"), valor)
        self.assertEqual(SEG.onde_esta("WIKI_TESTE_CHAVE"), "arquivo protegido")
        SEG.apagar("WIKI_TESTE_CHAVE")
        self.assertIsNone(SEG.segredo("WIKI_TESTE_CHAVE"))

    def test_02_arquivo_so_do_dono(self):
        SEG.guardar("WIKI_TESTE_CHAVE", "valor-qualquer")
        arq = Path(self.tmp.name) / "segredos.env"
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(arq.stat().st_mode), 0o600)
            os.chmod(arq, 0o644)
            self.assertIn("chmod 600", SEG.Arquivo().aviso())

    def test_03_variavel_de_ambiente_vence(self):
        SEG.guardar("WIKI_TESTE_CHAVE", "do-cofre")
        os.environ["WIKI_TESTE_CHAVE"] = "do-ambiente"
        try:
            self.assertEqual(SEG.segredo("WIKI_TESTE_CHAVE"), "do-ambiente")
            self.assertEqual(SEG.onde_esta("WIKI_TESTE_CHAVE"), "variável de ambiente")
        finally:
            os.environ.pop("WIKI_TESTE_CHAVE")

    def test_04_indice_guarda_so_nomes(self):
        SEG.guardar("WIKI_TESTE_CHAVE", "valor-secreto-123")
        indice = (Path(self.tmp.name) / "segredos-nomes.json").read_text(encoding="utf-8")
        self.assertIn("WIKI_TESTE_CHAVE", indice)
        self.assertNotIn("valor-secreto-123", indice)

    def test_05_nome_invalido_e_valor_vazio_sao_recusados(self):
        with self.assertRaises(ValueError):
            SEG.guardar("minusculo", "x")
        with self.assertRaises(ValueError):
            SEG.guardar("WIKI_TESTE_CHAVE", "")

    def test_06_mascara_valores_lidos_e_formatos_de_chave(self):
        SEG.guardar("WIKI_TESTE_CHAVE", "meu-valor-secreto-xyz")
        texto = "erro: meu-valor-secreto-xyz e Bearer abcdefghijklmnopqrstu e sk-ABCDEFGHIJKLMNOPQRST"
        mascarado = SEG.mascarar(texto)
        self.assertNotIn("meu-valor-secreto-xyz", mascarado)
        self.assertNotIn("abcdefghijklmnopqrstu", mascarado)
        self.assertNotIn("ABCDEFGHIJKLMNOPQRST", mascarado)
        self.assertEqual(mascarado.count("‹segredo›"), 3)

    def test_07_importar_traz_so_as_conhecidas_e_renomeia_o_apelido(self):
        env = Path(self.tmp.name) / "outro.env"
        env.write_text("X_OAUTH2_CLIENT_ID=abc123\nOUTRA_CHAVE=nao-traz\nGMAIL_ADDRESS='dono@exemplo.com'\n", encoding="utf-8")
        dados = SEG._ler_env(env)
        nomes = [n for n in SEG.CONHECIDAS if n in dados]
        for n in nomes:
            SEG.guardar(SEG.APELIDOS.get(n, n), dados[n])
        self.assertEqual(SEG.segredo("X_CLIENT_ID"), "abc123")
        self.assertEqual(SEG.segredo("GMAIL_ADDRESS"), "dono@exemplo.com")
        self.assertIsNone(SEG.segredo("OUTRA_CHAVE"))

    def test_08_base64_so_para_valores_fora_do_ascii(self):
        for v in ("simples", "com espaço", "b64:engano", "deadbeef", "emoji 🔑"):
            self.assertEqual(SEG._de_b64(SEG._para_b64(v)), v)
        self.assertEqual(SEG._para_b64("simples"), "simples")

    def test_10_guarda_da_area_de_transferencia_e_limpa(self):
        antes = (SEG.ler_area_de_transferencia, SEG.limpar_area_de_transferencia)
        limpou = []
        SEG.ler_area_de_transferencia = lambda: "  chave-copiada-XYZ9\n"
        SEG.limpar_area_de_transferencia = lambda: limpou.append(True) or True
        try:
            r = SEG.guardar_da_area_de_transferencia("WIKI_TESTE_CHAVE")
        finally:
            SEG.ler_area_de_transferencia, SEG.limpar_area_de_transferencia = antes
        self.assertEqual(r["termina_em"], "…XYZ9")
        self.assertEqual(r["area_de_transferencia"], "limpa")
        self.assertNotIn("chave-copiada", str(r))
        self.assertEqual(SEG.segredo("WIKI_TESTE_CHAVE"), "chave-copiada-XYZ9")
        self.assertEqual(limpou, [True])

    def test_11_recusa_o_que_nao_parece_chave(self):
        self.assertIn("vazia", SEG.conferir_valor(""))
        self.assertIn("várias linhas", SEG.conferir_valor("a\nb"))
        self.assertIn("espaços", SEG.conferir_valor("minha chave"))
        self.assertIsNone(SEG.conferir_valor("sk-abc123"))

    def test_09_cofres_do_sistema_so_no_seu_sistema(self):
        import platform
        self.assertEqual(SEG.CredenciaisWindows().disponivel(), platform.system() == "Windows")
        self.assertEqual(SEG.ChavesMac().disponivel(), platform.system() == "Darwin")
        self.assertIsNone(SEG.cofre_do_sistema())  # WIKI_SEGREDOS_COFRE=arquivo


if __name__ == "__main__":
    unittest.main()
