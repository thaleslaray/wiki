# Gravar `regra:` em cada página

Status: resolved

## O que é

Cada página grava a versão da regra que a escreveu, para achar as feitas pela regra antiga e refazer só essas.

## Pronto quando

o lint lista as páginas por versão da regra.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
