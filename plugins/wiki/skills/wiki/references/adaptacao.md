# Adaptação da skill llm-wiki (Hermes Agent v2.2.0) para o Claude Code

Origem: `NousResearch/hermes-agent`, `optional-skills/research/llm-wiki/` (SKILL.md com 518 linhas e
`references/typed-graph.md`), licença MIT. Adaptado e testado em 2026-12-17, com Claude Code 2.1.346.

## Por que adaptar

A estrutura do Hermes é diferente da do Claude Code em pontos que a skill pressupõe:

| No Hermes | No Claude Code | Consequência para a skill |
|---|---|---|
| A descrição da skill é cortada em 60 caracteres no índice de skills | A descrição inteira (até 1.536 caracteres com `when_to_use`) decide a ativação | Descrição reescrita com gatilhos em português e com a fronteira em relação às skills do Lipowczan e do brain |
| `read_file` com `offset` negativo lê as últimas N linhas | O Read não tem isso | "Ler o fim do log" virou `grep "^## \[" log.md \| tail -30` |
| `search_files` (ripgrep, regex com recuo para literal) | Grep e Glob | Exemplos de busca reescritos |
| `web_extract` devolve o markdown da página e aceita PDF | O WebFetch devolve um **resumo** feito por outro modelo | Proibido usar o WebFetch para capturar fonte; criado o `fetch_source.py` |
| `execute_code` (Python num kernel com acesso a arquivos) | Não existe; há Bash | Scripts versionados em `scripts/`, chamados por `${CLAUDE_SKILL_DIR}` |
| `skill_view(name, file_path=...)` para ler `references/` | Read com o caminho da pasta da skill | Referências apontadas por caminho relativo |
| `$WIKI_PATH` no `~/.hermes/.env` | Ordem: caminho dito na conversa > `$WIKI_PATH` > pasta atual se for wiki (trio `SCHEMA.md`+`index.md`+`log.md`) > `~/workspace/wiki`; `python3 scripts/wikilib.py` imprime o caminho | As ferramentas de arquivo não expandem `$VAR` nem `~`: resolver uma vez e usar o caminho absoluto |
| Frontmatter `version`, `platforms`, `metadata.hermes.*` | Ignorados pelo Claude Code | Removidos |
| "Contexto de cron": sem usuário para responder | `claude -p` e tarefas agendadas | A regra de pular a conversa e a regra das 10 páginas ganharam versão para sessão sem usuário |

## Defeitos da skill original encontrados nos testes

1. **Blocos de código aninhados quebrados.** O template do SCHEMA.md (bloco ```markdown) tem um ```yaml dentro.
   O fechamento indentado da linha 147 encerra o bloco externo, e o ``` da linha 215 abre um bloco em vez de
   fechar. Com o Opus não houve dano (o SCHEMA saiu completo), mas é ambíguo para modelos menores.
   Correção: os templates viraram arquivos em `references/templates/`.
2. **O índice é mantido à mão.** É a parte mais propensa a ficar desatualizada. Correção: `wiki_index.py`
   gera o `index.md` a partir do campo novo `summary:`; em wiki antigo, aproveita os resumos já escritos.
3. **O lint é feito lendo página por página.** Funciona com 13 páginas e não escala. Na rodada original, o
   agente declarou o grafo "conferido por script", e o lint determinístico achou 16 erros de domínio e alcance
   nas relações. Correção: `wiki_lint.py` (0,1 s para 600 páginas) mais a revisão de conteúdo pelo agente.
4. **Hash calculado com comandos improvisados.** Funcionou nos testes, mas depende de o agente acertar o
   que é o "corpo". Correção: `raw_hash.py stamp/check`.
5. **Proveniência sem linhas.** `^[raw/arquivo.md]` não permite conferir uma afirmação sem reler a fonte.
   Correção (emprestada do llmwiki): `^[raw/arquivo.md:N-M]` com `raw_hash.py numbered`, verificado pelo lint.
6. **Fontes em wikitexto gravadas como `.md`.** Os `[[Ficheiro:...]]` da Wikipédia viram links fantasmas no
   Obsidian. Aconteceu nas duas versões quando o Firecrawl ficou sem créditos. Correção: `fetch_source.py`
   grava esse tipo de fonte como `.txt`, e o lint avisa.

## Seção por seção: onde está cada parte do original

Uma linha por seção, título ou passo numerado do original, com o nome exato dele na primeira coluna.

| Seção do Hermes | Onde está na adaptada | Mudança |
|---|---|---|
| frontmatter (name, description, version, author, license, platforms, metadata) | frontmatter do SKILL.md | só `name` e `description`; descrição com gatilhos em PT |
| When This Skill Activates | `description` | o Claude Code ativa pela descrição; os 6 gatilhos foram para lá |
| Wiki Location | "Onde fica o wiki" | `settings.json` no lugar do `.env` do Hermes; caminho absoluto nas ferramentas |
| Architecture: Three Layers | "Arquitetura: três camadas" | mais `CLAUDE.md` dentro do wiki |
| Resuming an Existing Wiki | "Retomar um wiki existente" | igual |
| Resuming ① Read SCHEMA.md | Retomar, passo 1 | igual |
| Resuming ② Read index.md | Retomar, passo 2 | igual |
| Resuming ③ Scan recent log.md | Retomar, passo 3 | `grep "^## \[" log.md \| tail -30` no lugar do offset negativo |
| Initializing a New Wiki | "Criar o wiki" + `wiki_init.py` + `wiki_config.py` | estrutura, assunto e tags gravados só por script, a partir de modelos fixos |
| SCHEMA.md Template | `references/templates/SCHEMA.md` | arquivo próprio (corrige os blocos aninhados) |
| Template: Domain | § Domain | mais idioma das páginas |
| Template: Conventions | § Conventions | nomes sem acento; índice gerado; proveniência com linhas |
| Template: Frontmatter | § Frontmatter | mais `summary:` e `aliases:` |
| Template: raw/ Frontmatter | § Frontmatter das fontes | gerado por `raw_hash.py` |
| Template: Tag Taxonomy | § Tag Taxonomy | formato que o lint lê (inglês ou português) |
| Template: Page Thresholds | § Page Thresholds | igual |
| Template: Entity Pages | § Entity Pages | igual |
| Template: Concept Pages | § Concept Pages | igual |
| Template: Comparison Pages | § Comparison Pages | igual |
| Template: Update Policy | § Update Policy | "quem decide é o dono" explícito |
| index.md Template | `wiki_index.py` | gerado; divide seções com mais de 50 itens por letra; desde a 1.26 não lista as páginas de estudo, que se acham com `wiki_buscar.py` |
| log.md Template | `references/templates/log.md` | igual, com as ações `merge` e `archive` |
| Core Operations | "Operações" | igual |
| 1. Ingest | "### 1. Ingest" | 6 passos, como no original |
| Ingest ① Capture the raw source | Ingest ① + `fetch_source.py` + `raw_hash.py check/stamp` | raw/pdftotext/context.dev/Firecrawl; sem WebFetch; `.txt` para wikitexto; reingestão por hash |
| Ingest ② Discuss takeaways | Ingest ② | pular em `claude -p` |
| Ingest ③ Check what already exists | Ingest ③ | igual |
| Ingest ④ Write or update wiki pages | Ingest ④ | mais `summary:`; citação com linhas e regras do marcador |
| Ingest ⑤ Update navigation | Ingest ⑤ | `wiki_index.py` |
| Ingest ⑥ Report what changed | Ingest ⑥ | confere as citações (`wiki_citations.py`) e roda o lint antes de dizer que terminou |
| 2. Query | "### 2. Query" | 6 passos, como no original |
| Query ① Read index.md | Query ① e ② | desde a 1.26: busca primeiro (`wiki_buscar.py`); o índice, só em pergunta ampla |
| Query ② For wikis with 100+ pages | Query ② | Grep no lugar do `search_files` |
| Query ③ Read the relevant pages | Query ③ | Read no lugar do `read_file` |
| Query ④ Synthesize an answer | Query ④ | "o wiki não cobre" explícito; contradição mostrada nos dois lados |
| Query ⑤ File valuable answers back | Query ⑤ | com frontmatter, links e `wiki_index.py` |
| Query ⑥ Update log.md | Query ⑥ | igual |
| 3. Lint | "### 3. Lint" | script + leitura do agente |
| Lint ① Orphan pages | `wiki_lint.py` orphan | o index não conta como link de entrada |
| Lint ② Broken wikilinks | broken-link | ignora `[[...]]` em código; resolve `[[a\|b]]`, `[[a#h]]`, anexos |
| Lint ③ Index completeness | index | nos dois sentidos, mais a contagem |
| Lint ④ Frontmatter validation | frontmatter | campos, tipo, datas |
| Lint ⑤ Stale content | stale | pelo `ingested` das fontes que citam o título ou um alias |
| Lint ⑥ Contradictions | contested + leitura do agente | o script lista as marcadas; o agente procura as não marcadas |
| Lint ⑦ Quality signals | confidence | igual |
| Lint ⑧ Source drift | drift | igual |
| Lint ⑨ Page size | size | igual |
| Lint ⑩ Tag audit | tags + "Tags em uso" | igual |
| Lint ⑪ Log rotation | log | o script avisa; o agente renomeia |
| Lint ⑫ Report findings | saída do script + Lint ③ | nota de saúde de 0 a 100 |
| Lint ⑬ Append to log.md | Lint ⑤ | igual |
| 4. Typed Graph | "Grafo tipado" + `references/typed-graph.md` | igual |
| Working with the Wiki | "Trabalhando com o wiki" | igual |
| Searching | "Buscas" | Grep e Glob |
| Bulk Ingest | "Ingestão em lote" | subagentes para ler muitas fontes |
| Archiving | "Arquivamento" | igual; "nunca apague, mova" |
| Obsidian Integration | "Obsidian" + `references/obsidian.md` | igual |
| Obsidian Headless | `references/obsidian.md` | systemd vira nota; LaunchAgent no macOS |
| Pitfalls | "Armadilhas" | mais 6 (índice à mão, acento em nome, `[[...]]` em código, WebFetch, modelo único, contradição em silêncio) |
| Related Tools | removida (2026-12-17) | Falava de ferramentas que o aluno não tem; a exclusão do Lipowczan já está na descrição da skill |
| typed-graph: Ground rules | `references/typed-graph.md` | igual |
| typed-graph: 1. Scope test | idem | igual |
| typed-graph: 2. Relations schema | idem | igual; o lint lê a tabela `## Relations` |
| typed-graph: 3. Typed relations on pages | idem | igual; o lint confere domínio, alcance e evidência |
| typed-graph: 4. Quality gate | idem | igual |
| typed-graph: 5. Alias merging | idem | o bloqueio começa por `wiki_graph.py aliases` |
| typed-graph: 6. Graph queries | idem | `wiki_graph.py edges/paths/neighbors` no lugar do `execute_code` |
| typed-graph: 7. Extra lint checks (graph mode only) | `wiki_lint.py` | automático quando o SCHEMA tem `## Relations` |
| typed-graph: Pitfalls | idem | igual |
| typed-graph: Credits | idem | igual (licença MIT do graph-engineering preservada) |

Nenhuma seção do original ficou sem lugar.

## Ajustes depois do comparativo das 4 versões (2026-12-17)

O comparativo (`COMPARATIVO.md`, na raiz do projeto) apontou três pontos fracos. Os três foram corrigidos e
conferidos numa sessão real:

1. **Histórico local automático.**
   - `wiki_commit.py` cria o repositório se faltar e salva só quando há mudança. Nunca cria remoto nem faz push.
   - `wiki_init.py` já faz o primeiro commit.
   - A skill manda salvar ao fim de toda operação que muda arquivos.
2. **O que foi conferido na conversa volta para a página.**
   - Em pergunta de fato, a resposta diz primeiro o que o wiki registra.
   - O que for conferido fora entra na página com a fonte guardada em `raw/` e a data ("conferido em").
   - O que for só memória vai para `## A conferir`, nunca como fato.
   - Na conferência, a licença do Lightpanda virou fonte nova e seção da página, e a contradição ficou para o dono decidir.
3. **Português simples na verificação.**
   - O relatório do `wiki_lint.py` e as falas da skill trocam o jargão por português: "página solta", "cabeçalho", "fonte alterada", "nota de organização", "salvar no histórico".
   - Os nomes internos das checagens (`--json`) não mudaram.
   - Na conferência, a resposta saiu sem nenhum termo técnico.

## Proteções e reserva tiradas do código do Hermes (2026-12-17)

O `web_extract` do Hermes (`tools/web_tools.py`) não extrai nada sozinho. Ele escolhe um provedor externo:
- **Pagos:** Tavily, Perplexity, Exa, Parallel, Keenable, Firecrawl (ou o Firecrawl gerenciado da Nous).
- **Gratuitos:** versões públicas sem chave do Exa, Parallel, Firecrawl e Keenable, via MCP (`plugins/web/keyless_mcp.py`).

Não há extrator local para copiar. O que foi trazido para o `fetch_source.py`:
- **Recusa de URL com credencial** (como `agent/redaction/url.py`):
  - formatos de chave conhecidos;
  - parâmetros de credencial;
  - usuário e senha na URL;
  - valores das chaves configuradas neste computador.
- **Bloqueio de rede interna** (como `utils/url_safety.py`): localhost, IPs privados, CGNAT e metadados de nuvem, inclusive em nomes que resolvem para eles e em cada redirecionamento.
- **Imagens em base64 viram `[IMAGE: ...]`.**
- **O Exa gratuito como reserva** (`web_fetch_exa` em `https://mcp.exa.ai/mcp`), depois do context.dev e do Firecrawl.
- **Resgate:** se o site recusar o download direto (ex.: npm responde 403), os leitores remotos ainda são tentados.

O Hermes também não cria `AGENTS.md` para o wiki:
- Ele lê um arquivo de projeto por sessão, na ordem `.hermes.md`/`HERMES.md` → `AGENTS.md` → `CLAUDE.md` → `.cursorrules` (`agent/prompt_builder.py`).
- O wiki dele funciona de qualquer pasta porque a lista de skills vai em toda sessão, com a regra "carregue se for minimamente relevante", e o `WIKI_PATH` fica fixo no `~/.hermes/.env`.

## O que veio de fora do Hermes

- **llm-wiki-compiler (atomicstrata):**
  - citações por intervalo de linhas e a validação delas;
  - nota de saúde (−4 por link ou citação quebrada, −2 por contradição, −1 pelo resto);
  - recusa de página de login.
- **Testes das provas:** a conferência de citações mostrou que o agente punha marcadores soltos, abaixo de
  títulos, e citava uma linha só para frases com vários fatos. Daí vieram a regra "o marcador fecha a frase que
  sustenta", o erro "citação solta" no lint e o `wiki_citations.py`, que a ingestão passou a usar para o agente
  conferir as próprias citações.
- **Curso do Paweł Lipowczan:**
  - `[[...]]` dentro de código é falso positivo de link e fica ignorado;
  - "lint limpo prova a forma, não a verdade";
  - nunca apagar, só mover;
  - "a base cita ou admite que não sabe";
  - abrir a fonte antes de decisão que custa dinheiro;
  - o caso do `No module named yaml`, motivo de os scripts não dependerem do PyYAML.

## Pasta padrão `~/workspace/wiki` (2026-12-17)

- O padrão deixou de ser `~/wiki` e passou a ser `~/workspace/wiki`, ao lado do brain (`~/workspace/brain`).
- Antes do padrão, a skill reconhece a pasta atual (ou uma acima) como wiki quando ela tem `SCHEMA.md`, `index.md` e `log.md` juntos. Um `SCHEMA.md` sozinho não basta, para não confundir com `~/workspace/brain/clientes/SCHEMA.md`.
- Não precisa mais de `env` no `settings.json`: `$WIKI_PATH` continua valendo para quem quiser outro lugar.

## Plugin `wiki` e criação determinística (2026-12-17)

- A skill virou o plugin `wiki` (repositório `thaleslaray/wiki`), com uma skill só: `/wiki`.
- Toda chamada começa por `wikilib.py --status`, que diz `criar`, `configurar`, `pronto` ou `ocupada`.
- A criação não depende do modelo: `wiki_init.py` copia os modelos fixos de `references/templates/`
  (inclusive o `.gitignore`), confere a lista de pastas e arquivos e salva no histórico. O modelo só
  conversa: pergunta o assunto e propõe as tags, e `wiki_config.py` grava as duas coisas, recusando tags
  fora da regra (10 a 20, minúsculas, sem acento, sem repetição; o grupo Meta é fixo).
- Mesmas respostas, mesmo wiki, byte a byte: os testes conferem isso.
- O lint passou a acusar pasta ou arquivo da estrutura faltando, wiki sem assunto e tags, e ação do
  `log.md` fora da lista. Os três apareceram na auditoria do primeiro teste real.
- A seção "Wiki" das instruções globais do Claude é acrescentada pela própria skill no primeiro uso,
  com texto fixo e só com a permissão da pessoa.


## 1.0.1: ligação às instruções do Claude por script (2026-12-17)

- No primeiro teste real do plugin, a sessão acrescentou a seção Wiki ao `~/.claude/CLAUDE.md` sem avisar
  antes, e o texto fixo brigava com o do cérebro ("guardar ou anotar vai para o cérebro").
- Agora `wiki_ligar.py` diz se o wiki já está ligado e, com `--apply`, acrescenta um de dois textos fixos:
  a versão "com brain" (quando as instruções falam de `~/workspace/brain`) diz que um "guarda isso" sem
  falar do wiki continua indo para o cérebro; a versão simples vale para quem não tem o cérebro.
  Só acrescenta no fim, confere e nunca edita a seção do cérebro.
- O pedido de permissão vai na mesma pergunta das tags, e o SKILL.md proíbe editar o `CLAUDE.md` à mão.

## 1.0.2: tag nova entra sozinha, por script (2026-12-17)

- O SKILL.md tinha duas regras que brigavam: "tag nova entra primeiro no SCHEMA" (o modelo edita sozinho)
  e "mudar as tags é decisão da pessoa". E o limite de 10 a 20 só era conferido na criação.
- No comparativo: o Hermes original deixa o modelo acrescentar à mão (a lista nasceu com 33 tags, contra a
  regra de 10 a 20); o Lipowczan usa tags livres (70 tags diferentes para 27 notas); o Build It For Me não
  usa tags.
- Agora `wiki_tags.py add "Grupo" tag` é o único jeito de criar tag nova: confere o formato, recusa tag
  repetida ou parecida com uma da lista (`claudecode`, `agente`, `videos`, `copywritting`), nunca mexe no
  grupo Meta e registra `update | Tag nova` no `log.md`. A tag nova aparece no resumo do ingest.
- `wiki_tags.py list` mostra quantas páginas usam cada tag. A verificação pede para juntar tags quando a
  lista passa de 30. Tirar, renomear ou juntar tags continua sendo decisão da pessoa.

## 1.0.3: Obsidian configurado e atualização automática (2026-12-17)

- No teste real, a sessão abriu o Obsidian sem carregar o cofre, mandou procurar um menu com nome errado
  e gravou a configuração à mão com o Obsidian aberto.
- Agora `wiki_init.py` grava `.obsidian/app.json` e `.obsidian/graph.json` a partir de modelos fixos, sem
  sobrescrever o que o Obsidian já tenha escrito. Uma pasta com só `.obsidian/` ainda conta como vazia.
- `wiki_obsidian.py abrir` usa `obsidian://open?path=` quando o cofre já está registrado e, na primeira
  vez, abre o Obsidian e diz o botão ("Abrir pasta como cofre"). O link `obsidian://` não registra cofre
  novo, segundo a documentação do Obsidian.
- O INSTALL.md liga `"autoUpdate": true` na entrada do catálogo em `~/.claude/settings.json`; o campo
  vale em qualquer arquivo de configuração, segundo a referência de configurações do Claude Code.

## 1.0.4: redes sociais pelo ScrapeCreators (2026-12-17)

- Sem login, X e Instagram mostram pouco ou nada; os leitores genéricos (context.dev, Firecrawl, Exa)
  e o download direto costumam trazer a tela de login, que o script recusa.
- Com `SCRAPECREATORS_API_KEY`, `fetch_source.py` reconhece o link de um post (X, Instagram, TikTok,
  YouTube) e usa a API: `/v1/twitter/tweet`, `/v1/instagram/post` (+ `/v2/instagram/media/transcript`
  em vídeo), `/v2/tiktok/video?get_transcript=true`, `/v1/youtube/video` + `/v1/youtube/video/transcript`.
  A chave vai só no cabeçalho `x-api-key`, nunca na URL.
- Testado ao vivo em 17/12/2026 com um post de cada rede (os exemplos públicos da documentação da API e
  um tweet do Karpathy); os testes automáticos usam respostas fixas, sem rede.

## 1.0.5: lista de links é lote (2026-12-17)

- Num uso real, "guarda isso na wiki" com 50 links colados virou uma fonte só (a lista) e uma página de
  "radar", sem abrir nenhum link; depois a sessão parou para perguntar sobre créditos, descartou um link
  por conta própria e, ao processar, dividiu a escrita entre vários agentes ao mesmo tempo.
- Agora: lista de links = lote; `fetch_source.py --lista` baixa tudo em paralelo (6 por vez, com trava
  na hora de escolher o nome do arquivo); subagentes só leem; a sessão principal escreve numa passada;
  teto de 100 créditos sem perguntar; nunca descartar link sem a pessoa pedir.

## 1.0.6: link repetido não é baixado de novo (2026-12-17)

- A sessão do lote de 50 links foi interrompida depois de baixar 46 fontes e antes de escrever as páginas.
  Pedir de novo baixaria tudo outra vez (o script nunca sobrescreve, então criaria `nome-2.md`) e gastaria
  os créditos de novo. Agora o script procura o mesmo `source_url` em `raw/` antes de baixar.

## 1.0.7: aprofundar é o padrão (2026-12-17)

- No lote de 47 links, a sessão guardou os posts, mas não o que eles apontavam: guias, artigos, drives,
  listas de repositórios. Repositórios grandes foram lidos só pelo começo do README (o ECC, com 2.263
  linhas, virou uma frase). Com o dono pedindo "baixar e completar", entraram mais 56 destinos.
- Agora o aprofundamento é a regra, sem perguntar: seguir o destino do post (um nível), abrir os itens de
  listas, clonar e estudar repositórios, tratar imagens. Repositório é clonado raso numa pasta temporária
  e apagado; ficam só os textos que explicam o projeto, com o commit.
- Uma consulta feita em outra conversa salvou no histórico, com `git add -A`, as 47 fontes que o lote
  ainda estava baixando. `wiki_commit.py --so` resolve: a consulta salva só o que ela mudou.
- Das 98 citações do lote, 72 não tinham as linhas; a verificação passou a listá-las.
- Uma consulta "o que tem sobre o Karpathy" respondeu com o conteúdo do gist, sem dizer logo que o wiki
  não tinha nada sobre ele como pessoa. A primeira frase da resposta agora diz isso.

## 1.0.8: uma regra só para .txt (2026-12-17)

- No teste real da 1.0.7, a sessão renomeou à mão duas fontes de `.md` para `.txt` (o README do repositório,
  com HTML, e o texto extraído de uma imagem), porque a verificação acusava links falsos no Obsidian.
- O script de captura só olhava wikitexto; a verificação olhava também HTML. Agora os dois usam
  `wikilib.needs_txt`, e o SKILL.md diz que é o script que decide e que fonte guardada não se renomeia.

## 1.0.9: medir a profundidade (2026-12-17)

- O dono desconfiou que as fontes entravam de forma superficial. Medido no wiki dele: das 129 fontes, 66
  tinham 150 linhas ou mais; 14 repositórios estavam na lista `sources:` de uma página sem nenhuma
  frase que os citasse, e várias fontes grandes tinham de 1 a 3 citações.
- A verificação só conferia a forma e a citação, não a profundidade. Agora há os itens "lida por cima"
  e "fonte só listada", o script `wiki_cobertura.py` e o campo `fontes_por_cima:` para o uso parcial
  de propósito.

## 1.1.0: estudar a fonte e dizer o que ela é para você (2026-12-18)

- **Mudança uma por vez, medida em benchmark** (pasta `bench/`, fora do repositório):
  - fontes que já tinham dado errado no wiki real;
  - gabaritos escritos por agentes que leram a fonte inteira;
  - juízes separados de quem escreveu o wiki;
  - duas rodadas por versão, para saber a variação.
- **Baseline (1.0.9):** 58% dos pontos-chave e 93% de citações certas. ECC e OpenMAIC ficavam abaixo de 50%.
- **Página de estudo:** 91% dos pontos-chave. Mas o dono leu e disse que não via como aquilo o ajudava. Era um
  resumo fiel da fonte, e só isso. Daí veio a régua de utilidade (decidir, aplicar, ensinar, ligar ao que já
  foi pesquisado), com gabarito validado pelo dono.
- **"Para você":** a primeira versão lia o cérebro do dono e deu 75%. O dono pediu que o wiki não consulte o
  cérebro. A versão que tira tudo do próprio wiki, testada num wiki com histórico, deu 83%.
- **Skills instaladas:** foram testadas e ficaram de fora. Com `wiki_ferramentas.py`, o acerto em "você já tem" passou
  de 30% para 58%, e nenhuma skill foi inventada. Mas a utilidade geral mal mudou (85% contra 83%, dentro da
  variação). A busca é por palavras da descrição, e errava justo as skills mais importantes, como a `/producao` para
  o "trace" de uma fábrica de conteúdo, que está no corpo da skill e não na descrição. O dono decidiu tirar: esquecer
  as skills que tem é um problema maior que o wiki, para resolver à parte (um catálogo de skills). O script ficou
  guardado no benchmark.
- **"O que é, de fato" e nota de rodapé:**
  - **O que motivou:** o dono leu a página do Glide e reclamou de duas coisas. Os `^[raw/...]` no meio do texto
    atrapalhavam a leitura. E a página não dizia o que o produto faz: tratou como "mais um clone do Skydive", sem
    explicar que ele junta um agente de tela local, o controle do Mac pelo iPhone via Tailscale e os comandos pelo
    Raycast.
  - **O resultado no benchmark com histórico:**
    - o entendimento na abertura foi de 70% para 86%, e o Glide foi de 57% para 93%;
    - a legibilidade ficou "boa" em 12 de 12 aberturas, contra 1 de 12 antes;
    - a utilidade (85%) e a fidelidade (97%) se mantiveram.
  - **As citações certas na amostra caíram de 13,5 para 11.** As parciais vinham do próprio parágrafo de
    entendimento, que juntava vários fatos com uma nota só. A correção foi deixar essa seção sem nota, como leitura
    do wiki.
- **"Como funciona" e uma página por assunto:**
  - **O que motivou:** o dono entendeu o que o Glide faz, mas não como ("zero token é maravilhoso, mas como?").
  - **Primeira tentativa (v6):** uma seção longa com o mecanismo. Ela deixou a explicação bem mais clara, mas custou
    7 pontos de utilidade. Numa rodada, ela ainda dividiu o post e o repositório em duas páginas, e a explicação foi
    parar na página que o dono não abre.
  - **Segunda tentativa (v7):** a seção ficou curta (truque, exemplo e preço), e o post entra na página do produto
    que anuncia.
  - **Resultado da v7 contra a v5:**
    - mecanismo de 75% para 79%, com as duas rodadas acima das duas da v5;
    - clareza boa em 10 de 12 páginas, contra 3;
    - utilidade igual (84%) e entendimento de 86% para 88%;
    - fidelidade 95%, contra 97%.
  - **O custo por rodada subiu de cerca de US$ 4 para US$ 5 a 7.**


## 1.2.0: decidir o que fazer com cada fonte e sintetizar os temas (2026-12-18)

- **O que motivou:** o dono guarda muito e usa pouco. Queria uma revisão diária, logo de manhã, que fizesse cada item
  virar uma decisão (guardar, testar, aplicar, ensinar, descartar) e mostrasse os temas que estão crescendo. Ele já
  fazia isso no Notion, com os campos Ação, Veredicto, Resultado e Abstraction Level.
- **De onde veio o desenho** (pesquisas em `~/pesquisas/`, de 18/12/2026, uma de métodos e outra só de artigos
  científicos):
  - fila de tamanho fixo, para a revisão não virar dívida;
  - o dono decide antes de ver o veredito do agente, para não só concordar com ele;
  - teste com "o que testar" e "como saber", e uma pergunta de "desistiu?" depois de 14 dias;
  - volta espaçada (7, 30 e 90 dias);
  - um placar que diz quando nada virou nada.
- **Limiares decididos pelo dono:** 2 fontes (ou 1 central) criam a página de conceito; 3 dão a síntese completa,
  proposta na revisão; 40 viram proposta de divisão.
- **Síntese no lugar:** o "Entendimento atual" é reescrito só quando a fonte nova aprofunda, supera ou reorganiza o
  tema; os blocos "Acréscimos de AAAA-MM-DD" só crescem. A regra de confiança veio do The Grid: repetição da mesma
  origem não é consenso.
- **Achado no teste com uma cópia do wiki:** num wiki que já existe, a revisão propunha 15 sínteses no primeiro dia.
  Ficou em 2 temas por dia, dos maiores para os menores; o tema deixado para depois some por 30 dias.
- **O que é mecânico vai em script, com teste:** a montagem da fila, a gravação das decisões e o placar. O agente
  só sugere e traduz a fala do dono para o lote; nunca grava a decisão sozinho.
- **Ainda não medido:** como o agente escreve a síntese e se o "Entendimento atual" evolui certo com fontes
  chegando em sequência. Isso fica para o benchmark de acúmulo.
