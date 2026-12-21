# Conector `telegram`

Dois serviços: os links que o dono guarda nas **Mensagens salvas** (entrada, pela conta dele) e um **post público
de canal** (`t.me/canal/123`, sem conta).

## Ler um post público (`ler.py`)

| Etapa | Caminhos, na ordem | Vale quando | Custo |
|---|---|---|---|
| texto | incorporacao | a página traz `data-post` deste canal/post e o texto não está vazio | grátis |

- `https://t.me/<canal>/<n>?embed=1&mode=tme`: a página que o Telegram usa para mostrar o post em outros sites.
  Traz o texto (com os links), o nome do canal, a data, as visualizações e as imagens.
- Post só de mídia, apagado ou de canal privado falha com o motivo. Canal privado (`t.me/c/...`) nem é aceito.

## As Mensagens salvas (`entrada.py`, `rotina.py`, `telethon_ponte.py`)

Não há API oficial de bot para as Mensagens salvas: um bot não vê a conversa de ninguém consigo mesmo. O jeito é
o mesmo do Grid: a **Telethon**, biblioteca que entra no Telegram como o app do dono (API oficial de clientes,
MTProto). Ela não é da biblioteca padrão do Python, por isso roda à parte, pelo `uv run --with telethon
telethon_ponte.py`. O `uv` baixa a Telethon uma vez, num lugar só dele; o resto do conector é biblioteca padrão.

- `entrada.py salvos` lê a conversa "me" a partir do maior id já visto (`<wiki>/.wiki/telegram-entrada.json`).
  Junta os links do texto, dos links embutidos e da prévia da página. Tira repetidos e o que não é fonte
  (convite de grupo, canal privado, figurinhas). A primeira rodada só marca onde está.
- `rotina.py rodar` manda cada link para a captura (`fetch_source.py`): cada um cai no conector dele. Os avisos
  entram na revisão da manhã ("## Do Telegram"). `rotina.py agendar` agenda todo dia (padrão 1h15).
- A ponte **só lê**: não envia, não apaga, não marca como lido.

### Credenciais (no cofre, nunca na conversa)

| Nome | O que é |
|---|---|
| `TELEGRAM_API_ID`, `TELEGRAM_API_HASH` | o app do dono em my.telegram.org |
| `TELEGRAM_SESSAO` | a sessão da Telethon em texto. **Vale como login**: quem tiver entra na conta |

- `entrada.py importar-do-grid`: pega o app e a sessão do Grid (`~/Projetos/notion`) e guarda no cofre.
  Nada é impresso.
- `entrada.py autorizar`: login novo pelo número e pelo código do Telegram, num terminal (a Telethon pergunta).
  A sessão vai direto para o cofre.

## Riscos

- A sessão no cofre dá acesso à conta. Se o Mac for perdido, encerre a sessão no Telegram (Configurações >
  Dispositivos).
- Ler devagar e só uma conversa, uma vez por noite, é uso de app comum. O Telegram pode pedir para esperar
  (FloodWait): a rodada para e tenta na noite seguinte.

## O que foi provado e o que não foi

- **Provado no Mac (20/12/2026), com a conta do dono:** a sessão do Grid foi para o cofre; a primeira rodada
  marcou onde parar; voltando 15 mensagens, a segunda trouxe 16 links de 14 mensagens (X, Instagram, Drive,
  Gumroad, claude.ai). Um post público do @telegram lido de graça, com texto, links, data e visualizações.
- **Sem prova:** o agendamento, o login novo (`autorizar`) e o Windows (o `uv` existe para Windows).
