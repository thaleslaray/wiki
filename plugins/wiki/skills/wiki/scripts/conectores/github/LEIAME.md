# Conector github

Lê links de repositório do GitHub (`github.com/dono/repo` e `/tree/...`) para **catalogar**: saber o que o
repositório é, para que serve e o que tem dentro, sem baixá-lo inteiro. Ler mais é o **aprofundar**, que o
dono decide depois; testar de verdade é do executor de prova.

Issue, PR, release, wiki e perfil do GitHub continuam na captura (`fetch_source.py`, pelo `gh api`); arquivo
avulso (`/blob/...`) e gist vão pelo endpoint raw.

## Por que só o catálogo

Benchmark de 20/12/2026 (`~/Projetos/llmwiki/REGISTRO.md`): 5 jeitos de ler, 3 repositórios, páginas de
estudo julgadas às cegas contra um gabarito. Só o README acertou de 87% a 93% das perguntas "o que é, para que
serve, como instalar e usar", gastando de 0,24 a 0,35 milhão de tokens por página. Ler o repositório inteiro
em ordem custou de 1,2 a 1,5 milhão nos grandes e ganhou pouco. Ler escolhendo o que abrir custou metade
disso e foi melhor em 2 de 3: é o jeito do aprofundar.

## Ler (`ler.py`)

| Etapa | Caminho, em ordem | Deu certo quando | Custo |
|---|---|---|---|
| texto | api-do-github → git | veio o README (sem README: parcial, com a descrição) | grátis |
| estrutura | o mesmo caminho do texto | veio a árvore de arquivos (cortada pelo GitHub: parcial) | grátis |
| instrucoes | o mesmo caminho | só com README curto (menos de 2.000 caracteres): SKILL.md, AGENTS.md, CLAUDE.md da raiz | grátis |
| arquivos | api-do-github → git | o aprofundar: veio pelo menos um dos arquivos pedidos | grátis |

- **api-do-github:** 3 pedidos à API por repositório (dados, commit, árvore). Os arquivos vêm do
  `raw.githubusercontent.com`, no commit fixo, e não contam no limite. Sem login são 60 pedidos por hora
  (uns 20 repositórios); com o `gh` conectado (`gh auth login`), 5.000, e os repositórios privados do dono
  também abrem. O token do `gh` vai só no cabeçalho dos pedidos à API e nunca é impresso.
- **git:** reserva quando a API recusa. Cópia rasa sem o conteúdo dos arquivos (`--filter=blob:none`), numa
  pasta temporária apagada no fim; baixa só o que for lido. Sem os tamanhos dos arquivos no mapa.
- **O mapa dos documentos** lista `.md`, `.mdx`, `.rst` (e `.txt` de `docs/`) com caminho e tamanho, até 300.
  Ficam de fora: cópias (o mesmo arquivo em outra pasta, exato ou com o mesmo nome, a mesma pasta de cima e
  tamanho até 15% diferente; vence o que não está em pasta de ferramenta como `.claude/`), traduções, pastas de
  teste e pastas geradas (`node_modules`, `dist`...). A conta do que saiu vai escrita acima da lista.

Os tetos ficam em `regras` no `manifesto.json`.

## Aprofundar

`fetch_source.py <link do repositório> --arquivos "SKILL.md,docs/uso.md"` (ou `--arquivos @lista.txt`, um
caminho por linha) traz só esses arquivos, no commit de hoje, numa fonte nova (`repo-<dono>-<repo>-aprofundado`,
com `source_url` terminando em `#arquivos-<chave>`). Até 60 arquivos, 60 mil caracteres por arquivo e 400 mil no
total; o que não coube, não existe ou é binário vai em "Ficou de fora". Caminho absoluto ou com `..` é recusado.
A skill diz como escolher os arquivos (`references/revisao.md`, ④d).

## As estrelas do dono (`entrada.py`, `rotina.py`)

`GET /user/starred` com a data de cada estrela, pelo login do `gh`; 1 pedido por 100 estrelas, de graça. Só lê: não dá
nem tira estrela.

- `entrada.py estrelas`: as dadas depois da marca (`<wiki>/.wiki/github-entrada.json`, a data da estrela mais nova já
  vista). A primeira rodada só marca. A marca é uma data, não um repositório: tirar uma estrela não atrapalha. Se o GitHub
  recusar, a marca não anda. Passou de 100 numa rodada: vêm as mais antigas, e o resto na próxima.
- `entrada.py estrelas --todas --lista ARQ`: as antigas também, sem mexer na marca.
- `rotina.py rodar`: cataloga cada repositório novo e avisa na revisão ("## Do GitHub"). Entra sozinha no "processa".
  `rotina.py agendar`: todo dia (padrão 1h20).

## Chaves

Nenhuma. Para ler repositório, o `gh` é opcional e só sobe o limite; para as estrelas, ele precisa estar conectado
(`gh auth login`).

## Riscos

- Sem login, 60 pedidos por hora: um lote grande de repositórios passa do limite e cai na reserva do git
  (mais lenta: uns 5 a 20 segundos por repositório).
- O README é texto de divulgação do autor. A página de estudo trata o que ele promete como promessa.
- A regra das cópias pode juntar dois arquivos diferentes com o mesmo nome, na mesma pasta de cima e de
  tamanho parecido. Eles continuam contados ("mais N cópias") e o original aparece no mapa.

## Conferir

`python3 conectores/doctor.py --conector github` diz o que está pronto; com `--ao-vivo`, lê o caso de
`testes/casos.json` de verdade.

## O que foi provado e o que não foi

- 20/12/2026, Mac: catálogo de verdade de thaleslaray/mcp-creator (49 arquivos, 13 documentos no mapa),
  pbakaus/impeccable (5.315 arquivos, 107 documentos, 1.110 cópias tiradas), THU-MAIC/OpenMAIC (238
  documentos) e affaan-m/ECC (1.398 traduções tiradas), cada um em uns 2 segundos; aprofundar com 2 arquivos
  do mcp-creator; repositório inexistente recusado com o motivo; API recusando (403) e a reserva do git
  trazendo o catálogo.
- 23/12/2026, Mac, com a conta do dono: as 36 estrelas listadas; a primeira rodada só marcou; voltando a marca, 3
  repositórios catalogados num wiki de teste, e a rodada seguinte não repetiu nenhum. Sem prova: o agendamento e o Windows.
- Testes gravados (`tests/test_conector_github.py`) e a suíte simulando o Windows (Python sem UTF-8) passam.
- 20/12/2026, GitHub Actions (`macos-latest` e `windows-latest`, máquina sem nada instalado): a suíte e a captura de
  verdade do catálogo e do aprofundar do mcp-creator passaram nas duas.
- Sem prova: repositório privado com o `gh` conectado (testado só com resposta montada).
