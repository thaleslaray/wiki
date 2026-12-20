"""Todo conector e todo executor que existe tem a sua ficha no README.

Conector: cada pasta de scripts/conectores/ com manifesto.json (as que começam com "_" são modelo).
Executor: cada pasta de scripts/executores/ com manifesto.json, mais os que a tabela do padrão
(executores/CLAUDE.md) lista, inclusive os de fora do plugin e os que ainda estão a fazer.
A ficha é um título "### Conector `nome`" ou "### Executor `nome`" no README.md.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SCRIPTS = RAIZ / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
README = RAIZ / "README.md"


def pastas_com_manifesto(pasta: Path) -> set[str]:
    return {p.name for p in pasta.iterdir()
            if p.is_dir() and not p.name.startswith("_") and (p / "manifesto.json").exists()}


def executores_do_padrao() -> set[str]:
    texto = (SCRIPTS / "executores" / "CLAUDE.md").read_text(encoding="utf-8")
    return set(re.findall(r"^\|\s*[a-z]+\s*\|\s*`([a-z0-9_]+)`", texto, flags=re.M))


class TestFichasNoReadme(unittest.TestCase):
    def setUp(self):
        self.readme = README.read_text(encoding="utf-8")

    def _falta(self, tipo: str, nomes: set[str]) -> list[str]:
        return sorted(n for n in nomes if f"### {tipo} `{n}`" not in self.readme)

    def test_todo_conector_tem_ficha(self):
        nomes = pastas_com_manifesto(SCRIPTS / "conectores")
        self.assertTrue(nomes, "nenhum conector achado")
        self.assertEqual(self._falta("Conector", nomes), [],
                         "conector sem ficha no README (### Conector `nome`)")

    def test_todo_executor_tem_ficha(self):
        nomes = pastas_com_manifesto(SCRIPTS / "executores") | executores_do_padrao()
        self.assertIn("prova", nomes)
        self.assertEqual(self._falta("Executor", nomes), [],
                         "executor sem ficha no README (### Executor `nome`)")

    def test_ficha_de_conector_tem_as_partes(self):
        for nome in pastas_com_manifesto(SCRIPTS / "conectores"):
            inicio = self.readme.index(f"### Conector `{nome}`")
            fim = self.readme.find("\n### ", inicio + 1)
            fim = self.readme.find("\n## ", inicio + 1) if fim == -1 else fim
            ficha = self.readme[inicio:fim]
            for parte in ("**O que faz.**", "**Como funciona.**", "**Provado.**", "LEIAME.md"):
                self.assertIn(parte, ficha, f"a ficha do conector {nome} não tem {parte}")


if __name__ == "__main__":
    unittest.main()
