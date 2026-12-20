# A revisão mostra o resultado de qualquer executor, não só da prova

Status: ready-for-agent

## O que é

`wiki_revisao.py` hoje só conhece o campo `prova` ("Prova de conceito pronta…", teste 170b). Com o segundo executor, a revisão passa a ler o campo e o nome de cada executor pelo manifesto (`campo`, `secao`) e mostra o estado (`rodando`, `pronta`, `falhou`) e o veredito de qualquer um.

## Pronto quando

O texto da prova continua igual (170b passa sem mudar) e um executor de teste com outro campo aparece na revisão.

## Como medir

Testes automáticos.

Blocked by: executores/01

## Comments
