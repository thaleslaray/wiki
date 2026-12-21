#!/usr/bin/env python3
"""Create a new wiki. The structure is always the same: it comes from the fixed
files in references/templates/, never from what a model writes.

usage: wiki_init.py [--wiki PATH] [--domain "assunto" --tags "Grupo: a, b; Outro: c"] [--today AAAA-MM-DD]

- Without --domain/--tags the wiki is created with the subject and tags pending;
  wiki_config.py fills them later (that is what /wiki does on first use).
- With both, everything is written in one go. Tags are checked first (10 to 20,
  lowercase, no accents, no repeats); nothing is created if they break a rule.
- Refuses a folder that is already a wiki or that has other things in it.
- Also writes .obsidian/app.json and .obsidian/graph.json from the same templates, so the
  vault opens in Obsidian already set up (attachments in raw/assets, a coloured graph of the pages).
- Checks that every expected folder and file exists, then saves a local git snapshot.
Exit codes: 0 created, 1 refused (nothing changed), 2 bad tags, 3 structure incomplete.
"""
from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402

HERE = Path(__file__).resolve().parent
TPL = HERE.parent / "references" / "templates"


def tags_summary(groups) -> str:
    if not groups:
        return "a definir"
    n = sum(len(ts) for _, ts in groups)
    return f"{n} tags em {len(groups)} grupos, mais o grupo Meta"


def render(name: str, domain: str, groups, today: str) -> str:
    text = (TPL / name).read_text(encoding="utf-8")
    return (text.replace("{{DOMAIN}}", domain)
                .replace("{{TAGS_SUMMARY}}", tags_summary(groups))
                .replace("{{TAGS}}", W.render_taxonomy(groups) if groups else W.PENDING_TAGS)
                .replace("{{TODAY}}", today))


def missing_structure(root: Path) -> list[str]:
    miss = [d + "/" for d in W.STRUCTURE_DIRS if not (root / d).is_dir()]
    return miss + [f for f in W.STRUCTURE_FILES if not (root / f).is_file()]


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(HERE / script), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki")
    ap.add_argument("--domain")
    ap.add_argument("--tags")
    ap.add_argument("--today")
    ap.add_argument("--completar", action="store_true",
                    help="num wiki que já existe, cria só as pastas que faltam (versões novas trazem pastas novas)")
    a = ap.parse_args()
    if bool(a.domain) != bool(a.tags):
        print("passe --domain e --tags juntos, ou nenhum dos dois (o assunto e as tags ficam para o primeiro uso)",
              file=sys.stderr)
        return 2
    groups = []
    if a.tags:
        try:
            groups = W.parse_tags_arg(a.tags)
        except ValueError as e:
            print(f"tags recusadas: {e}. Nada foi criado.", file=sys.stderr)
            return 2
    root = W.wiki_root(a.wiki)
    today = a.today or dt.date.today().isoformat()
    if a.completar:
        if not W.is_wiki(root):
            print(f"{root} não é um wiki; nada foi alterado", file=sys.stderr)
            return 1
        novas = [d for d in W.STRUCTURE_DIRS if not (root / d).is_dir()]
        for d in novas:
            (root / d).mkdir(parents=True, exist_ok=True)
            (root / d / ".gitkeep").touch()
        gi = root / ".gitignore"
        if gi.exists() and re.search(r"^\.wiki/$", gi.read_text(encoding="utf-8"), re.M):
            gi.write_text(re.sub(r"^\.wiki/$", ".wiki/*\n!.wiki/provas-sintese/", gi.read_text(encoding="utf-8"),
                                 flags=re.M), encoding="utf-8")
            print(".gitignore: as provas da síntese agora entram no histórico")
        print("pastas criadas: " + ", ".join(d + "/" for d in novas) if novas else "nada faltava")
        return 0
    if W.is_wiki(root):
        print(f"já existe um wiki em {root}; nada foi alterado", file=sys.stderr)
        return 1
    if root.exists() and any(p.name not in W.IGNORABLE for p in root.iterdir()):
        print(f"a pasta {root} já tem outras coisas e não é um wiki; nada foi alterado. "
              "Use outra pasta ou esvazie esta.", file=sys.stderr)
        return 1
    for d in W.STRUCTURE_DIRS:
        (root / d).mkdir(parents=True, exist_ok=True)
        (root / d / ".gitkeep").touch()  # git does not keep empty folders
    domain = a.domain or W.PENDING_DOMAIN
    for name in ("SCHEMA.md", "log.md", "CLAUDE.md"):
        (root / name).write_text(render(name, domain, groups, today), encoding="utf-8")
    (root / ".gitignore").write_text((TPL / "gitignore").read_text(encoding="utf-8"), encoding="utf-8")
    (root / ".obsidian").mkdir(exist_ok=True)
    for name in W.OBSIDIAN_FILES:  # never overwrite settings Obsidian already wrote
        if not (root / ".obsidian" / name).exists():
            (root / ".obsidian" / name).write_text((TPL / "obsidian" / name).read_text(encoding="utf-8"), encoding="utf-8")
    run("wiki_index.py", "--wiki", str(root), "--today", today)
    miss = missing_structure(root)
    if miss:
        print("a estrutura ficou incompleta, faltam: " + ", ".join(miss), file=sys.stderr)
        return 3
    print(f"wiki criado em {root}")
    r = run("wiki_commit.py", "create: wiki iniciado", "--wiki", str(root))
    print((r.stdout or r.stderr).strip())
    if not groups:
        print("falta: o assunto e as tags (wiki_config.py --domain ... --tags ...)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
