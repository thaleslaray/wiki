# Gravar na página o modelo e a versão da regra que a escreveu

Status: needs-triage

## O que é

Dois campos novos no cabeçalho de cada página escrita pela ingestão: o modelo que escreveu e a versão do plugin (a "regra"). Serve para, depois de uma melhoria na ingestão, listar as páginas feitas pela regra antiga e refazer só essas. É controle interno: o dono não vê no dia a dia.

Origem: o llm-wiki-compiler 1.6.0 grava `modelId` e `promptVersion` em toda página (visto no teste lado a lado de 19/12/2026).

## Pronto quando

Toda página nova ou reescrita sai com os dois campos, a verificação (`wiki_lint.py`) aceita os campos e avisa página sem eles só como informação, e há um jeito por script de listar as páginas de uma versão anterior a N. Páginas antigas não são alteradas em massa.

## Como medir

Testes automáticos do plugin (`tests/run_tests.sh`): campos presentes, lint aceita, listagem por versão. Não muda o texto das páginas, então não precisa de juiz.

## Comments

Anotada em 19/12/2026 como implementação futura, a pedido do dono. Não decidida.
