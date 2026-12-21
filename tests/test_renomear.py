"""Nome descritivo das páginas de estudo (wiki_renomear.py), no padrão do Hermes, com os links atualizados."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent / "plugins" / "wiki" / "skills" / "wiki" / "scripts"
sys.path.insert(0, str(S))
import wikilib as W  # noqa: E402
import wiki_renomear as R  # noqa: E402


class TestNome(unittest.TestCase):
    def test_01_nome_da_ferramenta_antes_dos_dois_pontos(self):
        self.assertEqual(R.nome_descritivo("HexStrike AI: 150 ferramentas de segurança (post de @x)"), "hexstrike-ai")

    def test_02_ate_seis_palavras_sem_terminar_em_ligacao(self):
        self.assertEqual(R.nome_descritivo("Claude escreve os prompts e o Higgsfield refaz seu vídeo"),
                         "claude-escreve-os-prompts")
        self.assertEqual(R.nome_descritivo("Fazenda de celulares Android para operar contas"),
                         "fazenda-de-celulares-android-para-operar")


class TestAplicar(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()) / "w"
        subprocess.run([sys.executable, str(S / "wiki_init.py"), "--wiki", str(self.root)], capture_output=True)
        for stem, titulo in (("x-a-111", "PeachSim: simulador"), ("x-b-222", "PeachSim: na web"), ("lightpanda", "Lightpanda: navegador")):
            (self.root / "sources" / f"{stem}.md").write_text(f"---\ntitle: {titulo}\ntype: summary\n---\n# t\n", encoding="utf-8")
        (self.root / "concepts" / "tema.md").write_text("---\ntitle: Tema\n---\n[[x-a-111]] e [[x-b-222|o outro]]\n", encoding="utf-8")
        (self.root / "raw" / "articles").mkdir(parents=True, exist_ok=True)
        (self.root / "raw" / "articles" / "x-a-111.md").write_text("[[x-a-111]]\n", encoding="utf-8")
        (self.root / ".wiki").mkdir(exist_ok=True)
        (self.root / ".wiki" / "temas-propostos.json").write_text(json.dumps([{"slug": "t", "fontes": ["x-a-111", "x-b-222"]}]), encoding="utf-8")

    def test_10_plano_nao_muda_nada_e_resolve_nome_repetido(self):
        m = R.plano(self.root)
        self.assertEqual(m, {"x-a-111": "peachsim", "x-b-222": "peachsim-2"})
        self.assertTrue((self.root / "sources" / "x-a-111.md").exists())

    def test_11_aplicar_renomeia_e_atualiza_links_e_propostas_mas_nao_o_raw(self):
        R.aplicar(self.root, R.plano(self.root))
        self.assertTrue((self.root / "sources" / "peachsim.md").exists())
        self.assertFalse((self.root / "sources" / "x-a-111.md").exists())
        t = W.read(self.root / "concepts" / "tema.md")
        self.assertIn("[[peachsim]]", t)
        self.assertIn("[[peachsim-2|o outro]]", t)
        self.assertEqual(W.read(self.root / "raw" / "articles" / "x-a-111.md"), "[[x-a-111]]\n")
        props = json.loads((self.root / ".wiki" / "temas-propostos.json").read_text(encoding="utf-8"))
        self.assertEqual(props[0]["fontes"], ["peachsim", "peachsim-2"])


if __name__ == "__main__":
    unittest.main()
