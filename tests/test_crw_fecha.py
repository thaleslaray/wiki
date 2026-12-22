"""O conector web encerra o crw sem deixar o navegador dele aberto."""
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

S = Path(__file__).resolve().parent.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
from conectores.web import leitores as L  # noqa: E402

# Imita o crw: escreve "aberto", espera e só escreve "fechou" (o navegador fechado) numa saída normal.
FALSO = """
import signal, sys, time
def fim(*_):
    open(sys.argv[1], "w").write("fechou"); sys.exit(0)
signal.signal(signal.SIGTERM, fim)
print("aberto", flush=True)
if sys.argv[2] == "entrada":
    sys.stdin.read(); fim()
if sys.argv[2] == "surdo":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    print("surdo", flush=True)
time.sleep(60)
"""


class CrwFecha(unittest.TestCase):
    def rodar(self, modo, entrada):
        with tempfile.TemporaryDirectory() as d:
            marca = Path(d) / "marca"
            p = subprocess.Popen([sys.executable, "-c", FALSO, str(marca), modo], text=True,
                                 stdin=entrada, stdout=subprocess.PIPE)
            for _ in range(2 if modo == "surdo" else 1):
                p.stdout.readline()
            L._encerrar_crw(p)
            self.assertIsNotNone(p.poll())
            return marca.read_text() if marca.exists() else ""

    def test_fechar_a_entrada_basta(self):
        self.assertEqual(self.rodar("entrada", subprocess.PIPE), "fechou")

    @unittest.skipIf(sys.platform == "win32", "no Windows, terminate mata direto")
    def test_sem_entrada_pede_para_sair_antes_de_matar(self):
        self.assertEqual(self.rodar("sinal", subprocess.DEVNULL), "fechou")

    @unittest.skipIf(sys.platform == "win32", "no Windows, terminate mata direto")
    def test_programa_que_nao_sai_e_morto(self):
        t = time.time()
        self.assertEqual(self.rodar("surdo", subprocess.DEVNULL), "")
        self.assertLess(time.time() - t, 30)


if __name__ == "__main__":
    unittest.main()
