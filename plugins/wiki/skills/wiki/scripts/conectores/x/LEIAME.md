# Conector do X

Lê posts do X para o wiki e lista os salvos e as curtidas do dono. É o molde dos próximos conectores:
`manifesto.json` (o que aceita, caminhos de cada etapa, o que cada um exige), `ler.py`, `entrada.py`,
`isca.py`, `testes/` (respostas gravadas e `casos.json`).

## Ler um post (`ler.py`, chamado pelo `fetch_source.py` para todo link `x.com/.../status/...`)

| Etapa | Caminho, em ordem | Deu certo quando | Custo |
|---|---|---|---|
| Texto | fxtwitter → (o `fetch_source` tenta o ScrapeCreators) | não vazio e o id bate | grátis / 1 crédito |
| Artigo longo | fxtwitter | mais de um bloco e mais texto que o resumo | grátis |
| Comentários | fxtwitter (até ~57 respostas) | lidas ≥ 90% do contador do post; senão "parcial: N de M" | grátis |
| Imagens | listar (a ingestão baixa e lê) | — | grátis |
| Vídeo | legenda automática do X → yt-dlp + whisper → ScrapeCreators | palavras ≥ 0,5 por segundo de vídeo | grátis / 1 crédito |

Cada etapa sai com um estado (ok, parcial, falhou, pulou), escrito na seção "Captura" da fonte e em
`<wiki>/.wiki/capturas.jsonl`, que alimenta o placar de acerto de cada caminho no `doctor`.
`LLM_WIKI_X_SEM_VIDEO=1` pula o vídeo numa rodada.

## Salvos e curtidas (`entrada.py`)

API oficial do X, app do próprio dono: US$ 0,001 por post. Uma vez: o dono copia o Client ID e o Claude roda
`wiki_segredos.py guardar X_CLIENT_ID --da-area-de-transferencia` (ou `importar` de um `.env`); depois
`entrada.py autorizar` e, se a volta do app não for 127.0.0.1:8765, `entrada.py concluir` com o endereço copiado. O endereço de volta do
app vai em `~/.config/wiki/conectores.json` (`"x": {"redirect_uri": ...}`); sem ele, `http://127.0.0.1:8765/callback`.
O token fica no cofre do wiki (`X_OAUTH_TOKEN`). Depois, a cada rodada:
`entrada.py salvos --lista /tmp/salvos.txt` e `fetch_source.py --lista /tmp/salvos.txt`. Cada lista lembra
onde parou em `<wiki>/.wiki/x-entrada.json`.

## Post isca (`isca.py`)

Reconhece o pedido ("comment X", "comenta X"...), responde com a palavra, lê a DM, abre o link e guarda o
material no `raw/` ligado ao post. Se a página pede e-mail, preenche com o do dono, lê o Gmail pela API, só
leitura (`GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_ADDRESS` no cofre; autorização com
`isca.py --autorizar-gmail`; token no cofre como `GMAIL_OAUTH_TOKEN`), confirma a inscrição e guarda o material.
Responder, ler DMs e cadastrar o e-mail agem em nome do dono: ligar em `~/.config/wiki/conectores.json`:

```json
{"x": {"isca": {"responder": true, "ler_dm": true, "cadastrar_email": true}}}
```

Travas, porque a resposta é pública e sai na conta do dono: a palavra só vale com sinal forte (entre aspas, em
MAIÚSCULAS, ou com promessa de envio no post); post com mais de `isca.idade_maxima_dias` (padrão 7) não recebe
resposta; no máximo `isca.respostas_por_rodada` (padrão 3) por rodada, e o resto fica para a seguinte.
Seguir o autor e curtir o post **não são feitos pela API**: o X tirou essas duas ações da API paga por uso em
20/04/2026 (changelog do X; sobraram só nos planos fechados). Quando o post exige uma delas, o conector responde
mesmo assim e anota em `pede_ao_dono` o que só o dono pode fazer ("seguir @autor", "curtir o post").

Custo da API: US$ 0,015 por resposta e US$ 0,010 por DM lida. Cada ação fica em `<wiki>/.wiki/x-isca.json`.

## Caixa de e-mail do agente

No cadastro do post isca, o conector usa um endereço só para aquele post (`isca-<id>@<domínio>`), numa caixa na
Cloudflare (`caixa.py` e `caixa-cloudflare/`), em vez do e-mail do dono. A técnica completa, para reaproveitar:
`docs/tecnicas/caixa-de-email-do-agente.md`.

## Chaves

Todas no cofre do wiki (`wiki_segredos.py`): Chaves do macOS ou Gerenciador de Credenciais do Windows (reserva:
arquivo só do dono). Nunca pelo chat: o dono copia, o script lê a área de transferência e a limpa.

## Riscos

- O fxtwitter não tem garantia (caiu por horas em jul/2025). Se falhar, o texto vai pelo ScrapeCreators.
- O yt-dlp muda quase todo mês: fixar a versão.
- Nunca usar a sessão da conta principal em raspador (twikit, instaloader): suspensão.

## Conferir

`doctor.py --conector x` mostra o que está pronto, o que falta e o placar de cada caminho;
`doctor.py --conector x --ao-vivo` lê os links de `testes/casos.json` de verdade.
