# Segurança

## Como avisar de uma falha

**Não abra issue pública.** Use o botão **Report a vulnerability**, na aba [Security](https://github.com/thaleslaray/wiki/security) deste repositório. A mensagem chega só para o mantenedor.

Diga o que acontece, como reproduzir e qual versão você usa. **Nunca mande senha, chave ou dado de outra pessoa.**

## O que conta como falha

- Um script que manda para fora do computador o conteúdo do wiki, sem a pessoa pedir.
- A captura de fontes aceitando endereço com senha, chave ou token, ou endereço interno da rede (localhost, rede local, metadados de nuvem), ou mandando a chave do ScrapeCreators para outro lugar que não a API dele.
- Um script que escreve fora da pasta do wiki, além da seção Wiki no fim do `~/.claude/CLAUDE.md`.
- Qualquer envio para repositório remoto (`git push`) ou criação de remoto feita pelo plugin.

## O que não conta

- Erro de conteúdo numa página escrita pelo modelo: abra uma issue com o modelo "Aviso de erro".
- Serviço de captura de fora (context.dev, Firecrawl, Exa, ScrapeCreators) fora do ar ou sem créditos.

## Versões cobertas

Só a [versão mais recente](https://github.com/thaleslaray/wiki/releases/latest).
