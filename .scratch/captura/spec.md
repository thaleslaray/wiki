# Captura das fontes (frente A)

A captura já estragou fontes do wiki real: 8 cortadas, repositórios com changelog demais, interface do GitHub no meio do texto, `t.co` sem seguir, Drive e artigo do X sem abrir. É a primeira frente da proposta, e refazer as fontes antigas depende dela.

Origem: `~/pesquisas/pesquisa-ingestao-revisao-completa-2026-12-17.md`, seção 4 (e 6 para o tomtom). Estado geral: `~/Projetos/llmwiki/bench/PLANO.md`.

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Tarefas

- `issues/01-corte-do-exa.md`: Detectar o corte do Exa e paginar ou recusar (ready-for-agent)
- `issues/02-erro-dentro-do-texto.md`: Detectar 403, 404 e página vazia dentro do texto devolvido (ready-for-agent)
- `issues/03-tamanho-contra-html.md`: Conferir o tamanho do texto contra o HTML (ready-for-agent; espera 01, 02)
- `issues/04-repositorio-por-clone.md`: Repositório: peso baixo para changelog e docs antigos, limite por arquivo, sempre pelo clone (ready-for-agent)
- `issues/05-tco-x-drive.md`: Expandir `t.co`, ler artigo do X e baixar pasta pública do Drive (ready-for-agent)
- `issues/06-ficha-da-fonte.md`: Ficha da fonte e `veio_de:` (ready-for-agent; espera 03)
- `issues/07-duplicata-por-conteudo.md`: Duplicata pelo conteúdo, não só pela URL (ready-for-agent)
- `issues/08-docs-pelo-md.md`: Documentação pelo `.md` ou `llms.txt` (ready-for-agent; espera 02)
