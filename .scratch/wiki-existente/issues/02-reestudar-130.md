# Refazer as páginas de estudo das 130 fontes, em rodadas de 10

Status: ready-for-human
Blocked by: 01

## O que é

Páginas de estudo das fontes antigas, das maiores para as menores, uma rodada por commit, cada uma entrando na fila da revisão da manhã. Custo de agente por fonte: o dono aprova o lote.

## Pronto quando

as fontes antigas aparecem na revisão da manhã.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
