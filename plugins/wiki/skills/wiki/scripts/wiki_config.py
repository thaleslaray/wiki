#!/usr/bin/env python3
"""Fill in the subject and the tags of a wiki created with them pending.

usage: wiki_config.py --domain "assunto" --tags "Grupo: a, b; Outro: c" [--wiki PATH] [--today AAAA-MM-DD]

Only replaces the two pending markers that wiki_init.py writes (in SCHEMA.md and
CLAUDE.md), appends one fixed entry to log.md and saves a local git snapshot.
Refuses a wiki whose subject and tags are already set: changing them later is a
decision for the owner, made by editing SCHEMA.md.
Exit codes: 0 done, 1 refused (nothing changed), 2 bad tags.
"""
from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402
from wiki_init import tags_summary  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki")
    ap.add_argument("--domain", required=True)
    ap.add_argument("--tags", required=True)
    ap.add_argument("--today")
    a = ap.parse_args()
    try:
        groups = W.parse_tags_arg(a.tags)
    except ValueError as e:
        print(f"tags recusadas: {e}. Nada foi alterado.", file=sys.stderr)
        return 2
    domain = " ".join(a.domain.split())
    if not domain:
        print("o assunto está vazio; nada foi alterado", file=sys.stderr)
        return 2
    root = W.wiki_root(a.wiki)
    if not W.is_wiki(root):
        print(f"não há wiki em {root}; crie com wiki_init.py", file=sys.stderr)
        return 1
    schema = root / "SCHEMA.md"
    text = schema.read_text(encoding="utf-8")
    if W.PENDING_DOMAIN not in text or W.PENDING_TAGS not in text:
        print("este wiki já tem assunto e tags; nada foi alterado (para mudar, edite o SCHEMA.md com o dono)",
              file=sys.stderr)
        return 1
    today = a.today or dt.date.today().isoformat()
    schema.write_text(text.replace(W.PENDING_DOMAIN, domain).replace(W.PENDING_TAGS, W.render_taxonomy(groups)),
                      encoding="utf-8")
    cm = root / "CLAUDE.md"
    if cm.exists():
        cm.write_text(cm.read_text(encoding="utf-8").replace(W.PENDING_DOMAIN, domain), encoding="utf-8")
    log = root / "log.md"
    entry = (f"\n## [{today}] update | Assunto e tags definidos\n"
             f"- Domínio: {domain}\n- Tags: {tags_summary(groups)}\n")
    with log.open("a", encoding="utf-8") as f:
        f.write(entry)
    print(f"assunto e tags gravados em {schema}")
    r = subprocess.run([sys.executable, str(Path(__file__).with_name("wiki_commit.py")),
                        "update: assunto e tags definidos", "--wiki", str(root)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print((r.stdout or r.stderr).strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
