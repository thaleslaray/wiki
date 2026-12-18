# Correção do dono vira regra

Status: ready-for-agent

## O que é

Quando o dono corrige algo, gravar em "Preferências / Não fazer" no SCHEMA e aplicar a todas as páginas que quebram a regra.

## Pronto quando

teste: uma correção vira linha no SCHEMA e as páginas afetadas são listadas.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
