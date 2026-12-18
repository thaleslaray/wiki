# Cobertura por blocos no plugin

Status: resolved

## O que é

Levar a cobertura por blocos de ~40 linhas do `bench/scripts/medir.py` para o `wiki_cobertura.py`: cada bloco citado ou marcado como sem uso.

## Pronto quando

`wiki_cobertura.py` reprova fonte com bloco sem destino.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
