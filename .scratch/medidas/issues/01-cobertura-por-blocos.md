# Cobertura por blocos no plugin

Status: ready-for-agent

## O que é

Levar a cobertura por blocos de ~40 linhas do `bench/scripts/medir.py` para o `wiki_cobertura.py`: cada bloco citado ou marcado como sem uso.

## Pronto quando

`wiki_cobertura.py` reprova fonte com bloco sem destino.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
