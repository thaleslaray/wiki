# Obsidian com o wiki

## No computador

- Abra a pasta do wiki como vault ("Open folder as vault").
- Settings → Files and links → "Default location for new attachments": `raw/assets/`.
- Deixe ligados os Wikilinks (já vêm ligados).
- Plugin Dataview para consultas no frontmatter, por exemplo:
  `TABLE tags, updated FROM "entities" WHERE contains(tags, "company")`.
- Graph View mostra hubs e páginas órfãs.
- Obsidian Web Clipper ajuda a capturar artigos para a pasta `raw/articles/`. Depois, peça ao agente
  para ingerir e carimbar a fonte (`raw_hash.py stamp`).

## Sincronizar entre máquinas

Escolha um caminho só:
- **git:** o wiki é texto; um repositório privado dá histórico e desfazer. É o recomendado.
- **Obsidian Sync** (pago) ou **iCloud Drive** (coloque a pasta do vault dentro dele).

## Servidor sem interface (obsidian-headless)

Só se o agente rodar num servidor e você quiser ver o vault no notebook ou no celular. Requer Node 22+
e assinatura do Obsidian Sync:

```bash
npm install -g obsidian-headless
ob login            # pede email e senha: rode você mesmo, não o agente
ob sync-create-remote --name "LLM Wiki"
cd "$(python3 "${CLAUDE_SKILL_DIR}/scripts/wikilib.py")" && ob sync-setup --vault "<vault-id>"
ob sync --continuous
```

No Linux, para manter rodando: um serviço systemd de usuário com `ExecStart=/caminho/do/ob sync --continuous`
e `loginctl enable-linger`. No macOS, use um LaunchAgent ou simplesmente o app do Obsidian.
