# Chaves e autorizações

> Parte do manual da skill `wiki`. `$S` (pasta dos scripts) e `$W` (pasta do wiki) são os da entrada (`SKILL.md`):
> defina os dois em todo comando do Bash. Uma "operação N" citada aqui está no arquivo que a tabela da entrada indica.

### Chaves e senhas: nunca pelo chat

As chaves (ScrapeCreators, context.dev, app do X, Gmail) ficam no **cofre do wiki**: as Chaves do macOS ou o
Gerenciador de Credenciais do Windows (sem cofre, um arquivo só do dono). Os scripts leem sozinhos: variável de
ambiente → cofre → arquivo.
- **Nunca peça uma chave, senha ou token no chat** e nunca leia o cofre, o arquivo `segredos.env` ou um `.env`.
- **Quando faltar uma chave**, diga ao dono onde pegá-la e peça: "copie a chave (Cmd+C ou Ctrl+C) e me avise".
  Quando ele avisar, rode `python3 "$S/wiki_segredos.py" guardar NOME --da-area-de-transferencia`. O script lê a
  área de transferência, guarda no cofre e a limpa; devolve só o tamanho e os 4 últimos caracteres, para o dono
  conferir. Se ele colar a chave no chat mesmo assim, guarde-a do mesmo jeito (peça para copiar de novo) e
  recomende trocar a chave no serviço, porque ela ficou na conversa.
- Para trazer as chaves de um `.env` que o dono já tem: `python3 "$S/wiki_segredos.py" importar CAMINHO.env`
  (só as chaves que o plugin usa; não mostra valores).
- **Autorizar o X:** rode `python3 "$S/conectores/x/entrada.py" autorizar`. Se o app voltar para
  `http://127.0.0.1:8765/callback`, o script espera o dono autorizar e termina sozinho (rode em segundo plano).
  Se voltar para outro endereço, o navegador para numa página de erro: peça ao dono para copiar o endereço da barra
  e rode `python3 "$S/conectores/x/entrada.py" concluir`.
- **Autorizar o YouTube** (os vídeos que o dono curte): rode em segundo plano `python3 "$S/conectores/youtube/entrada.py" autorizar`
  e peça ao dono para permitir no navegador. Se o navegador não voltar sozinho e o dono colar o endereço
  `localhost:8089/callback?...`, entregue esse endereço ao programa que está esperando.
- **Estrelas do GitHub:** os repositórios em que o dono dá estrela entram pela rodada, com o login do `gh` (se faltar,
  o dono roda `gh auth login` num terminal). A primeira rodada só marca a estrela mais nova. "O que marquei com
  estrela" = `python3 "$S/conectores/github/entrada.py" estrelas --nao-marcar`; as antigas também = `estrelas --todas
  --lista ARQ` (não mexe na marca; processar todas só com pedido do dono). `conectores/github/rotina.py agendar` só com
  o sim dele.
- **Telegram (Mensagens salvas):** quem já usa o Grid pede "importa o Telegram do Grid": rode
  `python3 "$S/conectores/telegram/entrada.py" importar-do-grid` (guarda o app e a sessão no cofre, sem imprimir).
  Login novo ("autoriza o Telegram"): o dono roda num terminal `python3 "$S/conectores/telegram/entrada.py" autorizar`
  e digita o número e o código que o Telegram manda; nunca peça o código no chat. Precisa do `uv`. A rodada da noite
  é `conectores/telegram/rotina.py` (`agendar` só com o sim do dono); "o que salvei no Telegram" =
  `entrada.py salvos --nao-marcar`. Um link `t.me/canal/123` é post público: a captura lê sozinha.
- **Autorizar o Gmail:** rode em segundo plano `python3 "$S/conectores/x/isca.py" --autorizar-gmail` e peça ao dono
  para autorizar no navegador que abriu.
- **Instagram:** o post e a fala do reel vêm de graça pelo `yt-dlp` e pelo `whisper` (ScrapeCreators de reserva).
  **Salvos do Instagram:** leitura pelo Chrome do dono, desligada até ele ligar (`instagram.salvos.ler_pelo_chrome` em
  `~/.config/wiki/conectores.json`; só com o sim dele, porque vai contra os termos do Instagram). Os salvos antigos vêm
  pela exportação oficial: `python3 "$S/conectores/instagram/exportacao.py" importar ARQUIVO --lista L --marcar` e
  `fetch_source.py --lista L`. Uma coleção só: `conectores/instagram/entrada.py colecao <link da coleção>`. O resto
  está no `conectores/instagram/LEIAME.md`.
- Para saber o que existe: `wiki_segredos.py listar` (só nomes) e `conectores/doctor.py`. Para saber se tudo
  **funciona de verdade** (a autorização do X, do Google e do YouTube não venceu, o Chrome responde): `wiki_preparar.py`.

Nunca calcule hash, contagem de linhas ou lista de links "de cabeça": rode o script.
