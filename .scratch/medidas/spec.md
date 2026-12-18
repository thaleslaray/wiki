# Medidas que seguram (frente D)

Parte das checagens existe só no benchmark e não protege o wiki real.

Origem: `~/pesquisas/pesquisa-ingestao-revisao-completa-2026-12-17.md`, seção 4 (e 6 para o tomtom). Estado geral: `~/Projetos/llmwiki/bench/PLANO.md`.

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Tarefas

- `issues/01-cobertura-por-blocos.md`: Cobertura por blocos no plugin (ready-for-agent)
- `issues/02-abaixo-da-mediana.md`: Fonte do lote muito abaixo da mediana reprova (ready-for-agent; espera 01)
- `issues/03-duas-paginas-donas.md`: Lint: assunto com duas páginas donas (ready-for-agent)
- `issues/04-versao-da-regra.md`: Gravar `regra:` em cada página (ready-for-agent)
