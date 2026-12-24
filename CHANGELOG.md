# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), versões [SemVer](https://semver.org/lang/pt-BR/).

## 1.30.1 (23/12/2026)
**Dois defeitos achados ao catalogar as estrelas.**

- **O mesmo endereço não entra duas vezes:** `http` e `https`, com ou sem `www.`, com maiúsculas no nome do repositório. O n8n tinha entrado em dobro.
- **README que é só um atalho:** o conector do GitHub segue até o texto de verdade (caso do R2R).
- **Testes:** 3 novos.

## 1.30.0 (23/12/2026)
**Os repositórios em que você dá estrela no GitHub entram no wiki.** Entram na rodada e no "processa", como os salvos dos outros serviços.

- **`github/entrada.py` e `rotina.py`:** pela API oficial, com o login do `gh`, só leitura e de graça. A primeira rodada só marca a estrela mais nova.
- **As antigas:** `entrada.py estrelas --todas` lista todas, sem mexer na marca.
- **Nada se perde:** se o GitHub recusar, a marca não anda; se passar do limite da rodada, o resto vem na próxima.
- **Testes:** 9 novos.

## 1.29.0 (23/12/2026)
**Salve e curta o mesmo post no X para testar.** O wiki cruza as duas listas na rodada da noite, escreve a página, o que testar e como saber, e lança o teste sem perguntar nada. Nasce desligado.

- **`wiki_testar.py`:** "testa isso" também funciona numa conversa, com um link ou uma página. Quem escreve é o Claude sem nenhuma ferramenta; citação de linha que não existe não entra.
- **`gatilho.py`:** cada post dispara uma vez; o que já estava nas duas listas não dispara; post isca espera o seu sim.
- **`vigia.py`:** busca o resultado a cada 20 minutos e avisa na tela (Mac).
- **Custo do X:** a rodada mostrava só o custo dos posts novos; agora mostra o de todos os lidos, que é o que o X cobra.
- **"Processa" vale para tudo:** `conectores/processar.py` puxa o que há de novo em todos os serviços conectados e lista o que falta virar página. Antes era um serviço por vez.
- **Fila sem engano:** post cuja página você arquivou não aparece mais como "esperando virar página".
- **Tema:** a página nasce encaixada no tema que ela ensina, só entre os que já existem.
- **Configuração lida na hora:** os testes podiam ler a configuração real do computador, conforme a ordem em que rodavam.
- **Testes:** 23 novos.

## 1.28.1 (23/12/2026)
**O link do tema fica no lugar certo da página.** Em páginas de estudo com notas de rodapé no fim, encaixar num tema escrevia o link depois das notas, fora da seção "Temas". Agora ele entra na seção, antes das notas.

- **Testes:** 1 novo.

## 1.28.0 (22/12/2026)
**Tirar do wiki o que você não usa mais, e trazer de volta, com um comando.** Antes o manual só tinha três linhas de instrução, e numa faxina de 110 páginas o agente precisou escrever um programa na hora. E o plugin não sabia que a página tinha saído de propósito: se o link aparecesse de novo, mandava escrever a página outra vez.

- **`wiki_arquivar.py`:** `ver` mostra o que mudaria; `tirar` move as páginas para `_archive/`, troca os links pelo título com "(arquivada)" e arruma temas, propostas, índice e registro; `voltar` desfaz; `listar` mostra o que está guardado. Um nome errado e nada é feito.
- **Trechos dos temas:** com `--trechos`, sai também dos temas o que vinha só das páginas arquivadas. O que também se apoia numa página que ficou permanece. Os trechos ficam guardados em `_archive/trechos/`.
- **Link arquivado que reaparece:** a captura avisa que a página está no arquivo, e o agente pergunta antes de refazer.
- **Verificação:** fonte de página arquivada não aparece mais como "fonte sem uso".
- **Encaixar página num tema:** um `[[nome]]` dentro de um exemplo de código contava como se a página já estivesse lá.
- **Testes:** 14 novos.

## 1.27.0 (22/12/2026)
**O agente lê só a parte do manual que o pedido usa.** O `SKILL.md` tinha 77 KB e ia inteiro para toda conversa. Agora é uma entrada de 14 KB, com as regras gerais, a consulta e uma tabela que diz qual arquivo de `references/` ler em cada pedido. Na prova em cópias do wiki, a pergunta simples foi de US$ 0,23 para US$ 0,10 e a revisão da manhã de US$ 0,63 para US$ 0,42 (preço de tabela). Guardar um link quase não mudou.

- **Manual dividido:** `criar.md`, `guardar.md`, `lote.md`, `verificar.md`, `revisao.md`, `sintese.md`, `chaves.md`, `scripts.md` e `abrir-obsidian.md`. O texto das regras foi movido sem mudar.
- **A busca diz a pasta do wiki.** `wiki_buscar.py` mostrava só o caminho dentro do wiki, e o agente podia supor a pasta padrão e gravar no wiki errado.
- **Consulta:** o registro é feito antes da resposta, e a última mensagem traz a resposta inteira.
- **Caminho dos scripts** nas páginas de grafo e de Obsidian: usavam uma variável que só é trocada dentro do `SKILL.md`.
- **Testes:** 8 novos, que barram a entrada crescer de novo, arquivo do manual sem entrada na tabela e script citado que não existe.

## 1.26.0 (22/12/2026)
**O wiki acha as coisas sem ler o índice inteiro.** Com 699 páginas, o `index.md` tinha 205 KB e era lido a cada pergunta. Na prova com 54 perguntas em 6 sistemas (cópias do wiki do dono), índice curto com busca empatou nos acertos com o jeito antigo, lendo 45 mil tokens por pergunta em vez de 297 mil. Com o plugin inteiro, que também carrega as instruções da skill, 8 perguntas foram de 552 mil para 326 mil tokens e de 40 para 20 segundos em média.

- **`wiki_buscar.py`:** busca por palavra no wiki todo (título, resumo, tags, texto e apelidos), sem acento e juntando palavras da mesma família. `--vizinhas` mostra as páginas ligadas a uma página; `--tema` sugere em que temas uma página de estudo se encaixa. Sem instalar nada e sem arquivo de índice para ficar velho.
- **Índice curto:** o `index.md` lista temas (com o número de fontes), entidades, comparações e respostas guardadas. As páginas de estudo só são contadas. Página de estudo sem resumo continua listada, para o resumo antigo não se perder.
- **Apelidos:** campo novo `apelidos:` nas páginas de estudo, com expressões de como o dono lembraria da página sem saber o nome. `wiki_apelidos.py` lista as que faltam e grava várias de uma vez, conferindo antes; a verificação avisa quantas faltam.
- **Consulta:** a skill busca primeiro e só lê o índice em pergunta ampla.
- **Testes:** 17 novos.

## 1.25.3 (22/12/2026)
- **Gravar a origem não desloca mais as citações.** `wiki_destinos.py --carimbar` rodado depois de escrever as páginas acrescentava uma linha na ficha da fonte, e as citações por linha ficavam uma linha adiantadas. Agora a ficha nova já nasce com as linhas vazias de autor, data, motivo e origem, e preencher depois não move nada. Em fonte antiga que alguma página já cita, o carimbo que mudaria as linhas é recusado e aparece no relatório como "origem não gravada".
- **Testes:** 3 novos.

## 1.25.2 (22/12/2026)
- **Chrome invisível não fica mais aberto.** O conector web matava o `crw` à força depois de cada página, e o Chrome e o lightpanda que ele abre ficavam rodando para sempre. Agora ele fecha a entrada do programa e espera; só mata se o programa não sair. Vale também quando a página demora demais.
- **Carrossel do Instagram com foto e vídeo.** Bastava um slide em vídeo para o conector tratar o post como reel: vinha só a legenda, e a fala aparecia como falha. Agora vêm todos os slides com o texto de cada um (do vídeo, a capa), e a fala só dos vídeos que têm som.
- **Testes:** 7 novos (3 do Chrome, 4 do Instagram).

## 1.25.1 (21/12/2026)
- **Artigo do X entra.** O link `x.com/i/article/ID` não abre sozinho, e 7 destinos falhavam por isso. O post que publica o artigo abre, e o conector do X traz o artigo inteiro (testado: 435 linhas). Na captura, esse post vem como "- Link: .../status/N" logo antes do link do artigo; o plano dos destinos troca um pelo outro.
- **Código dos artigos do X.** Os blocos de código e de prompt dos artigos vinham vazios: o X guarda cada um numa entidade (`entityMap`, tipo MARKDOWN), e o conector pulava todo bloco "atomic". Agora entram, como bloco de código; imagem vira "[imagem do artigo]". No artigo de teste, 12 blocos que faltavam.
- **Testes:** 2 novos.

## 1.25.0 (21/12/2026)
**Encaixe automático no tema.** Depois de ler centenas de destinos, 47 páginas de estudo ficaram soltas e 21 temas explicados ficaram para trás, esperando o dono. Encaixar uma página num tema que ele já aprovou não é decisão nova; só tema novo é.

- `wiki_temas.py encaixar <tema> --fontes a,b`: põe as páginas na lista "Fontes" do tema (antes das notas de rodapé), no cabeçalho e liga as páginas de volta; marca o tema `revisar: sim`.
- A verificação avisa tema com `revisar: sim`; `wiki_sintese.py aplicar` tira a marca quando a explicação nova passa na prova.
- Ingestão: a skill manda encaixar sem perguntar e atualizar o tema na mesma sessão; sobra com 2 ou mais páginas vira proposta de tema para a revisão da manhã.
- **Correção:** `juntar` num tema já explicado escrevia as páginas depois das notas de rodapé; agora entram na lista "Fontes".
- **Testes:** 3 novos.

## 1.24.1 (21/12/2026)
- **Conta de créditos certa.** A 1.24.0 contava todo post de rede social como pago e mandava parar acima de 100 créditos. Mas X, Instagram e YouTube são lidos primeiro por caminhos grátis (fxtwitter, yt-dlp); o ScrapeCreators só entra se eles falharem. O plano agora separa os créditos previstos (rede sem caminho grátis pronto, conferido no manifesto do conector) do máximo, e só avisa quando os previstos passam de 100.

## 1.24.0 (21/12/2026)
**Sem teto na leitura dos destinos.** Na importação do Telegram (cerca de 140 posts), o teto de 30 links por lote e 5 por post deixou centenas de links sem ler: as páginas de estudo nasceram rasas, e os temas foram explicados sobre elas. Uma fila só adiaria isso e daria o dobro de trabalho (reescrever a página depois).

- `wiki_destinos.py`: sem teto por padrão; todos os links do post são lidos antes de escrever a página. `--por-fonte N` e `--lote N` continuam, para quem quiser limitar.
- **Custo:** o plano estima os créditos do ScrapeCreators (1 a 2 por post de rede social; repositório, site e PDF são de graça) e avisa acima de 100, para perguntar ao dono uma vez.
- **Testes:** 1 novo.

## 1.23.1 (21/12/2026)
- **Verificação avisa o grafo sem cores.** O Obsidian regrava `.obsidian/graph.json` enquanto está aberto, e um salvamento no histórico levou o arquivo sem os grupos de cor: o grafo ficou todo cinza. Agora `wiki_lint.py` avisa e diz como repor (com o Obsidian fechado, `wiki_obsidian.py aplicar --grafo-padrao`).
- **Testes:** 1 novo.

## 1.23.0 (21/12/2026)
Agentes próprios do plugin para a prova e a escrita, no padrão do `planejar-v9:implementador`: Sonnet, só arquivos e terminal (o verificador também busca na web), sem os conectores da conversa. O `general-purpose` carrega todas as ferramentas e conectores (Gmail, Notion, anúncios...) antes de começar.

- **Agentes:** `wiki-escritor`, `wiki-gabarito`, `wiki-citacoes`, `wiki-revisor`, `wiki-verificador` (`plugins/wiki/agents/`).
- **Medida** (mesmo teste gabarito, mesmo tema, Sonnet): completo 244.697 tokens de entrada e US$ 0,36; enxuto 39.287 e US$ 0,04, com as mesmas respostas. Cerca de 6 vezes menos tokens e 10 vezes menos custo.
- A skill manda usar esses agentes na prova (operações 6 e 6a).

## 1.22.0 (21/12/2026)
Sexto teste da prova: o **verificador**. Os outros testes conferem a página contra a fonte; nenhum conferia se a fonte estava certa. Caso real: as fontes não diziam se o Muse era da Meta; uma busca achou `github.com/meta/muse-gadget-sdk`. Nas referências, o Hermes raiz só marca `confidence` e deixa a confirmação para a pessoa; o Karpathy sugere buscas no lint; dos 341 repositórios do gist, só o swarmvault confere na web, sob pedido (`~/pesquisas/pesquisa-verificacao-de-fatos-llm-wiki-2026-12-21.md`).

- **verificador (agente):** de 3 a 6 fatos que mais pesam (dono, o que é, preço, versão, licença, número), conferidos numa busca fora das fontes; confirmado vira fonte nova e nota; contradito aparece com as duas versões; sem achar, fica dito.
- O revisor aceita o fato que o verificador conferiu fora das fontes, mesmo sem estar numa página de estudo.
- `prova` exige os seis testes; `registrar --teste verificador`.
- **Testes:** 1 novo.

## 1.21.1 (21/12/2026)
O que a primeira prova dos 23 temas ensinou. Dois temas certos ficaram reprovados porque o gabarito trazia fato que a fonte não tem ("69 skills" quando a fonte lista 67; um exemplo de média e mediana que não existe).

- **Gabarito com fonte:** cada resposta guarda as linhas que a sustentam (`raw/...:A-B`); `gabarito` recusa fonte que não existe, e o agente de citações confere também as respostas do gabarito.
- **`wiki_sintese.py aplicar <tema> --texto ARQ`:** põe a explicação na página no lugar do esqueleto (ou da anterior), renumera as notas e roda a prova; só com os cinco testes grava `sintese: conceito` e o log; senão a página volta como estava.
- **`wiki_sintese.py renumerar <tema>`:** notas de rodapé na ordem em que aparecem.
- **Prova no histórico:** `.wiki/provas-sintese/` sai do `.gitignore` (num wiki que já existe, `wiki_init.py --completar` ajusta).
- **Exemplo inventado vem marcado:** o "exemplo passo a passo" da página de estudo, quando não é da fonte, leva "(exemplo ilustrativo deste wiki, não da fonte)"; sem a marca, o revisor cobrava da página de tema um exemplo que o teste de citações proíbe.
- **Revisor:** só cobra o que está escrito numa página de estudo e não cobra cada número.
- **Testes:** 5 novos. Suíte: 503.

## 1.21.0 (21/12/2026)
O tema aprovado nasce explicando. A fase de "lista de fontes" (1.18.0) não servia ao dono: "pra que serve o conceito, se ele não explica nada e só junta fontes". Nenhuma referência tem essa fase: o Hermes põe definição, o que se sabe hoje, questões em aberto e conceitos ligados; o Lipowczan (`compile`) mostra o plano e escreve um artigo; o Grid nasce com a síntese; o Heptabase diz que o que só lista tópicos "não está terminado".

- **Aprovar** deixa o tema `sintese: pendente`, e a skill segue logo a **operação 6a**: plano curto (definição, 3 a 6 ideias com exemplo e fonte, contradições, lacunas) e o OK do dono, como no Lipowczan; depois a página no formato do Hermes (`## Definição`, `## O que se sabe hoje`, `## Questões em aberto`, `## Temas ligados`).
- **Prova do conceito:** `wiki_sintese.py prova <tema> --conceito` confere o formato do Hermes, nota em cada ideia e as origens, junto dos três agentes; passou, a página vira `sintese: conceito`.
- **Verificação** avisa tema aprovado ainda sem explicação.
- A síntese completa (operação 6) continua para depois, quando o tema crescer.
- **Testes:** 4 novos. Suíte: 498.

## 1.20.0 (21/12/2026)
Nome descritivo nas páginas de estudo, no padrão do Hermes. No grafo do Obsidian, que mostra o nome do arquivo, as páginas apareciam como `x-ecapridev-2133412119198449795`: a página copiava o nome da fonte, e os conectores nomeiam a fonte pelo código do post. Nenhuma referência (Hermes, Lipowczan, Grid, Heptabase, os repositórios do gist) usa código no nome da página.

- **Regra:** a página de estudo tem o nome da ferramenta ou do assunto, tirado do título (`hexstrike-ai`, `arcads-cut`); o código fica só na fonte em `raw/`.
- **`wiki_renomear.py`**: mostra e, com `--aplicar`, dá o nome descritivo às páginas que ainda têm o código, atualiza os links (inclusive `|texto`) e as propostas de tema, sem tocar em `raw/` nem no `log.md`.
- **Grafo:** o filtro do modelo esconde `_archive/`; os temas arquivados apareciam como se valessem.
- **Testes:** 4 novos. Suíte: 494.

## 1.19.1 (21/12/2026)
Aprovar um tema religa as páginas de estudo a ele. No wiki do dono, arquivar os 16 temas criados sem o sim dele deixou 59 páginas de estudo soltas e 79 com menos de 2 links, porque elas só se ligavam ao resto pelos temas.

- **`wiki_temas.py aprovar` e `juntar` (num tema que já existe):** cada página de estudo do tema ganha a seção `## Temas` com o link para ele, sem repetir. Numa cópia do wiki do dono, aprovar os 23 temas propostos levou a nota de 0 a 86; sobram as páginas que não entraram em tema nenhum.
- **Testes:** 1 novo. Suíte: 490.

## 1.19.0 (21/12/2026)
A prova da síntese: só chega ao dono a síntese que passou em cinco testes. Pergunta do dono: "Como garanto que as sínteses sejam boas?".

- **`wiki_sintese.py`**:
  - `origens`: conta as origens independentes do tema (o mesmo autor, ou o destino que um post anuncia, contam como uma); com menos de 2, o plano diz "ainda não dá".
  - `gabarito`: guarda, antes de escrever, de 3 a 6 perguntas que o tema precisa responder, com a resposta e a fonte.
  - `registrar`: grava o resultado dos três testes feitos por agentes separados, que não escreveram a síntese: o gabarito (responder as perguntas lendo só a página), as citações (todas as afirmações contra as linhas) e o revisor (lê como o dono: batendo o olho, exemplos concretos, contradições à vista).
  - `prova`: confere ainda a estrutura (seis seções, quadro atual, nota em cada afirmação, nota definida, "Entendimento atual" curto) e só sai com 0 quando os cinco passaram.
  - `avaliacao`: grava a resposta do dono ao lado do resultado da prova no `log.md` e avisa quando discordam, o sinal para ajustar os testes.
- **Skill, operação 6:** origens antes do plano, perguntas antes de escrever, exemplos concretos no quadro, os três agentes em paralelo, a prova antes de mostrar; duas voltas sem passar e a página volta a ser lista.
- **Testes:** 13 novos. Suíte: 489. **Sem prova no Windows.** A prova ainda não rodou numa síntese de verdade: a primeira avaliação do dono é o primeiro dado.

## 1.18.0 (21/12/2026)
Tema é decisão do dono, e lista não é síntese. Na primeira importação grande (dezembro do Telegram, 118 páginas de estudo), o agente criou 8 temas sozinho, um deles pelo jeito de divulgar e não pelo conteúdo, e a verificação deu nota 0 num wiki sem erro. Comparação com as referências (Karpathy, Hermes, Lipowczan, Heptabase, Build It For Me, Grid) em `~/pesquisas/pesquisa-sinteses-referencias-2026-12-21.md`.

- **Temas propostos** (`wiki_temas.py`): o agente nunca cria página de tema; propõe, pelo que as fontes ensinam em comum (nunca formato, origem, preço ou isca), com 2 fontes ou mais que já têm página de estudo. A revisão da manhã mostra a seção "Temas propostos"; o dono responde `aprovar`, `aprovar nome='...'`, `juntar em='...'` ou `cortar` pelo `wiki_decidir.py`. Aprovado, o tema nasce como **lista** (`sintese: lista`), com as fontes, as tags delas e a entrada no índice.
- **Síntese:** lê as páginas de estudo, não a fonte crua; o plano pode concluir "ainda não dá" (origem repetida, só redes sociais, fontes que não respondem a mesma pergunta) e a página continua lista. Depois de escrever, o dono responde uma vez se ela ensina o tema batendo o olho; vai para o `log.md`.
- **Contagem do tema** soma as fontes do cabeçalho e as páginas de estudo ligadas (nos dois sentidos). A verificação avisa tema sem fontes no cabeçalho quando há páginas de estudo ligadas.
- **Nota de organização** mede só erros e avisos de forma; o que pede decisão do dono continua contado à parte e não tira ponto (no wiki do dono, de 0 para 92).
- **Custo na ingestão em lote:** os conectores leem as redes de graça; só a reserva paga gasta. Saiu a estimativa de 1 a 2 créditos por post.
- **Leitores em paralelo:** o pedido diz que o "Para você" usa só o que está no wiki, sem citar skills ou ferramentas da sessão.
- **SCHEMA:** Page Thresholds com a regra de tema e de síntese.
- **Testes:** 12 novos. Suíte: 476. **Sem prova no Windows.**

## 1.17.1 (20/12/2026)
O cardápio mostra também o que já está ligado. Na reinstalação do dono, com as chaves e opções guardadas, ele listou só as duas rodadas da noite que faltavam, e o dono achou que nada tinha sido configurado.

- **"Já ligado neste computador"** sempre aparece: uma linha por conector (trazer sozinho os salvos, post isca, rodada da noite, reserva paga, programas) e uma por executor ligado. Sem nada ligado, diz "nada ainda". O detalhe de cada parte continua em `--todos`.
- **Skill, passo 7c:** mostrar as três partes como saem, sem cortar a do que já está ligado.
- **Testes:** 3 novos (a linha do X com o que está ligado, o executor ligado, "nada ainda"). Suíte: 464.

## 1.17.0 (20/12/2026)
O passo depois da instalação: o aluno fica sabendo o que dá para ligar. Pedido do dono: "um aluno novo não vai saber que pode configurar tudo nem o que tem disponível".

- **`wiki_configurar.py`** (o cardápio): o que o wiki já lê sem configurar nada e, numerado, o que dá para ligar, tirado dos manifestos: trazer sozinho os salvos e curtidas (X, YouTube, Telegram), as ações em nome do dono (post isca, salvos do Instagram pelo Chrome), os programas que melhoram a leitura, as reservas pagas, a rodada da noite e os executores. Cada item com o que o dono ganha, o custo e o que ele faz. O que é de uma vez só (a exportação do Instagram) vem à parte. Não grava nada e não vai à rede.
- **Skill, passo 7c da criação:** depois do preparo, mostra o cardápio e faz uma pergunta só ("Quer ligar algum? Diga os números, ou 'depois'"). Cada número escolhido é ligado um por vez, seguindo o LEIAME, com o sim do dono para o que age em nome dele. Depois, o dono pede de novo com "o que dá para ligar no meu wiki?".
- **Guia de instalação e README** dizem que esse passo existe.
- **Textos dos manifestos** do post isca e da exportação do Instagram em linguagem de aluno (sem nome de comando).
- **Testes:** 8 novos (aluno novo vê tudo numerado, salvos e curtidas do X num item só, exportação à parte, o que está ligado sai da lista, rodada da noite, executor por último com o que faz fora, chave nunca aparece). Suíte: 461. **Sem prova no Windows.**

## 1.16.0 (20/12/2026)
Conector do Telegram, com os links das Mensagens salvas.

- **Conector `telegram`** (`scripts/conectores/telegram/`): o post público de canal (`t.me/canal/123`) de graça e sem conta, pela página de incorporação (texto com links, canal, data, visualizações, imagens).
- **Mensagens salvas pela conta do dono** (`entrada.py`, `rotina.py`): o mesmo jeito do Grid, a Telethon, rodada à parte pelo `uv run --with telethon` (o resto segue só biblioteca padrão). Só lê; a partir do último id visto; a primeira rodada só marca; cada link vai para o conector dele; convite e canal privado ficam de fora. `importar-do-grid` leva o app e a sessão do Grid para o cofre sem imprimir; `autorizar` faz login novo no terminal. Avisos na revisão da manhã ("## Do Telegram").
- **Preparo** (`preparo.py`): o `wiki_preparar.py` testa de verdade se a sessão do Telegram ainda vale.
- **Testes:** 11 novos, com a página real de um post do @telegram gravada. Provado no Mac com a conta do dono: 16 links de 14 mensagens (X, Instagram, Drive, Gumroad).
- README: PDF escaneado agora é lido por OCR (o aviso antigo dizia que não).

## 1.15.0 (20/12/2026)
O preparo: antes de usar, conferir de verdade tudo o que pede login. Pedido do dono, para recomeçar o wiki do zero sem descobrir no meio que uma autorização venceu.

- **`wiki_preparar.py`**: passa por todos os conectores e executores. Do manifesto, os programas e as chaves de cada caminho; da parte própria de cada conector, a autorização testada ao vivo (o X responde quem é você, o Gmail e o YouTube aceitam o token, o Chrome responde ao opencli, o `gh` está conectado) e a rodada da noite agendada para o wiki certo. No fim, "Precisa de você", um item por vez, com o passo para resolver. `--sem-rede` só olha este computador. Nunca mostra o valor de uma chave. Sai com 1 quando algo precisa do dono.
- **Parte nova do padrão dos conectores:** `preparo.py` (opcional), com `conferir(ao_vivo)`. Estados: `ok`, `falta`, `vencida`, `opcional` (parte que o dono não ligou), `sem_teste` (sem rede). Feita para `x`, `youtube`, `instagram` e `github`; o comum fica em `conectores/preparo.py`.
- **Skill:** o preparo roda ao criar o wiki (passo 7b) e quando o dono pergunta se está tudo pronto.
- **Testes:** 16 novos (todos os conectores sem rede, chave nunca aparece, o que precisa do dono muda a saída, preparo que quebra vira item, os estados do X, do YouTube e do Instagram). Suíte: 442.
- **Provado** em 20/12/2026, no Mac, com as contas do dono: tudo pronto, com X, Gmail, YouTube, Chrome do Instagram, `gh` e a rodada da noite testados de verdade. **Sem prova no Windows.**

## 1.14.1 (20/12/2026)
As telas do YouTube no padrão dos conectores.

- **Etapa `telas` no manifesto do YouTube** (caminho `modelos-da-apple`, grátis, exige `yt-dlp`, `ffmpeg` e `swift`): o `doctor` passa a mostrar se as telas estão prontas neste computador e oferece ligar.
- **As telas gravam a fonte sozinhas** (`telas.gravar`, com o carimbo do `raw_hash.py`), sem usar função interna da captura.
- **`conectores/apple.swift` documentado** no padrão (`conectores/CLAUDE.md`), junto do OCR no `comum.py`.

## 1.14.0 (20/12/2026)
Conector do YouTube, com os vídeos que o dono curte.

- **Conector `youtube`** (`scripts/conectores/youtube/`): o vídeo de graça e sem conta. O `yt-dlp` traz título, canal, data, descrição, capítulos e números; a fala vem da legenda do próprio YouTube (a do autor ou a automática no idioma falado, nunca tradução), em `json3`, sem as repetições do `.vtt`. Sem legenda, o `whisper` transcreve neste computador. O ScrapeCreators, que era o único caminho, fica de reserva; a captura chama o leitor do conector.
- **Curtidos pela API oficial** (`entrada.py`, `rotina.py`): a lista "Vídeos curtidos" pela YouTube Data API, só leitura, com o mesmo app do Google do Gmail (`autoriza o YouTube`). Só os novos, com a data de cada curtida; a primeira rodada só marca. Não usa navegador. O "Assistir mais tarde" a API não lê desde 2016.
- **Telas dos tutoriais, só no Mac com Apple Intelligence** (`telas.py`, `apple.swift`): na rodada da noite, até 5 vídeos novos baixados na maior resolução; quadros por mudança de tela e onde a legenda aponta para a tela ("clica", "digita", "here"; até 40); o Vision da Apple lê o texto para tirar repetidas e separar tutorial de pessoa falando; o modelo do Apple Intelligence (Foundation Models) descreve cada tela; quadros em `raw/assets/`, fonte `youtube-<id>-telas.md` com descrição e fala por tela; o vídeo é apagado sempre. Sem os modelos da Apple (Windows), só legenda e nada é baixado. Custo zero. Provado no Mac: 12 min em 4K, 46 telas descritas, 11 min.
- **OCR pelo Vision da Apple no Mac** (`conectores/apple.swift`, `comum.ler_texto_da_imagem`): no benchmark (9 telas, 97 trechos), 83% dos trechos certos contra 19% do tesseract. Vale para todos: telas do YouTube, carrosséis do Instagram, toda imagem capturada (o texto vira `raw/articles/<nome>-texto-da-imagem.md` sozinho, e o Claude só confere o que citar) e PDF escaneado (páginas lidas por OCR antes dos leitores pagos). No Windows continua o tesseract.
- **Testes:** 20 novos, com o `yt-dlp -J` e a legenda reais gravados. A suíte (418) passa. Provado no Mac: um vídeo de 14 min com 9 capítulos e 2.835 palavras de fala em 4 s, e a lista dos curtidos com a conta do dono (a primeira rodada marcou 50; a segunda trouxe só os novos). **Sem prova:** o agendamento rodando de noite e o Windows.

## 1.13.0 (20/12/2026)
Conector do Instagram, com os posts que o dono salva. Não existe API oficial para os salvos; o jeito veio da leitura de 40 projetos do GitHub e do código de 3 deles (pesquisa de 20/12).

- **Conector `instagram`** (`scripts/conectores/instagram/`): o post, reel ou carrossel **de graça e sem conta**: o `yt-dlp` lê a página pública (legenda, autor, data, números) e, no reel, baixa o vídeo para o `whisper` transcrever neste computador. O ScrapeCreators, que antes era o único caminho, fica de reserva. **Carrossel:** as imagens vêm pela página pública de incorporação do post e o `tesseract` lê o texto de cada slide neste computador (6 slides em 3,6 s).
- **Salvos pelo Chrome do dono** (`entrada.py`, `rotina.py`): o mesmo pedido que a página "Salvos" faz, de dentro da aba logada, pelo `opencli`. Só o que é novo (para no primeiro já visto), até 3 páginas por noite com 3 a 6,5 s entre elas, parada no primeiro aviso do Instagram com pausa de 12 a 72 h, e a seção "Do Instagram" na revisão da manhã. A primeira rodada só marca o que já estava salvo. Antes de abrir o Instagram, a rodada confere os pré-requisitos (o programa do opencli rodando e a extensão OpenCLI ligada no Chrome); faltando algo, não abre nada e a revisão diz o que fazer. Uma coleção só, pelo link dela. **Nasce desligado** (`instagram.salvos.ler_pelo_chrome`): ler os salvos de forma automática vai contra os termos do Instagram.
- **Salvos antigos pela exportação oficial** (`exportacao.py`): lê o ZIP, a pasta ou o `saved_posts.json`, nos dois formatos conhecidos e em qualquer idioma, com a data em que o post foi salvo. Nenhum pedido ao Instagram.
- **No padrão dos conectores:** os leitores do Instagram moram na pasta dele (`leitores.py`; a captura chama de lá); a transcrição de vídeo e a regra "já virou página" saíram do conector do X para `conectores/comum.py`, que os dois usam; a lista dos salvos recebe o tipo, como a do X; os testes usam respostas reais gravadas de um carrossel e o `doctor --ao-vivo` lê esse carrossel de verdade.
- **Testes:** 26 novos. A suíte (403) passa, também simulando o Windows. Provado no Mac com o Chrome de verdade: a primeira rodada marcou 21 salvos e a segunda trouxe só os 3 novos, com 1 pedido cada. **Sem prova:** a rodada agendada com a conta real, a exportação com um arquivo de verdade, uma coleção específica e o Windows.

## 1.12.1 (20/12/2026)
Correção nos executores.

- **`E.abertas` com `--fonte` só devolve pedido rodando.** Antes, acompanhar de novo uma fonte com pedido já pronto refazia tudo e guardava o resultado duas vezes em `raw/`. Achado no executor de prova, que agora usa o núcleo do padrão em vez de ter a própria versão de cada função.

## 1.12.0 (20/12/2026)
Repositório do GitHub vira catálogo: o que é, para que serve e o que tem dentro, sem ler o repositório inteiro. Ler mais é decisão do dono (aprofundar); rodar é do executor de prova. Medido por benchmark de 5 jeitos de ler em 3 repositórios, com páginas julgadas às cegas (registro de 20/12).

- **Conector `github`** (`scripts/conectores/github/`): os dados do repositório (descrição, estrelas, licença, última atualização, commit), o README, a estrutura (pastas, arquivos e documentos de cada uma) e o mapa dos documentos (caminho e tamanho, sem cópias, traduções, testes e pastas geradas). SKILL/AGENTS/CLAUDE.md da raiz só quando o README é curto. Pela API do GitHub, 3 pedidos e uns 2 segundos, **sem precisar do git** (vale para o Windows sem git); o git é a reserva quando a API recusa. Com o `gh` conectado, o limite sobe de 60 para 5.000 pedidos por hora e os repositórios privados abrem.
- **Aprofundar:** `fetch_source.py <repo> --arquivos "a.md,docs/b.md"` (ou `@lista.txt`) traz só os arquivos escolhidos do mapa, no commit de hoje, numa fonte à parte. A skill ganhou o passo ④d (como escolher: instruções, uso e um documento de cada pasta importante; até 60 arquivos).
- **Saiu a leitura do repositório inteiro** (cópia rasa com até 600 mil caracteres de documentação em ordem). No benchmark ela custou de 1,2 a 1,5 milhão de tokens por página num repositório grande e ganhou pouco do README; quando o conector falha, a captura recusa com o motivo em vez de ler tudo.
- **Gasto:** a página de estudo de um repositório grande cai de 1,2 a 1,5 para algo perto de 0,3 milhão de tokens.
- **Testes:** 18 novos (conector, mapa, aprofundar, token que nunca aparece, captura). A suíte (374) e a captura de verdade de um repositório (catálogo e aprofundar) passam em Mac e Windows, numa máquina sem nada instalado. A prova do GitHub Actions passou a capturar também um repositório.

## 1.11.0 (19/12/2026)
Executores: o que age depois da decisão do dono ganha um padrão, nos moldes dos conectores. Não foi medido pelo método dos duelos: mede-se pelo uso em 2 semanas.

- **Padrão escrito** (`scripts/executores/CLAUDE.md`): conector lê uma fonte na entrada; executor age depois que o dono decide e devolve o resultado para o wiki (uma seção na página e o resultado em `raw/`). Um por decisão: testar, aprofundar, ensinar, aplicar. Treze regras: só age depois da decisão, nasce desligado, custo escrito, o que faz fora do wiki escrito, nunca grava campo do dono, nunca inventa, `--simular` em tudo.
- **Núcleo, chamador e diagnóstico** (`executores/nucleo.py`, `rodar.py`, `doctor.py`): manifesto conferido campo a campo, executor desligado ou fora do padrão não roda, dois ligados para a mesma decisão é acusado.
- **Pasta-modelo** (`executores/_modelo/`): manifesto, `executar.py` que já segue o contrato, LEIAME e testes do contrato para copiar.
- **Executor de fora do plugin:** quem usa contas pessoais do dono fica numa pasta dele, apontada em `~/.config/wiki/executores.json`. A prova de conceito é o primeiro.
- **Skill:** o gancho da prova (`.wiki/prova.json`) virou um gancho geral de executores. Sem nenhum ligado, a skill pula. **Quem usava `.wiki/prova.json` precisa ligar o executor em `~/.config/wiki/executores.json`**; o arquivo antigo não é mais lido.
- **Testes:** 21 novos (núcleo, chamador e a pasta-modelo rodando os próprios testes).
- **Fica para depois** (`.scratch/executores/`): os executores `pesquisa`, `pauta` e `tarefa`, e a revisão mostrar o resultado de qualquer executor (hoje só conhece o campo `prova`). **Sem prova no Windows.**

## 1.10.0 (19/12/2026)
O passo depois da prova de conceito. Não foi medido pelo método dos duelos: é revisão da manhã, mede-se pelo uso em 2 semanas.

- **"Ficou de aplicar" na revisão.** Fonte com decisão `aplicar` há 7 dias ou mais volta com a pergunta "já aplicou?". Respostas novas no `wiki_decidir.py`: `aplicado` e `nao-vou-aplicar` (com `nota`). O que foi aplicado de verdade entra no placar da semana.
- **Skill:** depois do "serviu" ou "não serviu" de um teste com prova, uma pergunta só ("para quê?"), o `fechar` do script de provas e a atualização das páginas de tema ligadas, com o relatório da prova como fonte nova. Sem a resposta do dono, as páginas de tema não mudam.
- Só vale em wiki com `.wiki/prova.json`. A skill foi de 674 para 685 linhas.

## 1.9.3 (19/12/2026)
O plugin passa a funcionar no Windows com qualquer Python. Provado numa máquina Windows do GitHub.

- **Acentos no Windows.** Com Python anterior ao 3.15, o Windows não usa UTF-8 por padrão: páginas e fontes com acento eram lidas e gravadas trocadas, e scripts caíam ao mostrar uma seta ou um acento. Agora toda leitura, gravação, programa chamado e saída dos scripts declara UTF-8 (29 pontos corrigidos).
- **Programas instalados pelo npm** (context.dev, Firecrawl, cf) são chamados pelo caminho inteiro: no Windows eles são `.cmd` e não rodavam só pelo nome.
- **Caminhos do estudo de repositório** saem com barra normal no Windows.
- **Testes:** a suíte inteira (339) passa em Mac e em Windows; dois testes novos acusam texto sem codificação declarada. O teste sob demanda roda só em Mac e Windows.
- **Continua só no Mac:** a rodada da noite do X (usa o agendador do Mac) e 'abre o wiki no Obsidian'. **Sem prova no Windows:** crw, defuddle, vídeo do X e o cofre de senhas.

## 1.9.2 (19/12/2026)
Achados da primeira rodada de testes em máquinas do GitHub (Linux, Mac e Windows).

- **Página com dois-pontos no título era ignorada em computador com o PyYAML instalado** (`title: A: b`): o cabeçalho não era lido. Agora, quando o PyYAML recusa, vale o leitor próprio, igual a quem não tem o PyYAML.
- **Três testes do conector web só passavam com o crw instalado.** Corrigidos; a suíte passa numa máquina sem nada.
- **Teste sob demanda nos três sistemas** (`.github/workflows/testes.yml`): a suíte e uma captura de verdade num wiki novo.
- **Provado no Windows:** criar o wiki, guardar uma página da web (Exa grátis) e um post do X, e o aviso dos conectores. **Não provado no Windows:** crw, defuddle e vídeo; e cerca de 40 testes da suíte falham lá, ainda sem análise.

## 1.9.1 (19/12/2026)
- **O plugin conta o que os conectores fazem.** Na primeira captura de cada wiki, a pessoa vê o que já está pronto no computador dela (páginas da web pelo Exa grátis, posts do X pelo fxtwitter) e o que dá para ligar, com o ganho de cada coisa: crw, defuddle, yt-dlp e whisper, a chave do ScrapeCreators, os salvos do X. Aparece uma vez; depois, é só perguntar (`conectores/doctor.py --resumo`). `LLM_WIKI_SEM_APRESENTACAO=1` desliga.
- **Padrão dos conectores:** campos novos de caminho `ganho` e `ganho_com` (a frase do que a pessoa ganha). Só é oferecido o que tem a frase escrita; context.dev e Firecrawl ficaram de fora de propósito.
- Nada é instalado sozinho. Simulado numa máquina sem programas nem chaves; **sem prova numa instalação de verdade nem no Windows.**

## 1.9.0 (19/12/2026)
A decisão "testar" pode virar prova de conceito. Não foi medido pelo método dos duelos: é revisão da manhã, mede-se pelo uso em 2 semanas (testes que viraram "serviu" ou "não serviu").

- **Gancho opcional na revisão da manhã.** Em wiki com `.wiki/prova.json` (`script` e `modelo_de_pedido`), a skill roda `acompanhar` antes da revisão e `lancar` depois de um "testar". Sem o arquivo, nada muda. O script que fala com o serviço de agentes fica fora do plugin.
- **A revisão mostra a prova no teste em aberto:** rodando, pronta (com o veredito do agente) ou falhou. Campo `prova` no cabeçalho da fonte.
- **Quem diz se serviu continua sendo o dono.**

## 1.8.1 (19/12/2026)
Arrumação, sem mudança de comportamento.

- **O conector web fica inteiro na pasta dele**, como o do X. Os leitores (crw, defuddle, Exa grátis, context.dev, Firecrawl) saíram do `fetch_source.py` para `conectores/web/leitores.py`, e o `defuddle_extrair.cjs` foi para a mesma pasta. A captura usa esse módulo no caminho de PDF.
- **Regra escrita no padrão** (`conectores/CLAUDE.md`): quem vai à rede ou roda programa por uma fonte mora na pasta do conector. Um teste acusa se um leitor voltar para a captura.

## 1.8.0 (19/12/2026)
O defuddle entra como extrator opcional depois do crw. Não foi medido pelo método dos duelos: é captura.

- **O crw busca, o defuddle extrai.** Com o `defuddle` instalado (`npm install -g defuddle`), o conector web pede ao crw o HTML cru na mesma leitura e o defuddle tira o texto dele, neste computador e sem rede. O texto sai mais limpo, com regra pronta para 26 sites e com autor e data.
- **A leitura do crw é a régua.** O defuddle só fica com pelo menos 85% do texto corrido dela. Medido em 14 páginas: ficou em 13 (87% a 101%); no Stack Overflow, onde ele traz só a primeira resposta (19%), ficou o crw.
- **Abas fechadas não se perdem:** documentação com "macOS | Windows | Linux" vem com o conteúdo de todas (docs do Claude Code: de 1.280 para 1.617 palavras).
- **Sem o defuddle nada muda.** `LLM_WIKI_SEM_DEFUDDLE=1` desliga. A tabela de captura diz quem extraiu (`extrator`).
- **Padrão dos conectores:** campo novo de caminho `melhora_com_programas` (programa opcional); o `doctor` mostra se está instalado.
- **Não feito:** autor e data ainda não vão para o cabeçalho da fonte. **Sem prova no Windows.**

## 1.7.2 (19/12/2026)
- **Chamada de matéria fechada não passa mais por matéria inteira.** Leitura curta que termina no meio de uma frase fica guardada como parcial, com o motivo e as últimas palavras. Caso real: New York Times pelo Exa grátis, 178 palavras até "Now the comp". Conferido em 189 leituras guardadas: nenhum alarme falso.

## 1.7.1 (19/12/2026)
O conector web deixa de perder comentários, respostas e notas de rodapé. Não foi medido pelo método dos duelos: é captura.

- **Duas leituras por página.** O crw lê o "conteúdo principal" e a "página inteira, sem os menus" de uma vez; fica a segunda quando ela tem 25% ou mais de texto corrido a mais. Medido: Hacker News de 145 para 4.277 palavras de texto corrido (os comentários), Stack Overflow de 836 para 21.741 (as respostas), Wikipédia com as 627 notas de rodapé; blog, ensaio e documentação ficam iguais.
- **Fim do alarme falso de "leitura parcial" em documentação.** A regra de tamanho contava como texto um bloco de dados de até 400 mil caracteres que o site embute no HTML. Corrigido para todos os leitores.
- **Site que barra robô:** o motivo dado pelo crw (Cloudflare, DataDome) entra no placar e a página vai para o leitor seguinte, sem repetir. O conector não usa disfarce, proxy nem resolve captcha.
- **Como:** as opções de tirar menus só existem no modo MCP do crw (`crw mcp`), aberto e fechado a cada página, sem servidor nem porta. Sem esse modo, vale a regra da 1.7.0.
- **Medido em sites com proteção:** LinkedIn (perfil), Quora, Udemy, Medium e Reddit (post) vêm; G2, New York Times e Glassdoor barram o crw.

## 1.7.0 (19/12/2026)
O conector web: página comum lida neste computador, de graça. Não foi medido pelo método dos duelos: é captura, não mudança na página de estudo.

- **Conector web** (`scripts/conectores/web/`): lê artigo, blog, documentação e discussão. A ordem dos leitores mudou para grátis primeiro: `crw` (programa local, [fastcrw/crw](https://github.com/fastcrw/crw)), Exa gratuito, e só então context.dev e Firecrawl, que são pagos. Antes a ordem era context.dev, Firecrawl, Exa.
  - Leitura que não é leitura (erro, login, só o menu, cortada) passa para o leitor seguinte, em vez de falhar no primeiro que respondeu.
  - Página que não existe (404 ou 410) não é guardada e não vai aos leitores pagos.
  - Discussão em que o corte de "conteúdo principal" leva os comentários: o conector pede a página inteira ao crw.
  - Sem o crw instalado, nada quebra: a leitura segue pelo Exa e pelos pagos.
- **Conector geral** (`"geral": true` no manifesto): a reserva, que só entra quando nenhum conector próprio nem caminho da captura serve. `nucleo.geral()`.
- **Placar:** as leituras do conector web, as que falharam inclusive, entram em `.wiki/capturas.jsonl` e no `doctor.py`.
- **PDF sem `pdftotext`:** o crw é tentado antes do context.dev.
- **Medido em 12 páginas reais:** o crw leu as 12; em 9 trouxe de 92% a 100% do texto do Firecrawl; pela captura completa, 11 páginas em 6 segundos sem chamada paga.
- **Limites conhecidos:** só testado no Mac; na Wikipédia o crw corta a lista de referências; site com bloqueio pesado contra robôs não foi testado.

## 1.6.1 (19/12/2026)
O padrão dos conectores, escrito e conferido por código. Nada muda na captura nem nas páginas.

- **Padrão escrito** (`scripts/conectores/CLAUDE.md`): as regras que valem para todo conector, a estrutura da pasta, o manifesto campo a campo, o contrato do `ler.py`, as partes opcionais (entrada, rodada da noite, ações em nome do dono, caixa de e-mail), os testes e o passo a passo de um conector novo.
- **Pasta-modelo** (`scripts/conectores/_modelo/`): manifesto, `ler.py`, caso gravado, `LEIAME.md` e o arquivo de testes para copiar. Copiada e renomeada, passa nos testes como está. Pasta que começa com `_` não é conector.
- **Manifesto conferido** (`nucleo.validar_manifesto`): campo que falta, campo desconhecido, expressão inválida, exemplo que nenhum padrão reconhece, etapa sem caminho. O `doctor.py` mostra o que fugir do padrão.
- **Conector novo entra sozinho:** o `fetch_source.py` e o `wiki_revisao.py` não citam mais o X pelo nome. A captura chama o `ler.py` do conector que aceita o link (`method: conector-<nome>`); a revisão mostra os avisos de todo conector que tem `rotina.py` e já rodou no wiki. `LLM_WIKI_X_SEM_VIDEO` passa a ser lida dentro do conector do X.

## 1.6.0 (19/12/2026)
O conector do X. Não foi medido contra a 1.5.1 pelo método dos duelos: é captura nova, não mudança na página de estudo. Cada parte foi testada com a conta real do dono.

- **Conectores** (`scripts/conectores/`): cada rede ganha uma pasta com manifesto, leitura, entrada e testes; `doctor.py` diz o que falta. O `fetch_source.py` passa os links do X pelo conector e mantém o ScrapeCreators de reserva.
- **Conector do X:**
  - **Leitura** (`ler.py`): texto, artigo longo, conversa, imagens e vídeo de um post. O vídeo é baixado pelo endereço direto do arquivo e transcrito neste computador, pelo whisper.cpp quando existe (o `whisper` comum fica de reserva).
  - **Entrada** (`entrada.py`): salvos e curtidas pela API oficial do X, lembrando onde parou.
  - **Post isca** (`isca.py`): reconhece o post "comente X que eu te mando", pede ao dono o comentário (o conector nunca posta, segue nem curte), lê a DM do autor pelo chat cifrado (`chat.py`) e guarda o material. Página que pede e-mail é reconhecida: o conector cadastra um endereço só daquele post e guarda o texto inteiro, ou marca "só a prévia".
  - **Caixa de e-mail do agente** (`caixa.py` e `caixa-cloudflare/`): um endereço por post na Cloudflare, em vez do e-mail do dono.
  - **Rodada da noite** (`rotina.py`): lista o que é novo, guarda em `raw/` e roda o post isca; `agendar` cria a tarefa diária no Mac.
- **Cofre de chaves** (`wiki_segredos.py`): as chaves ficam no cofre do sistema (Chaves do macOS), copiadas pela área de transferência; nunca na conversa nem em arquivo.
- **Revisão da manhã:** seção "Do X" com o que só o dono pode fazer, o que a rodada da noite fez e quantos posts esperam virar página.
- **Limites conhecidos:** só testado no Mac (cofre, DMs cifradas, transcrição e agendamento); a leitura de DM pega as 100 mensagens mais recentes de cada conversa; página que monta o formulário por JavaScript não é reconhecida; material que chega por e-mail de um autor só foi provado com e-mail de controle.

## 1.5.1 (19/12/2026)
Uma mudança só, medida pelo método v2 contra a 1.5.0.

- **Ordem fixa da página de estudo, com seção "Exemplos":** a página segue a ordem do que serve ao dono, não a ordem em que a fonte foi escrita: o que é, como funciona, para você, exemplos, os pontos da fonte, como usar e armadilhas, limites, o que ficou de fora e, no fim, "Histórico e números" (versões, changelog, estrelas, autores, licença, instalação passo a passo).
  - `## Exemplos` entra quando a fonte traz casos, receitas, prompts ou usos reais: ficam juntos, um por item, com o nome do caso em negrito; nunca resumidos num parágrafo nem espalhados.
  - `## Como usar e armadilhas` passa a ser obrigatória quando a fonte é uma ferramenta, um método ou um sistema.
- **Medição:** no duelo às cegas venceu a 1.5.0 por 20 a 0 em 10 fontes longas e por 44 a 2 (14 empates) em 30 fontes comuns; o leitor apressado foi de 0,64 para 0,69 nas comuns e ficou igual nas longas; custo igual nas comuns e 1,32 vez nas longas.

## 1.5.0 (19/12/2026)
Esta é a versão "só o que foi medido". Cada mudança desde a 1.0.9 passou por um benchmark, uma de cada vez; fica o que ganhou, mais três coisas que ficam por decisão do dono.

- **Entrou por medição:**
  - **A base é a 1.1.0** (página de estudo por fonte, "O que é, de fato", "Como funciona", uma página por assunto), que venceu a 1.0.9 por 44 a 1.
  - **Seguir os links do post, com teto:** `wiki_destinos.py` lê os links de cada post, tira o que já está no wiki e aplica o teto (5 por fonte, um post-lista abre todos, 30 por lote); o material que o post aponta entra na página do próprio post, numa seção por destino. Venceu por 27 a 11.
  - **Síntese de tema com o quadro atual:** com 3 fontes, o conceito pode ganhar a síntese completa, com o "Entendimento atual" e a tabela do que existe hoje no tema, atualizada a cada fonte nova. Venceu por 21 a 2.
- **Ficou por decisão do dono** (não foi medido, mas o dono usa no dia a dia):
  - **Revisão da manhã** (da 1.2): a fila de decisão, `wiki_revisao.py`, `wiki_decidir.py` e o placar da semana. Na ingestão, o agente só sugere (`status: nova`, `sugestao`, `sugestao_motivo`) e nunca grava a decisão. É a revisão que propõe a síntese quando um tema chega a 3 fontes.
  - **Cor da síntese no grafo do Obsidian** (da 1.4.2): `sintese: completa` no cabeçalho pinta a página de amarelo; `wiki_obsidian.py aplicar` acrescenta a cor a um grafo que já existe.
  - **Captura das fontes** (da 1.3): texto cortado recusado, página de erro ou de login recusada, GitHub limpo pelo clone e pelo `gh`, `t.co` aberto, pasta do Drive, duplicata pelo conteúdo e a ficha da fonte.
- **Saiu até ser medido:** as cinco frentes da 1.4.0 (regras contra o raso, medidas por blocos, lote em rodadas, fonte que mudou e o lugar do dono), o "um parágrafo por linha" e a legibilidade no Obsidian. Saíram os scripts `wiki_lote.py`, `raw_diff.py`, `wiki_regras.py` e `wiki_legivel.py`, e o `raw_hash.py escopo`. As páginas que a 1.4 escreveu continuam valendo: campos como `regra:`, `escrito_por:`, `confiabilidade:` e `fontes_por_cima` com linhas não dão erro na verificação, e o `raw/_fila.md` não conta como fonte.

## 1.4.3 (18/12/2026)
- **O destino entra na página do post:** o material que um post aponta (itens de uma lista, artigo citado) entra na página de estudo do post, numa seção por destino, em vez de ganhar página própria; só o destino que é o assunto do post tem página (`wiki_lote.py fila --proprio`). No benchmark: "Como funciona" 79% → 85% contra a 1.1.0, mesma utilidade, 31 páginas e custo médio de US$ 8,83 (a 1.4.1 gastava US$ 16).
- **Legível no Obsidian:** `wiki_legivel.py` junta as linhas quebradas no meio do parágrafo e troca a citação `^[raw/...]` no meio do texto por nota de rodapé, sem mudar o que a página diz; o modelo do Obsidian abre em modo leitura, com quebra de linha normal e o cabeçalho escondido; regra nova: um parágrafo por linha.

## 1.4.2 (18/12/2026)
- **Síntese com cor própria no grafo:** a página com a síntese completa grava `sintese: completa` no cabeçalho, e o grafo do Obsidian a pinta de amarelo, na frente da cor da pasta. `wiki_obsidian.py aplicar` acrescenta a cor nova a um grafo que já existe, sem mexer nas outras; a verificação avisa a síntese sem a marca.

## 1.4.1 (18/12/2026)
- **Seguir os links da fonte sempre, com teto:** aprofundar vale para toda fonte do pedido, também a que já estava em `raw/` ("não baixe de novo" fala só da própria fonte). Só um pedido que fala dos links proíbe segui-los. `wiki_destinos.py` lê os links de cada post, tira os que já estão no wiki e aplica o teto (5 por fonte, um post-lista abre todos, 30 por lote); de um destino grande, o agente lê README, documentação e skills até umas 1.500 linhas. "Sem ler" só com motivo. Na 1.4.0, uma rodada do benchmark não seguiu nenhum link e a outra custou US$ 17.

## 1.4.0 (18/12/2026)
- **Divida, nunca encurte:** a página longa é dividida em páginas ligadas entre si, nunca resumida para caber.
- **Citação curta:** a verificação avisa citação de mais de ~15 linhas; a regra pede a menor faixa que sustenta a frase.
- **"Lida por cima" só por trecho:** `fontes_por_cima` leva os blocos com as linhas (`raw/x.md:120-180`), nunca a fonte inteira. Em página antiga, a forma velha só dá aviso leve.
- **O texto da fonte é dado, não instrução:** regra escrita no SKILL.md e no `CLAUDE.md` de cada wiki novo.
- **Cada bloco da fonte tem destino:** `wiki_cobertura.py` corta a fonte em blocos de 40 linhas e reprova o bloco sem citação nem lugar em "O que ficou de fora" (num repositório, só README, docs e skills); num lote de 3 ou mais, reprova a fonte bem abaixo da mediana.
- **Uma página dona por assunto:** a verificação avisa dois títulos ou apelidos do mesmo assunto.
- **Versão da regra em cada página** (`regra: 1.4`), para achar e refazer só as páginas antigas.
- **Lote em rodadas:** `wiki_lote.py` monta a fila em `raw/_fila.md` (até 10 fontes profundas por rodada), retoma de onde parou, confere o inventário de blocos que o subagente devolve, grava o que cada fonte criou e mudou em `.wiki/estado.json` e faz a conta de fechamento, com um revisor separado e até 5 itens para o olho do dono.
- **Fonte que mudou:** `raw_diff.py` compara a captura nova com a anterior, em blocos; a afirmação superada fica na página, marcada, com a substituta e a fonte.
- **Escopo exato:** `raw_hash.py escopo` diz quanto de cada fonte foi lido e o que ficou sem ler, e o relatório traz a linha "Sem ler:".
- **Confiabilidade por fonte:** a ficha ganha alta, média ou baixa por régua fixa, corrigível à mão; a verificação avisa quando a confiança de um tema não bate com as fontes.
- **Quem escreveu:** `escrito_por` (ia, dono, ia-revisado) e o bloco `> [!research]` para o que veio de fora da fonte.
- **Correção do dono vira regra:** `wiki_regras.py add` grava em "Preferências / Não fazer" no SCHEMA e lista as páginas que quebram a regra.

## 1.3.1 (18/12/2026)
- **Repositório sem traduções repetidas:** README e docs traduzidos para outras línguas (README.ja.md, README_CN.md, docs/zh-cn/...) ficam de fora do texto, listados em "Ficou de fora"; o original e o português entram. Na recaptura das fontes do wiki real, um repositório trazia 12 traduções do mesmo README.

## 1.3.0 (18/12/2026)
- **Texto cortado não entra mais pela metade:** quando o leitor gratuito do Exa corta um texto longo, o script busca o resto; se não conseguir, recusa a fonte como "cortada", venha de qual leitor vier.
- **Página que não é o conteúdo é recusada:** página de erro, de login, de bloqueio ou só de menu. Página curta de verdade continua entrando.
- **Tamanho conferido contra a página:** se o leitor trouxe bem menos texto que a página, a fonte entra marcada como incompleta, com o motivo, e a verificação a lista para decisão.
- **GitHub sempre limpo:** repositório pela cópia do código, nunca pela página do site; changelog, licença e documentação antiga entram por último e curtos, e a fonte diz o que ficou de fora. Issue, pull request, release e perfil entram pelo `gh`, sem a interface do site.
- **Links do X e Drive:** `t.co` vira o endereço real em todo caminho, com tempo máximo por fonte; cada arquivo de uma pasta pública do Drive vira uma fonte. Artigo do X ainda não é suportado e é recusado com aviso.
- **Mesma fonte por dois links** não é guardada duas vezes.
- **Documentação** vazia ou cortada é buscada na versão em markdown (`<endereço>.md` ou `llms.txt`).
- **Ficha da fonte** no cabeçalho de `raw/`: tipo, tamanho, completa, autor, data de publicação e `veio_de`. Fonte antiga sem ficha continua valendo.

## 1.2.1 (18/12/2026)
- **Quadro atual na síntese:** o "Entendimento atual" traz a tabela ou a lista completa do que existe hoje no tema (ferramentas, opções, números), atualizada a cada fonte nova, mesmo quando ela só aprofunda. Os blocos de "Por fonte" continuam como histórico. Na 1.2.0, a tabela antiga ficava congelada no primeiro bloco e a ferramenta nova não entrava nela. No teste com fontes chegando uma por vez, num julgamento cego: entendimento do tema 88,6% na 1.1.0 contra 94,3%, o que já estava foi 100% preservado, contradições registradas de 62,5% para 91,7% e nenhum erro.

## 1.2.0 (18/12/2026)
- **Revisão da manhã:** `wiki_revisao.py` monta uma fila de decisão de tamanho fixo: primeiro os testes em aberto (teste com mais de 14 dias pergunta "desistiu?"), depois até 10 fontes novas, das mais antigas para as mais novas e agrupadas por tema, 1 ou 2 fontes antigas que voltam e até 2 temas que cresceram. Para testar, aplicar e descartar, a sugestão do agente fica escondida até você decidir; as sugestões de guardar aceitam "ok" em lote.
- **Decisões gravadas na fonte:** `wiki_decidir.py --lote "1 guardar; 2 testar o_que='...' como_saber='...'"` grava no cabeçalho da página de estudo a decisão (guardar, testar, aplicar, ensinar, descartar, aprofundar ou depois), o teste, o destino, o resultado, a sua frase e a sua posição, registra no `log.md` e mostra ao lado o que o agente sugeria. Se uma parte do lote estiver errada, nada é gravado.
- **Na ingestão, o agente só sugere:** a página de estudo nasce com `status: nova`, `sugestao` e o motivo. Quem decide é você. Fonte que fica nova por mais de 7 dias vira "guardar" sozinha; nada é apagado. Adiada 3 vezes, vira proposta de descarte.
- **Volta espaçada:** a fonte guardada volta à revisão em 7, 30 e 90 dias.
- **Placar da semana:** `wiki_revisao.py --semana` mostra o que entrou, o que foi decidido, os testes, o que virou algo (aplicado, ensinado ou teste que serviu) e o que foi descartado; quando nada saiu do "guardar", ele diz isso.
- **Síntese por tema:** com 3 fontes, a página de conceito pode ganhar a síntese completa ("Entendimento atual", "Por fonte", convergências e divergências, contradições, lacunas e fontes), proposta na revisão e escrita só com o seu sim. Cada fonte nova é classificada como aprofunda, supera, reorganiza ou não muda, e só as que mudam algo reescrevem o "Entendimento atual". Nova operação: "sintetiza o que eu tenho sobre X", que mostra o plano antes de escrever. Com 40 fontes, a revisão propõe dividir o tema.
- **Verificação:** valores errados na fila de decisão, teste sem o que testar e como saber, aplicar sem destino e síntese pela metade. O conceito com síntese completa divide pelo número de fontes, não pelo tamanho.
- **Cabeçalho gravado por script:** `wikilib.set_frontmatter` troca só os campos pedidos e deixa o resto da página igual, byte a byte.

## 1.1.0 (18/12/2026)
- **Página de estudo por fonte:** cada fonte ganha uma página em `sources/`, escrita depois de ler a fonte inteira em pedaços, com um bloco por ponto importante, citação por parágrafo e as seções "como usar e armadilhas", "limites" e "o que ficou de fora". Em benchmark com 6 fontes, a parte da fonte que chegou ao wiki subiu de 58% para mais de 90%.
- **"O que é, de fato" abre a página:** de 3 a 5 frases que dizem o que a coisa faz, como, para quê e o que tem de diferente. Quando a fonte se descreve como junção ("X encontra Y e Z"), a seção explica cada parte e o que a junção entrega. No benchmark, o entendimento na abertura foi de 70% para 86%.
- **"Como funciona" logo depois:** de 6 a 12 linhas em linguagem simples, com o truque que faz a coisa funcionar, um exemplo passo a passo e o preço, e os termos técnicos traduzidos. No benchmark, a explicação do mecanismo foi de 75% para 79%, e a clareza dos termos técnicos ficou boa em 10 de 12 páginas, contra 3 de 12.
- **Uma página por assunto:** o post que anuncia um produto, artigo ou repositório também guardado entra como fonte na página do destino, em vez de ganhar página própria com metade da história.
- **Citação em nota de rodapé:** `[^1]` no fim da frase e `[^1]: raw/...:N-M` no fim da página, para o texto ficar limpo de ler; no Obsidian a nota vira um número pequeno. Os scripts leem as duas formas, e a forma antiga continua valendo.
- **"Para você" logo depois:** o que você já pesquisou sobre o assunto, o veredito (testar, adotar, copiar uma ideia ou ignorar), aplicações e ângulos de aula ou post. Sai só do próprio wiki, por `wiki_interesses.py`, que lê o domínio, o que entrou por último e as páginas recentes. No benchmark, a utilidade para o dono subiu de 58% para 83%.
- **Verificação:** a página de estudo não leva mais o aviso de "acima de 200 linhas" (ela acompanha o tamanho da fonte); e a página marcada como contestada sem a lista de contradições ganha um aviso que diz isso, em vez de uma frase cortada.
- **Wikis antigos:** `wiki_init.py --completar` cria só as pastas novas (como `sources/`); a skill roda isso ao retomar o wiki. O grafo do Obsidian ganhou a cor da pasta nova.

## 1.0.9 (17/12/2026)
- **Medir a profundidade:** a verificação aponta as fontes lidas por cima (150 linhas ou mais e no máximo uma citação) e as fontes que uma página lista em `sources:` sem nenhuma frase que as cite. `wiki_cobertura.py` mostra, por fonte, as linhas, as citações e quanto foi citado.
- **No fim de cada ingestão:** a skill roda a cobertura das fontes novas e estuda de novo as que ficaram por cima, ou declara em `fontes_por_cima:` que o resto não interessa, dizendo o porquê no registro.

## 1.0.8 (17/12/2026)
- **Fonte em HTML ou wikitexto já sai como `.txt`:** o script de captura e a verificação usam a mesma regra, então um README com HTML não precisa mais ser renomeado à mão para o Obsidian não criar links falsos.

## 1.0.7 (17/12/2026)
- **Aprofundar é o padrão:** a skill segue o material que o post aponta (um nível), abre cada item de um post que é lista e lê os repositórios inteiros. A fonte de rede social traz as seções "Links no post" e "Imagens".
- **Repositório do GitHub:** cópia rasa numa pasta temporária; README, documentação, SKILL/AGENTS/CLAUDE.md, changelog e manifestos viram um texto só, com o commit; a cópia é apagada.
- **Imagens:** vão para `raw/assets/`; gráfico fica como imagem na página, e imagem de texto ganha o texto extraído, marcado como leitura do modelo.
- **Consulta não leva o trabalho de outra conversa:** `wiki_commit.py --so` salva só os arquivos dados; a consulta salva só o que ela mudou.
- **Citações com linha:** a verificação lista as citações sem as linhas da fonte em páginas de 3 fontes ou mais.
- **Respostas mais claras:** a primeira frase diz o quanto o wiki sabe sobre o que foi perguntado e, quando é pouco, a resposta oferece buscar uma fonte.

## 1.0.6 (17/12/2026)
- **Sem fonte repetida:** um link que já está em `raw/` (mesmo `source_url`) não é baixado de novo nem gasta crédito; o resultado aponta para o arquivo que já existe. `--de-novo` baixa outra vez, para comparar versões.

## 1.0.5 (17/12/2026)
- **Lista de links é lote:** "guarda isso no wiki" com vários links processa cada link como fonte, em vez de guardar a lista. `fetch_source.py` aceita vários links ou `--lista` (um arquivo ou o texto colado), baixa em paralelo, ignora repetidos e devolve um resultado por link; um link que falha não para os outros.
- **Escrita numa passada só:** subagentes só leem as fontes; páginas, índice, registro e histórico ficam com a sessão principal.
- **Créditos:** a skill só pergunta antes de passar de 100 créditos do ScrapeCreators num lote, e nunca descarta um link por conta própria.

## 1.0.4 (17/12/2026)
- **Redes sociais pelo ScrapeCreators:** com `SCRAPECREATORS_API_KEY` no ambiente, posts de X, Instagram, TikTok e YouTube viram texto com autor, data, números e o texto inteiro (tweets longos inclusive, com os links reais no lugar dos t.co), e vídeos trazem a transcrição em `raw/transcripts/`. Sem a chave, o script diz por que falhou e sugere colar o texto.

## 1.0.3 (17/12/2026)
- **Obsidian pronto na criação:** todo wiki novo já vem com `.obsidian/app.json` (anexos em `raw/assets`, links que se atualizam) e `.obsidian/graph.json` (grafo só com as páginas, uma cor por tipo, com setas), a partir de modelos fixos.
- **Abrir no Obsidian:** `wiki_obsidian.py abrir` abre o cofre quando o Obsidian já o conhece, ou diz qual botão apertar na primeira vez. `conferir` e `aplicar` completam a configuração de um wiki antigo sem mudar o que já existe.
- **Atualização automática na instalação:** o "Instalar com um prompt" liga `autoUpdate` no catálogo, nas configurações do usuário.

## 1.0.2 (17/12/2026)
- **Tag nova pelo script:** `wiki_tags.py add` é o único jeito de criar tag; recusa tag repetida ou parecida com uma da lista e registra no `log.md`. A tag nova aparece no resumo de cada fonte guardada.
- **Lista de tags grande:** a verificação pede para juntar tags quando a lista passa de 30.

## 1.0.1 (17/12/2026)
- **Ligação às instruções do Claude por script:** `wiki_ligar.py` acrescenta a seção Wiki ao `~/.claude/CLAUDE.md` com texto fixo, em versão com ou sem o cérebro (`~/workspace/brain`), só no fim e só depois do sim da pessoa.
- **Uma pergunta só:** a permissão para ligar vem junto com a pergunta das tags.

## 1.0.0 (17/12/2026)
- **Primeira versão como plugin:** a skill `/wiki`, adaptada da `llm-wiki` do Hermes Agent.
- **Criação determinística:** `wiki_init.py` cria a estrutura a partir de modelos fixos e `wiki_config.py` grava o assunto e as tags, conferindo as regras.
- **Verificação:** acusa pasta ou arquivo faltando, wiki sem assunto e tags, e ação fora da lista no `log.md`.
