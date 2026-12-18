# Duplicata pelo conteúdo, não só pela URL

Status: resolved

## O que é

Hoje a duplicata é detectada só pela URL. Comparar também o sha256 do corpo.

## Pronto quando

a mesma fonte por duas URLs não é guardada duas vezes.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `captura` (fluxo implement-spec: teste antes do código, revisão de código no fim). Medida pelos testes automáticos; o benchmark de captura fica para quando as fontes do wiki real forem recapturadas (wiki-existente/01).
