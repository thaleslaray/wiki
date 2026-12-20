# Executor <nome>

TROQUE: o que este executor faz, em uma ou duas frases, e para qual decisão do dono (testar, aprofundar, ensinar ou aplicar).

## O que acontece

| Comando | O que faz | Escreve onde |
|---|---|---|
| `lancar` | confere a decisão do dono e faz o pedido lá fora | campo `<campo>` no cabeçalho da página; `log.md` |
| `acompanhar` | traz de volta o que terminou | seção `## <seção>` na página; o resultado em `raw/articles/` |
| `estado` | lista os pedidos | nada |

Com `--simular`, nada é gravado e nada sai do computador.

## Custo

TROQUE: o que cada pedido gasta e quanto tempo leva. O mesmo texto do campo `custo` do manifesto.

## O que faz fora do wiki

- TROQUE: cada coisa, em palavras simples. O mesmo do campo `age_fora` do manifesto.

Por isso nasce desligado. O dono liga em `~/.config/wiki/executores.json`:

```json
{"<nome>": {"ligado": true}}
```

## Chaves

| Nome no cofre | Para quê | Como o dono consegue |
|---|---|---|
| TROQUE | TROQUE | TROQUE |

O dono copia a chave e o Claude guarda com `wiki_segredos.py guardar NOME --da-area-de-transferencia`.

## Riscos

- TROQUE: o que pode quebrar (serviço fora do ar, limite de uso) e o que acontece quando quebra.

## Conferir

`python3 executores/doctor.py --executor <nome>` diz se está ligado e o que falta.

## O que foi provado e o que não foi

- TROQUE: cada parte testada de verdade, com a data; e o que ainda não tem prova (ex.: Windows).
