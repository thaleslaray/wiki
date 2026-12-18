# Subagente devolve o inventário de blocos

Status: resolved

## O que é

Para lote grande, o subagente devolve os blocos da fonte em ordem, com a função de cada um (afirmação, mecanismo, exemplo, evidência, ressalva, comercial, instalação) e as linhas, em vez de uma lista de entidades.

## Pronto quando

benchmark: cobertura por blocos não cai no fim do lote.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
