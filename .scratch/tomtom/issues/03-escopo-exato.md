# Dizer o escopo exato do que foi lido

Status: resolved

## O que é

"Nunca diga que leu tudo quando leu só uma parte": a página e o resumo dizem o que foi lido e o que não.

## Pronto quando

o resumo da ingestão lista o que ficou sem ler.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
