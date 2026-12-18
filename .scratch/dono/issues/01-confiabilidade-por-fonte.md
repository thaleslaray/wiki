# `confiabilidade:` por fonte

Status: resolved

## O que é

Régua fixa no SCHEMA (documentação, repositório, artigo, post) gravada em cada fonte; a confiança do conceito sai dela pela regra da 1.2.

## Pronto quando

o lint confere a confiança do conceito contra a das fontes.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
