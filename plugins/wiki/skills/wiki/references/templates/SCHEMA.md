# Wiki Schema

> Regras deste wiki. O agente lê este arquivo no começo de toda sessão.
> Os títulos de seção ficam em inglês porque os scripts os procuram pelo nome.

## Domain

{{DOMAIN}}

Idioma das páginas: português do Brasil. Nomes próprios, código, URLs e títulos
de obras ficam no original. Fontes em outro idioma são resumidas em português.

## Conventions

- Nome de arquivo: minúsculas, hífens, sem acento e sem espaço (`gestao-de-trafego.md`).
  O título com acento vai no `title:`.
- Toda página começa com o frontmatter YAML abaixo.
- Links entre páginas com `[[nome-do-arquivo]]` ou `[[nome-do-arquivo|texto]]`; no mínimo 2 links de saída por página.
- Nunca escreva `[[...]]` dentro de código como exemplo: o lint ignora, mas o Obsidian não.
- Ao atualizar uma página, sempre mude `updated`.
- `index.md` é gerado por `scripts/wiki_index.py` a partir do `summary:`. Não edite à mão.
- Toda ação entra no `log.md`.
- **Proveniência:** em páginas que juntam 3 ou mais fontes, termine cada parágrafo que vem
  de uma fonte específica com uma nota de rodapé, `[^1]`, e ponha no fim da página
  `[^1]: raw/articles/arquivo.md:INÍCIO-FIM` (linhas do arquivo, contadas com `scripts/raw_hash.py numbered`).
  A forma antiga, `^[raw/articles/arquivo.md:INÍCIO-FIM]` no meio do texto, ainda vale, mas atrapalha a leitura.
  Em página de fonte única, o campo `sources:` basta, menos na página de estudo de uma fonte (`sources/`),
  que cita cada parágrafo com as linhas.

## Frontmatter

```yaml
---
title: Título da Página
created: AAAA-MM-DD
updated: AAAA-MM-DD
type: entity | concept | comparison | query | summary
tags: [da taxonomia abaixo]
sources: [raw/articles/nome-da-fonte.md]
summary: Uma linha que diz do que a página trata (vai para o index.md).
# Opcionais:
aliases: [Outro Nome, Sigla]
confidence: high | medium | low
contested: true
contradictions: [outra-pagina]
fontes_por_cima: [raw/articles/fonte.md]   # fontes longas usadas só em parte, de propósito
---
```

`confidence` e `contested` são recomendados em temas opinativos ou que mudam rápido.
O lint lista `contested: true` e `confidence: low` para revisão.

### Frontmatter das fontes em raw/

Gerado por `scripts/raw_hash.py stamp`, nunca à mão:

```yaml
---
source_url: https://exemplo.com/artigo
ingested: AAAA-MM-DD
sha256: <hash do corpo, calculado pelo script>
---
```

## Tag Taxonomy

<!-- 10 a 20 tags do domínio, em minúsculas, sem acento. Formato: "- Grupo: tag1, tag2".
     Toda tag usada numa página precisa estar aqui. Tag nova entra só pelo scripts/wiki_tags.py add. -->

{{TAGS}}

## Page Thresholds

- **Criar página** quando a entidade ou conceito aparece em 2 ou mais fontes, ou é central em uma.
- **Acrescentar a uma página existente** quando a fonte fala de algo já coberto.
- **Não criar página** para menção de passagem, detalhe menor ou assunto fora do domínio.
- **Dividir** a página que passar de ~200 linhas, com links entre as partes.
- **Arquivar** a página totalmente superada: mover para `_archive/` e tirar do índice.

## Entity Pages

Uma página por entidade relevante: o que é; fatos e datas; relações com outras entidades
(`[[links]]`); fontes.

## Concept Pages

Uma página por conceito: definição; o que se sabe hoje; questões em aberto; conceitos relacionados.

## Comparison Pages

Comparações lado a lado: o que se compara e por quê; dimensões (de preferência em tabela);
veredito ou síntese; fontes.

## Update Policy

Quando uma informação nova conflita com o que já está no wiki:

1. Confira as datas: a fonte mais nova costuma valer mais.
2. Se a contradição é real, registre as duas posições, com data e fonte. Nunca sobrescreva em silêncio.
3. Marque no frontmatter: `contested: true` e `contradictions: [pagina]`.
4. Quem decide é o dono do wiki: o lint traz a contradição para revisão.
