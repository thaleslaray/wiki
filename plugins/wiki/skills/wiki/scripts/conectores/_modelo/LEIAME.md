# Conector <nome>

TROQUE: o que este conector lê, em uma ou duas frases, e de onde vêm os links.

## Ler (`ler.py`)

| Etapa | Caminho, em ordem | Deu certo quando | Custo |
|---|---|---|---|
| Texto | api-publica → servico-pago | o id bate e o texto não vem vazio | grátis / 1 crédito |

Cada etapa sai com um estado (ok, parcial, falhou, pulou), escrito na seção "Captura" da fonte e em
`<wiki>/.wiki/capturas.jsonl`.

## Chaves

| Nome no cofre | Para quê | Como o dono consegue |
|---|---|---|
| `CHAVE_DO_SERVICO_PAGO` | caminho de reserva do texto | TROQUE |

O dono copia a chave e o Claude guarda com `wiki_segredos.py guardar NOME --da-area-de-transferencia`.

## Riscos

- TROQUE: o que pode quebrar (mudança da API, limite de uso, bloqueio) e o que acontece quando quebra.

## Conferir

`python3 conectores/doctor.py --conector <nome>` diz o que está pronto e o que falta; com `--ao-vivo`, lê os
links de `testes/casos.json` de verdade.

## O que foi provado e o que não foi

- TROQUE: cada parte testada de verdade, com a data; e o que ainda não tem prova (ex.: Windows).
