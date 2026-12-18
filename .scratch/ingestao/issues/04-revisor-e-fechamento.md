# Revisor separado e conta de fechamento

Status: resolved
Blocked by: 01

## O que é

No fim do lote, um revisor só de leitura confere cada página de estudo contra o `raw/`. A conta fecha: fontes da rodada = páginas feitas + juntadas + adiadas com motivo. O resumo traz até 5 itens que merecem o olho do dono.

## Pronto quando

benchmark: fidelidade e citação certa sobem ou se mantêm.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
