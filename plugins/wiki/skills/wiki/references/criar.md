# Criar o wiki

> Parte do manual da skill `wiki`. `$S` (pasta dos scripts) e `$W` (pasta do wiki) são os da entrada (`SKILL.md`):
> defina os dois em todo comando do Bash. Uma "operação N" citada aqui está no arquivo que a tabela da entrada indica.

## Criar o wiki

A estrutura é sempre a mesma e quem escreve é o script. **Na criação, nunca escreva nem edite à mão
`SCHEMA.md`, `index.md`, `log.md`, `CLAUDE.md` ou `.gitignore`**, nem crie pastas: se um script recusar,
corrija o que ele disse e rode de novo.

1. Se a pessoa não disse outro lugar, o wiki fica em `~/workspace/wiki`.
2. Rode `python3 "$S/wiki_init.py"`. Ele cria as pastas e os arquivos a partir dos modelos fixos, confere
   que nada faltou e salva no histórico. Se terminar com erro, mostre a mensagem e pare.
3. Pergunte o **assunto** do wiki, em uma pergunta. Se a pessoa já disse nesta conversa, ou se as instruções
   do Claude dela dizem, proponha esse texto e peça só um "sim".
4. Proponha as **tags**: de 10 a 20, em 3 a 6 grupos, tiradas do assunto e do que a pessoa estuda.
   Minúsculas, sem acento, palavras ligadas por hífen (`trafego-pago`). Não inclua o grupo Meta: o
   script coloca sozinho. Antes de perguntar, rode `python3 "$S/wiki_ligar.py"`: ele não muda nada,
   só diz se o wiki já está ligado às instruções globais do Claude (`~/.claude/CLAUDE.md`).
   - Se disser `já ligado`, pergunte só: "Posso gravar essas tags?".
   - Se disser `falta ligar`, faça **uma pergunta só**: "Posso gravar essas tags e ligar o wiki às suas
     instruções do Claude? Isso acrescenta uma seção no fim do `~/.claude/CLAUDE.md`, para o Claude
     consultar o wiki em qualquer pasta, sem mexer no resto do arquivo."

   Ajuste o que a pessoa pedir e pergunte de novo. Um "sim" vale só para o que estava na pergunta.
5. Grave com o script, numa linha só, grupos separados por ponto e vírgula:
   `python3 "$S/wiki_config.py" --domain "o assunto" --tags "IA: ia, agentes, claude; Marketing: seo, copywriting"`.
   Se ele recusar as tags, corrija o que ele apontou e rode de novo.
6. **Ligar o wiki ao Claude**, só se a pessoa disse sim a isso na pergunta do passo 4:
   `python3 "$S/wiki_ligar.py" --apply`. O script escolhe sozinho o texto fixo: se as instruções já falam
   do cérebro (`~/workspace/brain`), entra a versão que diz que um "guarda isso" sem falar do wiki
   continua indo para o cérebro; senão, a versão simples. Ele só acrescenta no fim e confere.
   - **Nunca** escreva nem edite à mão o `~/.claude/CLAUDE.md`: nem a seção Wiki, nem a do cérebro, nem
     outra. Se a pessoa quiser outra divisão entre o wiki e o cérebro, mostre o texto e só mude com um
     novo sim dela.
   - Se a pessoa disse não, não ligue e diga que basta pedir "liga o wiki às minhas instruções" depois.
   - Se o script falhar, não diga que ligou: mostre a mensagem.
7. Rode `python3 "$S/wiki_lint.py"` e confira que não há nada em "Corrigir primeiro" nem em "Avisos".
7b. **Preparo:** rode `python3 "$S/wiki_preparar.py"` e mostre o resumo. Se ele listar algo em "Precisa de você",
   peça ao dono só o primeiro item, siga o "Como" dele e rode de novo. Chave nunca pelo chat (veja "Chaves e
   senhas"). Item `opcional` não se pede: só se diz que existe. Também quando o dono perguntar se está tudo pronto.
7c. **O que dá para ligar** (o passo depois da instalação; o dono não sabe o que existe): rode
   `python3 "$S/wiki_configurar.py"` e mostre a saída como está, com as **três partes**: o que o wiki lê sem
   configurar nada, o que **já está ligado** neste computador (um conector ou executor por linha) e o que dá para
   ligar. Não resuma nem corte a parte do que já está ligado: é ela que mostra ao dono o que foi configurado.
   Faça **uma pergunta só**: "Quer ligar algum? Diga os
   números, ou 'depois'." Para cada número escolhido, um por vez: siga o LEIAME do conector (ou do executor), mostre o
   comando antes de rodar, peça o sim de novo para ação em nome do dono e para executor (que agem fora do wiki), e
   chave nunca pelo chat. No fim, rode o `wiki_preparar.py` e diga o que ficou pronto. "Depois" não se pergunta de
   novo; o dono pede quando quiser ("o que dá para ligar no meu wiki?").
8. **Aviso final**, curto: a pasta do wiki; o assunto e as tags; se ficou ligado às instruções do Claude
   (ligou agora, já estava ligado, ou a pessoa preferiu não ligar);
   que está salvo no histórico local e nada foi enviado para fora. Depois sugira 2 ou 3 primeiras fontes
   concretas, ligadas ao assunto, e diga como mandar: "guarda isso no wiki: <link>". Diga também que o
   wiki já vem configurado para o Obsidian e que basta pedir "abre o wiki no Obsidian".

Acrescentar uma tag nova é automático, pelo `wiki_tags.py add` (ver Ingest ④). Mudar o assunto, ou tirar,
renomear e juntar tags de um wiki que já está `pronto`, é decisão da pessoa: proponha a mudança e só
aplique com o sim dela, nas páginas e no `SCHEMA.md`, registrando `update` no `log.md`.

Se a pessoa pedir para ligar o wiki às instruções do Claude depois ("liga o wiki às minhas instruções"),
rode `wiki_ligar.py`, mostre o que ele diz, peça o sim e só então rode `wiki_ligar.py --apply`.
