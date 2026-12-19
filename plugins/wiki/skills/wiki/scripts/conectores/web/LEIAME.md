# Conector web

Lê páginas comuns da web (artigo, blog, documentação, notícia, discussão) e entrega o texto em markdown.
É o **conector geral**: a captura só chega aqui quando o link não é de outro conector (X) nem de um caminho
próprio do `fetch_source.py` (GitHub, gist, PDF, arquivo de texto, imagem, pasta do Drive).

## Onde está cada coisa

| Arquivo | O que faz |
|---|---|
| `manifesto.json` | os caminhos, na ordem, com custo e o que cada um exige; as regras (os números) |
| `ler.py` | chama os leitores na ordem do manifesto, julga cada leitura e monta o resultado |
| `leitores.py` | quem busca: `via_crw`, `via_crw_leituras`, `via_defuddle`, `via_exa_keyless`, `via_context_dev`, `via_firecrawl` |
| `defuddle_extrair.cjs` | o apoio em Node que chama a biblioteca do defuddle |
| `testes/` | os casos e as respostas gravadas |

Do `fetch_source.py` este conector só usa o que é comum a toda captura: as réguas de julgamento, o conversor
de HTML (o caminho `stdlib-html`), o `http_get` e as recusas de URL. A captura usa o `leitores.py` daqui no
caminho de PDF.

## Ler (`ler.py`)

| Ordem | Caminho | Onde roda | Custo | O que precisa |
|---|---|---|---|---|
| 1 | `crw` | neste computador | grátis | o programa `crw` no PATH |
| 2 | `exa (grátis)` | serviço de fora, sem chave | grátis | nada (`LLM_WIKI_NO_KEYLESS=1` desliga) |
| 3 | `context-dev` | serviço de fora | 1 crédito | `CONTEXT_DEV_API_KEY` no cofre e o programa `context-dev` |
| 4 | `firecrawl` | serviço de fora | 1 crédito | o programa `firecrawl`, já com login |
| 5 | `stdlib-html` | neste computador | grátis | o HTML já baixado; só entra se nenhum leitor devolveu texto |

Um caminho vale quando o que ele trouxe é uma leitura:

- **Recusada** (passa para o caminho seguinte): vazio ou com menos de 200 caracteres, cortado, página de erro,
  página de login ou só o menu do site. O site barrou o crw (403, 429, aviso de bloqueio): também passa adiante.
- **Não existe** (para ali): o crw recebeu 404 ou 410. Nenhum outro leitor é chamado e nada é guardado.
- **Parcial** (fica, marcada `completa: nao`): é uma leitura, mas tem menos da metade das palavras do HTML,
  ou é curta e termina no meio de uma frase (a chamada de uma matéria fechada para assinantes). A
  leitura para aqui de propósito: outro leitor traria o mesmo corpo, e os de reserva são pagos.
- **Ok:** o resto.

Sem crw instalado, a ordem continua valendo a partir do Exa: nada quebra.

### O crw lê a página de dois jeitos

O crw corta menu e rodapé por padrão ("conteúdo principal"). Em muita página esse corte leva o que importa:
os comentários de uma discussão, as respostas de uma pergunta, as notas de rodapé de uma enciclopédia.
Por isso o conector pede as duas leituras de uma vez, na mesma conversa com o programa:

1. **conteúdo principal:** o padrão do crw;
2. **página inteira, sem os menus:** tudo, menos navegação, cabeçalho, rodapé, barra lateral, formulários e
   scripts (a lista `CRW_FORA`, no `leitores.py`).

Se a segunda tem pelo menos 25% mais texto corrido que a primeira (`crw_limpa_vezes`, no manifesto), fica a
segunda. Senão fica a primeira. Medido em 19/12/2026:

| Página | Conteúdo principal | Inteira, sem os menus | Fica |
|---|---|---|---|
| Hacker News (discussão) | 145 palavras de texto corrido | 4.277 | a inteira: vieram os comentários |
| Stack Overflow (pergunta) | 836 palavras | 21.741 | a inteira: vieram as respostas |
| Wikipédia pt (artigo longo) | 32.098 | 46.840 | a inteira: vieram as 627 notas |
| Blog, ensaio, Anthropic, React, docs do Claude Code | igual, com 1 a 2% de diferença | | o conteúdo principal |

Como a comparação já foi feita com a página inteira, o conector não compara de novo com o HTML bruto. Isso
acabou com o alarme falso nas páginas de documentação ("o leitor trouxe 12% do texto"): o HTML delas embute
um bloco de dados de até 400 mil caracteres, que a regra de tamanho contava como texto. A regra também foi
corrigida para todos os leitores (`_sem_blocos_de_dados`).

A linha de comando do crw não tem a opção de tirar os menus; ela existe no modo MCP (`crw mcp`), que o
conector abre, usa e fecha a cada página, sem servidor ligado e sem porta de rede. Se esse modo faltar (crw
mais antigo), vale a regra anterior, pela linha de comando: pede a página inteira (`--raw`) quando o texto
corrido é menos da metade do HTML.

Página que só aparece com JavaScript: o crw percebe e usa o Chrome deste computador, ou o LightPanda quando
existe. Leva de 3 a 16 segundos em vez de 1 a 3.

### Com o defuddle instalado, ele extrai o texto (opcional)

O crw busca a página; o [defuddle](https://github.com/kepano/defuddle) (o extrator do Obsidian Web Clipper)
tira o texto do HTML que o crw buscou. Não há segunda busca: o HTML cru vem na mesma leitura da "página
inteira" (`formats: ["markdown", "rawHtml"]`), e o defuddle roda neste computador, com a rede desligada.

- **O que melhora:** o texto sai mais limpo (sem rodapé de site, "assine a newsletter"), com regra pronta
  para 26 sites (Reddit, Hacker News, Wikipédia, Medium...) e com autor e data da página.
- **Quem decide:** a leitura do crw é a régua. O defuddle só fica se tiver pelo menos 85% do texto corrido
  dela (`defuddle_minimo_do_crw`) e passar no mesmo julgamento de toda leitura. No Stack Overflow ele traz
  só a pergunta e a primeira resposta (19% do texto): fica o crw, com todas as respostas.
- **Na tabela de captura:** `extrator: defuddle` (com a regra do site, quando houve) ou
  `extrator: crw (o defuddle trouxe menos texto)`. O caminho continua `crw`: foi ele que buscou.
- **Sem o defuddle** nada muda: o crw nem pede o HTML cru. `LLM_WIKI_SEM_DEFUDDLE=1` desliga.
- **Por que um arquivo `.cjs`:** a linha de comando do defuddle, lendo da entrada padrão, não recebe o
  endereço da página, e sem o endereço as regras por site não rodam (Reddit: 5.982 palavras em vez de
  7.679). O `defuddle_extrair.cjs` (20 linhas, nesta pasta) chama a biblioteca com o endereço,
  com `useAsync: false` e com o `fetch` trocado por um que recusa.
- Autor e data ficam no resultado do `ler()` (`autor`, `data`); ainda não vão para o cabeçalho da fonte.

### Site que barra robô

O crw diz quando foi barrado ("Blocked by anti-bot (cloudflare)", "DataDome captcha"). O conector registra o
motivo e passa a página para o leitor seguinte; não tenta de novo, porque repetir piora o bloqueio.

Medido em 19/12/2026, deste computador, no modo padrão do crw:

| Site | O que veio |
|---|---|
| LinkedIn (perfil público), Quora, Udemy, openai.com, Medium | a página |
| Reddit (discussão) | o post inteiro e os primeiros comentários; a listagem de um fórum não vem |
| Stack Overflow | a página; depois de 4 leituras seguidas, o desafio da Cloudflare, e o Exa grátis leu |
| G2 | barrado (captcha da DataDome); o Exa grátis leu |
| Glassdoor | barrado (desafio da Cloudflare); o Exa grátis leu (361 palavras, a página da empresa) |
| New York Times | barrado (DataDome); o Exa grátis traz só o começo (178 palavras, até "Now the comp"): a matéria é para assinantes. Fica guardada como parcial, com o motivo |

O dono testou o `--stealth` à mão nos três barrados, em 19/12/2026: os três continuaram barrados.

**O que o conector não faz, de propósito:** não liga o modo `--stealth`, não troca a identidade do navegador,
não usa proxy e não resolve captcha. O crw tem essas opções; são formas de enganar a proteção do site, e a
proteção costuma estar nos termos de uso dele. Página barrada segue para os outros leitores e, se nenhum
ler, a captura diz o motivo e o dono cola o texto.

## Instalar o crw

Programa de código aberto (github.com/fastcrw/crw, AGPL-3.0), um arquivo só, de 16 MB. O conector chama o
programa; não embute o código dele.

- **Mac:** baixe `crw-darwin-arm64.tar.gz` (ou `x64`) da página de versões do projeto, confira a soma com o
  `SHA256SUMS` e ponha o `crw` em `~/.local/bin`. O instalador oficial faz o mesmo:
  `curl -fsSL https://fastcrw.com/install | CRW_INSTALL_DIR=~/.local/bin sh`. Não passe chave: sem ela, ele
  só instala o programa.
- **Windows:** existe `crw-win32-x64.zip` na mesma página. **Sem prova:** não foi testado.
- Não rode `crw setup` com conta da nuvem: o conector quer o modo local, que é o padrão sem configuração.

Conferir: `crw doctor` e `python3 conectores/doctor.py --conector web --ao-vivo`.

## Instalar o defuddle (opcional)

Precisa do Node (18 ou mais novo). `npm install -g defuddle` põe o comando `defuddle` no PATH; o conector
acha o pacote a partir dele. Conferir: o `doctor.py --conector web` mostra `"opcionais": {"defuddle":
"instalado"}` no caminho `crw`. Licença MIT.

## Segurança

- O defuddle nunca busca a página: recebe o HTML que o crw já trouxe, depois das recusas de endereço
  interno. Roda com `useAsync: false` (sem as buscas de reserva dele em serviços de fora) e com o `fetch`
  do processo trocado por um que recusa.

- O crw lê o endereço que recebe, **inclusive deste computador** (`127.0.0.1`). Por isso o `ler()` recusa
  antes endereço interno e URL com cara de credencial (`host_problem`, `secret_in_url`), e a captura faz a
  mesma recusa antes de chegar aqui.
- Redirecionamento para endereço interno: o próprio crw recusa, com e sem JavaScript (testado com dois
  servidores locais em 19/12/2026).
- Com os leitores de fora (Exa, context.dev, Firecrawl), o endereço da página passa pelo serviço.

## Riscos

- O limite de 85% foi tirado de 14 páginas: a mais baixa que é boa deu 87% (um blog, onde a diferença é o
  rodapé do site) e a ruim deu 19%. Página boa abaixo de 85% fica com o crw, que é o comportamento de antes.
- O `defuddle_extrair.cjs` usa arquivos de dentro do pacote (`dist/node.js`) e o `linkedom` que vem com
  ele. Se uma versão nova mudar isso, a extração devolve nada e fica a leitura do crw.

- O crw é novo (primeira versão em março de 2026) e muda rápido. Se a saída de `crw scrape --format json`
  mudar, o `via_crw` devolve nada e a leitura segue pelos outros caminhos; o placar do `doctor` mostra a queda.
- A "página inteira, sem os menus" traz também o que o site põe fora dessas marcações (links relacionados,
  avisos de rodapé sem a marca de rodapé). É ruído pequeno, e só entra quando o corte perdia texto.
- A regra dos 25% decide por quantidade de texto, não por sentido: uma página com uma barra lateral enorme
  de texto corrido, fora da marca `aside`, pode ficar com a versão inteira sem precisar.
- Reddit: os comentários vêm em parte (os que o site carrega de início).
- O modo MCP do crw pode abrir um aviso do macOS na primeira vez que o Chrome ou o LightPanda são chamados
  por ele; apareceu um durante os testes e não foi identificado.

## O que foi provado e o que não foi

Defuddle, provado em 19/12/2026, no Mac, com o defuddle 0.19.13, o Node 26 e o crw 0.59.0:

- 14 páginas reais pelo `ler()`: em 13 ficou a leitura do defuddle (regra de site em Wikipédia, Medium,
  Hacker News e Reddit); no Stack Overflow ficou a do crw. Texto corrido do defuddle contra o do crw
  sozinho: de 87% a 101%. Docs do Claude Code: 1.617 palavras (com o conteúdo das abas fechadas).
- As mesmas 14 pela captura completa, num wiki de teste: 14 guardadas, nenhuma paga.
- Os 7 casos de `testes/casos.json` passam com `doctor.py --ao-vivo` com o defuddle ligado.
- **Sem prova no Windows:** achar o pacote ao lado do `defuddle.cmd` só foi provado por teste gravado.
- **Não medido:** se a página de estudo fica melhor com o texto do defuddle (benchmark de ingestão).


Provado em 19/12/2026, no Mac, com o crw 0.59.0:

- 12 páginas reais (ensaio antigo, blog, Wikipédia, Anthropic, docs do Claude Code, React, Medium, openai.com,
  Substack, Hacker News, blog do GitHub): em 9 o crw trouxe de 92% a 100% do texto do Firecrawl.
- As mesmas páginas pela captura completa, num wiki de teste: 11 guardadas pelo crw em 6 segundos, sem
  nenhuma chamada paga; a página que não existe foi recusada com o motivo; o PDF foi pelo `pdftotext`.
- Os 7 casos de `testes/casos.json` passam com `doctor.py --ao-vivo` (blog, ensaio, discussão, página com
  JavaScript, enciclopédia com notas, pergunta com respostas, documentação com bloco de dados).
- Segunda captura completa, com a leitura dupla: 14 links, 13 guardados, nenhuma chamada paga; a página
  que não existe foi recusada; o Stack Overflow foi barrado na quinta leitura seguida e o Exa grátis leu.

Sem prova: Windows; se o crw manda dados de uso para fora em modo local (no código, a
opção de telemetria aparece ligada à conta da nuvem; a rede não foi medida).
