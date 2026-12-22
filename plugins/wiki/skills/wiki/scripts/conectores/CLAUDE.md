# Conectores: o padrão

Um conector lê **uma fonte** (X, Instagram, YouTube, uma página) e entrega ao wiki o texto pronto para o `raw/`.
Leia este arquivo antes de criar ou mudar um conector. O conector do X (`x/`) é o exemplo completo de uma rede social; o `web/` é o conector geral, das páginas
comuns; o `github/` cataloga repositórios e traz, no aprofundar, só os arquivos escolhidos; a pasta `_modelo/`
é o ponto de partida de um novo.

## Regras que valem para todo conector

Vêm de decisões do dono. Não mude sem ele pedir.

1. **Grátis primeiro.** Em cada etapa, o caminho sem custo vem antes; o pago é reserva. O custo de cada caminho
   fica escrito no manifesto.
2. **API e documentação atual.** Use a API oficial ou um serviço com contrato. Antes de escrever, leia a
   documentação de hoje (Context7 para biblioteca, `/firecrawl` para página); não escreva de memória.
3. **O conector nunca age em público pelo dono.** Não comenta, não segue, não curte, não posta. Quando a fonte
   exige isso, o conector pede ao dono e espera.
4. **Ação em nome do dono nasce desligada.** Ler DM, cadastrar e-mail e parecidas só rodam depois de ligadas em
   `~/.config/wiki/conectores.json` (`N.ligado`). Mandar mensagem em nome do dono só com o sim dele.
5. **Chave nunca passa pela conversa.** O dono copia; o Claude guarda com
   `wiki_segredos.py guardar NOME --da-area-de-transferencia`. O código lê com `N.segredo("NOME")` e nunca
   imprime o valor, nem em erro.
6. **Nunca inventar texto.** Parte que não veio é `parcial` ou `falhou`, com o motivo. "Respondeu" não é
   "deu certo": cada etapa tem uma regra que diz quando valeu (o id bate, veio 90% dos comentários).
7. **Só a biblioteca padrão do Python.** Programa de fora (yt-dlp, whisper) entra como `exige_programas` e o
   conector segue sem ele.
8. **Mac e Windows.** Os alunos usam Windows; ninguém usa Linux. O que só foi testado no Mac vai escrito no
   `LEIAME.md` como "sem prova no Windows".
9. **Testado de verdade.** Os testes gravados provam o código; a conta real do dono prova o conector. O
   `LEIAME.md` separa o que foi provado do que não foi.
10. **Ficha no README.** Conector novo só entra com a sua ficha no `README.md` do repositório, no título
    "### Conector `nome`": o que faz, como funciona (os passos em ordem), um exemplo, o que precisa, o que faz
    fora do computador, o que foi provado e o link para o `LEIAME.md`. Mudou o conector, mude a ficha. O teste
    `tests/test_readme_fichas.py` falha sem ela.

## A pasta

```
conectores/
  nucleo.py        o código comum (manifesto, etapas, requisitos, resultado, rede, registro)
  doctor.py        o que cada conector tem pronto, o que falta e quanto cada caminho acertou
  comum.py         o que mais de um conector usa e não é do núcleo: transcrever vídeo, saber se a fonte já virou página
  apple.swift      os modelos da Apple no Mac (Vision para OCR, Foundation Models para descrever imagem); só pelo comum.py e pelo youtube/telas.py
  CLAUDE.md        este arquivo
  _modelo/         ponto de partida; pasta que começa com "_" não é conector
  <nome>/
    manifesto.json   obrigatório
    ler.py           obrigatório
    __init__.py      obrigatório (uma linha de descrição)
    testes/          obrigatório: casos.json e as respostas gravadas
    LEIAME.md        obrigatório: caminhos, custos, chaves, riscos, o que foi provado
    entrada.py       opcional: listar o que é do dono (salvos, curtidas)
    rotina.py        opcional: a rodada da noite e os avisos para a revisão da manhã
    preparo.py       opcional: as autorizações testadas de verdade, para o wiki_preparar.py (ver abaixo)
    <outros>.py      opcional: o que for só desta fonte (no X: isca.py, chat.py, caixa.py; na web: leitores.py)
```

**Tudo o que é de um conector mora na pasta dele:** quem vai à rede ou roda um programa por essa fonte
(leitor, API, extrator, script de apoio) fica aqui, não no `fetch_source.py`. Da captura o conector só usa
o que é comum a todos: as réguas de julgamento (`nao_leitura`, `conferir_tamanho`, `termina_no_meio`), o
conversor de HTML, o `http_get`, o cliente do ScrapeCreators (`sc_get`), a montagem do texto de post (`_post_md`)
e as recusas de URL. O que serve a mais de um conector e não é da captura (transcrever vídeo, "já virou página")
mora em `conectores/comum.py` (o OCR de imagem também: Vision da Apple no Mac, tesseract no Windows). Se a captura precisar de um leitor do conector, ela
importa da pasta dele (como faz com `web/leitores.py` no caminho de PDF). Um teste de cada conector confere.

O nome da pasta é o nome do conector: minúsculas, sem acento, sem hífen (vira módulo do Python).

## O manifesto, campo a campo

`N.validar_manifesto(nome)` confere tudo isto; o `doctor` mostra o que fugir do padrão.

| Campo | Obrigatório | O que é |
|---|---|---|
| `nome` | sim | igual ao nome da pasta |
| `descricao` | sim | uma frase: o que o conector lê |
| `aceita` | sim | lista de expressões regulares dos links que ele lê. Entre dois conectores, vence o padrão mais longo |
| `exemplo` | sim | um link real que algum padrão de `aceita` reconhece |
| `etapas` | sim | por etapa (`texto`, `comentarios`, `imagens`, `video`...), a lista de caminhos **na ordem em que são tentados** |
| `testes` | sim | caminho do `casos.json`, a partir da pasta do conector |
| `quebrado` | não | `null`, ou uma frase dizendo o que quebrou e desde quando |
| `regras` | não | os números que dizem quando uma etapa valeu (mínimos, limites). Ficam aqui, não no código |
| `entrada` | não | por tipo (`salvos`, `curtidas`), um caminho só |
| `acoes_em_nome_do_dono` | não | `"grupo.acao": "o que faz, em uma frase"`. A chave é a mesma de `N.ligado(nome, "grupo.acao")` |
| `geral` | não | `true` só no conector de reserva (hoje, o `web`): ele não disputa o link com os outros, ver "O conector geral" |

Cada **caminho** (em `etapas` e em `entrada`):

| Campo | Obrigatório | O que é |
|---|---|---|
| `caminho` | sim | o nome do caminho (`fxtwitter`, `api-do-x`); é o que aparece no placar |
| `custo` | sim | `"grátis"`, `"1 crédito"`, `"US$ 0,001 por post"` |
| `nota` | não | limite ou motivo, em uma frase |
| `exige_chaves` | não | nomes no cofre; sem a chave, o caminho é pulado |
| `exige_programas` | não | programas no PATH |
| `melhora_com_programas` | não | programas opcionais: o caminho roda sem eles e melhor com eles (no `web`, o defuddle depois do crw). O `doctor` mostra se estão instalados |
| `ganho` | não | uma frase para o dono: o que ele ganha ligando este caminho. Caminho em falta que tem `ganho` entra em "dá para ligar" na apresentação (`doctor.py --resumo`, e uma vez na primeira captura de cada wiki); sem `ganho`, não é oferecido |
| `ganho_com` | não | `{"programa": "frase"}`: o mesmo, para cada programa de `melhora_com_programas` |
| `exige_opcao` | não | `"<conector>:<grupo.acao>"`, opção que o dono precisa ligar |

Campo fora destas tabelas é erro. Precisa de um novo? Acrescente em `nucleo.py` (`CAMPOS`, `OPCIONAIS` ou
`CAMPOS_DO_CAMINHO`), nesta tabela e num teste.

## `ler.py`: o contrato

Três funções, que o `fetch_source.py` e o `doctor.py` chamam:

- `ler(url) -> dict`: o resultado de `N.novo_resultado(NOME, url)` preenchido.
- `para_markdown(res) -> str`: o texto que vai para `raw/`, terminando na tabela `## Captura` (etapa, estado,
  caminho, observação).
- `nome_do_arquivo(res) -> str`: nome em `raw/`, sem extensão: `<conector>-<autor>-<id>`.

O resultado:

| Chave | O que é |
|---|---|
| `ok` | `True` quando o texto principal veio |
| `texto`, `de_onde` | o texto principal e o caminho que o trouxe |
| `titulo`, `autor`, `data`, `numeros` | o que a fonte informar |
| `etapas` | por etapa: `estado` (`ok`, `parcial`, `falhou`, `pulou`), `caminho`, `motivo`, `numeros`. Grave com `N.etapa` |
| `tentativas` | toda tentativa de todo caminho, na ordem. Grave com `N.tentativa`; alimenta o placar do `doctor` |
| `<nome>` | o que é só desta fonte (no X: artigo, comentários, vídeos) |

Dentro de `ler()`:

- Para cada etapa, percorra `N.caminhos(man, etapa)` na ordem; pule o caminho quando `N.requisitos(c)` disser o
  que falta; pare no primeiro que cumpre a regra da etapa.
- Toda a rede passa por `N.abrir` ou `N.json_de`. É o que os testes trocam por respostas gravadas.
- Etapa secundária que falha não derruba o resultado: registre e siga. `N.completo(res)` diz depois se veio tudo.
- `ler.py URL [--markdown]` mostra o resultado sem gravar nada.

## As partes opcionais

Só crie quando a fonte tiver. O X é a referência de cada uma.

| Parte | Para quê | Contrato | Guarda o estado em |
|---|---|---|---|
| `entrada.py` | listar os links do que é do dono | `listar(root, tipo, maximo, marcar)`; lembra onde parou; `autorizar` quando a API pede login | `<wiki>/.wiki/<nome>-entrada.json` |
| `rotina.py` | rodada da noite: lista o novo, guarda em `raw/`, tenta de novo o que falhou | `rodar(root)`, `avisos(root)` → `{"fazer", "saber", "esperando", "ultima"}`, `texto_dos_avisos(a)` → linhas da seção `## Do <nome>`, `agendar` | `<wiki>/.wiki/<nome>-rotina.json` |
| ações em nome do dono | o que precisa de permissão (ler DM, cadastrar e-mail) | declarada no manifesto, desligada por padrão, conferida com `N.ligado` | `~/.config/wiki/conectores.json` |
| `preparo.py` | dizer, testando de verdade, se a parte que pede login funciona (autorização, chat, extensão) | `conferir(ao_vivo) -> list[dict]` com `item`, `estado` (`ok`, `falta`, `vencida`, `opcional`, `sem_teste`), `detalhe` e `como`; use `conectores/preparo.py` (`item`, `recusou`); o teste ao vivo só lê; parte desligada pelo dono é `opcional`, nunca `falta`; erro de rede é `sem_teste` | nada |
| caixa de e-mail do agente | receber material sem usar o e-mail do dono | reutilize `x/caixa.py`; a técnica está em `docs/tecnicas/caixa-de-email-do-agente.md`, na raiz do repositório | Cloudflare |

Onde fica cada coisa: estado do conector em `<wiki>/.wiki/<nome>-*.json`; opções do dono em
`~/.config/wiki/conectores.json`, na chave do conector; chaves e tokens no cofre (`wiki_segredos.py`); histórico
de capturas em `<wiki>/.wiki/capturas.jsonl` (`N.registrar`).

## Testes

- `testes/casos.json`: cada caso tem `nome`, `url`, `gravado` (começo da URL pedida → arquivo com a resposta),
  `contem` (textos que precisam aparecer no markdown), `etapas` (estado esperado) e, se não roda ao vivo,
  `pular` com o motivo. O X usa chaves com nome em `gravado` (`status`, `conversa`, `legenda`), anteriores a
  este padrão.
- As respostas gravadas são respostas **reais** da fonte, salvas na pasta `testes/`. Tire o que for dado pessoal.
- Os testes nunca vão à rede nem tocam o cofre ou a configuração do dono: `WIKI_SEGREDOS_COFRE=arquivo`,
  `WIKI_SEGREDOS_DIR` e `WIKI_CONECTORES_CONFIG` apontam para pastas temporárias.
- Rodar tudo, da raiz do repositório: `TMPDIR=$(mktemp -d) bash tests/run_tests.sh`.

## Passo a passo de um conector novo

1. **Pesquise antes** como a fonte entrega o conteúdo: API oficial, preço, limites, o que os outros projetos
   usam. Teste cada caminho à mão com um link real e anote o que veio e o que faltou.
2. **Copie o modelo:** `cp -R _modelo <nome>`. Mova `<nome>/teste_conector.py` para
   `tests/test_conector_<nome>.py` e troque `NOME` nele. Troque `"nome"` no `manifesto.json`.
3. **Rode os testes do conector.** Passam com o exemplo do modelo. A partir daqui, um teste por vez.
4. **Manifesto:** `descricao`, `aceita`, `exemplo` e as etapas com os caminhos na ordem (grátis primeiro).
5. **Grave respostas reais** em `testes/` e escreva os casos no `casos.json`.
6. **Escreva o `ler.py`** até os casos passarem: um leitor por caminho, a regra de cada etapa em `regras`.
   Se os leitores ficarem grandes, ponha-os num `leitores.py` ao lado (como na web), nunca no `fetch_source.py`.
7. **Capture um link** com o `fetch_source.py` num wiki de teste: o conector entra sozinho (ver abaixo).
8. **`entrada.py` e `rotina.py`**, se a fonte tiver o que listar. Os avisos entram sozinhos na revisão.
9. **Prove de verdade:** `doctor.py --conector <nome> --ao-vivo` e uma captura inteira num wiki de teste, com a
   conta do dono quando houver login.
10. **Documente:** `LEIAME.md` do conector, a ficha no `README.md` do repositório, o manual da skill (o que o dono pode pedir: `references/guardar.md`, `lote.md` ou `chaves.md`; o `SKILL.md` é só a entrada curta), `CHANGELOG.md` e a versão.

## Como o conector entra na captura e na revisão

Sozinho, pelo nome da pasta. Não edite o `fetch_source.py` nem o `wiki_revisao.py` para ligar um conector.

- **Captura:** o `fetch_source.py` pergunta ao núcleo quem aceita o link (`N.escolher`) e chama o `ler.py` desse
  conector. A fonte sai com `method: conector-<nome>` e `tipo: post`, em `raw/articles/` (defina
  `subpasta(res)` no `ler.py` para mandar a outra, como `transcripts`). Se o `ler()` não trouxer o texto
  principal, a captura segue para as reservas (ScrapeCreators, leitores web).
- **Revisão da manhã:** entra o conector que tem `rotina.py` e já rodou neste wiki, isto é, tem algum
  `<wiki>/.wiki/<nome>-*.json`. A seção dele é escrita pelo próprio `rotina.texto_dos_avisos`. Rotina que
  quebra vira um aviso; a revisão não para.
- **Opção só de um conector** (como `LLM_WIKI_X_SEM_VIDEO`) é lida dentro do `ler.py` dele, não na captura.

### O conector geral

Um conector com `"geral": true` é a reserva: lê a página quando nenhum conector próprio aceita o link e nenhum
caminho da captura (GitHub, gist, PDF, arquivo, imagem) serve. Hoje é o `web/`. Só pode haver um.

- `N.escolher(url)` nunca devolve o geral; `N.geral(url)` devolve.
- A captura chama `ler(url, html=...)` com o HTML que já baixou (ou `False`, quando o site recusou o pedido
  direto) e usa `res["texto"]` e `res["de_onde"]`: o caminho vira o `method` da fonte, e as checagens da
  captura (página de erro, login, tamanho, espelho da documentação) continuam valendo por cima.
- Leitura recusada por todos os caminhos fica em `res[<nome>]["recusada"]`, para a captura dizer o motivo.
- O `web/` é o exemplo de **reserva em cadeia**: tenta os caminhos na ordem, recusa o que não é leitura e só
  chega nos pagos quando os grátis falham. Um conector próprio que quiser a mesma disciplina copia o laço dele.

## Pronto quer dizer

- `N.validar_manifesto(<nome>)` devolve `[]` e a suíte inteira passa.
- `doctor.py --conector <nome> --ao-vivo` passa nos casos que não têm `pular`.
- Um link real foi capturado de ponta a ponta num wiki e a tabela "Captura" bate com o que veio.
- O `LEIAME.md` diz custos, chaves, riscos, o que foi provado e o que não foi.
