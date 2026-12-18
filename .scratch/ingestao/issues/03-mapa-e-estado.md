# Mapa por fonte e `.wiki/estado.json`

Status: ready-for-agent

## O que é

Cada ingestão grava o que a fonte criou e o que cada página existente ganhou, mais as contradições, no log e em `.wiki/estado.json` (fonte, hash, páginas derivadas). Serve para refazer só o que muda.

## Pronto quando

`estado.json` existe e é lido na reingestão.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
