<div align="center">

# wiki

**Um wiki de estudo que o Claude escreve e mantém para você: você manda as fontes, ele guarda o original, liga as páginas e responde dizendo de onde veio cada coisa.**

[![Versão](https://img.shields.io/badge/vers%C3%A3o-1.30.0-blue)](CHANGELOG.md)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-plugin-d97757)](#instalação-manual)
[![Python](https://img.shields.io/badge/python-3-3776ab)](https://www.python.org)
[![Sistemas](https://img.shields.io/badge/testado%20no-macOS%20%C2%B7%20Windows-lightgrey)](#compatibilidade)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

<img src="docs/fluxo.svg" alt="Você manda um link, PDF ou aula; o /wiki guarda o original e escreve as páginas; tudo fica em ~/workspace/wiki; você pergunta e a resposta vem com a fonte e a linha" width="760">

</div>

<details>
<summary>Sumário</summary>

- [Por que usar](#por-que-usar)
- [Aviso de risco](#aviso-de-risco)
- [Instalar com um prompt](#instalar-com-um-prompt)
- [Uso](#uso)
- [Conectores](#conectores): [web](#conector-web), [x](#conector-x), [github](#conector-github)
- [Executores](#executores): [prova](#executor-prova), [pesquisa](#executor-pesquisa), [pauta](#executor-pauta), [tarefa](#executor-tarefa)
- [Como é testado](#como-é-testado)
- [Compatibilidade](#compatibilidade)
- [Instalação manual](#instalação-manual)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Limites conhecidos](#limites-conhecidos)
- [Contribuindo](#contribuindo)

</details>

## Por que usar

O que você lê vira conhecimento que fica. Em vez de favoritos e anotações soltas, cada artigo, PDF ou aula que você manda entra num wiki em markdown no seu computador. O Claude escreve uma página para cada ferramenta, pessoa e conceito, liga as páginas entre si e anota quando duas fontes discordam. Quando você pergunta "o que eu salvei sobre X?", ele responde a partir do que você leu, e não do que ele acha. É o padrão [LLM Wiki de Andrej Karpathy](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f), pronto para o Claude Code.

- **A estrutura sai sempre igual.** Pastas, regras e tags são criadas por scripts a partir de modelos fixos, não pelo modelo de IA. Mesmas respostas, mesmo wiki, arquivo por arquivo.
- **Cada afirmação aponta para a linha da fonte.** O original fica guardado sem alteração, e as páginas citam as linhas de onde tiraram cada fato, para você conferir.
- **Tudo fica com você.** Os arquivos ficam em `~/workspace/wiki`, abrem no Obsidian e têm histórico num git local. Nada é enviado para repositório nenhum.

## Aviso de risco

> [!WARNING]
> As páginas são escritas por um modelo de IA e podem ter erro. Antes de uma decisão que custa dinheiro, abra a fonte guardada e confira a linha citada. Para baixar uma página da web, o wiki usa primeiro o `crw`, que roda no seu computador (se estiver instalado; com o `defuddle` também instalado, o texto sai mais limpo); sem ele, ou quando ele não consegue, pode usar serviços de fora (o Exa gratuito, context.dev, Firecrawl ou, para redes sociais, o ScrapeCreators): o endereço da página passa por eles, e o ScrapeCreators gasta créditos da sua conta. No primeiro uso, com a sua permissão, ele acrescenta uma seção no fim do seu `~/.claude/CLAUDE.md`.

## Instalar com um prompt

Abra o **Claude Desktop** na aba **Code** (ou o Claude Code no terminal), cole o texto abaixo e envie:

```text
Instale o plugin wiki seguindo o guia
https://raw.githubusercontent.com/thaleslaray/wiki/main/INSTALL.md
Leia o guia inteiro antes de rodar qualquer comando e me diga o que vai fazer.
```

> [!NOTE]
> Precisa do Claude Code ou do Claude Desktop (aba Code), com Python 3 e git. No Mac, se faltar algum dos dois, o próprio sistema oferece instalar. Enquanto o repositório for privado, a sua conta do GitHub precisa ter acesso a ele. Prefere fazer à mão? Veja [Instalação manual](#instalação-manual).

## Uso

Depois de instalar, abra uma conversa **nova** e peça em linguagem normal:

```text
cria minha wiki
```

```text
guarda isso no wiki: https://example.com/artigo
```

```text
guarda no wiki: https://x.com/usuario/status/123
```

```text
guarda isso no wiki:
1. https://github.com/usuario/projeto
2. https://x.com/usuario/status/123
3. https://www.youtube.com/watch?v=abc
```

```text
o que eu salvei sobre agentes?
```

```text
verifica o wiki
```

```text
revisão do wiki
```

```text
o que meus conectores têm pronto?
```

```text
está tudo pronto para usar?
```

```text
o que dá para ligar no meu wiki?
```

A **revisão da manhã** mostra, num tamanho fixo, as fontes novas para você decidir (guardar, testar, aplicar, ensinar, aprofundar ou descartar), os testes em aberto e os temas que cresceram. Você responde em frases soltas e ela grava. Quem decide é sempre você: o wiki só sugere.

Para saber se uma fonte foi estudada ou só passada por cima, a verificação aponta as fontes longas com quase nenhuma citação e as fontes que uma página lista sem citar. Também dá para perguntar direto:

```text
o que o wiki tirou do repositório X, e o que ficou de fora?
```

Ele aprofunda sozinho: se o post aponta para um guia, um artigo ou um repositório, baixa também o destino; repositório do GitHub é copiado numa pasta temporária, estudado (README, documentação, skills) e apagado; imagem de gráfico fica como imagem, e imagem de texto vira texto. Uma lista de links é processada inteira: cada link vira uma fonte, baixada em paralelo, e no fim ele diz quais entraram e quais falharam. Link que já está no wiki não é baixado de novo.

Na primeira vez, ele cria a pasta `~/workspace/wiki`, propõe o assunto do wiki e as tags e pergunta se pode gravar e ligar o wiki às suas instruções do Claude. Também dá para chamar direto com `/wiki`.

O wiki já nasce configurado para o [Obsidian](https://obsidian.md): os anexos vão para `raw/assets` e o grafo (Cmd+G) mostra só as páginas, com uma cor por tipo. Para abrir, peça:

```text
abre o wiki no Obsidian
```

## Conectores

<div align="center">
<img src="docs/conectores.svg" alt="Você manda um link; a captura escolhe o conector; ele tenta o caminho grátis e só depois o pago; o texto inteiro vai para raw/ com o estado de cada etapa" width="760">
</div>

Conector é **o que entra**: lê uma fonte e entrega o texto inteiro para `raw/`, sem resumir. Todos seguem o mesmo padrão ([`conectores/CLAUDE.md`](plugins/wiki/skills/wiki/scripts/conectores/CLAUDE.md)):

- **Grátis primeiro.** O pago só entra se o grátis falhou, e o custo de cada caminho fica escrito.
- **Nunca inventa.** Cada etapa sai como ok, parcial ou falhou, com o motivo, na seção "Captura" da fonte.
- **Nunca age em público por você.** Não comenta, não segue, não curte, não posta. O que age em seu nome (ler DM, cadastrar e-mail) nasce desligado.
- **Chave nunca passa pela conversa.** Fica no cofre do sistema (Chaves do macOS ou Gerenciador de Credenciais do Windows).

| Conector | Lê | Sem configurar nada |
|---|---|---|
| [`web`](#conector-web) | artigo, blog, documentação, notícia, discussão | sim, com o `crw` instalado; sem ele, pelo Exa grátis |
| [`x`](#conector-x) | post, artigo longo, comentários, imagens, vídeo; seus salvos e curtidas | o post sim; salvos e curtidas pedem autorizar o seu app do X |
| [`github`](#conector-github) | o que um repositório é e o que tem dentro, sem baixá-lo; os repositórios em que você dá estrela | o repositório sim; as estrelas (e os privados) pedem o `gh` conectado |
| [`instagram`](#conector-instagram) | post, reel e carrossel, com a fala do reel e o texto dos slides; os seus salvos | o post sim, com o `yt-dlp` e o `whisper`; os salvos pedem ligar a leitura pelo seu Chrome |
| [`youtube`](#conector-youtube) | vídeo com descrição, capítulos e a fala; os vídeos que você curte | o vídeo sim, com o `yt-dlp`; os curtidos pedem autorizar o YouTube uma vez |
| [`telegram`](#conector-telegram) | post público de canal; os links que você guarda nas Mensagens salvas | o post sim, sem conta; as Mensagens salvas pedem o login do Telegram uma vez e o `uv` |

**Depois de instalar: o que dá para ligar.** Ao criar o wiki, ele mostra o que já funciona sem configurar nada e, numerado, o que dá para ligar: trazer sozinho os seus salvos e curtidas do X, os curtidos do YouTube, os salvos do Instagram as Mensagens salvas do Telegram e as suas estrelas do GitHub, a rodada da noite, os programas que melhoram a leitura, as reservas pagas e os executores. Cada item diz o que você ganha, quanto custa e o que você precisa fazer, e ele pergunta uma vez só se você quer ligar algum. Ligar é sempre com o seu sim; para ver de novo, pergunte `o que dá para ligar no meu wiki?`.

**Antes de começar: o preparo.** Ao criar o wiki, e quando você perguntar `está tudo pronto para usar?`, o `wiki_preparar.py` passa por todos os conectores e executores e testa de verdade o que pede login: o X responde quem é você, o Google e o YouTube aceitam a autorização guardada, o Chrome responde para ler os salvos do Instagram, a rodada da noite está agendada. O que precisar de você vem numa lista, um item por vez, com o passo para resolver. Parte que você não ligou aparece como opcional. Nunca mostra o valor de uma chave. Para ver só o que está instalado, pergunte `o que meus conectores têm pronto?`. Um conector novo parte da pasta [`conectores/_modelo/`](plugins/wiki/skills/wiki/scripts/conectores/_modelo/).

### Conector `web`

**O que faz.** Lê páginas comuns (artigo, blog, documentação, notícia, discussão) e guarda o texto em markdown. É o conector geral: pega todo link que não é de outro conector.

**Como funciona.** Tenta, nesta ordem, e para no primeiro que traz uma leitura boa:

1. **`crw`, no seu computador, grátis.** Lê a página de dois jeitos de uma vez: o "conteúdo principal" e a página inteira sem os menus. Fica a inteira quando ela tem 25% mais texto (é assim que vêm os comentários de uma discussão, as respostas de uma pergunta, as notas da Wikipédia). Página que só aparece com JavaScript abre no Chrome do seu computador.
2. **`defuddle`, opcional, no seu computador.** Limpa o texto que o crw trouxe (sem rodapé nem "assine a newsletter") e traz autor e data. Só fica se não perder texto.
3. **Exa grátis**, um serviço de fora sem chave.
4. **context.dev e Firecrawl**, pagos, 1 crédito cada, só se os grátis falharam.
5. **Conversor próprio**, a partir do HTML já baixado.

Leitura vazia, de login, de erro ou só com o menu passa adiante. Página que não existe (404) para ali, sem gastar nada. Matéria fechada para assinantes fica guardada como parcial, com o motivo.

**Exemplo.** Uma discussão do Hacker News: o corte padrão traria 145 palavras; a página inteira sem os menus traz 4.277, com os comentários.

**O que precisa.** Nada. O `crw` (um programa de 16 MB, código aberto) e o `defuddle` (precisa do Node) melhoram a leitura e deixam tudo no seu computador.

**Fora do seu computador.** Só nos caminhos 3 e 4: o endereço da página passa pelo serviço. O conector não tenta enganar site que barra robô (sem modo furtivo, proxy ou captcha): passa para o leitor seguinte.

**Provado.** No Mac, 14 páginas reais (Wikipédia, Medium, Reddit, Hacker News, Stack Overflow, documentação) sem nenhuma chamada paga. **Sem prova no Windows.**

Manual: [`conectores/web/LEIAME.md`](plugins/wiki/skills/wiki/scripts/conectores/web/LEIAME.md).

### Conector `x`

**O que faz.** Lê posts do X (texto, artigo longo, comentários, imagens e vídeo) e traz os seus salvos e curtidas. Também cuida do "post isca", o post que promete um material para quem comentar uma palavra.

**Como funciona.**

1. **Texto e artigo longo:** pelo fxtwitter, grátis. Se falhar, pelo ScrapeCreators, pago (1 crédito).
2. **Comentários:** até uns 57. Abaixo de 90% do contador do post, fica "parcial: N de M".
3. **Imagens:** listadas e baixadas; imagem de texto vira texto.
4. **Vídeo:** primeiro a legenda automática do X; depois baixa e transcreve no seu computador (whisper); por último o ScrapeCreators.
5. **Salvos e curtidas:** pela API oficial do X, com o seu próprio app (US$ 0,001 por post). Uma **rodada da noite** guarda os novos em `raw/` (até 30 por tipo) e a revisão da manhã avisa o que entrou.
6. **Salvar + curtir = testar** (nasce desligado): o post que você salva e curte vira página e teste na rodada da noite, sem perguntas. Post que não tem o que rodar não é lançado, e a revisão diz por quê.
7. **Post isca:** você comenta a palavra à mão. O conector espera a DM do autor, abre o link e guarda o material. Se a página pede e-mail, usa um endereço só daquele post, numa caixa própria.

**Exemplo.** Uma DM real de post isca com um boletim: a página mostrava 2 mil caracteres; depois do cadastro, o conector guardou os 17 mil do artigo inteiro.

**O que precisa.** Para ler um post, nada. Para salvos e curtidas, autorizar o seu app do X uma vez. Para ler DMs, destravar o chat com o seu PIN, uma vez. Ler DM e cadastrar e-mail nascem desligados.

**Fora do seu computador.** O fxtwitter e, de reserva, o ScrapeCreators recebem o endereço do post. Comentar, seguir e curtir ficam sempre com você: a própria API do X recusa isso para quem não é empresa.

**Provado.** No Mac, com a conta real: posts, DM de post isca e uma rodada da noite (6 posts novos em 24 s). **No Windows, sem agendamento automático da rodada da noite.**

Manual: [`conectores/x/LEIAME.md`](plugins/wiki/skills/wiki/scripts/conectores/x/LEIAME.md).

### Conector `github`

**O que faz.** **Cataloga** um repositório: o que é, para que serve e o que tem dentro, sem baixá-lo inteiro. Ler mais é decisão sua (aprofundar); rodar o código é do executor de prova.

**Como funciona.**

1. **Três pedidos à API do GitHub** trazem os dados (descrição, estrelas, licença, última atualização), o commit e a árvore de arquivos. Uns 2 segundos.
2. Guarda o **README**, a **estrutura** (pastas e documentos de cada uma) e o **mapa dos documentos** (caminho e tamanho), sem cópias, traduções, testes e pastas geradas.
3. README curto: traz também o SKILL.md, o AGENTS.md e o CLAUDE.md da raiz.
4. **Aprofundar:** você (ou a revisão) escolhe arquivos do mapa e eles vêm numa fonte à parte, até 60.
5. **Reserva:** se a API recusar, uma cópia rasa pelo git, apagada no fim.
6. **As suas estrelas:** cada repositório em que você dá estrela é catalogado na rodada seguinte. A primeira rodada só marca a mais nova; as antigas entram se você pedir. Ele nunca dá nem tira estrela.

**Exemplo.** Um repositório com 5.315 arquivos virou um catálogo com 107 documentos no mapa (1.110 cópias tiradas) em uns 2 segundos.

**Por que só o catálogo.** Num teste com 3 repositórios e páginas julgadas às cegas, o README sozinho acertou de 87% a 93% do que importa; ler o repositório inteiro custava de 4 a 5 vezes mais e ganhava pouco.

**O que precisa.** Nada, nem o git. Sem login, são 60 pedidos por hora (uns 20 repositórios). Com o `gh` conectado, 5.000, e os seus repositórios privados também abrem. As estrelas precisam do `gh` conectado.

**Fora do seu computador.** Só a API do GitHub.

**Provado.** No Mac e no Windows, numa máquina sem nada instalado. As estrelas, no Mac com a conta do dono: 36 listadas e 3 catalogadas num wiki de teste. **Sem prova:** repositório privado com o `gh` conectado; o agendamento das estrelas e elas no Windows.

Manual: [`conectores/github/LEIAME.md`](plugins/wiki/skills/wiki/scripts/conectores/github/LEIAME.md).

### Conector `instagram`

**O que faz.** Lê um post ou reel do Instagram (legenda, autor, data, números e a transcrição do vídeo) e traz os posts que você **salva**, para virarem fonte do wiki.

**Como funciona.**

1. **O post:** o `yt-dlp` lê a página pública, sem conta: legenda, autor, data e números. **A fala do reel:** o `yt-dlp` baixa o vídeo e o `whisper` transcreve no seu computador. **O carrossel:** as imagens vêm pela página pública de incorporação do post e o `tesseract` lê o texto de cada slide no seu computador. Tudo de graça; o ScrapeCreators fica só de reserva.
2. **Os salvos novos, toda noite:** o seu Chrome, já logado no Instagram, abre a página de salvos e pega só o que é novo. Para no primeiro post já visto. Até 3 páginas por noite, com 3 a 6,5 segundos entre elas.
3. **No primeiro aviso do Instagram, para.** Espera 12 horas (dobra a cada aviso seguido, até 72) e a revisão da manhã diz o que fazer, como "entre no Instagram no Chrome" ou "confirme que é você".
4. **Só uma coleção, se você quiser:** mande o link dela (`instagram.com/voce/saved/nome/numero/`) e ele lê só ela.
5. **Os salvos antigos, uma vez:** pela exportação oficial da Meta (Central de Contas > Exportar suas informações > Salvos, em JSON). Nenhum pedido ao Instagram.

**Por que assim.** Não existe API oficial para os salvos. Dos projetos que fazem isso, o mais cuidadoso (instagram-mcp) usa o mesmo pedido que a página de salvos faz, com pausas e parada no primeiro aviso; daqui vieram os números. Ler pelo seu Chrome é o jeito que mais parece você usando o Instagram.

**O que precisa.** Para o post, o `yt-dlp`; para a fala, o `whisper`; para o texto dos slides, o `tesseract` (a chave do ScrapeCreators só como reserva). Para os salvos: o `opencli` (`npm install -g @jackwener/opencli`), a **extensão OpenCLI** ligada no Chrome e o Chrome aberto e logado no Instagram na hora da rodada. A rodada confere isso antes; faltando algo, avisa na revisão da manhã. A leitura pelo Chrome **nasce desligada**: você liga (`instagram.salvos.ler_pelo_chrome`).

**Risco.** Ler os salvos de forma automática vai contra os termos do Instagram. O risco é a conta ser limitada por um tempo. Por isso: poucos pedidos, nada de curtir, seguir, comentar ou tirar dos salvos, e parada no primeiro aviso.

**Fora do seu computador.** O Instagram recebe os pedidos do `yt-dlp` (sem conta) e, nos salvos, do seu próprio Chrome. O ScrapeCreators só recebe o endereço do post quando o caminho grátis falha.

**Provado.** No Mac: uma página dos salvos lida pelo Chrome de verdade (21 posts); um reel com a fala transcrita (2.700 caracteres, uns 50 s); um carrossel de 6 slides com o texto de todos lido em uns 20 s, de graça. **Sem prova:** a rodada da noite inteira com a conta real, a exportação oficial com um arquivo de verdade e o Windows.

Manual: [`conectores/instagram/LEIAME.md`](plugins/wiki/skills/wiki/scripts/conectores/instagram/LEIAME.md).

### Conector `youtube`

**O que faz.** Lê um vídeo do YouTube (título, canal, data, descrição, capítulos, números e a fala inteira) e traz os vídeos que você **curte**, para virarem fonte do wiki.

**Como funciona.**

1. **O vídeo:** o `yt-dlp` lê os dados sem conta e sem baixar nada.
2. **A fala:** a legenda do próprio YouTube, a escrita pelo autor ou a automática no idioma falado (nunca uma tradução). Vem no formato `json3`, sem as repetições da legenda comum. Vídeo sem legenda: o `yt-dlp` baixa e o `whisper` transcreve no seu computador, até 2 horas.
3. **Os curtidos, toda noite:** pela API oficial do YouTube, só leitura, com o mesmo app do Google do Gmail. Só os novos; a primeira rodada marca o que você já tinha curtido.
4. **As telas dos tutoriais, só num Mac com Apple Intelligence:** toda noite, para até 5 vídeos novos, o `yt-dlp` baixa o vídeo na maior resolução e o `ffmpeg` tira um quadro a cada mudança de tela e onde a fala aponta para a tela ("clica aqui", "digita"). O Vision da Apple lê o texto (só para separar tutorial de pessoa falando), e o modelo do Apple Intelligence descreve cada tela, de graça e sem sair do Mac. Sai uma fonte `· telas` com a imagem, a descrição e a fala de cada trecho; o vídeo é apagado. No Windows, o vídeo fica só com a legenda. Exemplo: um tutorial de 12 min virou 46 telas descritas em 11 min.
5. **O ScrapeCreators** fica só de reserva, para vídeo que o caminho grátis não lê.

**Por que curtidos e não o "Assistir mais tarde".** A API oficial não lê o "Assistir mais tarde" desde 2016. Os curtidos ela lê, com a data de cada curtida.

**O que precisa.** Para o vídeo, o `yt-dlp` (e o `whisper` para vídeo sem legenda). Para os curtidos, autorizar o YouTube uma vez (`autoriza o YouTube`) e a YouTube Data API ativada no projeto do Google do app. Não usa navegador: roda com o Chrome fechado.

**Fora do seu computador.** O YouTube recebe os pedidos do `yt-dlp` (sem conta) e da API (com a sua autorização, só leitura).

**Provado.** No Mac: um vídeo de 14 minutos com 9 capítulos e 2.835 palavras de fala em 4 s, de graça. **Sem prova:** a lista dos curtidos com a sua conta, o agendamento e o Windows.

Manual: [`conectores/youtube/LEIAME.md`](plugins/wiki/skills/wiki/scripts/conectores/youtube/LEIAME.md).

### Conector `telegram`

**O que faz.** Traz para o wiki os links que você guarda nas **Mensagens salvas** do Telegram, e lê um post público de canal (`t.me/canal/123`).

**Como funciona.**

1. **As Mensagens salvas, toda noite:** a Telethon entra no Telegram com a sua conta, como o app do celular, e lê só a conversa "Mensagens salvas", a partir da última mensagem vista. Só lê: não envia, não apaga, não marca nada.
2. **Cada link vai para o conector dele:** um post do X vai para o conector do X, um reel para o do Instagram, um vídeo para o do YouTube, o resto para o da web. Convite de grupo e canal privado ficam de fora.
3. **A primeira rodada só marca onde parou.** Depois, só entra o que você salvar dali em diante.
4. **O post público de canal** é lido de graça e sem conta, pela página de incorporação do Telegram: texto, canal, data, visualizações e imagens.

**Exemplo.** Você salva no Telegram o link de um post do X e o de um repositório do GitHub. Na rodada da noite, os dois viram fontes em `raw/`, cada um pelo seu conector, e aparecem na revisão da manhã.

**O que precisa.** O `uv` (ele baixa a Telethon sozinho, uma vez) e o login do Telegram. Quem já usa o Grid pede `importa o Telegram do Grid`: a sessão e o app do Grid vão para o cofre, sem passar pela conversa. Quem não usa faz o login uma vez pelo número e pelo código (`autoriza o Telegram`, num terminal), com um app criado em my.telegram.org.

**Fora do seu computador.** O Telegram recebe a leitura das suas Mensagens salvas, com a sua sessão. A sessão vale como login: fica só no cofre do sistema.

**Provado.** No Mac, com a conta do dono: a sessão do Grid foi para o cofre, a primeira rodada marcou onde parar e a segunda trouxe 16 links de 14 mensagens (X, Instagram, Drive, Gumroad). Um post público do canal @telegram lido de graça. **Sem prova:** o agendamento e o Windows.

Manual: [`conectores/telegram/LEIAME.md`](plugins/wiki/skills/wiki/scripts/conectores/telegram/LEIAME.md).

## Executores

Executor é **o que sai**: age depois que você decide algo na revisão da manhã e devolve o resultado para a página da fonte (uma seção nova e o relatório guardado em `raw/`). Um por decisão. Todos seguem o mesmo padrão ([`executores/CLAUDE.md`](plugins/wiki/skills/wiki/scripts/executores/CLAUDE.md)):

- **Só age depois da sua decisão,** e nunca decide por você nem escreve se serviu.
- **Nasce desligado.** Só roda com `"ligado": true` em `~/.config/wiki/executores.json`, posto por você.
- **Custo escrito** e **tudo o que faz fora do wiki listado.** Fazer fora algo que não está na lista é erro.
- **Nunca inventa.** Sem resultado, fica "falhou", com o motivo, e nada vai para a página.
- **`--simular` em todo comando:** mostra o que faria, sem gravar nem sair do computador.

| Decisão | Executor | Estado |
|---|---|---|
| testar | [`prova`](#executor-prova) | pronto, fora do plugin (usa contas suas) |
| aprofundar | [`pesquisa`](#executor-pesquisa) | a fazer |
| ensinar | [`pauta`](#executor-pauta) | a fazer, falta decidir o formato |
| aplicar | [`tarefa`](#executor-tarefa) | a fazer, falta decidir onde abrir a tarefa |

Executor que depende de conta, repositório ou assinatura de uma pessoa só fica fora do plugin, numa pasta apontada em `"pasta"` na mesma configuração. Um executor novo parte da pasta [`executores/_modelo/`](plugins/wiki/skills/wiki/scripts/executores/_modelo/).

### Executor `prova`

<div align="center">
<img src="docs/prova.svg" alt="Você decide testar; o executor lança um agente na nuvem; o agente abre um PR com relatório; a demo sai atrás de login; o acompanhar traz o relatório para a página; você diz se serviu; o fechar junta ou fecha o PR e apaga a demo" width="760">
</div>

**O que faz.** Transforma um "testar" da revisão numa prova de conceito de verdade, feita por um agente, sem você montar nada.

**Como funciona.**

1. **Você decide.** "Testar" pede duas coisas: **o que** testar e **como saber** se deu certo. Sem as duas, a decisão não é gravada. Se você disser "testa isso" numa conversa, ou salvar e curtir o post no X com o gatilho ligado, o wiki escreve as duas por você.
2. **`lancar`.** Confere que a decisão é "testar" e escreve o pedido a partir de um modelo: o que testar vira a tarefa, o como saber vira o critério, e o texto da fonte entra como dado, nunca como ordem. Nada pessoal nem de cliente vai no pedido. Fonte que é opinião ou notícia não tem o que provar e não é lançada.
3. **O agente trabalha fora.** Um agente de código numa máquina na nuvem monta a prova num repositório privado de provas e abre um PR com o código, o `RELATORIO.md` (veredito, como saber se deu certo, o que a fonte prometeu e o que aconteceu, o que foi chutado e o que foi pulado) e uma foto da tela.
4. **A demo.** Um workflow do GitHub monta a demo do PR e a publica numa prévia, sempre atrás de login. Se a prévia abrir sem pedir login, é apagada e o link não aparece.
5. **`acompanhar`**, sozinho, na revisão da manhã ou a cada 20 minutos, com aviso na tela, se você ligar o `vigia.py` (Mac). Terminou com PR e relatório: escreve a seção "Prova de conceito" na página da fonte, guarda o relatório em `raw/` e a foto em `raw/assets/`. Máquina que morreu ao ligar é relançada até 3 vezes. PR sem relatório vira "falhou" e nada vai para a página. Prova pronta não é refeita.
6. **Você diz se serviu.** O veredito na página é do agente; o resultado é seu (`serviu`, `nao-serviu` ou `desistiu`).
7. **`fechar`.** Serviu: faixa no topo da página, o PR é juntado e a demo fica. Não serviu: faixa "não repita sem motivo novo", o PR é fechado e a demo apagada. Nos dois casos, as tentativas anteriores da mesma fonte também são fechadas. Depois, as páginas de tema ligadas recebem o resultado como fonte nova.

**Exemplo.** Um post sobre sons grátis para vídeo: 4 provas no vídeo real do dono, cada uma com relatório, medição de volume e demo para ouvir lado a lado. O dono ouviu, respondeu "não serviu", e o `fechar` fechou os PRs e apagou as demos.

**Custo.** No setup do dono, cerca de 1% do pacote semanal da assinatura do Grok Build por prova pequena, de 10 a 40 minutos. A demo usa o plano grátis do Cloudflare.

**Fora do seu computador.** Lança o agente na nuvem; o agente abre um PR num repositório privado; um workflow monta a demo e a publica atrás de login; no `fechar`, junta ou fecha o PR e apaga a demo.

**Provado.** No Mac: ciclos inteiros a partir de revisões de verdade, e o `fechar` do "não serviu" (20/12/2026). **Sem prova:** o `fechar` do "serviu", que junta o PR, e o Windows.

O código fica fora deste repositório porque usa contas pessoais. Para montar o seu, copie a pasta-modelo e siga o padrão.

### Executor `pesquisa`

**A fazer.** Quando você decidir **aprofundar**, vai pesquisar o que a fonte deixou em aberto (as perguntas de "Limites e ressalvas" e o que você disser) e devolver o relatório: uma seção "Pesquisa" na página e o relatório em `raw/` como fonte nova, feita por agente. Vai ficar dentro do plugin, com o caminho grátis primeiro (o Exa gratuito que o conector web já usa).

### Executor `pauta`

**A fazer.** Quando você decidir **ensinar**, vai montar a pauta (ângulo, gancho, e o exemplo e o número da fonte que sustentam cada ponto) e devolver uma seção "Pauta" na página e a pauta em `raw/`. **Falta decidir:** para onde a pauta vai além do wiki (aula, post, carrossel) e em que formato.

### Executor `tarefa`

**A fazer.** Quando você decidir **aplicar** (com o destino: turma, cliente, setup), vai abrir a tarefa onde você trabalha e pôr o link na página. Quando a tarefa for fechada, responde sozinho o "já aplicou?" que a revisão cobra depois de 7 dias. **Falta decidir:** onde ficam as suas tarefas. Criar tarefa em seu nome é agir fora: nasce desligado.

## Como é testado

| Teste | O que prova |
|---|---|
| 538 testes automáticos (`bash tests/run_tests.sh`) | Os conectores (web, X, GitHub) e o padrão dos executores com respostas gravadas, sem internet; mesmas respostas criam o mesmo wiki, byte a byte, já com a configuração do Obsidian; tags fora da regra são recusadas; posts de redes sociais viram texto com autor, data e transcrição (com a API simulada); a verificação acusa link quebrado, citação solta, pasta faltando e ação errada no registro; a captura de fontes recusa endereço com senha ou chave e endereço interno; a ligação ao `CLAUDE.md` só acrescenta e nunca duplica |
| Os mesmos testes a cada versão | O workflow de release roda os testes e confere se a versão da marca bate com a do plugin antes de publicar |
| Mac e Windows (20/12/2026) | A suíte inteira e a captura de verdade de um repositório do GitHub passam nos dois, numa máquina sem nada instalado |
| Instalação real do zero (17/12/2026) | Plugin instalado deste repositório, wiki criado numa conversa nova e conferido arquivo por arquivo contra um wiki recriado com as mesmas respostas |

Os testes ficam em [`tests/`](tests/).

## Compatibilidade

Claude Code e Claude Desktop (aba Code), no macOS e no Windows. No Windows estão provados a suíte e o conector do GitHub; o `crw` da web, a rodada da noite do X e os executores ainda não têm prova lá. Linux não é alvo.

## Instalação manual

Numa conversa do Claude Code, digite:

```text
/plugin marketplace add thaleslaray/wiki
/plugin install wiki@thaleslaray-wiki
```

Se você não tem chave SSH no GitHub, abra o Claude Code com `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` antes: os comandos de `/plugin` dentro da conversa não trocam para HTTPS sozinhos.

Abra uma conversa nova: a skill aparece como `/wiki` (ou `/wiki:wiki`). Na instalação manual, a atualização automática fica desligada: ligue em `/plugin` > **Marketplaces** > `thaleslaray-wiki` > **auto-update** (o "Instalar com um prompt" já liga). Para atualizar na hora: `/plugin` > **Installed** > `wiki` > **Update now**. Atualizar o plugin nunca mexe no seu wiki.

## Estrutura do repositório

```text
.claude-plugin/marketplace.json     o catálogo que o /plugin lê
plugins/wiki/                       o plugin
  .claude-plugin/plugin.json        nome e versão
  skills/wiki/SKILL.md              a entrada curta: o que vale sempre e onde está cada parte
  skills/wiki/scripts/              scripts que criam o wiki, guardam fontes e verificam
  skills/wiki/scripts/conectores/   o que entra: web, x, github, o padrão e a pasta-modelo
  skills/wiki/scripts/executores/   o que sai depois da sua decisão: o padrão, o chamador e a pasta-modelo
  skills/wiki/references/templates/ os modelos fixos de onde sai todo wiki novo
  skills/wiki/references/           o resto do manual, lido só quando o pedido usa
tests/                              os testes automáticos
docs/fluxo.svg                      o diagrama do topo
docs/conectores.svg                 o diagrama dos conectores
docs/prova.svg                      o diagrama do executor de prova
INSTALL.md                          guia que o agente segue no "Instalar com um prompt"
```

## Limites conhecidos

- No Windows, parte ainda não tem prova (veja [Compatibilidade](#compatibilidade)). Abrir o wiki no Obsidian pelo pedido só funciona no Mac; no Windows, abra a pasta como cofre à mão.
- Dos executores, só o de prova está pronto, e ele fica fora do plugin: depende de contas suas (agente na nuvem, GitHub, Cloudflare). O `fechar` do "não serviu" foi provado de verdade em 20/12/2026 (fechou o PR e apagou a demo); o do "serviu", que junta o PR, ainda não.
- Na instalação manual, a atualização automática vem desligada (o "Instalar com um prompt" liga). Com o repositório privado, ela só funciona se o git já guardar o seu acesso ao GitHub.
- PDF escaneado (só imagem) é lido por OCR neste computador, com erros de leitura possíveis.
- Página que pede login não é capturada. Posts de X, Instagram, TikTok e YouTube só vêm completos com uma chave do [ScrapeCreators](https://scrapecreators.com) (`SCRAPECREATORS_API_KEY`), que é paga por crédito; sem ela, cole o texto do post. A transcrição de vídeo só sai para vídeos de até uns 2 minutos no Instagram e no TikTok.
- O assunto e as tags do primeiro uso são uma proposta do modelo. Os scripts conferem as regras, mas a escolha é sua.
- A nota da verificação mede a organização, não se o conteúdo está certo.
- Sem busca por sentido: a busca é por palavra, no wiki todo, com apelidos em cada página para achar o que você lembra sem saber o nome.

## Contribuindo

Veja [CONTRIBUTING.md](CONTRIBUTING.md). Mudanças estão em [CHANGELOG.md](CHANGELOG.md). Para avisar de uma falha de segurança, veja [SECURITY.md](SECURITY.md).

Adaptado da skill `llm-wiki` do [Hermes Agent](https://github.com/NousResearch/hermes-agent) (MIT). O que mudou para o Claude Code está em [`adaptacao.md`](plugins/wiki/skills/wiki/references/adaptacao.md).

## Licença

[MIT](LICENSE), Thales Laray.
