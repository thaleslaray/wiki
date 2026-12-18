# `fontes_por_cima` só por bloco

Status: resolved

## O que é

Hoje dá para marcar a fonte inteira como lida por cima. Passar a marcar só blocos, um a um, como sem conteúdo reutilizável.

## Pronto quando

o lint recusa `fontes_por_cima` com a fonte inteira.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
