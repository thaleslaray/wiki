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
  Cite a menor faixa que sustenta a frase; o lint avisa citação acima de ~15 linhas.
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
regra: 1.4   # versão da regra que escreveu a página (o /wiki grava)
# Opcionais:
aliases: [Outro Nome, Sigla]
confidence: high | medium | low
contested: true
contradictions: [outra-pagina]
fontes_por_cima: [raw/articles/fonte.md:120-180]   # só blocos sem conteúdo reutilizável, um a um, com as linhas
escrito_por: ia | dono | ia-revisado        # quem escreveu a página; ia-revisado = o dono leu e aprovou
---
```

O que o agente buscou fora das fontes da página (uma conferência na web, um dado novo) vai num bloco
`> [!research]`, com a data e de onde veio (link, fonte em `raw/` ou página). O lint avisa o bloco sem origem.

`confidence` e `contested` são recomendados em temas opinativos ou que mudam rápido.
O lint lista `contested: true` e `confidence: low` para revisão.

### Fila de decisão (só nas páginas de estudo, em sources/)

Cada fonte nova entra na fila da revisão da manhã (`scripts/wiki_revisao.py`). Na ingestão, o agente grava só
`status: nova`, `sugestao` e `sugestao_motivo`. Quem decide é o dono: `decisao` e o resto são gravados por
`scripts/wiki_decidir.py`, nunca à mão pelo agente.

```yaml
status: nova | revisada
sugestao: guardar | testar | aplicar | ensinar | descartar | aprofundar   # do "Decidir" do Para você
sugestao_motivo: "uma linha"
decisao: guardar | testar | aplicar | ensinar | descartar | aprofundar | depois
decidido_em: AAAA-MM-DD
teste:              # só com decisao: testar
  o_que: "o que vai ser testado"
  como_saber: "como saber se deu certo"
  data: "AAAA-MM-DD"
resultado: "serviu | não serviu | desistiu: nota"
destino: "turma, cliente ou setup"   # obrigatório com aplicar
adiado: 1            # quantas vezes ficou para depois; 3 vezes vira proposta de descarte
proxima_revisao: AAAA-MM-DD   # a fonte guardada volta em 7, 30 e 90 dias
minha_frase: "a frase do dono, com as palavras dele"
posicao: apoia | contesta | complica   # só o dono preenche
```

Fonte que fica `nova` por mais de 7 dias vira `guardar` sozinha (`decisao_auto: true`). Nada é apagado.

### Frontmatter das fontes em raw/

Gerado por `scripts/raw_hash.py stamp`, nunca à mão:

```yaml
---
source_url: https://exemplo.com/artigo
ingested: AAAA-MM-DD
sha256: <hash do corpo, calculado pelo script>
autor: Nome do autor          # só quando a fonte diz
publicado: AAAA-MM-DD         # a data que a fonte diz, não a de hoje
tipo: pagina                  # pagina | post | repositorio | pdf | texto-colado | transcricao
tamanho: 120                  # linhas do corpo, contadas pelo script
completa: sim                 # sim | nao | nao-conferido
motivo_incompleta: "..."      # só com completa: nao
veio_de: https://...          # quando foi baixada a partir de outra (link do post, pasta do Drive)
confiabilidade: media         # alta | media | baixa, pela régua abaixo
---
```

**Confiabilidade da fonte** (régua fixa, aplicada pelo script a partir do `tipo` e da origem, o `source_url`):

- `alta`: documentação oficial (`docs.`, `developer.`, caminho `/docs/`), repositório (GitHub, GitLab) e
  artigo científico (arXiv, DOI, revistas);
- `baixa`: post e rede social (X, Instagram, TikTok, YouTube, LinkedIn, Reddit) e texto colado;
- `media`: o resto (blog, página de notícia, PDF qualquer, transcrição de aula).

Quando a régua erra (um anúncio oficial fora de `docs.`), o dono corrige com `--confiabilidade`.

As linhas de `autor` em diante são a ficha da fonte; o `sha256` cobre só o corpo, então a ficha não o muda.
Fonte antiga sem ficha continua valendo (o lint só avisa, em "Para saber"); `completa: nao` aparece no
lint como decisão: buscar o texto inteiro ou aceitar como está.

## Tag Taxonomy

<!-- 10 a 20 tags do domínio, em minúsculas, sem acento. Formato: "- Grupo: tag1, tag2".
     Toda tag usada numa página precisa estar aqui. Tag nova entra só pelo scripts/wiki_tags.py add. -->

{{TAGS}}

## Page Thresholds

- **Criar página** quando a entidade ou conceito aparece em 2 ou mais fontes, ou é central em uma.
- **Acrescentar a uma página existente** quando a fonte fala de algo já coberto.
- **Não criar página** para menção de passagem, detalhe menor ou assunto fora do domínio.
- **Síntese completa** quando o conceito chega a 3 fontes: a revisão da manhã propõe, e o agente só escreve
  com o sim do dono. Abaixo de 3, a página fica como está.
- **Dividir** a página que passar de ~200 linhas, com links entre as partes. Divida, nunca encurte: nada sai para caber. Conceito com síntese completa
  não divide pelo tamanho: divide quando passa de 40 fontes, com o sim do dono.
- **Arquivar** a página totalmente superada: mover para `_archive/` e tirar do índice.

## Entity Pages

Uma página por entidade relevante: o que é; fatos e datas; relações com outras entidades
(`[[links]]`); fontes.

## Concept Pages

Uma página por conceito: definição; o que se sabe hoje; questões em aberto; conceitos relacionados.

Com 3 fontes ou mais, e o sim do dono, a página ganha a síntese completa, nesta ordem:

1. `## Entendimento atual`: a tese em 2 a 4 frases, o foco, o que já é chão firme e a próxima conexão a
   investigar, e o **quadro atual**: a tabela ou a lista do que existe hoje no tema (as ferramentas, as opções,
   os números), sempre completa. É reescrita no lugar quando uma fonte nova muda o entendimento; o quadro atual
   é atualizado a cada fonte que acrescenta um item ou muda um dado, mesmo quando o efeito é "aprofunda".
2. `## Por fonte`: blocos `### Acréscimos de AAAA-MM-DD`, um por ingestão, que só crescem. São o histórico:
   quem abre a página acha o estado de hoje no quadro atual, não aqui. Cada bloco diz a
   fonte, o que ela trouxe e o efeito no tema: **aprofunda**, **supera**, **reorganiza** ou **não muda**.
3. `## Convergências e divergências`: onde as fontes concordam e onde não.
4. `## Contradições e alertas`: as contradições abertas, com as duas versões, data e fonte.
5. `## Lacunas`: o que o wiki ainda não sabe sobre o tema.
6. `## Fontes`: a lista das fontes, com `[[nome]]` da página de estudo.

A página com a síntese completa leva `sintese: completa` no cabeçalho (cor própria no grafo do Obsidian).

O "Entendimento atual" só muda quando o efeito não é "não muda". Confiança do conceito: `high` só quando
várias fontes concordam e pelo menos uma tem `confiabilidade: alta` na ficha (documentação, artigo, repositório);
`low` com uma fonte só ou só redes sociais; contradição aberta acrescenta `contested: true`. Várias
fontes da mesma origem (o mesmo autor, o mesmo anúncio repetido) contam como uma: repetição não é consenso.

## Comparison Pages

Comparações lado a lado: o que se compara e por quê; dimensões (de preferência em tabela);
veredito ou síntese; fontes.

## Preferências / Não fazer

<!-- Correções do dono que valem para o wiki todo. Regra nova entra só pelo scripts/wiki_regras.py add. -->

## Update Policy

Quando uma informação nova conflita com o que já está no wiki:

1. Confira as datas: a fonte mais nova costuma valer mais.
2. Se a contradição é real, registre as duas posições, com data e fonte. Nunca sobrescreva em silêncio.
3. Marque no frontmatter: `contested: true` e `contradictions: [pagina]`.
4. Quem decide é o dono do wiki: o lint traz a contradição para revisão.
5. Quando a própria fonte mudou e agora diz outra coisa (ou o dono decidiu qual vale), a afirmação antiga
   é **superada**: fica na página, marcada, nunca apagada. Formato fixo, que o lint confere:

   ```
   > [!superada] AAAA-MM-DD
   > Antes: a afirmação antiga.[^3]
   > Agora: a afirmação que a substitui.[^7]
   ```

   A data é a da mudança; `Agora:` traz a nota da fonte nova.
