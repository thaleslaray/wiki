# Gravar `regra:` em cada página

Status: ready-for-agent

## O que é

Cada página grava a versão da regra que a escreveu, para achar as feitas pela regra antiga e refazer só essas.

## Pronto quando

o lint lista as páginas por versão da regra.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
