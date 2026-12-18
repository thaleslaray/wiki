# Teto de ~15 linhas por citação

Status: ready-for-agent

## O que é

Citação larga demais não prova a frase. O lint avisa citação acima de ~15 linhas e o SKILL pede a menor faixa que sustenta a frase.

## Pronto quando

o lint acusa citação acima do teto; benchmark de citação certa não cai.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
