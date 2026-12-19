# Avisar contradição dentro da mesma fonte

Status: needs-triage

## O que é

Hoje o wiki só marca contradição entre uma fonte nova e o que já estava nas páginas. Quando a própria fonte se contradiz, nada avisa. Na ingestão, a página de estudo passa a dizer, em "Limites e ressalvas": "a fonte se contradiz: diz X (linhas N-M) e Y (linhas N-M)", com as duas citações.

Origem: o llm-wiki-compiler 1.6.0 marcou sozinho, no teste lado a lado de 19/12/2026, que o README do claude-bughunter fala em "5 fases" num lugar e "6 fases" em outro (campo `contradictedBy` na página). O nosso plugin 1.7.2 não apontou.

## Pronto quando

A página de estudo do claude-bughunter (fonte do banco) traz a ressalva das 5 e 6 fases com as duas citações, e fontes sem contradição não ganham ressalva inventada.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação. Rodada de referência do teste: `bench/runs/cmp-llmwiki-v172`.

## Comments

Anotada em 19/12/2026 como implementação futura, a pedido do dono. Não decidida.
