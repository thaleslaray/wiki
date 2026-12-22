# Obsidian

> Parte do manual da skill `wiki`. `$S` (pasta dos scripts) e `$W` (pasta do wiki) são os da entrada (`SKILL.md`):
> defina os dois em todo comando do Bash. Uma "operação N" citada aqui está no arquivo que a tabela da entrada indica.

### Obsidian

A pasta do wiki já é um cofre (vault) do Obsidian, e o `wiki_init.py` já grava a configuração, a
partir de modelos fixos: anexos vão para `raw/assets/`, links se atualizam quando uma página muda de
nome, e o grafo (Cmd+G) mostra só as páginas, sem as fontes de `raw/` nem os arquivos de controle,
com uma cor por pasta (conceitos, entidades, comparações, perguntas) e setas.

- **Abrir:** quando a pessoa pedir para abrir o wiki no Obsidian, rode
  `python3 "$S/wiki_obsidian.py" abrir` e repita o que ele disser. Nunca abra o Obsidian de outro jeito
  nem descreva menus de cabeça: os nomes dos menus mudam entre versões.
- **Wiki criado antes dessa configuração** (ou se a pessoa estragou o grafo): `wiki_obsidian.py conferir`
  diz o que falta; com o sim da pessoa, `wiki_obsidian.py aplicar` cria o que falta e acrescenta o que
  falta sem mudar nada que já existe, e `aplicar --grafo-padrao` troca o grafo pelo do modelo, guardando
  o antigo em `graph.json.antes`. Com o Obsidian aberto, diga para fechar (Cmd+Q) e abrir de novo.
- **Nunca edite à mão** os arquivos de `.obsidian/`.
- **Com o Obsidian aberto, mudar `.obsidian/` não adianta:** ele grava por cima a configuração que tem na
  memória. Feche o Obsidian (com o sim do dono) antes do `wiki_obsidian.py aplicar` e abra depois com `abrir`.
- Sincronização entre máquinas e o Obsidian sem interface (servidores): `references/obsidian.md`.
