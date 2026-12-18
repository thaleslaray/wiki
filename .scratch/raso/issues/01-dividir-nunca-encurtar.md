# "Divida, nunca encurte" em todas as páginas

Status: ready-for-agent

## O que é

A página de estudo e o conceito com síntese já não têm o limite de 200 linhas. Trocar a regra das outras páginas por "divida, nunca encurte".

## Pronto quando

SKILL.md e lint dizem dividir, nunca resumir para caber; benchmark de fidelidade não cai.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
