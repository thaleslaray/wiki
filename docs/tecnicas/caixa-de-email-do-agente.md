# Técnica: caixa de e-mail do agente (um endereço por tarefa, na Cloudflare)

Para quando um agente precisa **receber e-mail** em nome do dono sem usar o e-mail pessoal dele: cadastro em
material ("comenta EU QUERO", formulário de lead), confirmação de inscrição, código de verificação, newsletter
que se quer ler uma vez. Construída em 19/12/2026 para o post isca do conector do X.

## A ideia em uma frase

Para cada tarefa, o agente cria um endereço novo no domínio do dono (`isca-2133@dominio.com`) que entrega a um
programa na Cloudflare; o programa guarda os e-mails por um tempo; o agente lê por uma chave e, terminado o
serviço, apaga os e-mails e, dias depois, o endereço.

## Por que assim

| Escolha | Motivo |
|---|---|
| Domínio do dono, não serviço de e-mail temporário | Formulários bloqueiam e-mail descartável **pelo domínio** (listas com 9 mil+ domínios). Domínio próprio não está nessas listas |
| Um endereço por tarefa | Cada e-mail já chega separado; dá para apagar só aquele; a newsletter do autor nunca chega ao e-mail do dono |
| Regra por endereço, não "pega-tudo" | Não mexe no e-mail que o domínio já recebe (endereços de verdade continuam iguais) |
| Cloudflare Email Routing + Worker + KV | Receber é grátis e ilimitado; o plano grátis de Workers e KV basta |
| O Worker guarda o e-mail **bruto**; quem entende é o script local | Worker pequeno, sem dependências; o Python lê com a biblioteca padrão (`email`) |
| Chave do Worker no cofre do dono | O endereço de leitura é público na internet; sem a chave, responde 401 |

## Ciclo de vida

| O quê | Onde | Até quando |
|---|---|---|
| Endereço (`isca-<id>@`) | regra do Email Routing → Worker | apagado depois de 7 dias (o que chegar depois volta como "inexistente", o que descadastra da lista) |
| E-mail recebido | KV da Cloudflare, bruto | apagado logo que o material entra no wiki; se nada acontecer, expira sozinho em 30 dias |
| Material (link do e-mail ou anexo) | `raw/` do wiki, ligado ao post de origem | para sempre |

## Peças

| Peça | Arquivo | O que faz |
|---|---|---|
| Worker | `plugins/wiki/skills/wiki/scripts/conectores/x/caixa-cloudflare/src/index.ts` | `email()`: guarda o bruto no KV (`m:<endereço>:<hora>`, 30 dias, até 10 MB). `fetch()`: `GET /caixa/<endereço>` devolve os brutos em base64; `DELETE` apaga. Exige `Authorization: Bearer <TOKEN>` |
| Configuração do Worker | `caixa-cloudflare/cloudflare.config.ts` | nome `wiki-caixa`, KV `CAIXA`, segredo `TOKEN` |
| Cliente | `conectores/x/caixa.py` | `criar(id)` cria a regra pelo `cf`; `mensagens(endereço, com_anexos)` lê e entende os e-mails; `anexos_do_bruto`; `limpar`; `apagar(regra)` |
| Anexos | `fetch_source.guardar_arquivo` | guarda no `raw/` um arquivo que já está na mão (PDF, Word, texto, imagem) |
| Uso | `conectores/x/isca.py` | no cadastro, usa a caixa quando está pronta (senão, o Gmail do dono, só leitura); apaga endereços vencidos a cada rodada |
| Configuração do dono | `~/.config/wiki/conectores.json` | `{"x": {"caixa": {"url", "dominio", "worker", "dias_do_endereco"}}}` |
| Chave | cofre do wiki | `CAIXA_EMAIL_TOKEN` |

## Montar do zero (uma vez)

1. Um domínio com DNS na Cloudflare e **Email Routing ligado** (MX da Cloudflare).
2. Publicar o Worker (cria o KV sozinho), com uma chave aleatória como segredo:
   ```bash
   cd plugins/wiki/skills/wiki/scripts/conectores/x/caixa-cloudflare && npm i && npx cf deploy --secrets-file segredo.json
   ```
   `segredo.json` = `{"TOKEN": "<chave>"}`, gerado e apagado na hora; a mesma chave vai para o cofre como
   `CAIXA_EMAIL_TOKEN`.
3. Pôr a URL do Worker e o domínio em `conectores.json` (`x.caixa`).
4. Conferir: `python3 conectores/x/caixa.py pronta`.

## Testar

```bash
python3 conectores/x/caixa.py criar teste1          # cria isca-teste1@<domínio>
# mande um e-mail com um link para esse endereço
python3 conectores/x/caixa.py ler isca-teste1@<domínio>
python3 conectores/x/caixa.py limpar isca-teste1@<domínio>
python3 conectores/x/caixa.py apagar <regra>
```

## Limites e cuidados

- O Email Routing aceita até **200 regras por domínio**: por isso os endereços são apagados em 7 dias.
- Sem a CLI `cf` autenticada no computador, `criar` e `apagar` falham (a leitura continua funcionando).
- **Anexos** são guardados no `raw/`, ligados ao post: PDF (o `.pdf` e o texto, pelo `pdftotext`), Word (`.docx`),
  texto, Markdown, HTML e imagens. Imagens menores que 5 KB (logos de assinatura) são ignoradas. Outros tipos
  (zip, planilha) são recusados com o motivo. PDF escaneado (sem texto) também é recusado: leia com o Read.
- Remetente que exige responder o e-mail (não só clicar) não é atendido: a caixa só recebe.
- Para quem não tem Cloudflare (alunos): serviço pronto para agentes, como o AgentMail (3 caixas grátis), com
  domínio próprio se possível. Comparação em `~/pesquisas/pesquisa-email-para-agentes-2026-12-19.md`.

## Reaproveitar em outra tarefa

Troque o prefixo (`isca-`) e o gatilho: qualquer fluxo que precise "receber um e-mail e extrair um link ou um
código" usa as mesmas quatro funções de `caixa.py`. O Worker não sabe nada do post isca.
