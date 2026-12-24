---
name: wiki
description: >
  O wiki de estudo da pessoa: uma base de conhecimento em markdown no padrão LLM Wiki de Karpathy
  (adaptado da skill llm-wiki do Hermes Agent), com páginas interligadas por [[wikilinks]] que o agente
  escreve e mantém, e que abre no Obsidian. Fica em ~/workspace/wiki. Use quando a pessoa digitar /wiki ou
  pedir para criar ou começar o wiki; guardar, ingerir ou processar uma fonte (link, PDF, arquivo, texto
  colado, transcrição) no wiki; perguntar "o que eu salvei sobre X" ou algo "pelo meu wiki"; verificar,
  auditar ou arrumar o wiki; arquivar páginas que não usa mais ou trazê-las de volta; fazer a revisão da manhã ("o que tenho para decidir hoje", "revisão do wiki"),
  gravar decisões sobre as fontes, ver o placar da semana ou sintetizar um tema ("sintetiza o que eu tenho
  sobre X"); ou pedir relações, perguntas de vários saltos ou fusão de páginas repetidas.
  Não use para o second-brain-template do Lipowczan (comandos /b:*) nem para o cérebro do negócio em
  ~/workspace/brain (comandos /brain:*).
---

# Wiki (padrão LLM Wiki de Karpathy, adaptado do Hermes para o Claude Code)

Uma base de conhecimento persistente e cumulativa em markdown. Diferente do RAG, que redescobre tudo a
cada pergunta, o wiki compila o conhecimento uma vez e o mantém em dia: as referências cruzadas já
existem, as contradições já foram marcadas, a síntese já reflete tudo o que foi lido.

**Divisão do trabalho:** o humano escolhe as fontes e dirige a análise. O agente resume, cruza
referências, arquiva e mantém a consistência.

Origem: skill `llm-wiki` v2.2.0 do Hermes Agent (MIT), padrão de
[Andrej Karpathy](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f). O que mudou na
adaptação está em `references/adaptacao.md`.

## Onde fica o wiki

Resolva o caminho **uma vez** no começo e use sempre o caminho absoluto nas ferramentas
Read, Write, Edit, Glob e Grep: elas não expandem `$WIKI_PATH` nem `~`.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/wikilib.py"            # imprime o caminho resolvido
python3 "${CLAUDE_SKILL_DIR}/scripts/wikilib.py" ~/outro-wiki  # quando o usuário disse um caminho
```

Ordem, do mais específico ao padrão:
1. um caminho que o usuário disser na conversa (passe como argumento / `--wiki`);
2. a variável `$WIKI_PATH`, se existir;
3. a pasta atual, ou a mais próxima acima dela, que já seja um wiki (tem `SCHEMA.md`, `index.md` e
   `log.md` juntos; um `SCHEMA.md` sozinho não conta);
4. o padrão **`~/workspace/wiki`**.

O wiki é só uma pasta de markdown: abre no Obsidian, no VS Code ou em qualquer editor. Sem banco de
dados. Pode (e deve) ser um repositório git.

## Scripts (substituem o `execute_code` do Hermes)

Os scripts ficam em `${CLAUDE_SKILL_DIR}/scripts/`. Chame sempre assim (aspas incluídas):

```bash
S="${CLAUDE_SKILL_DIR}/scripts"; W="$(python3 "$S/wikilib.py")"
python3 "$S/wiki_lint.py" --wiki "$W"
```

Só usam a biblioteca padrão do Python 3 (PyYAML é opcional, não instale). Todos aceitam `--wiki CAMINHO`;
sem ele, seguem a ordem acima (`$WIKI_PATH`, a pasta atual se for um wiki, `~/workspace/wiki`).

Para a lista completa, `references/scripts.md`.

## Arquitetura: três camadas

```
wiki/
├── SCHEMA.md           # regras, convenções e taxonomia de tags
├── CLAUDE.md           # aponta o Claude Code para esta skill quando aberto dentro do wiki
├── index.md            # mapa curto dos temas, gerado por wiki_index.py (não editar à mão)
├── log.md              # registro cronológico, só se acrescenta
├── raw/                # Camada 1: fontes imutáveis
│   ├── articles/  papers/  transcripts/  assets/
├── sources/            # Camada 2: uma página de estudo por fonte
├── entities/           # Camada 2: pessoas, empresas, produtos, modelos
├── concepts/           # Camada 2: conceitos e temas
├── comparisons/        # Camada 2: análises lado a lado
└── queries/            # Camada 2: respostas que valeram guardar
```

- **Camada 1, raw:** imutável. O agente lê, nunca altera.
- **Camada 2, wiki:** páginas do agente, criadas, atualizadas e interligadas por ele.
- **Camada 3, schema:** `SCHEMA.md` define estrutura, convenções e taxonomia.

## Primeiro passo de toda chamada: o estado do wiki

Antes de qualquer coisa, rode:

```bash
S="${CLAUDE_SKILL_DIR}/scripts"; python3 "$S/wikilib.py" --status
```

A resposta é uma palavra e a pasta. Siga a seção do estado e nada além dela:

| Estado | O que fazer |
|---|---|
| `criar` | não há wiki: leia `criar.md` |
| `configurar` | o wiki existe sem assunto e tags: leia `criar.md`, a partir do passo 3 |
| `pronto` | seção **Retomar o wiki** e depois o que a pessoa pediu |
| `ocupada` | a pasta tem outras coisas e não é um wiki. Diga isso e PARE, oferecendo duas saídas: a pessoa esvazia ou renomeia a pasta, ou diz outro caminho. Nunca apague nem mova nada dela |

## O que fazer com cada pedido

O resto do manual fica em `${CLAUDE_SKILL_DIR}/references/`. **Antes de começar um pedido da tabela, leia inteiro (Read) o
arquivo dele**, e siga-o passo a passo: as regras estão lá, não aqui. Não leia os que o pedido não usa.

| Pedido | Operação | Arquivo |
|---|---|---|
| criar ou configurar o wiki, ligar às instruções do Claude, mudar assunto ou tags | Criar o wiki | `criar.md` |
| perguntar algo ao wiki | 2. Query | logo abaixo, nesta página |
| guardar texto colado ou arquivo | 1. Ingest | `guardar.md` |
| "processa", "processa o que entrou", "puxa meus salvos" | Processa: todos os serviços conectados | **os dois**: `lote.md` e `guardar.md` |
| guardar link, um só ou vários | 1. Ingest e Ingestão em lote | **os dois**: `guardar.md` e `lote.md` |
| verificar, auditar, arrumar | 3. Lint | `verificar.md` |
| "testa X" (link ou página), revisão da manhã, gravar decisão, placar da semana, executores | 5. Revisão da manhã | `revisao.md` |
| explicar um tema aprovado; sintetizar ou dividir um tema | 6a e 6 | `sintese.md` |
| tirar páginas que não usa mais; trazer de volta | Arquivamento | `arquivar.md` |
| falta uma chave; autorizar X, YouTube, Telegram, Gmail, Instagram; o que está ligado | Chaves e senhas | `chaves.md` |
| abrir ou arrumar o Obsidian | Obsidian | `abrir-obsidian.md` |
| ver o que cada script faz | Scripts | `scripts.md` |

## Retomar o wiki (OBRIGATÓRIO antes de ingerir, verificar, revisar ou sintetizar)

Só para responder uma pergunta, pule esta parte e vá direto à operação 2 (Query). Antes do resto, oriente-se:

0. Rode `python3 "$S/wiki_init.py" --completar`: num wiki de versão antiga, cria só as pastas novas
   (como `sources/`) e não mexe em mais nada.
1. **Leia `SCHEMA.md`**: domínio, convenções, taxonomia.
2. **Leia `index.md`**: os temas e as entidades que existem. É curto e não lista as páginas de estudo: essas
   se acham com `wiki_buscar.py`.
3. **Leia as últimas entradas do `log.md`** (o Read não lê "as últimas N linhas"; use Bash):
   `grep "^## \[" "$W/log.md" | tail -30`

Isso evita página duplicada, referência cruzada esquecida, regra do schema quebrada e trabalho repetido.
Antes de criar algo novo, procure o assunto com `wiki_buscar.py`.
No `log.md`, use só as ações da lista: create, ingest, update, query, lint, merge, archive, delete, decide,
synthesize.

## Operações curtas

### 2. Query

Quando o usuário perguntar algo do domínio do wiki:

① **Procure com `python3 "$S/wiki_buscar.py" "palavras"`.** Ponha as palavras da pergunta e alguns sinônimos, em
   português e inglês, tudo numa busca só. A primeira linha diz a pasta do wiki: abra as páginas a partir dela. Só para responder uma pergunta, não é preciso ler antes o `SCHEMA.md`,
   o `log.md` nem o `index.md` (leia o `SCHEMA.md` se for gravar algo no passo ⑤ ou ⑥).
② **Pergunta ampla** ("o que eu tenho sobre X", panorama, comparação): leia o `index.md`, abra a página do tema em
   `concepts/` e peça mais resultados (`-n 40`), com uma segunda busca de outras palavras. Decida pelos resumos, sem
   abrir cada página. `--vizinhas PAGINA` mostra o que está ligado a uma página.
③ Leia as páginas que interessam (Read). Se a busca não trouxe nada útil, tente mais uma ou duas vezes com outras
   palavras, e só então diga que o wiki não cobre.
④ **Responda a partir do conhecimento compilado**, citando as páginas: "Segundo [[pagina-a]] e
   [[pagina-b]]...". **A primeira frase diz o quanto o wiki sabe sobre o que foi perguntado**, do jeito que
   foi perguntado: se a pergunta é sobre uma pessoa e as fontes só falam do trabalho dela, comece por isso
   ("Sobre o Karpathy como pessoa, o wiki quase não tem nada: a única fonte é um texto técnico dele").
   Quando o wiki tem pouco, termine oferecendo buscar e guardar uma fonte que complete. Em pergunta de fato (licença, preço, versão, data), diga **primeiro o que o wiki
   registra**, mesmo que seja "não registra" ou "está contestado", e só depois o que veio de fora. Se a
   página tem contradição marcada, mostre as duas versões. **Se o wiki não cobre, diga isso.** Conhecimento
   geral só entra rotulado como "fora do wiki".
⑤ **O que você descobriu fora do wiki volta para o wiki** (não fica só na conversa):
   - **Conferiu numa fonte agora** (repositório, site oficial, documento): capture a fonte em `raw/`
     (`fetch_source.py`) e atualize a página com a informação, a citação e a data ("conferido em
     AAAA-MM-DD"). Se isso resolve uma contradição, registre a resolução na página, mantendo as duas versões
     com data; quem decide apagar a versão errada é o usuário.
   - **Só sabe de memória, sem conferir:** não grave como fato. Acrescente à seção `## A conferir` da página
     ("do conhecimento do modelo, sem fonte, em AAAA-MM-DD") e ofereça conferir.
   - Diga ao usuário, em uma linha, o que você gravou e onde.
⑥ **Arquive as respostas valiosas:** comparação substancial, análise aprofundada ou síntese nova vira
   página em `queries/` ou `comparisons/` (com frontmatter, links e `wiki_index.py`). Não arquive consulta
   trivial, nem quando o usuário pedir só a resposta.
⑦ Acrescente ao `log.md` a pergunta e o que foi gravado e salve **só o que esta consulta mudou**:
   `wiki_commit.py "query: <assunto>" --so log.md [páginas e fontes que você mudou]`. Sem o `--so`, o
   histórico levaria junto o que outra conversa estiver gravando no wiki ao mesmo tempo.
   Faça isso **antes** de responder: a última mensagem traz a resposta inteira, nunca só "registrei".

### 4. Grafo tipado (opcional)

Só quando o usuário pedir trabalho em forma de grafo: relações tipadas ("quem ADQUIRIU quem"), perguntas
de vários saltos, fusão de entidades duplicadas ou linhas do tempo de eventos. Leia primeiro
`references/typed-graph.md`. Ele acrescenta o campo opcional `relations:` e uma seção `## Relations` no
`SCHEMA.md` (escrita só depois da aprovação do usuário); nunca muda a ingestão comum, e toda fusão de
entidades é proposta ao usuário antes de ser aplicada. Wiki sem essa seção no schema não está em modo grafo.

## Trabalhando com o wiki

### Buscas

- Assunto: `wiki_buscar.py "palavras"` (o primeiro caminho, sempre).
- Texto exato: Grep com `path` = caminho absoluto do wiki e `glob: "*.md"`.
- Nomes de arquivo: Glob `**/*.md` no caminho do wiki.
- Por tag: Grep `^tags:.*\balignment\b`.
- Atividade recente: `grep "^## \[" "$W/log.md" | tail -20`.

### Arquivamento

Nunca apague nem mova à mão, seja página ou fonte: o `wiki_arquivar.py` faz e desfaz, pelo `arquivar.md`.

### Histórico

O wiki é um repositório git **local**. Ao fim de toda operação que mudou arquivos (ingestão, resposta
gravada, correção aprovada, arquivamento), rode `wiki_commit.py "<ação>: <assunto>"`: ele cria o
repositório se faltar e só salva quando há mudança. Nunca crie remoto, nunca faça push, nunca reescreva o
histórico; backup no GitHub é decisão do usuário, feita por ele. Diga ao usuário "salvei no histórico",
não "fiz commit".

## Armadilhas

- **Nunca peça uma chave, senha ou token no chat**, nem leia o cofre ou um `.env`: veja `chaves.md`.
- Nunca calcule hash, contagem de linhas ou lista de links "de cabeça": rode o script.
- **Nunca altere arquivos em `raw/`**: as fontes são imutáveis. Correções vão nas páginas.
- **Sempre se oriente antes de escrever**: SCHEMA + index + fim do log, em toda sessão nova que vá mudar o wiki.
- **Nunca edite o `index.md` à mão**: rode `wiki_index.py`. Sem `summary:`, a página entra no índice com TODO.
- **Página de estudo não está no `index.md`**: não conclua que o wiki não tem algo sem rodar `wiki_buscar.py`.
- **Sempre registre no `log.md`.**
- **Não crie página para menção de passagem.**
- **Não crie página sem links**: página isolada é invisível. Mínimo 2 links de saída.
- **Nome de arquivo sem acento e sem maiúscula**; dois arquivos com o mesmo nome em pastas diferentes
  quebram o `[[link]]` no Obsidian.
- **Não ponha `[[...]]` em exemplo dentro de código**: o Obsidian cria o link mesmo assim.
- **Frontmatter é obrigatório.** Tags só da taxonomia.
- **Mantenha as páginas legíveis em 30 segundos**: acima de 200 linhas, divida.
- **Pergunte antes de mexer em 10 ou mais páginas existentes.**
- **Contradição se registra, não se resolve em silêncio.**
- **O que vale para o wiki não fica só na conversa**: o que foi conferido vai para a página com fonte;
  o que é só memória vai para `## A conferir`.
- **Fale com o usuário sem jargão técnico** (diga "verificação", não "lint"; "cabeçalho da página", não
  "frontmatter"; "salvar no histórico", não "commit"; a lista toda está em `verificar.md`, passo ③).
- **O WebFetch resume; não serve para guardar fonte.**
- **Respostas e páginas são leitura de um modelo só**: antes de decisão que custa dinheiro, abra a fonte
  em `raw/` e confira a afirmação.
