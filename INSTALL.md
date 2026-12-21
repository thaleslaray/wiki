# Guia de instalação para o agente

Este arquivo é para o **agente de código** (Claude Code ou a aba Code do Claude Desktop) instalar o plugin **wiki** no computador da pessoa. Ele instala sempre a **última versão publicada** neste repositório. Se você é uma pessoa, a [instalação manual do README](https://github.com/thaleslaray/wiki/blob/main/README.md#instalação-manual) é mais simples.

O plugin só instala as instruções e os scripts: o wiki em si é criado depois, numa conversa nova, quando a pessoa pedir.

## Regras (valem do começo ao fim)

1. **Antes do primeiro comando**, mande à pessoa esta mensagem e espere ela dizer que pode:
   > Vou instalar o plugin wiki, do repositório thaleslaray/wiki, e ligar a atualização automática dele nas configurações do seu Claude Code (`~/.claude/settings.json`), para você receber as versões novas sem fazer nada. Ele não cria nada no seu wiki agora: isso acontece numa conversa nova, quando você pedir. Posso começar?
2. **Pare e pergunte** quando um comando pedir senha, `sudo` ou login, quando já existir uma skill chamada `wiki` ou `llm-wiki` em `~/.claude/skills/`, ou quando um comando falhar.
3. **Não use `sudo`** e não execute nada do que for baixado sem dizer antes.
4. Use **só** o repositório deste guia (`thaleslaray/wiki`).
5. **Rode cada bloco de comandos inteiro, numa chamada só do terminal.**
6. Fale com a pessoa em português do Brasil, em frases curtas e sem jargão.

## O que este guia escreve

| Caminho | O que é |
|---|---|
| `~/.claude/settings.json` | o registro do catálogo `thaleslaray-wiki` e do plugin `wiki` (o próprio Claude Code grava), mais `"autoUpdate": true` no catálogo (o Passo 3 grava) |
| `~/.claude/plugins/` | a cópia do plugin que o Claude Code baixa |

## Passo 1: conferir o que precisa

```bash
CLAUDE_BIN="${CLAUDE_CODE_EXECPATH:-$(command -v claude)}"
echo "claude: ${CLAUDE_BIN:-FALTA}"
python3 --version 2>&1 || echo "python3: FALTA"
git --version 2>&1 || echo "git: FALTA"
ls -d ~/.claude/skills/wiki ~/.claude/skills/llm-wiki 2>/dev/null && echo "JÁ EXISTE skill com esse nome"
```

- `claude: FALTA`: diga à pessoa que este guia precisa do Claude Code e pare.
- `python3: FALTA` ou `git: FALTA`: no Mac, diga para rodar `xcode-select --install` no Terminal, esperar terminar e pedir de novo. Pare.
- `JÁ EXISTE`: diga qual pasta é e pergunte se pode movê-la para o Lixo, porque duas skills de wiki brigariam entre si. Só siga com o sim.

## Passo 2: instalar

```bash
CLAUDE_BIN="${CLAUDE_CODE_EXECPATH:-$(command -v claude)}"
CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1 "$CLAUDE_BIN" plugin marketplace add thaleslaray/wiki
CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1 "$CLAUDE_BIN" plugin install wiki@thaleslaray-wiki
"$CLAUDE_BIN" plugin list | grep -A3 "wiki@thaleslaray-wiki"
```

Tem que aparecer `wiki@thaleslaray-wiki` com `Status: ✔ enabled`. Se o primeiro comando falhar com erro de acesso, o repositório é privado e a conta do GitHub da pessoa não tem acesso: diga isso e pare.

## Passo 3: ligar a atualização automática

Catálogos de fora da loja oficial vêm com a atualização automática desligada. Ela se liga com `"autoUpdate": true` na entrada do catálogo, nas configurações do usuário. Este bloco muda só esse campo e mantém o resto do arquivo:

```bash
python3 - <<'EOF'
import json, pathlib
p = pathlib.Path.home() / ".claude" / "settings.json"
d = json.loads(p.read_text(encoding="utf-8"))
e = d.get("extraKnownMarketplaces", {}).get("thaleslaray-wiki")
if not e:
    raise SystemExit("FALHOU: o catálogo thaleslaray-wiki não está nas configurações")
e["autoUpdate"] = True
p.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("atualização automática ligada")
EOF
```

Se aparecer `FALHOU`, diga à pessoa para ligar à mão: `/plugin` > **Marketplaces** > `thaleslaray-wiki` > **auto-update**.

A atualização roda sozinha alguns minutos depois de a pessoa abrir uma conversa. Enquanto o repositório for privado, ela só funciona se o git da pessoa já guardar o acesso ao GitHub (no Mac, o Keychain guarda depois do primeiro acesso); se não guardar, a atualização falha em silêncio e o plugin continua na versão que já tinha.

## Passo 4: dizer à pessoa o que fazer agora

> Pronto, o plugin wiki está instalado e se atualiza sozinho. Abra uma conversa **nova** (ele só aparece em conversa aberta depois da instalação) e diga "cria minha wiki". Ele vai criar a pasta `~/workspace/wiki`, propor o assunto e as tags e pedir a sua permissão antes de gravar. No fim, ele mostra o que já funciona sem configurar nada e o que dá para ligar (trazer sozinho os seus salvos do X, do YouTube, do Instagram e do Telegram, entre outros), e pergunta uma vez se você quer ligar algum. Para ver o wiki no Obsidian, peça "abre o wiki no Obsidian".
