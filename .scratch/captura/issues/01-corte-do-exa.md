# Detectar o corte do Exa e paginar ou recusar

Status: resolved

## O que é

O leitor gratuito do Exa devolve textos longos cortados sem avisar. Detectar o marcador de corte e paginar até o fim; sem como paginar, recusar com `cortada`.

## Pronto quando

`fetch_source.py` nunca grava uma fonte cortada como se estivesse inteira; teste com um texto cortado de exemplo.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `captura` (fluxo implement-spec: teste antes do código, revisão de código no fim). Medida pelos testes automáticos; o benchmark de captura fica para quando as fontes do wiki real forem recapturadas (wiki-existente/01).
