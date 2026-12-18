# Expandir `t.co`, ler artigo do X e baixar pasta pública do Drive

Status: resolved

## O que é

Hoje o `t.co` só é expandido nos posts que vêm pelo ScrapeCreators. Expandir em todo caminho, ler o artigo longo do X e baixar os arquivos de pasta pública do Drive.

## Pronto quando

teste com um `t.co`, um artigo do X e uma pasta pública do Drive.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `captura` (fluxo implement-spec: teste antes do código, revisão de código no fim). Medida pelos testes automáticos; o benchmark de captura fica para quando as fontes do wiki real forem recapturadas (wiki-existente/01).
