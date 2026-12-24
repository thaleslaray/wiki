# Conector do X

Lê posts do X para o wiki e lista os salvos e as curtidas do dono. É o exemplo completo do padrão dos
conectores, que está escrito em `../CLAUDE.md`; um conector novo parte da pasta `../_modelo/`.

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

Reconhece o pedido ("comment X", "comenta X"...), espera a DM do autor, abre o link e guarda o
material no `raw/` ligado ao post. Se a página pede e-mail, preenche com o do dono, lê o Gmail pela API, só
leitura (`GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_ADDRESS` no cofre; autorização com
`isca.py --autorizar-gmail`; token no cofre como `GMAIL_OAUTH_TOKEN`), confirma a inscrição e guarda o material.
Ler DMs e cadastrar o e-mail agem em nome do dono: ligar em `~/.config/wiki/conectores.json`:

```json
{"x": {"isca": {"ler_dm": true, "cadastrar_email": true}}}
```

**O conector não comenta, não segue e não curte: isso é do dono, à mão.** A API paga por uso do X recusa
(testado em 19/12/2026 e confirmado na documentação): resposta só vale em post cujo autor mencionou ou citou a
conta ("You can only reply to or quote posts where you are mentioned or are the author", regra contra spam de
IA); seguir, curtir e citar saíram em 20/04/2026. Só o plano Enterprise escapa. Por isso o caminho é: o dono
comenta a palavra e salva o post; o conector reconhece o post, anota em `pede_ao_dono` o que falta ("comentar
\"GUIDE\"", "seguir @autor", "curtir o post") e passa a esperar a DM daquele autor.
Travas: a palavra só vale com sinal forte (entre aspas, em MAIÚSCULAS, ou com promessa de envio); post com mais de
`isca.idade_maxima_dias` (padrão 7) é ignorado, e a espera pela DM acaba nesse mesmo prazo.

**As DMs são lidas pelo chat novo do X (`chat.py`).** As conversas saíram de `/2/dm_events` e são cifradas de
ponta a ponta: a API (`/2/chat/conversations/{id}/events`) entrega os eventos cifrados e a biblioteca oficial
Chat XDK decifra com as chaves do dono. Preparo, uma vez:

1. `python3 -m venv ~/.config/wiki/venv-xchat && ~/.config/wiki/venv-xchat/bin/pip install chatxdk` (outro
   lugar: `"x": {"chat": {"python": "..."}}` na configuração). O resto do plugin segue só com a biblioteca padrão.
2. O dono copia o PIN do chat (cria ou troca em x.com/i/chat/settings → "Alterar senha") e o Claude roda
   `chat.py destravar`: uma tentativa só, as chaves vão para o cofre (`X_CHAT_CHAVES`) e a área de
   transferência é limpa. O PIN não é guardado. **20 PINs errados apagam as chaves no X: nunca repetir sozinho.**

`chat.py pronto` diz o que falta; `chat.py mensagens @autor` mostra uma conversa. A rodada lê só a conversa com o
autor de cada post que espera DM, e só vale mensagem do autor, com link, posterior ao post. Sem o chat
destravado, a rodada anota "não leu a DM" e segue. Testado em 19/12/2026 com uma DM real de post isca.
O Grok Bot não contorna isso: o plugin do X dele pede o mesmo PIN.

**Página que pede e-mail para mostrar o resto** ("Subscribe to keep reading", "deixe seu e-mail"): o leitor
baixa só o começo. O conector reconhece (formulário de e-mail mais o aviso; caixa de boletim no rodapé não
conta), anota `so_a_previa` na ação e faz o cadastro com o endereço do post. Depois do cadastro aceito, ele
procura o texto inteiro no próprio HTML: o beehiiv manda o artigo completo em JSON e só o esconde na tela.
Achou: guarda como `<nome>-inteiro.md`, com os links e botões do artigo. Não achou e nenhum e-mail chegou: o
estado fica `so_a_previa` (a prévia é o material, e o dono vê que falta o resto), nunca `material_guardado`.
Link encurtado (t.co, bit.ly) é resolvido antes. Segunda tentativa do mesmo post usa o mesmo endereço.
Testado em 19/12/2026 com uma DM real (boletim Big Players, beehiiv): 17 mil caracteres guardados, contra
2 mil da prévia; o beehiiv aceitou o cadastro e não mandou e-mail nenhum.

Cada ação fica em `<wiki>/.wiki/x-isca.json`.

## Caixa de e-mail do agente

No cadastro do post isca, o conector usa um endereço só para aquele post (`isca-<id>@<domínio>`), numa caixa na
Cloudflare (`caixa.py` e `caixa-cloudflare/`), em vez do e-mail do dono. A técnica completa, para reaproveitar:
`docs/tecnicas/caixa-de-email-do-agente.md`.

**A regra nova demora a valer.** Depois de criar o endereço, o conector espera 60 s (`x.caixa.espera_da_regra`)
antes de enviar o formulário. Medido em 19/12/2026 com e-mails de controle: enviado 10 s depois da criação, o
e-mail caiu na regra geral do domínio (encaminhado ao Gmail do dono) e não na caixa; enviado 60 s depois, chegou
na caixa na hora.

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

## Rodada da noite

`rotina.py rodar` faz, de uma vez: lista os salvos e as curtidas novos (`entrada.py`), guarda cada post em `raw/`
pelo caminho normal de captura (4 por vez) e roda o post isca. Não cria página: isso é da skill, quando o dono
abre o wiki. Nunca levanta erro: o que falhou fica anotado em `<wiki>/.wiki/x-rotina.json`.

- **Limite por noite:** 30 posts por tipo (`x.rotina.maximo`); `x.rotina.tipos` escolhe entre `salvos` e
  `curtidas`. A primeira rodada não traz o histórico inteiro.
- **Post que falhou** entra de novo nas noites seguintes, até 3 tentativas; depois a revisão avisa que desistiu.
- **Agendar no Mac:** `rotina.py agendar --wiki <wiki> --hora 5` cria o LaunchAgent `com.wiki.rotina-x`
  (todo dia às 5h; com o Mac dormindo, roda ao acordar). `rotina.py agendada` mostra; `desagendar` tira. A saída
  de cada rodada fica em `~/.config/wiki/rotina-x.log`. No Windows ainda não há agendamento automático.
- **Avisos na revisão da manhã** (`rotina.py avisos`, mostrados pelo `wiki_revisao.py` na seção "Do X"):
  - só o dono pode fazer: comentar a palavra do post isca (até ele dizer que fez: `rotina.py feito <id>`),
    autorizar o X de novo, destravar o chat;
  - para saber, por 3 dias: material que chegou, página de que só veio o começo, DM sem material, autor que
    não mandou a DM, falha da rodada, rodada parada há mais de 36 horas;
  - quantos posts guardados ainda esperam virar página.

Testado em 19/12/2026 num wiki de teste, com a conta real: 6 posts novos, 4 guardados (2 já estavam), 24 s.

## Salvar + curtir = testar

Nasce desligado. `gatilho.py ligar` marca como antigo o que já está nas duas listas e liga `x.testar.salvar_e_curtir`
em `~/.config/wiki/conectores.json`; `desligar` volta ao normal. Ligado, a rodada da noite cruza a página de 100 posts
que já lê de cada lista (nenhuma leitura a mais) e, para cada par novo, chama o `wiki_testar.py`: página, o que testar,
como saber, lançamento. Salvar num dia e curtir no outro também vale. Tirar a curtida antes da rodada cancela.

- **Não há limite por semana.** Cada post dispara uma vez só; o registro fica em `<wiki>/.wiki/x-testar.json`.
- **Post isca** não dispara: a revisão pergunta, e "testa o 123" lança (`gatilho.py testar 123`).
- **Sem nada para rodar** (opinião, notícia): não lança e a revisão diz por quê.
- **Falhou:** tenta de novo em até 3 noites.
- **Se uma das listas não veio**, não cruza naquela noite. Estado estragado também não dispara.
- **Custo de leitura:** US$ 0,001 por post devolvido, e a API devolve 100 por lista, novos ou não: até US$ 0,20 por
  noite. Já era assim antes do gatilho; o custo mostrado contava só os posts novos, e isso foi corrigido.

Provado em 23/12/2026 numa cópia do wiki, com as listas reais e sem lançar de verdade. O ciclo real, do gesto no X
ao resultado na página, ainda não foi feito.

## Vídeo: por que demorava e o que mudou

Na primeira rodada agendada (19/12/2026), 55 posts levaram 15 minutos e meio, quase tudo em vídeo. Duas causas:

- **O `whisper` comum só usa o processador.** Um vídeo de 14 s com música levou 50 s; quatro ao mesmo tempo,
  99 s. Com o whisper.cpp (`whisper-cli`) e um modelo dele em `~/.cache/whisper-cpp/` (ou em
  `x.whisper_cpp_modelo`), o conector usa esse: o mesmo vídeo em 2 s e um de 8 minutos em 29 s, num M4 Pro. Sem
  o whisper.cpp, continua no `whisper` comum.
- **Várias transcrições juntas disputavam o processador.** Agora vai uma por vez; baixar continua 4 por vez.

E o X recusava o yt-dlp com 403: o vídeo agora é baixado pelo endereço direto do arquivo, e o yt-dlp virou reserva.
Vídeo sem trilha de som conta como ouvido e sem fala. Em vídeo só com música o modelo às vezes inventa uma frase;
a regra de palavras por segundo já classifica isso como "quase sem fala".

