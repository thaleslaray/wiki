# Repositório: peso baixo para changelog e docs antigos, limite por arquivo, sempre pelo clone

Status: resolved

## O que é

Páginas do GitHub sempre pelo clone, nunca pelo leitor web. No texto do repositório, changelog, LICENSE e docs de versões antigas com peso baixo, limite por arquivo e a lista do que ficou de fora.

## Pronto quando

o texto do repositório não traz a interface do GitHub e diz o que deixou de fora.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `captura` (fluxo implement-spec: teste antes do código, revisão de código no fim). Medida pelos testes automáticos; o benchmark de captura fica para quando as fontes do wiki real forem recapturadas (wiki-existente/01).
