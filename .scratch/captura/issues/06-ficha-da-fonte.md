# Ficha da fonte e `veio_de:`

Status: resolved
Blocked by: 03

## O que é

Cada fonte em `raw/` ganha a ficha: autor, data de publicação, tipo, tamanho, `completa: sim|nao` e o motivo; a fonte baixada a partir de outra grava `veio_de:`.

## Pronto quando

`raw_hash.py stamp` grava a ficha; o lint acusa fonte sem ficha.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `captura` (fluxo implement-spec: teste antes do código, revisão de código no fim). Medida pelos testes automáticos; o benchmark de captura fica para quando as fontes do wiki real forem recapturadas (wiki-existente/01).
