# Conector instagram

Lê um post ou reel do Instagram e traz os posts que o dono **salva**. Pesquisa que embasou:
`~/pesquisas/pesquisa-instagram-salvos-2026-12-20.md` (API oficial, exportação, 40 projetos do GitHub, código
de 3 deles lido).

## Ler um post (`ler.py`)

| Etapa | Caminho, em ordem | Deu certo quando | Custo |
|---|---|---|---|
| texto | yt-dlp → scrapecreators | veio a página do post (legenda, autor, data, números) | grátis / 1 crédito |
| fala (só vídeo) | yt-dlp+whisper → scrapecreators | veio a transcrição | grátis / 1 crédito |
| imagens (carrossel e foto) | incorporacao → scrapecreators | vieram os endereços dos slides; com o Vision (Mac) ou o tesseract (Windows), o texto de cada um | grátis / 1 crédito |

- **yt-dlp:** lê a página pública do post sem login (`yt-dlp -J`). Em carrossel sem vídeo ele termina com erro
  ("no video"), mas a legenda vem na resposta e é aproveitada.
- **yt-dlp+whisper:** a função comum aos conectores (`conectores/comum.py`, que nasceu no X): baixa o vídeo sem login e
  transcreve neste computador (whisper-cli quando há; senão o whisper comum).
- **incorporacao:** a página pública que os sites usam para mostrar um post (`/p/<código>/embed/captioned/`) traz,
  sem login, o endereço de cada slide (do slide em vídeo, a capa, marcada como "capa do vídeo"). O texto de cada imagem é lido neste computador: no Mac pelo Vision da Apple (`conectores/apple.swift`;
  no benchmark de 20/12/2026, 83% dos trechos certos contra 19% do tesseract), no Windows pelo `tesseract` (`por+eng`). Sem nenhum dos dois, as imagens ficam listadas e a etapa sai "parcial". Imagem sem texto não
  ganha trecho. Os endereços do Instagram expiram em uns dias: o texto lido é o que fica.
- **Carrossel que mistura foto e vídeo:** traz todos os slides e a fala só dos vídeos que têm som; animação muda não
  conta como falha. Do vídeo só a capa é lida: texto que aparece depois, no meio da animação, não entra.
- O ScrapeCreators só entra quando o caminho grátis falha. Os leitores moram em `leitores.py`, nesta pasta; a
  captura chama `leitores.via_scrapecreators` para link de Instagram que não passa pelo conector.

Medido em 20/12/2026: reel de 2.700 caracteres de fala em uns 50 s; carrossel de 6 slides com o texto dos 6 lido em
uns 20 s (o tesseract leva 3,6 s), de graça. O tesseract troca uma letra ou outra ("vocé", "Al" por "AI").

## Os salvos (`entrada.py`, `rotina.py`)

Não existe API oficial para os salvos. O conector faz o mesmo pedido que a página "Salvos" faz
(`/api/v1/feed/saved/posts/`, ou `/api/v1/feed/collection/<id>/posts/` para uma coleção), **de dentro da aba
do Instagram no Chrome do dono**, pelo `opencli browser eval`. Ideias e números do instagram-mcp (YoppaV).

| Regra | Valor (em `regras` no manifesto) |
|---|---|
| páginas por rodada | até 3 (21 posts cada) |
| pausa entre páginas | 3 a 6,5 s, ao acaso |
| posts novos por rodada | até 60 |
| para quando | acha o primeiro post já visto |
| primeira rodada | não traz nada: marca o que já está salvo como visto |
| aviso do Instagram (429, "espere", login, confirmar) | para; pausa de 12 h, dobrando a cada aviso seguido até 72 h |

O que ele lembra fica em `<wiki>/.wiki/instagram-entrada.json` (os últimos 2.000 códigos vistos, a pausa, a
última rodada); a rodada guarda o resumo em `<wiki>/.wiki/instagram-rotina.json`.

Comandos:

- `entrada.py salvos [--lista ARQ]`: lista os novos (e marca como vistos).
- `entrada.py colecao <link da coleção>`: passa a ler só essa coleção; `colecao --todos` volta para todos.
- `entrada.py estado`: o que ele lembra.
- `rotina.py rodar`: lista os novos e guarda cada post em `raw/` pela captura normal.
- `rotina.py avisos --texto`: a seção "Do Instagram" da revisão da manhã.
- `rotina.py agendar [--hora 1 --minuto 30]`: todo dia neste Mac (precisa do Chrome aberto e logado na hora).

### Pré-requisitos

| O quê | Para quê | Como |
|---|---|---|
| Node 20 ou mais novo | roda o opencli | `node --version` |
| `opencli` | é quem fala com o Chrome | `npm install -g @jackwener/opencli` |
| extensão **OpenCLI** no Chrome | abre a aba do Instagram logada | [Chrome Web Store](https://chromewebstore.google.com/detail/opencli/ildkmabpimmkaediidaifkhjpohdnifk), ligada em `chrome://extensions` |
| Chrome **aberto** e **logado no Instagram** na hora da rodada | a leitura usa a sua sessão | pode ficar minimizado |

`opencli doctor` diz se está tudo de pé (`daemonRunning` e `extensionConnected`). A rodada confere isso antes de
abrir o Instagram: faltando algo, não abre nada, não pausa (não é aviso do Instagram) e a revisão da manhã diz o que fazer.
Para o post, o reel e o carrossel: `yt-dlp`, `whisper` (ou `whisper-cli`) e `tesseract` (`brew install yt-dlp`; no Windows, também o `tesseract`).

### Ligar

Nasce desligado. O dono liga em `~/.config/wiki/conectores.json`:

```json
{"instagram": {"salvos": {"ler_pelo_chrome": true}}}
```

## Os salvos antigos (`exportacao.py`)

Central de Contas > Suas informações e permissões > Exportar suas informações > Instagram > Personalizar: só
**Salvos**, formato **JSON**. Chega um ZIP (de minutos a dias). Depois:

`exportacao.py importar <ZIP ou pasta ou saved_posts.json> --lista /tmp/salvos.txt --marcar`

e `fetch_source.py --lista /tmp/salvos.txt`. Lê os dois formatos conhecidos (antigo, `saved_saved_media`; novo,
`label_values`), em qualquer idioma, sem repetir post, do mais recente ao mais antigo, com a data em que foi salvo
(só a exportação tem essa data). `--marcar` faz a rodada da noite não trazer de novo.

## Riscos

- **Termos do Instagram:** leitura automática vai contra eles. O risco é a conta ser limitada por um tempo
  (já aconteceu com quem baixou os próprios salvos por outras ferramentas). Por isso: pouco pedido, só leitura,
  parada no primeiro aviso, nasce desligado.
- **O pedido interno pode mudar:** o endereço não é público. Quando mudar, a rodada para com o erro na revisão.
- **A lista de coleções** (`/api/v1/collections/list/`) já não responde (404 em 20/12/2026); por isso a coleção
  é escolhida pelo link dela.
- **Chrome fechado ou deslogado na hora da rodada:** ela não lê nada e a revisão avisa.

## O que foi provado e o que não foi

- 20/12/2026, Mac: um reel lido e transcrito de graça (yt-dlp e whisper) e dois carrosséis lidos de graça.
- 20/12/2026, Mac: uma página dos salvos lida pelo Chrome de verdade, pelo `opencli browser eval` (21 posts,
  com código, autor e tipo); a lista de coleções respondeu 404.
- `doctor.py --conector instagram --ao-vivo` passa no carrossel real (20/12/2026). Respostas reais gravadas em
  `testes/`: o `yt-dlp -J` e a página de incorporação desse carrossel.
- Testes sem internet (`tests/test_conector_instagram.py`): post, sem chave, desligado, primeira rodada,
  só os novos, teto de páginas e pausas, aviso e pausa dobrando, login, coleção, exportação nos dois formatos e
  em ZIP, rodada e avisos.
- **Sem prova:** a rodada inteira com a conta real e o agendamento; a exportação com um arquivo de verdade;
  ler uma coleção específica; o Windows (o agendamento é só do Mac).
