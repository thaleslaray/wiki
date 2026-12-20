# Executores (o que acontece depois da decisão do dono)

Conector lê uma fonte na entrada. **Executor** age depois que o dono decide, e devolve o resultado para o wiki: uma seção na página da fonte e o resultado guardado em `raw/` como fonte nova. Um executor por decisão que pede ação:

| Decisão | Executor | O que faz | Estado |
|---|---|---|---|
| testar | `prova` | um agente monta uma prova de conceito e devolve relatório, foto e demo | pronto (fora do plugin: usa contas pessoais) |
| aprofundar | `pesquisa` | pesquisa o que a fonte deixou em aberto e devolve o relatório | a fazer |
| ensinar | `pauta` | monta a pauta de aula ou post a partir da fonte | a fazer |
| aplicar | `tarefa` | abre a tarefa no lugar onde o dono trabalha | metade: a cobrança de 7 dias já existe na revisão |

O padrão (regras, manifesto, contrato, modelo) está em `plugins/wiki/skills/wiki/scripts/executores/CLAUDE.md`; a pasta `_modelo/` é o ponto de partida. Aprovado pelo dono em 19/12/2026, que pediu os três de baixo para depois.

Como medir: revisão da manhã e decisões medem-se pelo uso em 2 semanas, sem duelo (`~/Projetos/llmwiki/bench/METODO.md`). Um executor por vez.

## Tarefas

- `issues/01-pesquisa-aprofundar.md`: Executor `pesquisa` para a decisão aprofundar (ready-for-agent)
- `issues/02-pauta-ensinar.md`: Executor `pauta` para a decisão ensinar (needs-info)
- `issues/03-tarefa-aplicar.md`: Executor `tarefa` para a decisão aplicar (needs-info)
- `issues/04-revisao-mostra-qualquer-executor.md`: A revisão mostra o resultado de qualquer executor, não só da prova (ready-for-agent)
