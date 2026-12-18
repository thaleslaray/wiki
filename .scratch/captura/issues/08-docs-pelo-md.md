# Documentação pelo `.md` ou `llms.txt`

Status: resolved
Blocked by: 02

## O que é

Página de documentação que volta com o menu e cortada: tentar `<url>.md`, depois `/llms.txt`, depois o arquivo-fonte no GitHub (tomtom: vendor-docs-markdown-mirror).

## Pronto quando

teste com uma documentação que tem espelho em markdown.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `captura` (fluxo implement-spec: teste antes do código, revisão de código no fim). Medida pelos testes automáticos; o benchmark de captura fica para quando as fontes do wiki real forem recapturadas (wiki-existente/01).
