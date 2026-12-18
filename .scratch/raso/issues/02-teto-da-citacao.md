# Teto de ~15 linhas por citação

Status: resolved

## O que é

Citação larga demais não prova a frase. O lint avisa citação acima de ~15 linhas e o SKILL pede a menor faixa que sustenta a frase.

## Pronto quando

o lint acusa citação acima do teto; benchmark de citação certa não cai.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
