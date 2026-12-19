# Conector web

Lê páginas comuns da web (artigo, blog, documentação, notícia, discussão) e entrega o texto em markdown.
É o **conector geral**: a captura só chega aqui quando o link não é de outro conector (X) nem de um caminho
próprio do `fetch_source.py` (GitHub, gist, PDF, arquivo de texto, imagem, pasta do Drive).

## Ler (`ler.py`)

| Ordem | Caminho | Onde roda | Custo | O que precisa |
|---|---|---|---|---|
| 1 | `crw` | neste computador | grátis | o programa `crw` no PATH |
| 2 | `exa (grátis)` | serviço de fora, sem chave | grátis | nada (`LLM_WIKI_NO_KEYLESS=1` desliga) |
| 3 | `context-dev` | serviço de fora | 1 crédito | `CONTEXT_DEV_API_KEY` no cofre e o programa `context-dev` |
| 4 | `firecrawl` | serviço de fora | 1 crédito | o programa `firecrawl`, já com login |
| 5 | `stdlib-html` | neste computador | grátis | o HTML já baixado; só entra se nenhum leitor devolveu texto |

Um caminho vale quando o que ele trouxe é uma leitura:

- **Recusada** (passa para o caminho seguinte): vazio ou com menos de 200 caracteres, cortado, página de erro,
  página de login ou só o menu do site. O site barrou o crw (403, 429, aviso de bloqueio): também passa adiante.
- **Não existe** (para ali): o crw recebeu 404 ou 410. Nenhum outro leitor é chamado e nada é guardado.
- **Parcial** (fica, marcada `completa: nao`): é uma leitura, mas tem menos da metade das palavras do HTML. A
  leitura para aqui de propósito: outro leitor traria o mesmo corpo, e os de reserva são pagos.
- **Ok:** o resto.

Sem crw instalado, a ordem continua valendo a partir do Exa: nada quebra.

### O crw e a "página inteira"

O crw corta menu e rodapé por padrão ("conteúdo principal"). Numa discussão (Hacker News), esse corte leva os
comentários junto. O sinal é pouco texto corrido perto do que o HTML tem (menos da metade). Aí o conector pede
a página inteira (`--raw`) e fica com ela só se vier pelo menos o dobro de texto corrido; senão o corte estava
certo. Os números ficam em `regras`, no manifesto.

Página que só aparece com JavaScript: o crw percebe e usa o Chrome deste computador, ou o LightPanda quando
existe. Leva de 3 a 13 segundos em vez de 1 a 2.

## Instalar o crw

Programa de código aberto (github.com/fastcrw/crw, AGPL-3.0), um arquivo só, de 16 MB. O conector chama o
programa; não embute o código dele.

- **Mac:** baixe `crw-darwin-arm64.tar.gz` (ou `x64`) da página de versões do projeto, confira a soma com o
  `SHA256SUMS` e ponha o `crw` em `~/.local/bin`. O instalador oficial faz o mesmo:
  `curl -fsSL https://fastcrw.com/install | CRW_INSTALL_DIR=~/.local/bin sh`. Não passe chave: sem ela, ele
  só instala o programa.
- **Windows:** existe `crw-win32-x64.zip` na mesma página. **Sem prova:** não foi testado.
- Não rode `crw setup` com conta da nuvem: o conector quer o modo local, que é o padrão sem configuração.

Conferir: `crw doctor` e `python3 conectores/doctor.py --conector web --ao-vivo`.

## Segurança

- O crw lê o endereço que recebe, **inclusive deste computador** (`127.0.0.1`). Por isso o `ler()` recusa
  antes endereço interno e URL com cara de credencial (`host_problem`, `secret_in_url`), e a captura faz a
  mesma recusa antes de chegar aqui.
- Redirecionamento para endereço interno: o próprio crw recusa, com e sem JavaScript (testado com dois
  servidores locais em 19/12/2026).
- Com os leitores de fora (Exa, context.dev, Firecrawl), o endereço da página passa pelo serviço.

## Riscos

- O crw é novo (primeira versão em março de 2026) e muda rápido. Se a saída de `crw scrape --format json`
  mudar, o `via_crw` devolve nada e a leitura segue pelos outros caminhos; o placar do `doctor` mostra a queda.
- Wikipédia: o modo padrão corta a lista de notas e referências; as seções do artigo vêm inteiras.
- Documentação com o menu inteiro dentro do HTML (docs do Claude Code): a leitura sai marcada como parcial
  ("12% do texto da página") mesmo estando certa. A regra de tamanho é a mesma de antes do crw.
- Site com desafio pesado contra robôs (LinkedIn, desafio da Cloudflare): não testado.

## O que foi provado e o que não foi

Provado em 19/12/2026, no Mac, com o crw 0.59.0:

- 12 páginas reais (ensaio antigo, blog, Wikipédia, Anthropic, docs do Claude Code, React, Medium, openai.com,
  Substack, Hacker News, blog do GitHub): em 9 o crw trouxe de 92% a 100% do texto do Firecrawl.
- As mesmas páginas pela captura completa, num wiki de teste: 11 guardadas pelo crw em 6 segundos, sem
  nenhuma chamada paga; a página que não existe foi recusada com o motivo; o PDF foi pelo `pdftotext`.
- Os 4 casos de `testes/casos.json` passam com `doctor.py --ao-vivo`.

Sem prova: Windows; site com bloqueio pesado; se o crw manda dados de uso para fora em modo local (no código, a
opção de telemetria aparece ligada à conta da nuvem; a rede não foi medida).
