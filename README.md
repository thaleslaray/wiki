<div align="center">

# wiki

**Um wiki de estudo que o Claude escreve e mantém para você: você manda as fontes, ele guarda o original, liga as páginas e responde dizendo de onde veio cada coisa.**

[![Versão](https://img.shields.io/badge/vers%C3%A3o-1.12.1-blue)](CHANGELOG.md)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-plugin-d97757)](#instalação-manual)
[![Python](https://img.shields.io/badge/python-3-3776ab)](https://www.python.org)
[![Sistemas](https://img.shields.io/badge/testado%20no-macOS%20%C2%B7%20Windows-lightgrey)](#compatibilidade)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

<img src="docs/fluxo.svg" alt="Você manda um link, PDF ou aula; o /wiki guarda o original e escreve as páginas; tudo fica em ~/workspace/wiki; você pergunta e a resposta vem com a fonte e a linha" width="760">

</div>

<details>
<summary>Sumário</summary>

- [Por que usar](#por-que-usar)
- [Aviso de risco](#aviso-de-risco)
- [Instalar com um prompt](#instalar-com-um-prompt)
- [Uso](#uso)
- [Conectores e executores](#conectores-e-executores)
- [Como funciona o executor de prova](#como-funciona-o-executor-de-prova)
- [Como é testado](#como-é-testado)
- [Compatibilidade](#compatibilidade)
- [Instalação manual](#instalação-manual)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Limites conhecidos](#limites-conhecidos)
- [Contribuindo](#contribuindo)

</details>

## Por que usar

O que você lê vira conhecimento que fica. Em vez de favoritos e anotações soltas, cada artigo, PDF ou aula que você manda entra num wiki em markdown no seu computador. O Claude escreve uma página para cada ferramenta, pessoa e conceito, liga as páginas entre si e anota quando duas fontes discordam. Quando você pergunta "o que eu salvei sobre X?", ele responde a partir do que você leu, e não do que ele acha. É o padrão [LLM Wiki de Andrej Karpathy](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f), pronto para o Claude Code.

- **A estrutura sai sempre igual.** Pastas, regras e tags são criadas por scripts a partir de modelos fixos, não pelo modelo de IA. Mesmas respostas, mesmo wiki, arquivo por arquivo.
- **Cada afirmação aponta para a linha da fonte.** O original fica guardado sem alteração, e as páginas citam as linhas de onde tiraram cada fato, para você conferir.
- **Tudo fica com você.** Os arquivos ficam em `~/workspace/wiki`, abrem no Obsidian e têm histórico num git local. Nada é enviado para repositório nenhum.

## Aviso de risco

> [!WARNING]
> As páginas são escritas por um modelo de IA e podem ter erro. Antes de uma decisão que custa dinheiro, abra a fonte guardada e confira a linha citada. Para baixar uma página da web, o wiki usa primeiro o `crw`, que roda no seu computador (se estiver instalado; com o `defuddle` também instalado, o texto sai mais limpo); sem ele, ou quando ele não consegue, pode usar serviços de fora (o Exa gratuito, context.dev, Firecrawl ou, para redes sociais, o ScrapeCreators): o endereço da página passa por eles, e o ScrapeCreators gasta créditos da sua conta. No primeiro uso, com a sua permissão, ele acrescenta uma seção no fim do seu `~/.claude/CLAUDE.md`.

## Instalar com um prompt

Abra o **Claude Desktop** na aba **Code** (ou o Claude Code no terminal), cole o texto abaixo e envie:

```text
Instale o plugin wiki seguindo o guia
https://raw.githubusercontent.com/thaleslaray/wiki/main/INSTALL.md
Leia o guia inteiro antes de rodar qualquer comando e me diga o que vai fazer.
```

> [!NOTE]
> Precisa do Claude Code ou do Claude Desktop (aba Code), com Python 3 e git. No Mac, se faltar algum dos dois, o próprio sistema oferece instalar. Enquanto o repositório for privado, a sua conta do GitHub precisa ter acesso a ele. Prefere fazer à mão? Veja [Instalação manual](#instalação-manual).

## Uso

Depois de instalar, abra uma conversa **nova** e peça em linguagem normal:

```text
cria minha wiki
```

```text
guarda isso no wiki: https://example.com/artigo
```

```text
guarda no wiki: https://x.com/usuario/status/123
```

```text
guarda isso no wiki:
1. https://github.com/usuario/projeto
2. https://x.com/usuario/status/123
3. https://www.youtube.com/watch?v=abc
```

```text
o que eu salvei sobre agentes?
```

```text
verifica o wiki
```

```text
revisão do wiki
```

```text
o que meus conectores têm pronto?
```

A **revisão da manhã** mostra, num tamanho fixo, as fontes novas para você decidir (guardar, testar, aplicar, ensinar, aprofundar ou descartar), os testes em aberto e os temas que cresceram. Você responde em frases soltas e ela grava. Quem decide é sempre você: o wiki só sugere.

Para saber se uma fonte foi estudada ou só passada por cima, a verificação aponta as fontes longas com quase nenhuma citação e as fontes que uma página lista sem citar. Também dá para perguntar direto:

```text
o que o wiki tirou do repositório X, e o que ficou de fora?
```

Ele aprofunda sozinho: se o post aponta para um guia, um artigo ou um repositório, baixa também o destino; repositório do GitHub é copiado numa pasta temporária, estudado (README, documentação, skills) e apagado; imagem de gráfico fica como imagem, e imagem de texto vira texto. Uma lista de links é processada inteira: cada link vira uma fonte, baixada em paralelo, e no fim ele diz quais entraram e quais falharam. Link que já está no wiki não é baixado de novo.

Na primeira vez, ele cria a pasta `~/workspace/wiki`, propõe o assunto do wiki e as tags e pergunta se pode gravar e ligar o wiki às suas instruções do Claude. Também dá para chamar direto com `/wiki`.

O wiki já nasce configurado para o [Obsidian](https://obsidian.md): os anexos vão para `raw/assets` e o grafo (Cmd+G) mostra só as páginas, com uma cor por tipo. Para abrir, peça:

```text
abre o wiki no Obsidian
```

## Conectores e executores

O wiki tem duas pontas que falam com o mundo de fora. Cada uma segue um padrão escrito, com uma pasta-modelo para criar uma nova.

**Conector: o que entra.** Lê uma fonte e entrega o texto inteiro para `raw/`, sem resumir. O caminho grátis vem antes do pago, e o custo de cada caminho fica escrito. Um conector nunca age em público por você (não comenta, não curte, não posta), e ação em seu nome nasce desligada.

| Conector | Lê | Sem configurar nada |
|---|---|---|
| `web` | artigo, blog, documentação, notícia | sim, pelo `crw` no seu computador; leitores de fora ficam de reserva |
| `x` | post, artigo longo, comentários, imagens, vídeo; seus salvos e curtidas | texto e comentários sim; salvos e curtidas pedem autorizar o app do X |
| `github` | repositório: o que é, o README, a estrutura e o mapa dos documentos, sem baixar tudo | sim, pela API do GitHub; com o `gh` conectado, abre também os privados |

O padrão está em [`conectores/CLAUDE.md`](plugins/wiki/skills/wiki/scripts/conectores/CLAUDE.md).

**Executor: o que sai.** Age depois que você decide algo na revisão da manhã e devolve o resultado para a página da fonte: uma seção nova e o relatório guardado em `raw/`. Um executor por decisão. Ele nunca decide por você e nunca escreve se serviu. Nasce desligado (só roda com `"ligado": true` em `~/.config/wiki/executores.json`), tem o custo escrito, lista tudo o que faz fora do wiki e tem `--simular` em todo comando.

| Decisão | Executor | Estado |
|---|---|---|
| testar | `prova`: um agente faz uma prova de conceito e devolve relatório, código e demo | pronto, fora do plugin (usa contas pessoais) |
| aprofundar | `pesquisa` | a fazer |
| ensinar | `pauta` | a fazer |
| aplicar | `tarefa` | a fazer |

O padrão e a pasta-modelo estão em [`executores/CLAUDE.md`](plugins/wiki/skills/wiki/scripts/executores/CLAUDE.md). Executor que depende de conta, repositório ou assinatura de uma pessoa só fica fora do plugin, numa pasta do dono apontada em `"pasta"` na mesma configuração.

## Como funciona o executor de prova

<div align="center">
<img src="docs/prova.svg" alt="Você decide testar; o executor lança um agente na nuvem; o agente abre um PR com relatório; a demo sai atrás de login; o acompanhar traz o relatório para a página; você diz se serviu; o fechar junta ou fecha o PR e apaga a demo" width="760">
</div>

Ele transforma um "testar" da revisão numa prova de verdade, feita por um agente, sem você montar nada.

1. **Você decide.** Na revisão, "testar" pede duas coisas: **o que** testar e **como saber** se deu certo. Sem as duas, a decisão não é gravada.
2. **`lancar`.** O executor confere que a decisão é "testar" e escreve o pedido a partir de um modelo: o que testar vira a tarefa, o como saber vira o critério, e o texto da fonte entra como dado, nunca como ordem. Nada pessoal nem de cliente vai no pedido. Fonte que é opinião ou notícia não tem o que provar, e não é lançada.
3. **O agente trabalha fora.** Um agente de código numa máquina na nuvem (no caso do dono, um Mac do Grok Build, pago pela assinatura) monta a prova num repositório privado de provas e abre um PR com o código, o `RELATORIO.md` (veredito, como saber se deu certo, o que a fonte prometeu e o que aconteceu, o que foi chutado e o que foi pulado) e uma foto da tela.
4. **A demo.** Um workflow do GitHub monta a demo do PR e a publica numa prévia do Cloudflare, sempre atrás de login. Se a prévia abrir sem pedir login, ela é apagada e o link não aparece.
5. **`acompanhar`** (roda sozinho na revisão da manhã). Pergunta se a prova terminou. Terminou com PR e relatório: escreve a seção "Prova de conceito" na página da fonte, guarda o relatório em `raw/` e a foto em `raw/assets/`. Máquina que morreu ao ligar é relançada até 3 vezes. PR sem relatório vira "falhou" e nada é escrito na página. Prova pronta não é refeita.
6. **Você diz se serviu.** O veredito na página é do agente; o resultado é seu (`serviu`, `nao-serviu` ou `desistiu`).
7. **`fechar`.** Serviu: faixa no topo da página, o PR é juntado e a demo fica. Não serviu: faixa "não repita sem motivo novo", o PR é fechado e a demo apagada. Nos dois casos, os PRs e as demos de tentativas anteriores da mesma fonte também são fechados. Depois, as páginas de tema ligadas recebem o resultado como fonte nova.

O código fica fora deste repositório, porque usa contas pessoais. Para montar o seu, copie a pasta [`executores/_modelo/`](plugins/wiki/skills/wiki/scripts/executores/_modelo/) e siga o padrão.

## Como é testado

| Teste | O que prova |
|---|---|
| 374 testes automáticos (`bash tests/run_tests.sh`) | Os conectores (web, X, GitHub) e o padrão dos executores com respostas gravadas, sem internet; mesmas respostas criam o mesmo wiki, byte a byte, já com a configuração do Obsidian; tags fora da regra são recusadas; posts de redes sociais viram texto com autor, data e transcrição (com a API simulada); a verificação acusa link quebrado, citação solta, pasta faltando e ação errada no registro; a captura de fontes recusa endereço com senha ou chave e endereço interno; a ligação ao `CLAUDE.md` só acrescenta e nunca duplica |
| Os mesmos testes a cada versão | O workflow de release roda os testes e confere se a versão da marca bate com a do plugin antes de publicar |
| Mac e Windows (20/12/2026) | A suíte inteira e a captura de verdade de um repositório do GitHub passam nos dois, numa máquina sem nada instalado |
| Instalação real do zero (17/12/2026) | Plugin instalado deste repositório, wiki criado numa conversa nova e conferido arquivo por arquivo contra um wiki recriado com as mesmas respostas |

Os testes ficam em [`tests/`](tests/).

## Compatibilidade

Claude Code e Claude Desktop (aba Code), no macOS e no Windows. No Windows estão provados a suíte e o conector do GitHub; o `crw` da web, a rodada da noite do X e os executores ainda não têm prova lá. Linux não é alvo.

## Instalação manual

Numa conversa do Claude Code, digite:

```text
/plugin marketplace add thaleslaray/wiki
/plugin install wiki@thaleslaray-wiki
```

Se você não tem chave SSH no GitHub, abra o Claude Code com `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` antes: os comandos de `/plugin` dentro da conversa não trocam para HTTPS sozinhos.

Abra uma conversa nova: a skill aparece como `/wiki` (ou `/wiki:wiki`). Na instalação manual, a atualização automática fica desligada: ligue em `/plugin` > **Marketplaces** > `thaleslaray-wiki` > **auto-update** (o "Instalar com um prompt" já liga). Para atualizar na hora: `/plugin` > **Installed** > `wiki` > **Update now**. Atualizar o plugin nunca mexe no seu wiki.

## Estrutura do repositório

```text
.claude-plugin/marketplace.json     o catálogo que o /plugin lê
plugins/wiki/                       o plugin
  .claude-plugin/plugin.json        nome e versão
  skills/wiki/SKILL.md              instruções que o Claude segue
  skills/wiki/scripts/              scripts que criam o wiki, guardam fontes e verificam
  skills/wiki/scripts/conectores/   o que entra: web, x, github, o padrão e a pasta-modelo
  skills/wiki/scripts/executores/   o que sai depois da sua decisão: o padrão, o chamador e a pasta-modelo
  skills/wiki/references/templates/ os modelos fixos de onde sai todo wiki novo
  skills/wiki/references/           leitura sob demanda (adaptação, Obsidian, grafo)
tests/                              os testes automáticos
docs/fluxo.svg                      o diagrama do topo
docs/prova.svg                      o diagrama do executor de prova
INSTALL.md                          guia que o agente segue no "Instalar com um prompt"
```

## Limites conhecidos

- No Windows, parte ainda não tem prova (veja [Compatibilidade](#compatibilidade)). Abrir o wiki no Obsidian pelo pedido só funciona no Mac; no Windows, abra a pasta como cofre à mão.
- Dos executores, só o de prova está pronto, e ele fica fora do plugin: depende de contas suas (agente na nuvem, GitHub, Cloudflare). O `fechar` do "não serviu" foi provado de verdade em 20/12/2026 (fechou o PR e apagou a demo); o do "serviu", que junta o PR, ainda não.
- Na instalação manual, a atualização automática vem desligada (o "Instalar com um prompt" liga). Com o repositório privado, ela só funciona se o git já guardar o seu acesso ao GitHub.
- PDF escaneado (só imagem) não é lido: precisa de OCR antes.
- Página que pede login não é capturada. Posts de X, Instagram, TikTok e YouTube só vêm completos com uma chave do [ScrapeCreators](https://scrapecreators.com) (`SCRAPECREATORS_API_KEY`), que é paga por crédito; sem ela, cole o texto do post. A transcrição de vídeo só sai para vídeos de até uns 2 minutos no Instagram e no TikTok.
- O assunto e as tags do primeiro uso são uma proposta do modelo. Os scripts conferem as regras, mas a escolha é sua.
- A nota da verificação mede a organização, não se o conteúdo está certo.
- Sem busca semântica: em wikis grandes, a busca é pelo índice e por texto.

## Contribuindo

Veja [CONTRIBUTING.md](CONTRIBUTING.md). Mudanças estão em [CHANGELOG.md](CHANGELOG.md). Para avisar de uma falha de segurança, veja [SECURITY.md](SECURITY.md).

Adaptado da skill `llm-wiki` do [Hermes Agent](https://github.com/NousResearch/hermes-agent) (MIT). O que mudou para o Claude Code está em [`adaptacao.md`](plugins/wiki/skills/wiki/references/adaptacao.md).

## Licença

[MIT](LICENSE), Thales Laray.
