"""O manual da skill: entrada curta (SKILL.md) e o resto em references/, lido só quando o pedido usa."""
import re
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "plugins" / "wiki" / "skills" / "wiki"
REFS = SKILL / "references"
PARTES = ("criar", "guardar", "lote", "verificar", "revisao", "sintese", "chaves", "scripts", "abrir-obsidian",
          "arquivar")
ler = lambda p: p.read_text(encoding="utf-8")


class TestManual(unittest.TestCase):
    def setUp(self):
        self.entrada = ler(SKILL / "SKILL.md")
        self.tudo = self.entrada + "".join(ler(REFS / f"{n}.md") for n in PARTES)

    def test_01_a_entrada_continua_curta(self):
        # ela vai inteira para toda conversa: regra de um pedido só mora no arquivo dele
        self.assertLess(len(self.entrada.encode("utf-8")), 16_000)

    def test_02_toda_parte_esta_na_tabela_e_existe(self):
        tabela = "\n".join(l for l in self.entrada.splitlines() if l.startswith("|"))
        self.assertEqual(set(re.findall(r"`([a-z-]+)\.md`", tabela)), set(PARTES))

    def test_03_todo_md_de_references_e_citado(self):
        for p in REFS.glob("*.md"):
            self.assertIn(p.name, self.tudo, p.name)

    def test_04_variavel_da_skill_so_na_entrada(self):
        # o Claude Code só troca a variável dentro do SKILL.md; num arquivo lido depois ela chega vazia
        for p in REFS.glob("*.md"):
            if p.name != "adaptacao.md":
                self.assertNotIn("${CLAUDE_SKILL_DIR}", ler(p), p.name)

    def test_05_todo_script_citado_existe(self):
        nomes = {p.name for p in (SKILL / "scripts").rglob("*.py")}
        for n in set(re.findall(r"\b(wiki_\w+\.py|wikilib\.py|raw_hash\.py|fetch_source\.py)", self.tudo)):
            self.assertIn(n, nomes)

    def test_07_guardar_link_manda_ler_o_lote(self):
        # na prova, o agente leu só o guardar.md e pulou a regra de seguir os links do post (22/12/2026)
        self.assertIn("`lote.md`", ler(REFS / "guardar.md")[:900])

    def test_06_operacao_citada_tem_dono(self):
        titulos = set(re.findall(r"^### (\d+a?)\. ", self.tudo, re.M))
        for n in set(re.findall(r"operação (\d+a?)", self.tudo)):
            self.assertIn(n, titulos)


if __name__ == "__main__":
    unittest.main()
