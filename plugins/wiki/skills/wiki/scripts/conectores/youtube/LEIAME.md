# Conector youtube

Lê um vídeo do YouTube e traz os vídeos que o dono **curte**.

## Ler um vídeo (`ler.py`, `leitores.py`)

| Etapa | Caminho, em ordem | Deu certo quando | Custo |
|---|---|---|---|
| texto | yt-dlp → scrapecreators | veio o vídeo (título, canal, data, duração, descrição, capítulos, números) | grátis / 1 crédito |
| fala | legenda-do-youtube → yt-dlp+whisper → scrapecreators | veio fala de verdade (pelo menos 20 palavras por minuto de vídeo) | grátis / grátis / 1 crédito |

- **legenda-do-youtube:** a legenda escrita pelo autor no idioma do vídeo; sem ela, a automática original desse
  idioma (`<língua>-orig`). Nunca uma tradução automática. Vem em `json3` (eventos sem repetição; o `.vtt` da
  legenda automática repete cada fala 2 ou 3 vezes).
- **yt-dlp+whisper:** a função comum aos conectores (`conectores/comum.py`): baixa o vídeo e transcreve neste
  computador, até 2 horas (`regras.whisper_duracao_maxima_segundos`).
- O texto da fonte diz de onde veio a fala (legenda do YouTube, whisper ou ScrapeCreators).
- A captura chama `leitores.via_scrapecreators` para link de YouTube que não passa pelo conector.

Medido em 20/12/2026: vídeo de 14 min, 9 capítulos, 2.835 palavras de fala, em 4 s.

## Os curtidos (`entrada.py`, `rotina.py`)

A YouTube Data API v3 lê a lista "Vídeos curtidos" (`playlistItems.list?playlistId=LL`), do mais recente ao mais
antigo, com a data de cada curtida. Cada página de 50 gasta 1 das 10.000 unidades diárias da cota grátis. O
"Assistir mais tarde" a API não lê desde 15/09/2016 (volta vazio, de propósito).

- Até 4 páginas por rodada e 100 vídeos novos; para no primeiro já visto. A primeira rodada só marca.
- O que ele lembra: `<wiki>/.wiki/youtube-entrada.json` (últimos 3.000 vistos); a rodada: `youtube-rotina.json`.
- Recusa da API vira aviso na revisão: autorizar de novo, cota do dia acabou, ou a API desligada no projeto.

### Autorizar

O mesmo app do Google do Gmail (`GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET` no cofre), com a permissão
`youtube.readonly`, e o endereço de volta dele (`http://localhost:8089/callback`). No projeto do Google, a
**YouTube Data API v3** precisa estar ativada (APIs e serviços > Biblioteca).

`python3 conectores/youtube/entrada.py autorizar` (em segundo plano): abre o navegador, o dono permite, e o token
vai para o cofre (`YOUTUBE_OAUTH_TOKEN`). Nunca passa pela conversa.

Comandos: `entrada.py curtidos [--lista ARQ]`, `entrada.py estado`, `rotina.py rodar`, `rotina.py avisos --texto`,
`rotina.py agendar [--hora 1 --minuto 45]`, `rotina.py desagendar`.

## As telas (`telas.py`, `apple.swift`)

**Só num Mac com Apple Intelligence** (macOS 27.2 ou mais novo). No Windows e em Mac sem os modelos da Apple, o vídeo
fica só com a legenda e nada é baixado (`rotina` registra `so_legenda`). Na rodada da noite, até `telas_por_rodada` (5)
vídeos novos:

1. `yt-dlp -f "bv*/b"`: o vídeo na maior resolução, só a imagem, numa pasta temporária (3 tentativas: o YouTube às vezes devolve 403 e aceita logo depois).
2. `ffmpeg`: um quadro a cada mudança de tela (`gt(scene,0.3)`), reduzido a 960 px.
3. **Vision da Apple** (`apple.swift ocr`) lê o texto de cada quadro, só para triagem: com menos de 2 telas de texto, é "pessoa falando" e o vídeo fica só com a legenda.
4. Se é tutorial, **a fala escolhe onde olhar**: nas frases da legenda que apontam para a tela ("clica", "digita", "aqui", "olha", "click", "type", "here", "this"...), um quadro 1,5 s depois, até 40, com 8 s entre eles. Ideia do `curso2skill`/`claude-real-video` (âncoras na legenda) e dos artigos VSI e Chapter-Llama.
5. Tira a transição (menos de 2 s da anterior; fica a mais nova) e a repetida (texto 85% igual a uma das 3 últimas).
6. **Modelo do Apple Intelligence** (`apple.swift descrever`, Foundation Models com imagem) escreve o que cada tela mostra; "pessoa falando" sai.
7. Fonte `raw/transcripts/youtube-<id>-telas.md`: por tela, a imagem (em `raw/assets/`), a descrição e a fala do trecho. O vídeo é apagado, sempre.

Custo: zero; tudo no Mac. O Claude não precisa olhar imagem; só confere uma tela quando o que ela diz vai virar afirmação.

À mão: `python3 telas.py URL --wiki CAMINHO`.

Provado no Mac (20/12/2026), vídeo de 12 min em 4K: 27 quadros de cena + 39 pela fala, 46 telas descritas, 1,7 MB, 11 min (cerca de 10 s por tela no modelo da Apple). O diagrama "AI Knowledge Map" saiu com os 10 itens certos. **O modelo local inventa às vezes:** numa tela de terminal escreveu títulos que não estão nela, e 2 telas saíram sem descrição. Por isso a regra no `SKILL.md`: a fala vence, e o que vira afirmação se confere na imagem. Pesquisa: `~/pesquisas/pesquisa-telas-de-video-tutorial-2026-12-20.md`.

## Riscos

- App do Google em modo "teste": o token vence em 7 dias. Com o app publicado, não vence (o do dono já foi publicado
  para o Gmail).
- Curtir também conta para o algoritmo e para o criador; tudo o que o dono curtir vira fonte (o que não interessa,
  ele descarta na revisão).

## O que foi provado e o que não foi

- 20/12/2026, Mac: um vídeo público lido de graça (texto, capítulos, fala pela legenda automática).
- Testes sem internet (`tests/test_conector_youtube.py`), com o `yt-dlp -J` e a legenda json3 reais gravados.
- **Sem prova:** a lista dos curtidos com a conta do dono, o agendamento e o Windows.
