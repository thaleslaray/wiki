# Fonte do lote muito abaixo da mediana reprova

Status: ready-for-agent
Blocked by: 01

## O que é

A regra "o fim do lote não sai mais fino": fonte com cobertura bem abaixo da mediana do lote reprova.

## Pronto quando

teste com um lote em que a última fonte saiu rasa.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
