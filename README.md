# wiki

Um wiki de estudo que o Claude escreve e mantém para você, no padrão
[LLM Wiki de Andrej Karpathy](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f).

Você manda as fontes (links, PDFs, transcrições de aula, posts). O Claude guarda o original, escreve
páginas sobre cada ferramenta, pessoa e conceito, liga as páginas entre si e anota quando duas fontes
discordam. Depois você pergunta "o que eu salvei sobre X?" e ele responde a partir do que você leu, citando
de onde veio cada coisa.

Tudo fica em arquivos markdown na pasta `~/workspace/wiki`, no seu computador. Abre no Obsidian. Nada é
enviado para fora: o histórico de mudanças fica num git local.

## Instalar

Numa conversa do Claude Code, digite:

```
/plugin marketplace add thaleslaray/wiki
/plugin install wiki@thaleslaray-wiki
```

Depois abra uma conversa **nova** e digite `/wiki`. Na primeira vez ele:

1. cria a pasta `~/workspace/wiki`, sempre com a mesma estrutura;
2. pergunta o assunto do seu wiki e propõe as tags;
3. pede permissão para avisar as instruções do Claude de que o wiki existe, para ele consultar o wiki em
   qualquer pasta.

A partir daí é só usar: "guarda isso no wiki: <link>", "o que eu tenho sobre X?", "verifica o wiki".

## Receber as atualizações

Plugins de fora da loja oficial não se atualizam sozinhos. Para ligar a atualização automática:
`/plugin` → aba **Marketplaces** → `thaleslaray-wiki` → ligar **auto-update**.

Para atualizar na hora: `/plugin` → aba **Installed** → `wiki` → **Update now**.

Atualizar o plugin nunca mexe no seu wiki: só troca as instruções e os scripts.

## Precisa ter

- Claude Code.
- Python 3 e git. No Mac, se faltar, o próprio sistema oferece instalar quando o comando roda
  (ou rode `xcode-select --install` no Terminal).

## O que tem aqui

- `plugins/wiki/skills/wiki/SKILL.md`: as instruções que o Claude segue.
- `plugins/wiki/skills/wiki/scripts/`: os scripts que criam o wiki, guardam as fontes, montam o índice e
  verificam a organização. Só usam a biblioteca padrão do Python.
- `plugins/wiki/skills/wiki/references/templates/`: os modelos fixos de onde sai todo wiki novo.
- `tests/`: a bateria de testes (`bash tests/run_tests.sh`).

## Origem

Adaptado da skill `llm-wiki` do [Hermes Agent](https://github.com/NousResearch/hermes-agent) (MIT), com
o que mudou para o Claude Code descrito em `plugins/wiki/skills/wiki/references/adaptacao.md`.
