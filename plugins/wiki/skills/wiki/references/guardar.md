# Guardar uma fonte

> Parte do manual da skill `wiki`. `$S` (pasta dos scripts) e `$W` (pasta do wiki) são os da entrada (`SKILL.md`):
> defina os dois em todo comando do Bash. Uma "operação N" citada aqui está no arquivo que a tabela da entrada indica.

### 1. Ingest

**A fonte é um link, mesmo um só? Leia agora também o `lote.md` inteiro, na mesma chamada**, antes de baixar: é lá que está
como seguir o que a fonte aponta (passo 4), ler repositório e tratar imagem. Texto colado sem link não precisa dele.

Quando o usuário trouxer uma fonte (URL, arquivo, texto colado):

① **Capture a fonte bruta, inteira e literal** em `raw/`:
   - **Reingestão primeiro:** o `fetch_source.py` não baixa de novo um link que já está em `raw/` (devolve
     `"ja_existia": true`). Para saber se a fonte mudou, baixe com `--de-novo` e compare com
     `raw_hash.py check "$W/raw" --url URL`.
     `new`: siga. `unchanged`: baixe de novo para `/tmp` e compare; se for igual, não processe nada e
     registre no log. `changed`: capture a versão nova num arquivo novo (raw é imutável), reingira e diga
     ao usuário o que mudou.
   - **Apresentação dos conectores:** na primeira captura que dá certo num wiki, o resultado do
     `fetch_source.py` traz `conectores.dizer_ao_dono`: o que está pronto neste computador e o que dá para
     ligar. Mostre esse texto ao dono **uma vez**, no fim do relato da ingestão, como veio, sem perguntar nada e
     sem instalar nada por conta própria. Ele só aparece uma vez por wiki. Se o dono perguntar depois ("o que
     meus conectores têm pronto?", "o que dá para ligar?"), rode `python3 "$S/conectores/doctor.py" --resumo`.
     Se ele pedir para ligar algo ("instala o crw"), siga o `LEIAME.md` do conector e mostre o comando antes de rodar.
   - **URL (página, PDF, gist, GitHub):** `python3 "$S/fetch_source.py" URL --name nome-descritivo`.
     Ele escolhe o caminho mais fiel: endpoint raw para gist e GitHub; `pdftotext` para PDF (guarda o
     `.pdf` e a extração `.md` em `raw/papers/`); para HTML, o conector web: primeiro o `crw`, que lê a página
     neste computador, de graça (quando o programa está instalado), e traz também comentários, respostas e
     notas de rodapé quando o corte de "conteúdo principal" os deixaria de fora (com o `defuddle` também
     instalado, ele extrai o texto do HTML que o crw buscou, mais limpo, e só fica quando não perde texto); depois o Exa gratuito (sem chave; desligue
     com `LLM_WIKI_NO_KEYLESS=1`); só então context.dev e Firecrawl, que são pagos; por fim um conversor
     próprio. Página que não existe (404) não é guardada nem vai aos pagos. Se o site
     recusar o download direto, ele ainda tenta esses leitores. Quebra linhas longas para as citações
     funcionarem, troca imagens embutidas em base64 por `[IMAGE: ...]`, recusa página vazia ou de login e já
     carimba o hash e a ficha. Leia o JSON que ele imprime: `ok`, `path`, `method`; `completa: false` com
     `motivo_incompleta` quando o leitor trouxe bem menos texto que a página (a fonte fica, com `completa: nao`
     na ficha, e o lint a lista como decisão); `veio_de` em cada arquivo de uma pasta do Drive.
     A ficha que o script grava: `tipo` (pagina, post, repositorio, pdf, transcricao), `tamanho` (linhas),
     `completa` e `veio_de`. Autor e data de publicação ele não sabe: se a fonte diz, acrescente com
     `raw_hash.py stamp ARQ --autor "Nome" --publicado AAAA-MM-DD` logo depois de baixar, antes de citar
     (a ficha nova move as linhas do corpo só na primeira vez; o hash do corpo não muda).
   - **Texto colado** pela pessoa (sem link) vai para `raw/articles/` como fonte, com
     `raw_hash.py stamp ARQ --tipo texto-colado` (e `--autor`/`--publicado` se o texto disser).
     Se o texto colado é uma lista de links, siga a **Ingestão em lote**.
   - **Aprofunde também numa fonte só:** siga o material que o post aponta, abra os itens de uma lista,
     catalogue o repositório e trate as imagens, como está no passo 4 da **Ingestão em lote**.
   - **Post de rede social** (X, Instagram, TikTok, YouTube): com a chave `SCRAPECREATORS_API_KEY` no cofre do wiki, o
     script busca pela API do ScrapeCreators o autor, a data, os números e o texto inteiro, e a transcrição
     dos vídeos (vai para `raw/transcripts/`). Custa de 1 a 2 créditos da pessoa por post. Sem a chave,
     redes sociais costumam cair na tela de login: o script recusa e diz isso. Aí peça à pessoa para colar
     o texto do post e guarde como texto colado. Nunca reescreva o post de memória.
     **Ele recusa (saída 4) URL com cara de credencial** (chave, token, senha, parâmetro `api_key` etc.) **e
     URL que aponta para este computador, a rede local ou endereço de metadados de nuvem**, inclusive por
     redirecionamento. Recusou: não tente baixar de outro jeito (curl, WebFetch); diga ao usuário o motivo
     e peça a versão da URL sem a credencial.
     **Não use o WebFetch para capturar a fonte:** ele devolve um resumo feito por outro modelo, não o texto
     original, e o `raw/` precisa do texto original. Se o script falhar, diga ao usuário o motivo que ele deu.
   - **Arquivo local:** copie para a subpasta certa de `raw/` (não mova o original do usuário) e rode
     `raw_hash.py stamp ARQ --tipo pdf` (ou o tipo que for). PDF local: `pdftotext ARQ.pdf ARQ.md` e carimbe o `.md`.
     Baixou uma fonte a partir de outra (o link de um post, um item de lista)? Acrescente `--veio-de URL_DA_ORIGEM`.
     Sabe que veio faltando um pedaço? `--completa nao --motivo "..."`; conferiu inteira, `--completa sim`.
   - **Texto colado:** grave literalmente em `raw/transcripts/` (ou `raw/articles/`) e rode
     `raw_hash.py stamp ARQ --tipo texto-colado` (`--tipo transcricao` para transcrição).
   - Nome descritivo, sem acento: `raw/articles/karpathy-llm-wiki-2026.md`.
   - **Fonte que não é markdown limpo** (wikitexto, HTML cru) vai com extensão `.txt`: o Obsidian
     transformaria os `[[...]]` dela em links fantasmas. O `fetch_source.py` já faz isso.

② **Converse sobre os pontos principais** com o usuário: o que é interessante, o que importa para o
   domínio. Pule em sessão sem usuário (`claude -p`, tarefa agendada) ou quando o usuário pedir para seguir direto.

③ **Veja o que já existe:** procure com `wiki_buscar.py` as entidades e conceitos da fonte, com sinônimos. É a
   diferença entre um wiki que cresce e uma pilha de duplicatas.

③b **Escreva a página de estudo da fonte** em `sources/<nome-descritivo>.md` (`type: summary`): uma por
   fonte, antes de mexer nas páginas de entidade e conceito. É o lugar onde a fonte é digerida inteira; as
   **O nome da página é descritivo** (padrão do Hermes): o nome da ferramenta ou do assunto, tirado do título,
   minúsculo, sem acento, com hífen, até 6 palavras (`hexstrike-ai`, `arcads-cut`, `fazenda-de-celulares-android`).
   Nunca o código do post (`x-autor-2133412119198449795`): esse fica só no nome da fonte em `raw/`, que o grafo não
   mostra. `python3 "$S/wiki_renomear.py"` mostra o nome que cada página teria; com `--aplicar`, renomeia as que
   ainda têm o código e atualiza os links.
   outras páginas ligam para ela com `[[nome]]` e não precisam repetir tudo.
   - **Uma página por assunto.** Um post que anuncia **um** produto, artigo ou repositório que também foi
     guardado (antes ou nesta ingestão) não ganha página própria: a página de estudo é a do destino, e o post
     entra nela como fonte (em `sources:` e numa linha "quem anunciou, quando e o que prometeu"). Assim quem abre
     a página tem a história inteira num lugar só. Post que é uma lista de vários itens continua com a própria
     página.
   - **O destino entra na página do post.** O material que um post aponta (os itens de uma lista, o artigo citado,
     a ferramenta mencionada) não ganha página de estudo própria: entra na página do post, numa seção por destino
     (`### Nome do destino`), com o que é, como funciona em poucas linhas e as citações ao `raw/` do destino. A
     página do post lista os destinos em `sources:`. Só ganha página própria o destino que é o assunto do post
     (a regra acima).
   - **Leia a fonte inteira antes de escrever,** em pedaços de até 200 linhas
     (`raw_hash.py numbered ARQ --from N --to M`), do começo ao fim. Não pare no começo e não escolha trechos
     por busca.
   - **Um bloco por ponto maior:** cada argumento, mecanismo, processo, comparação, exemplo
     ou armadilha que importa vira um parágrafo ou uma seção própria, com o porquê e as condições, não só o
     nome do tema. Uma lista de temas com uma frase cada não é estudo, mesmo que tudo esteja certo e citado.
   - **Estrutura:**
     - `## O que é, de fato` (sempre primeiro; ver abaixo);
     - `## Como funciona` (quando a fonte é uma ferramenta, um método ou um sistema; ver abaixo);
     - `## Para você` (ver abaixo);
     - `## Exemplos`, quando a fonte traz casos, receitas, prompts ou usos reais: os exemplos concretos dela juntos,
       um por item, com o nome do caso em negrito e o que ele faz; nunca os resuma num parágrafo nem os espalhe;
     - os pontos da fonte, na ordem do que serve ao dono, não na ordem em que a fonte os escreve: primeiro o que a
       coisa faz e como, depois o que dá para fazer com ela;
     - `## Como usar e armadilhas` (sempre que a fonte for uma ferramenta, um método ou um sistema);
     - `## Limites e ressalvas`;
     - `## Histórico e números`, quando houver: versões e changelog, datas, estrelas, forks, downloads, autores,
       licença, instalação passo a passo. Fica no fim; nunca abre a página nem vem antes do que a coisa faz;
     - `## O que ficou de fora`: os trechos sem conteúdo reutilizável, com as linhas e o porquê.
   - **`## O que é, de fato`:** o seu entendimento da fonte, em 3 a 5 frases suas, para o dono saber do que se
     trata sem ler o resto. Diga:
     - o que a coisa faz de fato;
     - como faz, no essencial;
     - para quê, ou que problema resolve;
     - o que tem de diferente do que já existe.

     Escreva só depois de ler a fonte inteira e, se ela aponta para um repositório ou artigo guardado, depois de
     ler esse destino também: o post costuma ser o anúncio, o destino é o produto. Quando a fonte se descreve como
     uma junção ("X encontra Y e Z", "o A do B"), explique o que cada parte é e o que a junção entrega, em vez de
     repetir a analogia. Esta seção é a sua leitura da fonte: fica sem nota de citação, porque junta vários fatos
     numa frase só e uma nota não daria conta de todos; os fatos que ela resume são citados um a um nas seções
     de baixo.
   - **`## Como funciona`:** curto, de 6 a 12 linhas, em linguagem simples, para alguém esperto que não é
     programador. Três partes:
     - **o truque:** a ideia que faz a coisa funcionar e por que ela entrega a promessa que chama atenção (custo
       zero, velocidade, "sem X");
     - **um exemplo passo a passo:** um caso concreto seguido por dentro até o resultado. Use o caso da fonte; se
       ela não traz nenhum e você inventar um para ilustrar, marque na frase "(exemplo ilustrativo deste wiki, não
       da fonte)": sem a marca, quem lê depois toma o exemplo por fato e o cobra da página de tema;
     - **o preço:** o que esse jeito exige ou onde ele falha.

     Traduza cada termo técnico na primeira vez em que aparece. A lista completa das peças não entra aqui: vai
     para os pontos da fonte, mais abaixo. Se a fonte não diz como algo é feito, diga isso em vez de supor.
   - **`## Para você`:** o que a fonte significa para o dono, tirado só do próprio wiki, e partindo do que está em
     "O que é, de fato" (um veredito sem entender o produto erra). Antes de escrever,
     rode uma vez por sessão `python3 "$S/wiki_interesses.py"`, que mostra o domínio, o que entrou por último e
     as tags e páginas mais recentes. Depois procure com `wiki_buscar.py` as páginas que tocam o assunto
     da fonte, e leia as que importam. Não consulte nada fora do wiki para saber quem é o dono.
     A seção tem quatro partes:
     - **O que você já pesquisou sobre isso:** as páginas e fontes do wiki ligadas a esta, com `[[nome]]`, e
       o que esta fonte acrescenta, confirma ou contradiz em cada uma. Se não há nada, diga que o assunto é
       novo no wiki.
     - **Decidir:** o veredito (testar, adotar, copiar uma ideia ou ignorar) e o porquê, ligado ao domínio e
       aos interesses recentes; diga o que já está no wiki que cobre ou conflita com a fonte.
     - **Aplicar:** de 1 a 4 aplicações concretas no trabalho que o domínio e o wiki mostram, específicas o
       bastante para agir.
     - **Ensinar:** ângulos de aula ou post, com a ideia, o exemplo ou o número da fonte que sustenta. Se a
       fonte não vale aula, diga isso e por quê.

     Esta seção é leitura do wiki, não da fonte: abra com `> Leitura deste wiki para você, não afirmação da
     fonte.` e cite a fonte só no que vier dela. Se o veredito depende de algo que o wiki não mostra, escreva
     no condicional. Seja honesto: se a fonte é hype ou repete o que já está no wiki, diga.
   - Cite cada parágrafo com as linhas, mesmo sendo página de uma fonte só, no formato de nota de rodapé
     (ver Proveniência).
   - **O tamanho acompanha a fonte:** post curto rende poucas linhas; fonte longa, quantas seções precisar. A
     regra de dividir acima de 200 linhas não vale para esta página. Não encurte para caber.
   - **Cabeçalho da fila:** grave na página de estudo `status: nova`, `sugestao:` (o veredito do "Decidir",
     numa palavra: guardar, testar, aplicar, ensinar, descartar ou aprofundar) e `sugestao_motivo:` (uma
     linha). **Nunca grave `decisao`:** quem decide é o dono, na revisão da manhã. Numa reingestão, não mexa
     nesses campos se a fonte já foi revisada.
   - **Repositório (catálogo):** a fonte é o README, a estrutura e o mapa dos documentos, não o repositório
     inteiro. A página diz o que ele é, o objetivo, para quem, como instalar e usar, o que tem dentro (pela
     estrutura e pelo mapa) e se serve para o dono. Escreva o que o README promete como promessa do autor
     ("o README diz que..."), não como fato conferido; e diga em `## O que ficou de fora` que o resto não foi
     lido. Quando o repositório parece valer mais que o catálogo, a sugestão é `aprofundar` (ler mais) ou
     `testar` (rodar).

④ **Escreva ou atualize as páginas:**
   - **Encaixe no tema, sem perguntar:** toda página de estudo nova entra no tema que já existe e que ela ensina
     de fato (o tema sai do conteúdo, nunca do formato ou da origem):
     `python3 "$S/wiki_buscar.py" --tema <página>` sugere os temas mais parecidos (sugestão, leia antes de aceitar);
     `python3 "$S/wiki_temas.py" encaixar <tema> --fontes <página>[,<página>]`. O tema já foi aprovado pelo dono,
     então encaixar não é decisão nova. O tema fica marcado `revisar: sim`; na mesma sessão, atualize a explicação
     dele (operação 6a: escrever, prova com os seis testes, `wiki_sintese.py aplicar`, que tira a marca). Página que
     não cabe em nenhum tema não é forçada: com 2 ou mais páginas do mesmo assunto, `wiki_temas.py propor`, e o dono
     aprova na revisão da manhã; sozinha, fica sem tema até aparecer outra.
   - **Novas de entidade** (pessoa, empresa, produto): só se cumprirem os Page Thresholds do SCHEMA (2 ou mais
     fontes, ou central em uma).
   - **Tema novo (página em `concepts/`): nunca crie; proponha.** Quem decide que um tema existe é o dono. Quando
     2 ou mais páginas de estudo ensinam a mesma coisa e nenhum tema cobre, rode
     `python3 "$S/wiki_temas.py" propor --nome "..." --fontes a,b,c --porque "o que elas ensinam em comum"`. A
     proposta aparece na revisão da manhã; ele aprova, junta, renomeia ou corta. **O tema sai do conteúdo** que as
     fontes ensinam (uma ferramenta, uma técnica, um assunto), nunca do formato, da origem, do preço ou do jeito de
     divulgar (isca, grátis, pago, "como produto"). Tema que já existe: só ligue a fonte a ele (e ponha a fonte no
     `sources:` dele). Numa importação grande, proponha os temas no fim, todos juntos, em vez de criar páginas.
   - **Conceito com a síntese completa** (tem `## Entendimento atual`; ver Concept Pages no SCHEMA, ou em
     `references/templates/SCHEMA.md` num wiki antigo que não tem essa parte): classifique
     o efeito da fonte no tema, numa palavra: **aprofunda**, **supera**, **reorganiza** ou **não muda**. Acrescente
     em `## Por fonte` um bloco `### Acréscimos de AAAA-MM-DD` com a fonte, o que ela trouxe e o efeito. Ponha
     no **quadro atual** (a tabela ou a lista do "Entendimento atual") todo item ou dado novo que a fonte trouxer,
     mesmo com o efeito "aprofunda": o quadro é onde se acha o estado de hoje. Só reescreva a tese do
     `## Entendimento atual` quando o efeito não for "não muda", e atualize as convergências,
     contradições e lacunas que a fonte tocar. Recalcule a confiança pela regra do SCHEMA (várias fontes da
     mesma origem contam como uma). Conceito sem síntese não ganha a síntese na ingestão: quem propõe é a
     revisão da manhã, a partir de 3 fontes.
   - **Existentes:** acrescente o que a fonte traz, mude `updated`. Nunca apague a frase anterior para pôr
     a nova: quando a fonte contradiz o wiki, siga a Update Policy (as duas versões, com data e fonte;
     `contested: true`; `contradictions: [...]`). Quem decide é o usuário.
   - **Links:** toda página nova ou alterada aponta para pelo menos 2 outras com `[[nome-do-arquivo]]`,
     e as páginas antigas apontam de volta quando fizer sentido. Use só nomes de arquivo que existem ou
     que você está criando nesta ingestão.
   - **Tags:** de 1 a 3 por página, só da lista do SCHEMA (`wiki_tags.py list` mostra a lista e quantas
     páginas usam cada uma). Se nenhuma da lista serve para um assunto que vai voltar, crie a tag com
     `python3 "$S/wiki_tags.py" add "Grupo" tag`, de preferência num grupo que já existe. **Nunca edite a
     lista à mão.** Se o script recusar porque a tag é parecida com uma da lista, use a da lista. Assunto
     de passagem não ganha tag.
   - **summary:** toda página tem uma linha de `summary:` no frontmatter (é o que a busca e o índice mostram).
   - **apelidos:** toda página de estudo tem `apelidos: [...]` no frontmatter, de 6 a 14 expressões de 2 a 5
     palavras, do jeito que o dono lembraria dela meses depois sem saber o nome: o que faz, para que serve,
     objetos e situações concretas, sinônimos em português e o termo em inglês quando for usual. Não repita o
     título. Para um rastreador com ESP32: `[AirTag barato feito em casa, achar bolsa ou objeto perdido,
     localizar sem GPS nem chip, Bluetooth tracker DIY, ...]`. Não confunda com `aliases:`, que são outros nomes
     da mesma coisa (sigla, nome antigo).
   - **Proveniência:** em páginas que juntam 3 ou mais fontes, cite com as linhas de `raw_hash.py numbered`, em
     **nota de rodapé**, para o texto ficar limpo de ler: `[^1]` no fim da frase e, no fim da página, uma linha por
     nota, `[^1]: raw/articles/fonte.md:12-18`. Numere as notas na ordem em que aparecem. Não use a forma antiga
     `^[raw/...]` no meio da frase em página nova; os scripts leem as duas formas. Regras da citação:
     - a nota fecha a frase que ela sustenta, na mesma linha; nunca sozinha numa linha nem acima de uma
       tabela ou bloco de código (o lint acusa "citação solta");
     - as linhas citadas precisam dizer o que a frase diz; se a frase junta fatos de lugares diferentes,
       divida a frase ou use uma nota para cada fato (`[^2][^3]`), ou uma nota com os dois trechos:
       `[^2]: raw/a.md:10-12, raw/a.md:40`;
     - o que é conclusão sua, e não da fonte, fica sem citação e dito como tal ("leitura deste wiki").
   - **Confiança:** tema opinativo, que muda rápido, ou de uma fonte só: `confidence: medium` ou `low`.
     `high` só com apoio de várias fontes.

⑤ **Atualize a navegação:**
   - `wiki_index.py` (reconstrói o índice com as páginas novas e a contagem).
   - Acrescente ao `log.md`: `## [AAAA-MM-DD] ingest | Título da fonte`, listando cada arquivo criado ou alterado.
   - Se você sabe (ou acha) algo que contradiz ou completa a fonte, mas não tem fonte para isso agora, não
     grave como fato: registre na seção `## A conferir` da página, com "do conhecimento do modelo, sem fonte".

⑥ **Confira e relate:**
   - Rode `wiki_citations.py` com as páginas que você criou ou alterou e leia cada par afirmação × linhas.
     Corrija toda citação cujas linhas não dizem o que a frase diz (troque o intervalo, divida a frase ou
     tire a afirmação). Citação não é prova até ser conferida.
   - **Confira a profundidade:** `wiki_cobertura.py <as fontes desta ingestão>`. Fonte marcada
     "POR CIMA" (150 linhas ou mais e no máximo 1 citação) não foi estudada: volte a ela, leia inteira e
     acrescente às páginas o que importa, com citação. Se o resto de fato não interessa (instalação,
     licença, código), ponha a fonte em `fontes_por_cima: [raw/...]` no cabeçalho da página que a usa e
     diga o porquê no `log.md`. Toda fonte que está em `sources:` precisa de pelo menos uma frase que a cite.
   - Rode `wiki_lint.py` e corrija os erros que esta ingestão criou (link quebrado, citação solta, página
     fora do índice, frontmatter incompleto) antes de dizer que terminou.
   - `wiki_commit.py "ingest: <título da fonte>"` (salva no histórico; ver "Histórico").
   - Liste ao usuário cada arquivo criado ou alterado e cada tag nova, com o grupo ("criei a tag `3d` no
     grupo Criação"); se a pessoa não quiser a tag, tire-a da lista e das páginas e registre `update` no `log.md`.

Uma fonte costuma mexer em 5 a 15 páginas. Isso é normal e desejado: é o efeito cumulativo.
**Se for mexer em 10 ou mais páginas que já existiam, mostre o plano e espere o OK** (em sessão sem
usuário, faça só as páginas novas e as mudanças diretas, e liste o resto como pendente no relatório).
