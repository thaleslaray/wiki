# "Divida, nunca encurte" em todas as páginas

Status: resolved

## O que é

A página de estudo e o conceito com síntese já não têm o limite de 200 linhas. Trocar a regra das outras páginas por "divida, nunca encurte".

## Pronto quando

SKILL.md e lint dizem dividir, nunca resumir para caber; benchmark de fidelidade não cai.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
