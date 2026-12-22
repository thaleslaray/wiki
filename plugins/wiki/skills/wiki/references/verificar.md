# Verificar o wiki

> Parte do manual da skill `wiki`. `$S` (pasta dos scripts) e `$W` (pasta do wiki) são os da entrada (`SKILL.md`):
> defina os dois em todo comando do Bash. Uma "operação N" citada aqui está no arquivo que a tabela da entrada indica.

### 3. Lint

Quando o usuário pedir lint, health-check ou auditoria:

① Rode `wiki_lint.py`. Ele cobre: links quebrados (ignora `[[...]]` dentro de código), páginas com o
   mesmo nome em pastas diferentes, órfãs, temas e entidades fora do índice ou índice apontando para o nada, páginas de estudo sem apelidos,
   frontmatter incompleto, tags fora da taxonomia, fontes inexistentes, citações malformadas ou fora do
   arquivo, mudança no conteúdo de `raw/` (sha256), páginas velhas, contradições e baixa confiança,
   tamanho acima de 200 linhas, mínimo de links de saída, marcadores de proveniência, log acima de 500
   entradas e, no modo grafo, as relações. Ele também dá uma nota de organização de 0 a 100, que mede a
   forma do wiki, não se o conteúdo está certo.
② **Faça a parte que script não faz**, lendo as páginas: confira 10 citações sorteadas
   (`wiki_citations.py --sample 10`) e relate quantas as linhas sustentam; afirmações conflitantes entre páginas do mesmo
   tema que ainda não estão marcadas; conceitos importantes citados sem página própria; lacunas que uma
   busca na web poderia preencher; perguntas novas que valeria investigar.
③ **Relate em português simples**, para quem não é técnico, agrupando por gravidade (links quebrados >
   páginas soltas > fonte alterada > contradições > páginas desatualizadas > estilo), com o arquivo e a ação
   sugerida para cada item. Comece com uma frase que diga se o wiki está em ordem e o que pede decisão do
   usuário. Não use jargão: diga "verificação" (não "lint"), "cabeçalho da página" (não "frontmatter"),
   "página solta" (não "órfã"), "confiança baixa" (não "confidence: low"), "fonte alterada desde que foi
   guardada" (não "drift"/"sha256"), "salvar no histórico" (não "commit"). Termo técnico, se for
   inevitável, vai entre parênteses depois da palavra comum. Verificação limpa prova a forma, não a verdade
   do conteúdo.
④ Não conserte nada sem o usuário pedir, a não ser o índice (`wiki_index.py`) e a rotação do log.
⑤ Acrescente ao `log.md`: `## [AAAA-MM-DD] lint | N problemas encontrados`; se o usuário aprovou correções
   ou algum arquivo mudou, `wiki_commit.py "lint: correções aprovadas"`.
