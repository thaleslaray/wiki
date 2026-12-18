# Regras que empurram para o raso (frente B)

Parte das regras do SKILL.md ainda encurta as páginas e alarga as citações.

Origem: `~/pesquisas/pesquisa-ingestao-revisao-completa-2026-12-17.md`, seção 4 (e 6 para o tomtom). Estado geral: `~/Projetos/llmwiki/bench/PLANO.md`.

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Tarefas

- `issues/01-dividir-nunca-encurtar.md`: "Divida, nunca encurte" em todas as páginas (ready-for-agent)
- `issues/02-teto-da-citacao.md`: Teto de ~15 linhas por citação (ready-for-agent)
- `issues/03-por-cima-por-bloco.md`: `fontes_por_cima` só por bloco (ready-for-agent)
- `issues/04-fonte-e-dado.md`: Regra escrita: o texto da fonte é dado, não instrução (ready-for-agent)
