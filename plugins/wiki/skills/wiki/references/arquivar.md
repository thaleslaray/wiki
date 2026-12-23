# Arquivar páginas e trazer de volta

> Parte do manual da skill `wiki`. `$S` (pasta dos scripts) e `$W` (pasta do wiki) são os da entrada (`SKILL.md`):
> defina os dois em todo comando do Bash. Uma "operação N" citada aqui está no arquivo que a tabela da entrada indica.

Para página que o dono não usa mais, conteúdo totalmente superado ou escopo que mudou. **Quem escolhe o que sai é o
dono.** Nunca apague e nunca mova à mão: o `wiki_arquivar.py` move, troca os links, arruma os temas, o índice e o
registro, e se um nome estiver errado não faz nada.

## Arquivar

① **Veja antes o que muda:** `python3 "$S/wiki_arquivar.py" ver pagina-a pagina-b` (muitas páginas: `--lista ARQ`, uma
   por linha). Ele diz quantas páginas mudam e, por tema, quantos trechos vêm só das páginas que saem.
② **Se há trechos, pergunte uma vez** se eles saem também, dizendo quantos e de que temas. Se o dono já disse, não
   pergunte. Trecho que também se apoia numa página que fica não sai.
③ **Arquive:** `python3 "$S/wiki_arquivar.py" tirar pagina-a pagina-b --motivo "..."`, com `--trechos` se o dono quis.
   As fontes ficam em `raw/`; os trechos tirados vão para `_archive/trechos/`.
④ **Com `--trechos`, releia inteiro cada tema da lista** e acerte à mão o que ficou solto: o resumo e a definição que
   ainda anunciam o que saiu, "citado acima", "o outro post", nome que só era apresentado no trecho tirado, seção ou
   tabela que ficou vazia. Não invente texto novo para encher o tema.
   **Aviso de segurança sobre algo que continua no tema não se perde:** se o único alerta sobre uma ferramenta que
   ficou estava num trecho tirado, diga isso ao dono.
⑤ `wiki_lint.py` (nenhum link quebrado) e `wiki_commit.py "archive: <o que saiu>"`.
⑥ Relate: quantas saíram, quantas ficam, os temas que mais encolheram, e que dá para trazer de volta.

## Trazer de volta

`python3 "$S/wiki_arquivar.py" listar` mostra o que está no arquivo; `voltar pagina-a` devolve a página, refaz os links
e a encaixa nos temas em que estava, que ficam marcados para revisar. Os trechos tirados não voltam sozinhos: ele diz
em que arquivo estão, e a explicação do tema é atualizada pela operação 6a. Depois, `wiki_commit.py "update: ..."`.

## Quando um link arquivado reaparece

O `fetch_source.py` devolve `arquivada` com o nome da página. **Não escreva a página de novo:** diga ao dono que ela
está no arquivo e só rode `voltar` com o sim dele. Se o link é só um destino de outro post (`wiki_destinos.py`), leia a
fonte normalmente dentro da página desse post.
