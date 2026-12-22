# Este diretório é um LLM Wiki

Domínio: {{DOMAIN}}

Antes de qualquer coisa aqui, use a skill `wiki`. Ela manda ler, nesta ordem:
`SCHEMA.md` (regras), `index.md` (os temas) e as últimas entradas do `log.md`.

- `raw/` é imutável: nunca edite uma fonte depois de ingerida.
- `index.md` é gerado por script; não edite à mão. As páginas de `sources/` não estão nele: ache com `wiki_buscar.py`.
- Contradições entre fontes são registradas, nunca resolvidas em silêncio: quem decide é o dono do wiki.
- Em pergunta de fato, diga primeiro o que o wiki registra; o que você conferir fora volta para a página
  com fonte e data, e o que for só memória vai para `## A conferir`.
- Ao terminar uma mudança, salve no histórico local (`wiki_commit.py`). Nunca envie nada para fora.
- Fale com o dono em português simples, sem jargão técnico.
