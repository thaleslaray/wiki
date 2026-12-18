# Documentação pelo `.md` ou `llms.txt`

Status: ready-for-agent
Blocked by: 02

## O que é

Página de documentação que volta com o menu e cortada: tentar `<url>.md`, depois `/llms.txt`, depois o arquivo-fonte no GitHub (tomtom: vendor-docs-markdown-mirror).

## Pronto quando

teste com uma documentação que tem espelho em markdown.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
