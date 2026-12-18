# Diff entre capturas na reingestão

Status: resolved

## O que é

Quando `raw_hash.py check` diz `changed`, comparar a captura nova com a anterior e classificar cada mudança (aprendizado novo, entendimento mais fundo, reorganização, superado, nada que mude), aplicando a menor atualização fiel.

## Pronto quando

teste com duas versões de um README.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 no ramo `frentes` (teste antes do código, revisão de código no fim), entra na 1.4.0. Medida pelos testes automáticos; o benchmark com juiz cego não foi rodado para esta tarefa.
