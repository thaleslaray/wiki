# Executor `pesquisa` para a decisão aprofundar

Status: ready-for-agent

## O que é

Quando o dono decide `aprofundar`, o executor pesquisa o que a fonte deixou em aberto (as perguntas de "Limites e ressalvas" e o que o dono disser) e devolve o relatório: seção `## Pesquisa` na página da fonte e o relatório em `raw/articles/pesquisa-<nome>.md` como fonte nova, do tipo "pesquisa feita por agente".

Fica dentro do plugin (`scripts/executores/pesquisa/`), a partir de `_modelo/`. Caminho grátis primeiro: o leitor gratuito do Exa que o conector web já usa.

## Pronto quando

Segue o padrão de `executores/CLAUDE.md` (manifesto válido, `lancar`, `acompanhar`, `estado`, `--simular`), nasce desligado, tem o custo escrito e passa em `teste_executor.py` com uma pesquisa de verdade gravada.

## Como medir

Pelo uso em 2 semanas: quantos "aprofundar" viraram pesquisa lida pelo dono.

## Comments
