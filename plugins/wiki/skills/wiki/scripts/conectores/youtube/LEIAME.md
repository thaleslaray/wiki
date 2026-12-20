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

## As telas (`telas.py`)

Para tutorial, onde o que importa está na tela. Na rodada da noite, até `telas_por_rodada` (5) vídeos novos:

1. `yt-dlp -f "bv*/b"`: o vídeo na maior resolução, só a imagem, numa pasta temporária.
2. `ffmpeg` com `select='eq(n,0)+gt(scene,0.3)'`: um quadro a cada mudança de tela, reduzido a 960 px.
3. Telas a menos de 2 s da anterior são transição: fica a mais nova. `tesseract -l por+eng` lê cada uma só para **triagem**: tela com texto 85% igual ao da anterior sai, e com menos de 2 telas de texto o vídeo é "pessoa falando" (sem grade).
4. **Se é tutorial, a fala escolhe onde olhar:** nas frases da legenda que apontam para a tela ("clica", "digita", "aqui", "olha", "click", "type", "here", "this"...), um quadro 1,5 s depois, no máximo 40 por vídeo e com 8 s entre eles. Junta-se aos de mudança de cena e passa pela mesma limpeza (repetida comparada com as 3 últimas telas). Ideia tirada do `curso2skill`/`claude-real-video` (âncoras na legenda), sem o quadro fixo por segundo dele.
5. Grades de 3×3 telas (`ffmpeg tile`), para o Claude ler poucas imagens.
6. Fonte `raw/transcripts/youtube-<id>-telas.md`: as grades e, por tela, a posição na grade, a fala do trecho (legenda json3) e o OCR marcado como triagem. **Quem lê o que a tela mostra é o Claude, nas grades, ao escrever a página** (regras no `SKILL.md`: a fala vence, só o que dá para apontar). Modelo: o `curso2skill` (OCR só triagem, visão ancorada na fala).
7. O vídeo é apagado, sempre. O download tenta 3 vezes (o YouTube às vezes devolve 403 e aceita logo depois). Vídeo acima de `telas_duracao_maxima_segundos` (2 h) não é baixado.

Custo: grátis; o download em 4K pesa cerca de 15 MB por minuto (só durante a rodada). Sem `ffmpeg` ou `tesseract`, a rodada segue sem telas e diz o que falta.

À mão: `python3 telas.py URL --wiki CAMINHO`.

Provado no Mac (20/12/2026): vídeo de 12 min em 4K, 27 quadros de cena + 39 pela fala, 53 telas, 6 grades, 3 MB, 2 min (o `claude-real-video` do curso2skill, no mesmo vídeo: 324 quadros, 36 grades, 9,5 min); os quadros pela fala pegaram o passo a passo do Zapier MCP (conectar, lista de ferramentas do Gmail, busca de apps) que a mudança de cena perdia; a grade 1 lida pelo Claude trouxe o diagrama inteiro (10 áreas do "AI Knowledge Map") que o OCR tinha embaralhado. **Sem prova no Windows.** O baixo nível (`-f` de 480p) deu 403 do YouTube; a maior resolução não.

## Riscos

- App do Google em modo "teste": o token vence em 7 dias. Com o app publicado, não vence (o do dono já foi publicado
  para o Gmail).
- Curtir também conta para o algoritmo e para o criador; tudo o que o dono curtir vira fonte (o que não interessa,
  ele descarta na revisão).

## O que foi provado e o que não foi

- 20/12/2026, Mac: um vídeo público lido de graça (texto, capítulos, fala pela legenda automática).
- Testes sem internet (`tests/test_conector_youtube.py`), com o `yt-dlp -J` e a legenda json3 reais gravados.
- **Sem prova:** a lista dos curtidos com a conta do dono, o agendamento e o Windows.
