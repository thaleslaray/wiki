# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), versões [SemVer](https://semver.org/lang/pt-BR/).

## 1.0.2 (17/12/2026)
- **Tag nova pelo script:** `wiki_tags.py add` é o único jeito de criar tag; recusa tag repetida ou parecida com uma da lista e registra no `log.md`. A tag nova aparece no resumo de cada fonte guardada.
- **Lista de tags grande:** a verificação pede para juntar tags quando a lista passa de 30.

## 1.0.1 (17/12/2026)
- **Ligação às instruções do Claude por script:** `wiki_ligar.py` acrescenta a seção Wiki ao `~/.claude/CLAUDE.md` com texto fixo, em versão com ou sem o cérebro (`~/workspace/brain`), só no fim e só depois do sim da pessoa.
- **Uma pergunta só:** a permissão para ligar vem junto com a pergunta das tags.

## 1.0.0 (17/12/2026)
- **Primeira versão como plugin:** a skill `/wiki`, adaptada da `llm-wiki` do Hermes Agent.
- **Criação determinística:** `wiki_init.py` cria a estrutura a partir de modelos fixos e `wiki_config.py` grava o assunto e as tags, conferindo as regras.
- **Verificação:** acusa pasta ou arquivo faltando, wiki sem assunto e tags, e ação fora da lista no `log.md`.
