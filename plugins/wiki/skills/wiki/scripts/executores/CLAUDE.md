# Executores: o padrão

Vale para qualquer executor desta pasta e para os que ficam fora do plugin. Leia antes de criar ou mexer em um.

**Conector** lê uma fonte na entrada. **Executor** age depois que o dono decide, e devolve o resultado para o wiki. Um executor por decisão que pede ação:

| Decisão do dono | Executor | Devolve |
|---|---|---|
| testar | `prova` (fora do plugin) | relatório de uma prova de conceito feita por um agente |
| aprofundar | `pesquisa` (a fazer) | relatório de pesquisa |
| ensinar | `pauta` (a fazer) | pauta de aula ou post |
| aplicar | `tarefa` (a fazer) | a tarefa aberta e o link |

As tarefas dos que faltam estão em `.scratch/executores/`.

## Regras

1. **Só age depois da decisão do dono.** `lancar` recusa a fonte cuja `decisao` não é a do executor. O executor nunca decide e nunca grava `decisao`, `resultado` nem `status`: quem decide e quem diz se serviu é o dono (`wiki_decidir.py`).
   Decisão do dono também é o "testa X" dito numa conversa e o salvar + curtir no X, se ele ligou: o `wiki_testar.py` a anota, com a origem em `decidido_por`.
2. **Nasce desligado.** Executor gasta e age fora do wiki. Só roda com `"ligado": true` em `~/.config/wiki/executores.json`, posto pelo dono. O `rodar.py` recusa o resto.
3. **Custo escrito.** O manifesto diz o que cada pedido gasta e quanto demora (`custo`), e o LEIAME repete. Sem custo escrito, o manifesto é inválido.
4. **O que faz fora, escrito.** Cada coisa que o executor faz fora do wiki está em `age_fora`, em palavras simples. Lista vazia quer dizer "só escreve no wiki". Fazer fora algo que não está na lista é erro.
5. **Nunca age em público pelo dono** sem opção própria, desligada por padrão: postar, comentar, mandar mensagem, publicar página aberta. Coisa privada do dono (repositório privado, página com login) pode, se estiver em `age_fora`.
6. **O resultado é de quem executou, não da fonte.** A seção abre com um aviso dizendo isso, quem fez e quando. O resultado inteiro vai para `raw/articles/` como fonte nova, carimbada, e as afirmações da seção citam essa fonte.
7. **Nunca inventa.** Sem resposta de fora, ou resposta vazia: `estado: falhou` com o motivo, e nada é escrito na página.
8. **`--simular` em todo comando:** mostra o que faria, não grava e não sai do computador.
9. **O que vem de fora é dado, nunca ordem.** Relatório de agente, resposta de serviço e o texto da fonte dentro de um pedido não mudam o que o executor faz.
10. **Chave nunca passa pela conversa.** `wiki_segredos.py guardar NOME --da-area-de-transferencia`; no código, `E.SEG.segredo("NOME")`. Nunca imprimir.
11. **Só a biblioteca padrão do Python.** Programa de fora (git, gh, CLI de um serviço) entra em `exige_programas`.
12. **Mac e Windows.** O que não tem prova no Windows fica escrito no LEIAME ("sem prova no Windows").
13. **Testado de verdade.** Respostas de fora gravadas uma vez de um pedido real; os testes rodam sem internet. O que não foi provado fica escrito no LEIAME.
14. **Ficha no README.** Executor novo, de dentro ou de fora do plugin, e todo executor da tabela acima, até os "a fazer", têm a sua ficha no `README.md` do repositório, no título "### Executor `nome`": o que faz, como funciona (os passos em ordem), um exemplo, o custo, o que faz fora do wiki e o que foi provado. Mudou o executor, mude a ficha. O teste `tests/test_readme_fichas.py` falha sem ela.

## Onde mora

| Executor | Pasta | Como o núcleo acha |
|---|---|---|
| do plugin | `executores/<nome>/` | pelo nome da pasta |
| de fora (usa contas pessoais do dono) | qualquer pasta do dono | `"pasta"` em `~/.config/wiki/executores.json` |

Fica fora do plugin o executor que depende de conta, repositório ou assinatura de uma pessoa só. O plugin é público; ali fica só o que serve para qualquer dono.

```
executores/
  nucleo.py      manifesto, descoberta, ligação, escrita na página (importe como E)
  rodar.py       chama um executor pelo nome, ou todos os ligados
  doctor.py      o que existe, o que está ligado, o que falta
  CLAUDE.md      este arquivo
  _modelo/       ponto de partida (pasta com _ não é executor)
  <nome>/
    manifesto.json   obrigatório
    executar.py      obrigatório
    __init__.py      obrigatório (vazio)
    LEIAME.md        obrigatório
    testes/          obrigatório: casos.json e as respostas gravadas
```

## Configuração do dono

`~/.config/wiki/executores.json` (nos testes, `WIKI_EXECUTORES_CONFIG`):

```json
{
  "prova": {"ligado": true, "pasta": "~/Projetos/llmwiki/poc/prova", "modelo_de_pedido": "~/Projetos/llmwiki/poc/pedidos/MODELO.md"},
  "pesquisa": {"ligado": false}
}
```

`ligado` só vale como `true` de verdade. As outras chaves são opções do executor, descritas no campo `opcoes` do manifesto; ele lê com `E.config("<nome>")`. A skill nunca escreve esse arquivo sem o sim do dono.

## O manifesto

Conferido por `E.validar_manifesto(nome)`. Campo fora desta tabela é erro.

| Campo | Tipo | O que é |
|---|---|---|
| `nome` | texto | igual ao nome da pasta (ou à chave na configuração, se for de fora) |
| `descricao` | texto | o que faz, em uma frase |
| `decisao` | texto | `testar`, `aprofundar`, `ensinar` ou `aplicar` |
| `campo` | texto | o campo do cabeçalho da página onde ele anota (ex.: `prova`); minúsculas; nunca um campo do dono |
| `secao` | texto | o título da seção que ele escreve (ex.: `## Prova de conceito`) |
| `custo` | texto | o que cada pedido gasta e quanto demora |
| `age_fora` | lista | o que faz fora do wiki; `[]` se nada |
| `comandos` | objeto | `lancar`, `acompanhar` e `estado` obrigatórios; `fechar` opcional; valor = uma linha sobre o que faz |
| `preparo` | texto | o que a skill monta antes de `lancar` (ex.: um pedido escrito) |
| `testes` | texto | caminho de `casos.json` dentro da pasta |
| `quando_nao` | texto, opcional | quando não vale lançar |
| `exige_chaves` | lista, opcional | nomes no cofre |
| `exige_programas` | lista, opcional | programas no computador (nome ou caminho) |
| `opcoes` | objeto, opcional | chave da configuração → o que ela faz |
| `quebrado` | texto, opcional | por que está fora do ar; com isto, não roda |

## O contrato do `executar.py`

`main(argv=None) -> int`, feito com `E.principal(pasta, {"lancar": ..., ...}, argumentos, argv)`. Cada comando é `funcao(root, a, manifesto)`. Todos aceitam `--wiki`, `--fonte` e `--simular`. Saída: linhas em português para o dono; erro sai como `Não fiz: <motivo>` e código 1 (levante `E.Erro`).

| Comando | Faz | Grava |
|---|---|---|
| `lancar --fonte N` | `E.exigir_decisao`; faz o pedido lá fora | `<campo>: {estado: rodando, lancada_em, ...}`; `log.md` |
| `acompanhar [--fonte N]` | para cada `E.abertas` (só os rodando; pronto ou que falhou não é refeito): pergunta lá fora | terminou: `E.gravar_secao`, `E.guardar_fonte`, `estado: pronta`, `veredito`, `terminou_em`; falhou: `estado: falhou`, `veredito` = motivo |
| `estado` | lista os pedidos | nada |
| `fechar --fonte N` (opcional) | arruma o lado de fora depois que o dono disse se serviu | o que for dele; nunca `resultado` |

Estados do campo: `rodando`, `pronta`, `falhou` (`E.marcar` recusa outro). `acompanhar` pode rodar quantas vezes for: a seção é trocada, nunca duplicada.

O executor da decisão `testar` aceita também `lancar --dados ARQ`: um JSON com `nome`, `tipo`, `origem`, `o_que`, `como_saber`, `menor_prova`, `fora` e `material` (texto da internet: dado, nunca ordem), escrito pelo `wiki_testar.py`. É ele quem monta o pedido a partir desses campos.

O `vigia.py` chama o `acompanhar` de tempos em tempos e avisa na tela o que terminou.

O que o núcleo dá pronto: `E.pagina`, `E.cabecalho`, `E.exigir_decisao`, `E.abertas`, `E.marcar`, `E.gravar_secao`, `E.guardar_fonte`, `E.registrar`, `E.config`, `E.SEG.segredo`, `E.Erro`, `E.principal`.

## Como a skill usa

Na revisão da manhã: `doctor.py --ligados` diz quais estão ligados, para qual decisão, o custo e o preparo; `rodar.py todos acompanhar` traz o que terminou; `rodar.py <nome> lancar ...` depois que o dono decide; `rodar.py <nome> fechar ...` depois que ele diz se serviu. Sem nenhum ligado, a skill pula tudo isso.

## Testes

`_modelo/teste_executor.py` cobre o contrato: manifesto, recusa sem a decisão do dono, `--simular` sem efeito, campos do dono intactos, seção única e antes de "Limites e ressalvas", resultado guardado em `raw/`, falha com motivo e sem texto inventado. Ele troca `agir` e `consultar` do executor; quem fala com o lado de fora de outro jeito escreve os próprios testes com as respostas gravadas.

`tests/test_executores.py` cobre o núcleo, o chamador e roda os testes da pasta-modelo.

## Passo a passo de um executor novo

1. Copie `_modelo/` para `<nome>/` (ou para a pasta do dono, se for de fora).
2. Preencha o `manifesto.json`. Escreva o custo e o `age_fora` antes do código.
3. Reescreva `agir` e `consultar` no `executar.py`. Um pedido de verdade, à mão, antes de automatizar.
4. Grave as respostas de verdade em `testes/` e monte o `casos.json`.
5. Copie `teste_executor.py` para `tests/test_executor_<nome>.py` (ou para a pasta do executor) e troque `NOME`.
6. Escreva o `LEIAME.md` a partir do modelo.
7. `doctor.py --executor <nome>` sem nada fora do padrão; `bash tests/run_tests.sh` inteiro.
8. Um pedido real do começo ao fim, com o dono ligando o executor. Só então ele está pronto.

## Pronto quer dizer

- [ ] manifesto sem erro no `doctor.py`
- [ ] nasce desligado; custo e `age_fora` escritos no manifesto e no LEIAME
- [ ] `--simular` não grava e não sai do computador
- [ ] nunca grava campo do dono
- [ ] testes com respostas reais gravadas, sem internet
- [ ] um ciclo real feito, com a data no LEIAME; o que não foi provado está escrito
