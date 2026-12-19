<div align="center">

# wiki

**Um wiki de estudo que o Claude escreve e mantém para você: você manda as fontes, ele guarda o original, liga as páginas e responde dizendo de onde veio cada coisa.**

[![Versão](https://img.shields.io/badge/vers%C3%A3o-1.5.0-blue)](CHANGELOG.md)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-plugin-d97757)](#instalação-manual)
[![Python](https://img.shields.io/badge/python-3-3776ab)](https://www.python.org)
[![Sistemas](https://img.shields.io/badge/testado%20no-macOS-lightgrey)](#compatibilidade)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

<img src="docs/fluxo.svg" alt="Você manda um link, PDF ou aula; o /wiki guarda o original e escreve as páginas; tudo fica em ~/workspace/wiki; você pergunta e a resposta vem com a fonte e a linha" width="760">

</div>

<details>
<summary>Sumário</summary>

- [Por que usar](#por-que-usar)
- [Aviso de risco](#aviso-de-risco)
- [Instalar com um prompt](#instalar-com-um-prompt)
- [Uso](#uso)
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

## Como é testado

| Teste | O que prova |
|---|---|
| 110 testes automáticos (`bash tests/run_tests.sh`) | Mesmas respostas criam o mesmo wiki, byte a byte, já com a configuração do Obsidian; tags fora da regra são recusadas; posts de redes sociais viram texto com autor, data e transcrição (com a API simulada); a verificação acusa link quebrado, citação solta, pasta faltando e ação errada no registro; a captura de fontes recusa endereço com senha ou chave e endereço interno; a ligação ao `CLAUDE.md` só acrescenta e nunca duplica |
| Os mesmos testes a cada versão | O workflow de release roda os testes e confere se a versão da marca bate com a do plugin antes de publicar |
| Instalação real do zero (17/12/2026) | Plugin instalado deste repositório, wiki criado numa conversa nova e conferido arquivo por arquivo contra um wiki recriado com as mesmas respostas |

Os testes ficam em [`tests/`](tests/).

## Compatibilidade

Claude Code e Claude Desktop (aba Code), no macOS. Linux e Windows ainda não foram testados.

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
  skills/wiki/references/templates/ os modelos fixos de onde sai todo wiki novo
  skills/wiki/references/           leitura sob demanda (adaptação, Obsidian, grafo)
tests/                              os testes automáticos
docs/fluxo.svg                      o diagrama do topo
INSTALL.md                          guia que o agente segue no "Instalar com um prompt"
```

## Limites conhecidos

- Testado só no macOS. Abrir o wiki no Obsidian pelo pedido só funciona no Mac; nos outros sistemas, abra a pasta como cofre à mão.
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
