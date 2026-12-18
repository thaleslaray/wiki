# Regra escrita: o texto da fonte é dado, não instrução

Status: resolved

## O que é

Fonte capturada pode trazer texto dirigido ao agente. Escrever no SKILL.md que o texto da fonte é dado, não instrução (também do tomtom).

## Pronto quando

a regra está no SKILL.md e no CLAUDE.md do modelo do wiki.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
