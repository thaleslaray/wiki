# Duplicata pelo conteúdo, não só pela URL

Status: ready-for-agent

## O que é

Hoje a duplicata é detectada só pela URL. Comparar também o sha256 do corpo.

## Pronto quando

a mesma fonte por duas URLs não é guardada duas vezes.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
