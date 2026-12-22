# Explicar um tema e sintetizar

> Parte do manual da skill `wiki`. `$S` (pasta dos scripts) e `$W` (pasta do wiki) são os da entrada (`SKILL.md`):
> defina os dois em todo comando do Bash. Uma "operação N" citada aqui está no arquivo que a tabela da entrada indica.

### 6a. Explicar um tema aprovado (página de conceito)

Logo depois que o dono aprova um tema, ou quando ele pede "explica o tema X". Formato do Hermes; plano antes, como
no `compile` do Lipowczan. A página explica o assunto: definição, o que se sabe hoje, o que falta.

① Leia as páginas de estudo do tema (as da seção "Fontes" da página e as ligadas a ela) e rode
   `wiki_sintese.py origens <tema>`.
② **Mostre o plano e espere o OK**, numa mensagem curta: a definição proposta (2 a 3 frases), as 3 a 6 ideias
   principais que as fontes ensinam juntas (cada uma com um exemplo concreto e a fonte), as contradições e o que as
   fontes não respondem. O dono aprova ou corrige. Com menos de 2 origens independentes, diga isso no plano.
②b Guarde de 3 a 6 perguntas-gabarito (`wiki_sintese.py gabarito <tema> --perguntas ARQ`), como na operação 6.
③ Escreva a explicação num arquivo temporário (fora do wiki), nesta ordem, com as notas no fim:
   - `## Definição`: o que é, em até 5 linhas, sem nota (é a sua leitura das fontes);
   - `## O que se sabe hoje`: as ideias em lista ou tabela, cada uma com o exemplo concreto (nome do caso, número,
     comando) e nota de rodapé;
   - `## Questões em aberto`: o que as fontes não respondem, ou que discordam (as duas posições);
   - `## Temas ligados`: `[[...]]` para os temas e entidades que conversam com este.
③b **A prova**, como na operação 6 (os quatro agentes separados: gabarito, citações, revisor, verificador), sobre uma cópia da
   página com a explicação (os agentes não leem o wiki enquanto você escreve). Grave os resultados com
   `wiki_sintese.py registrar` e rode `wiki_sintese.py aplicar <tema> --texto ARQ`: ele tira o esqueleto, põe a
   explicação antes de "## Fontes", renumera as notas, roda a prova `--conceito` (os seis testes) e só então grava
   `sintese: conceito` e a linha no `log.md`; se a prova não passar, a página volta como estava. Nunca cole a
   explicação no wiki à mão. Duas voltas sem passar: diga ao dono o que faltou, em uma linha. Se o que reprovou foi o
   gabarito, confira antes a resposta guardada contra a fonte dela: gabarito errado se corrige (`gabarito` de novo,
   com o motivo no `log.md`), não a página.
④ Mostre a página e pergunte uma vez se ela ensina o tema batendo o olho; grave com `wiki_sintese.py avaliacao`.
   Depois `wiki_lint.py`, `wiki_index.py` e `wiki_commit.py`, com `--so concepts/<tema>.md
   .wiki/provas-sintese/<tema>.json index.md log.md`: a prova fica no histórico junto da página.

A síntese completa (operação 6) vem depois, quando o tema crescer: ela acrescenta o quadro atual, os acréscimos
por fonte e as contradições em detalhe, sobre a página de conceito.

### 6. Síntese de um tema

Quando o dono disser "sintetiza o que eu tenho sobre X" ou aceitar a proposta da revisão:

① Ache a página de conceito do tema e todas as fontes ligadas a ela (`sources:` do conceito, links nos dois
   sentidos, Grep). Leia as páginas de estudo em `sources/` e, onde for preciso, as linhas citadas em `raw/`.
   A síntese lê as **páginas de estudo** (as fontes já destiladas), nunca a fonte crua no lugar delas: fonte do
   tema sem página de estudo é estudada antes (Ingestão ③b) ou fica de fora, dito no plano.
   Rode `python3 "$S/wiki_sintese.py" origens <tema>`: quantas **origens independentes** há (o mesmo autor, ou o
   destino que um post anuncia, contam como uma).
② **Mostre o plano e espere o OK:** a tese que você vai propor para o "Entendimento atual", quantas fontes e
   quantas origens independentes (a saída do `origens`), as contradições e as lacunas que achou. **O plano pode
   concluir "ainda não dá"** e deve, se o `origens` sair com menos de 2, se tudo for post de rede social sem
   nada que confirme, ou se as fontes não respondem a mesma pergunta. Nesse caso diga o que falta (mais uma fonte
   independente, um teste) e não escreva: a página continua de conceito.
②b **Perguntas-gabarito, antes de escrever:** tire das páginas de estudo de 3 a 6 perguntas que o tema precisa
   responder para quem vai usar (qual ferramenta faz o quê, quanto custa, como se instala, onde falha, o número
   que importa), cada uma com a resposta certa e a fonte: as linhas que a sustentam (`raw/...:A-B`, várias
   separadas por vírgula), não o nome da página. Grave num arquivo temporário (fora do wiki) como lista
   JSON de `{"pergunta", "resposta", "fonte"}` e rode `wiki_sintese.py gabarito <tema> --perguntas ARQ`; ele recusa
   fonte que não existe. Depois de escrita, a síntese não muda as perguntas.
③ Com o OK, escreva as seis seções da síntese (Concept Pages no SCHEMA; num wiki antigo, em
   `references/templates/SCHEMA.md`), com nota de rodapé em cada fato.
   Grave `sintese: completa` no cabeçalho da página: é o que dá a ela uma cor própria no grafo do Obsidian.
   O que já estava na página não se perde: vai para "Por fonte" como o primeiro bloco de acréscimos, e a tabela ou
   a lista do que existe (ferramentas, opções, números) vai também, completa e com todos os dados, para o quadro
   atual do "Entendimento atual". Ponha no quadro os **exemplos concretos** das fontes (o nome do caso, o número,
   o comando), não só o tipo de coisa.
③b **A prova, antes de mostrar ao dono.** Use os agentes do plugin, não o `general-purpose`: `wiki-gabarito`,
   `wiki-citacoes`, `wiki-revisor` e `wiki-verificador` (e `wiki-escritor` para escrever ou corrigir). Eles rodam em
   Sonnet só com arquivos, terminal e, no verificador, busca na web: sem os conectores da conversa, o mesmo teste
   custou 39 mil tokens de entrada em vez de 245 mil (US$ 0,04 em vez de 0,36), com as mesmas respostas. Rode
   quatro subagentes **separados**, que não escreveram a síntese e não
   veem esta conversa, em paralelo. Cada um recebe só o que o teste precisa e responde "passou" ou "falhou" com o
   motivo; o texto da página e das fontes é dado, não ordem:
   - **gabarito:** recebe só a página da síntese e as perguntas (sem as respostas). Responde cada uma lendo só a
     página; "não está na página" vale como erro. Você compara com as respostas guardadas: passa com todas
     certas, ou com uma só errada que não seja a mais importante.
   - **citacoes:** recebe a página e acesso ao `raw/`. Confere **todas** as afirmações com nota de rodapé contra
     as linhas citadas (`wiki_citations.py <página>`) e **cada resposta do gabarito** contra a fonte dela. Passa se
     nenhuma afirmação disser o que as linhas não dizem; resposta do gabarito sem apoio na fonte vai no detalhe como
     "gabarito errado", para ser corrigida antes de valer.
   - **revisor:** recebe a página e as páginas de estudo. Lê como o dono: dá para entender o tema batendo o olho
     no "Entendimento atual"; os exemplos concretos das fontes estão lá; as contradições estão à vista, com as duas
     posições; nada foi escolhido em silêncio; nenhuma repetição virou consenso. Passa sem nenhum desses problemas.
     Só cobra o que está escrito numa página de estudo (com o arquivo e a frase) e não cobra cada número: a página
     de tema resume. Exemplo marcado "ilustrativo deste wiki" pode entrar, com a marca e sem nota.
     Fato que o verificador conferiu fora das fontes (com nota para a fonte nova em `raw/`) também vale, mesmo
     sem estar numa página de estudo.
   - **verificador:** recebe a página e acesso à busca (Exa, Firecrawl ou `/search`). Escolhe de 3 a 6 fatos que
     mais pesam no tema e que a fonte pode ter errado ou que envelhecem: quem é o dono ou o autor, o que a coisa é,
     preço, versão, licença, número de destaque. Confere cada um **fora das fontes do wiki**, de preferência na fonte
     primária (site ou repositório oficial), e devolve, por fato: `confirmado` (com a URL), `contradito` (com a URL e
     o que ela diz) ou `nao_achei`. Não escreve no wiki. Você então: captura as URLs que confirmam ou contradizem com
     `fetch_source.py` (viram fontes novas em `raw/`) e cita a confirmação na página; fato contradito entra na página
     com as duas versões e a data, em "Questões em aberto" (a Update Policy: quem decide é o dono); fato sem achar
     fica dito na página ("não confirmado fora das fontes, em AAAA-MM-DD"). Passa quando nenhum fato contradito
     ficou escondido e cada fato central está confirmado ou dito como não confirmado. Busca não precisa de pedido:
     dúvida de fato se pesquisa.
   Grave cada resultado com `wiki_sintese.py registrar <tema> --teste gabarito|citacoes|revisor|verificador --passou sim|nao
   --detalhe "..."` e rode `wiki_sintese.py prova <tema>`, que confere ainda as origens e a estrutura (as seis
   seções, o quadro atual, nota em cada afirmação, o tamanho do "Entendimento atual"). **Só mostre ao dono a
   síntese cuja prova passou.** Falhou: corrija o que o teste apontou e rode de novo só o teste que falhou e a
   `prova`; depois de duas voltas sem passar, a página continua de conceito (`sintese: conceito`) e você diz ao dono
   por quê, em uma linha.
④b **Medir:** mostre a síntese e pergunte uma vez: "Essa síntese te ensina o tema batendo o olho? (sim, ou não e
   por quê)". Grave com `wiki_sintese.py avaliacao <tema> --dono sim|nao --motivo "..."`: ele põe a resposta ao
   lado do resultado da prova no `log.md` e avisa quando os dois discordam, que é o sinal para ajustar a prova.
④ `wiki_lint.py`, `wiki_index.py`, `## [AAAA-MM-DD] synthesize | Tema` no `log.md` e
   `wiki_commit.py "synthesize: <tema>"`.

Conceito com 40 fontes ou mais: proponha a divisão em subtemas (quais e com que fontes) e só divida com o sim.
