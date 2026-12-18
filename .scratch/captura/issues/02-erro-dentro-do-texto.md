# Detectar 403, 404 e página vazia dentro do texto devolvido

Status: resolved

## O que é

Leitores devolvem 200 com o texto de uma página de erro, de login ou só o menu do site ("não leitura", do tomtom). Detectar e tratar como falha, sem citar nada dela.

## Pronto quando

teste com páginas de erro, de login e de menu: o script recusa e diz o motivo.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `captura` (fluxo implement-spec: teste antes do código, revisão de código no fim). Medida pelos testes automáticos; o benchmark de captura fica para quando as fontes do wiki real forem recapturadas (wiki-existente/01).
