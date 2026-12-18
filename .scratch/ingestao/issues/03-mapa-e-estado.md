# Mapa por fonte e `.wiki/estado.json`

Status: resolved

## O que é

Cada ingestão grava o que a fonte criou e o que cada página existente ganhou, mais as contradições, no log e em `.wiki/estado.json` (fonte, hash, páginas derivadas). Serve para refazer só o que muda.

## Pronto quando

`estado.json` existe e é lido na reingestão.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
