# Vários links, e tudo o que uma fonte aponta

> Parte do manual da skill `wiki`. `$S` (pasta dos scripts) e `$W` (pasta do wiki) são os da entrada (`SKILL.md`):
> defina os dois em todo comando do Bash. Uma "operação N" citada aqui está no arquivo que a tabela da entrada indica.

### Processa: todos os serviços conectados

"Processa", "processa o que entrou" ou "puxa meus salvos" vale para **todos** os serviços conectados, sem perguntar qual:

1. `python3 "$S/conectores/processar.py" --wiki "$W"` puxa agora o que há de novo em cada um (X, Instagram, Telegram, estrelas do GitHub,
   YouTube e o que vier depois) e lista em `caminhos` tudo o que espera virar página. Pode levar minutos: rode em
   segundo plano. Só fique num serviço se a pessoa disser o nome dele.
2. Siga a **Ingestão em lote** com esses `caminhos`, a partir do passo 4: já estão em `raw/`, não baixe de novo.
3. No resumo, uma linha por serviço: quantos novos, quantas páginas, o que falhou. Serviço com `primeira: true` só
   marcou o ponto de partida: diga isso. O que está em `fazer` e em `nao_conectados` entra em uma linha.

### Ingestão em lote

**Uma mensagem com vários links é um lote: cada link é uma fonte.** "Guarda isso no wiki" seguido de uma
lista quer dizer ler e guardar cada link, não guardar a lista. Não monte página de "radar" nem "fila de
leitura" no lugar de processar, e não pergunte se é para processar todos.

1. **Baixe tudo de uma vez, por script.** Grave o texto que a pessoa colou num arquivo temporário (fora do
   wiki) e rode `python3 "$S/fetch_source.py" --lista /caminho/da/lista.txt` (ou passe os links como
   argumentos). Ele tira todos os links, sem repetir, baixa em paralelo e devolve `total`, `ok`, `falhas`
   e um resultado por link. Um link que falha não para os outros.
   Link que já estava no wiki (mesmo `source_url` em `raw/`) não é baixado de novo: volta com
   `"ja_existia": true` e o caminho do arquivo. Se essa fonte ainda não tem página (a verificação lista como
   "fonte sem uso"), processe-a como as outras. **Se veio com `arquivada`,** o dono tirou essa página de propósito:
   não a escreva de novo; diga no resumo final que ela está no arquivo e que dá para trazer de volta (`arquivar.md`).
2. **Custo:** os conectores leem X, Instagram, YouTube, Telegram, GitHub e páginas web de graça, neste
   computador ou em serviço grátis. Só gasta o que cair na **reserva paga** (ScrapeCreators, context.dev,
   Firecrawl), quando o caminho grátis falha: 1 a 2 créditos por item. Não estime custo pelo número de posts;
   siga sem perguntar. Se a captura disser que um item foi para a reserva paga e o lote passar de 100 créditos
   assim, pare e pergunte uma vez. Se a pessoa já disse que o custo não importa, não pergunte.
3. **Nunca descarte um link por conta própria.** Só fica de fora o que a pessoa disse para tirar. Link
   que parece fora do assunto do wiki é processado e, se for o caso, comentado no resumo final.
4. **Aprofunde: guarde o que a fonte aponta, não só o post.** Para cada fonte baixada:
   - **Quem conta é o script:** `python3 "$S/wiki_destinos.py" <as fontes do pedido> --lista "$W/.wiki/destinos.txt"`.
     Ele lê os links de cada post (o material que o post aponta, cada item de uma lista), tira imagens,
     perfis e hashtags e diz o que já estava em `raw/`. **Não há teto:** todos os links são lidos antes de
     escrever a página, para ela nascer completa (o teto antigo deixava links para depois e a página nascia rasa).
     X, Instagram e YouTube são lidos primeiro de graça (fxtwitter, yt-dlp); o ScrapeCreators é reserva. O plano
     separa os créditos previstos do máximo (se o grátis falhar) e só avisa quando os previstos passam de 100. Baixe a lista com `fetch_source.py --lista "$W/.wiki/destinos.txt"`,
     grave o JSON que ele imprimir e rode `wiki_destinos.py --carimbar /caminho/do/resultado.json`: ele grava
     o `veio_de` de cada destino baixado e imprime a conta para o relatório. O destino é estudado dentro da
     página do post (passo ③b). Um nível só: não rode o `wiki_destinos.py` nos destinos. Página e
     repositório não são post: o script não segue os links deles.
   - **Teto de leitura de um destino grande** (documentação longa): leia na ordem até umas 1.500 linhas. O
     resto vai em `## O que ficou de fora` da página do post, com as linhas (`- 1501-2263: teto de leitura do destino`).
   - **Repositório do GitHub:** o conector `github` cataloga, sem baixar o repositório: os dados (descrição,
     estrelas, licença, última atualização, commit), o README, a estrutura (pastas, quantos arquivos e
     documentos cada uma tem) e o mapa dos documentos (caminho e tamanho, sem cópias, traduções e testes).
     SKILL/AGENTS/CLAUDE.md da raiz entram só quando o README é curto ou não existe. Leia o texto inteiro.
     Ler mais do repositório é o **aprofundar** (④d da revisão), que só acontece quando o dono decide. Se a
     API e o git falham, o script recusa com o motivo: página do GitHub nunca vai ao leitor web (traria a
     interface do site). Issue e PR (corpo e
     comentários), release (título e notas) e perfil (dados e README) vêm pelo `gh api`, em markdown limpo
     (`method: "gh-api"`); página da wiki vem do repositório `<repo>.wiki.git`. Sem o `gh`, o script recusa
     e diz como resolver (instalar e rodar `gh auth login`); outras páginas do GitHub (discussions,
     actions, páginas do site) seguem recusadas. README com HTML sai como `.txt`: é o script que decide; nunca renomeie
     uma fonte guardada.
   - **Imagem** (seção "Imagens" da fonte, ou link de imagem): baixe; o script guarda em `raw/assets/`.
     Abra com o Read. Gráfico, diagrama ou foto de produto fica como imagem e entra na página com
     `![[nome.png]]`. **Imagem de texto** (print de prompt, de tela, de slide): o script já lê o texto por OCR neste
     computador (Vision da Apple no Mac, tesseract no Windows) e grava `raw/articles/<nome>-texto-da-imagem.md`
     (o JSON traz `texto_da_imagem`). Não transcreva de novo: use esse texto e confira na imagem só o que for citar
     (o OCR acerta cerca de 83% dos trechos no Mac). Só se o script não gravou o texto (sem OCR, ou texto que
     precisa sair exato e veio ruim), escreva você o arquivo (ou `.txt`, se o texto tiver HTML, `{{...}}` ou
     `[[Arquivo:...]]`), começando por "Texto extraído da imagem raw/assets/<nome> pelo modelo; pode ter erro de
     leitura.", e carimbe com `raw_hash.py stamp`. **PDF escaneado** (sem texto) também é lido por OCR, página por
     página, antes de recorrer aos leitores pagos.
   - **Vídeo:** a transcrição vem junto quando o ScrapeCreators está ligado.
   - **Telas de um vídeo do YouTube** (fonte `raw/transcripts/youtube-<id>-telas.md`; só existe num Mac com Apple
     Intelligence, feita na rodada da noite ou com `conectores/youtube/telas.py URL --wiki "$W"`; fora disso o vídeo
     fica só com a legenda): cada tela traz o que ela mostra, escrito pelo modelo local da Apple, e a fala do trecho.
     Na página de estudo, use o que a tela mostra e a fala não diz (código, URL, número, passo), citando `tela N` e o
     tempo. O modelo da Apple **inventa às vezes**: se a tela e a fala divergem, vale a fala; um título, comando ou
     número que vai virar afirmação na página precisa ser conferido abrindo a imagem da tela com o Read; tela "(sem
     descrição)" ou que não acrescenta nada fica de fora.
   - **Material fechado** (login, drive privado, curso pago): não insista; diga no resumo final o que ficou
     de fora e por quê.
   Faça tudo isso sem perguntar: aprofundar é o padrão.
5. **Leia.** Para muitas fontes, delegue a leitura a subagentes, um grupo de fontes para cada, e peça a
   cada um só a lista de entidades e conceitos com as linhas de cada afirmação (`raw_hash.py numbered`).
   **Subagente não escreve no wiki:** nem página, nem índice, nem registro. Assim dois agentes nunca
   escrevem a mesma página ao mesmo tempo. Se o subagente escrever rascunhos, o pedido diz, com estas palavras:
   "a seção Para você usa só o que está no wiki (wiki_interesses.py, wiki_buscar.py e as páginas); não cite skills,
   conectores, ferramentas ou projetos que você vê nesta sessão ou no computador". Confira isso ao trazer o
   rascunho.
6. Escreva a página de estudo de cada fonte (passo ③b da Ingestão), uma por vez, lendo a fonte inteira, sem
   deixar as do fim mais curtas. Depois, junte as entidades e conceitos de todas as fontes e verifique o que
   já existe numa passada só. Espere todos os subagentes voltarem antes de escrever.
7. Crie e atualize as páginas numa passada, você mesmo (evita atualizar a mesma página várias vezes).
   **Toda citação leva as linhas**: `[^n]` com `[^n]: raw/articles/fonte.md:12-18` no fim da página. A verificação lista as que ficaram
   sem linha.
8. `wiki_index.py` uma vez no fim, uma entrada de log para o lote inteiro e um `wiki_commit.py` só.
9. Rode `wiki_cobertura.py` com as fontes do lote e trate as "POR CIMA" como no passo ⑥ da Ingestão.
10. No resumo final: quantos links entraram, quais falharam e por quê (post apagado, página com login,
   link quebrado), as páginas criadas e alteradas e as tags novas. Ponha a linha que o
   `wiki_destinos.py --carimbar` imprimiu: `Destinos: 18 baixados, 3 já estavam, 2 falharam, 0 fora do teto`.
