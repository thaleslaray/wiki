# Fila do lote em `raw/_fila.md`

Status: ready-for-agent

## O que é

O lote vira fila escrita por script, com no máximo 10 fontes profundas por rodada; a fila é o ponto de retomada. Post curto sem mecanismo segue direto.

## Pronto quando

um lote de 25 fontes vira 3 rodadas e retoma de onde parou.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
