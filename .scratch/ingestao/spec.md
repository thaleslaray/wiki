# Ingestão: fonte primeiro, wiki depois (frente C)

A página de estudo (C3), uma página por assunto (parte de C4) e a síntese (C5) já entraram. Falta o resto do fluxo.

Origem: `~/pesquisas/pesquisa-ingestao-revisao-completa-2026-12-17.md`, seção 4 (e 6 para o tomtom). Estado geral: `~/Projetos/llmwiki/bench/PLANO.md`.

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Tarefas

- `issues/01-fila-do-lote.md`: Fila do lote em `raw/_fila.md` (ready-for-agent)
- `issues/02-inventario-de-blocos.md`: Subagente devolve o inventário de blocos (ready-for-agent)
- `issues/03-mapa-e-estado.md`: Mapa por fonte e `.wiki/estado.json` (ready-for-agent)
- `issues/04-revisor-e-fechamento.md`: Revisor separado e conta de fechamento (ready-for-agent; espera 01)
