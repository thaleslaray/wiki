# Todos os scripts

> Parte do manual da skill `wiki`. `$S` (pasta dos scripts) e `$W` (pasta do wiki) são os da entrada (`SKILL.md`):
> defina os dois em todo comando do Bash. Uma "operação N" citada aqui está no arquivo que a tabela da entrada indica.

| Script | Para quê |
|---|---|
| `wikilib.py --status` | diz o estado do wiki: `criar`, `configurar`, `pronto` ou `ocupada`, e a pasta |
| `wiki_init.py` | cria o wiki a partir dos modelos fixos, sempre igual; confere a estrutura e salva no histórico; recusa pasta que já tem wiki ou outras coisas |
| `wiki_tags.py list \| add "Grupo" tag` | mostra a lista de tags e o uso de cada uma; `add` é o único jeito de criar tag nova: confere o formato, recusa tag repetida ou parecida com uma da lista e registra no `log.md` |
| `wiki_obsidian.py conferir \| aplicar \| abrir` | confere e completa a configuração do Obsidian do wiki (sem mudar o que já existe) e abre o cofre no Obsidian, no Mac |
| `wiki_cobertura.py [FONTE...] [--rasas]` | mostra, por fonte, quantas linhas e citações ela tem nas páginas e marca as lidas por cima (150+ linhas, no máximo 1 citação) |
| `wiki_ligar.py [--apply]` | diz se o wiki está ligado às instruções globais do Claude; com `--apply`, acrescenta a seção Wiki de texto fixo (versão com ou sem o cérebro), sem mexer no resto |
| `wiki_config.py --domain "..." --tags "Grupo: a, b; ..."` | grava o assunto e as tags num wiki recém-criado; confere as tags (10 a 20, minúsculas, sem acento, sem repetição) e recusa wiki já configurado |
| `fetch_source.py URL [URL...] \| --lista ARQ` | captura uma ou várias URLs em `raw/` pelo caminho mais fiel, em paralelo, e carimba o hash; posts de X, Instagram, TikTok e YouTube vão pelo ScrapeCreators quando há a chave; recusa URL com credencial ou endereço interno |
| `wiki_destinos.py FONTE... [--lista ARQ] [--json] \| --carimbar RESULTADO.json` | o plano dos destinos: os links que cada post aponta, com a origem e o estado (a baixar ou já estava; sem teto: todos os links são lidos) e os créditos estimados; `--lista` grava a lista para o `fetch_source.py`; `--carimbar` grava o `veio_de` dos baixados e faz a conta do relatório |
| `raw_hash.py stamp ARQ [--url URL] [--autor --publicado --tipo --completa --motivo --veio-de]` | grava `source_url`, `ingested` e `sha256` no frontmatter de uma fonte em `raw/`, e a ficha (autor, data de publicação, tipo, tamanho, completa, `veio_de`) |
| `raw_hash.py check DIR --url URL` | antes de reingerir: diz `new`, `unchanged` ou `changed` |
| `raw_hash.py numbered ARQ [--from N --to M]` | mostra a fonte com o número de cada linha, para citar com `[^n]: raw/...:N-M` |
| `wiki_citations.py PAGINA... \| --sample 10` | põe cada afirmação citada ao lado das linhas que ela cita, para conferir |
| `wiki_interesses.py` | domínio, o que entrou por último, tags e páginas recentes: a base do "Para você" |
| `wiki_revisao.py [--semana]` | monta a revisão da manhã (testes em aberto, até 10 fontes novas, as que voltam, temas que cresceram) e grava os números em `.wiki/`; com `--semana`, o placar dos últimos 7 dias |
| `wiki_decidir.py --lote "1 guardar; 2 testar o_que='...' como_saber='...'"` | grava as decisões do dono no cabeçalho das fontes e no `log.md`; recusa o lote inteiro se uma parte estiver errada |
| `wiki_testar.py LINK-OU-PÁGINA [--simular]` | "testa isso": escreve a página (se faltar), o que testar e como saber, e lança o executor de testar; o Claude que escreve roda sem nenhuma ferramenta |
| `conectores/x/gatilho.py ligar\|desligar\|estado\|testar ID` | salvar + curtir o mesmo post no X lança o teste na rodada da noite; nasce desligado |
| `executores/vigia.py agendar\|desagendar\|rodar` | busca sozinho o resultado do que foi lançado e avisa na tela (Mac) |
| `executores/doctor.py --ligados` e `executores/rodar.py NOME COMANDO` | os executores que o dono ligou (o que age depois de uma decisão: prova de conceito, pesquisa, pauta, tarefa) e o chamador deles; executor desligado não roda |
| `wiki_index.py` | reconstrói o `index.md`, o mapa curto: temas (com o número de fontes), entidades, comparações e respostas guardadas. As páginas de estudo não entram: ache com a busca (`--check` só confere) |
| `wiki_buscar.py "palavras" [-n 10]` | **a busca do wiki todo**: título, resumo, tags, texto e, com mais peso, os apelidos de cada página; `--vizinhas PAGINA` mostra as páginas ligadas a ela; `--tema PAGINA` diz em que temas uma página de estudo se encaixa |
| `wiki_apelidos.py faltam \| gravar ARQ.json` | lista as páginas de estudo sem apelidos e grava os apelidos de várias de uma vez, conferindo antes |
| `wiki_lint.py [--json]` | todas as checagens de forma do lint; não altera nada |
| `wiki_graph.py edges\|paths A B\|neighbors A\|aliases` | modo grafo: tabela de arestas e caminhos de até 2 saltos |
| `wiki_commit.py "mensagem" [--so ARQ ...]` | salva um ponto no histórico do git local (cria o repositório se faltar); com `--so`, só os arquivos dados; nunca envia nada para fora |
| `wiki_preparar.py [--sem-rede] [--conector x]` | o preparo: confere, testando de verdade, o que cada conector e executor precisa (programa, chave, autorização, extensão do Chrome, rodada da noite) e diz o que precisa do dono, um item por vez; nunca mostra o valor de uma chave |
| `wiki_configurar.py [--todos]` | o cardápio: o que o wiki já lê sem configurar nada e, numerado, o que dá para ligar (trazer sozinho os salvos, ações em nome do dono, programas, reservas pagas, rodada da noite, executores), cada um com o ganho, o custo e o que o dono faz; não grava nada |
| `wiki_arquivar.py ver \| tirar \| voltar \| listar` | arquiva as páginas que o dono não usa mais, com os links e os temas arrumados, e as traz de volta; `--trechos` tira também dos temas o que vinha só delas |
| `wiki_temas.py propor \| listar \| aprovar \| juntar \| cortar` | temas propostos: o agente propõe um tema pelo que as fontes ensinam; o dono aprova, junta, renomeia ou corta na revisão; aprovado, nasce pendente e o agente escreve a página de conceito (operação 6a) |
| `wiki_sintese.py origens \| gabarito \| registrar \| prova \| aplicar \| renumerar \| avaliacao TEMA` | a prova da síntese: origens independentes, perguntas-gabarito com a fonte de cada resposta, os testes dos agentes (gabarito, citações, revisor), a estrutura e a avaliação do dono; `aplicar` põe a explicação aprovada na página só se a prova passar; só a síntese que passou vai ao dono |
| `wiki_segredos.py listar \| cofre` | o cofre do wiki: diz quais chaves existem e onde (Chaves do macOS, Gerenciador de Credenciais do Windows, secret-tool no Linux, ou arquivo protegido), nunca o valor |
| `conectores/processar.py [--so-ver]` | o "processa": puxa o que há de novo em todos os serviços conectados e lista o que espera virar página |
| `conectores/doctor.py [--conector x] [--ao-vivo] [--resumo]` | o que cada conector tem pronto, o que falta e quanto cada caminho acertou |
| `conectores/CLAUDE.md` e `conectores/_modelo/` | o padrão dos conectores e a pasta de onde um conector novo parte; leia antes de criar ou mudar um |
