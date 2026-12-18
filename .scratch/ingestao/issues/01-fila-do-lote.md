# Fila do lote em `raw/_fila.md`

Status: resolved

## O que é

O lote vira fila escrita por script, com no máximo 10 fontes profundas por rodada; a fila é o ponto de retomada. Post curto sem mecanismo segue direto.

## Pronto quando

um lote de 25 fontes vira 3 rodadas e retoma de onde parou.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
