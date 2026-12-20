#!/usr/bin/env python3
"""Save a local git snapshot of the wiki. Never pushes, never touches remotes.

usage: wiki_commit.py "mensagem curta" [--wiki PATH] [--so ARQ ...]

- If the wiki folder is not a git repository yet, runs `git init` there first.
- Stages everything in the wiki folder (the .gitignore made by wiki_init.py keeps
  Obsidian's workspace files out) and commits only when something changed.
- With --so, stages only those paths (relative to the wiki): a query saves its own log line
  and pages without sweeping in what another session is still writing.
- If git has no user name/e-mail configured, commits as "llm-wiki <llm-wiki@local>"
  for this commit only, without changing any git configuration.
Prints the new commit id, or "nada para salvar".
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402


def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=check, encoding="utf-8", errors="replace")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mensagem")
    ap.add_argument("--wiki")
    ap.add_argument("--so", nargs="+", metavar="ARQ", help="stage only these paths, relative to the wiki")
    a = ap.parse_args()
    if not shutil.which("git"):
        print("git não está instalado: nada foi salvo no histórico (o wiki continua intacto)")
        return 0
    root = W.wiki_root(a.wiki)
    if not (root / "SCHEMA.md").exists():
        print(f"não parece um wiki (sem SCHEMA.md): {root}", file=sys.stderr)
        return 1
    top = git(root, "rev-parse", "--show-toplevel", check=False)
    if top.returncode != 0:
        git(root, "init", "-q")
    elif Path(top.stdout.strip()).resolve() != root.resolve():
        print(f"o wiki está dentro de outro repositório ({top.stdout.strip()}); não vou fazer commit nele",
              file=sys.stderr)
        return 1
    if a.so:
        bad = [s for s in a.so if Path(s).is_absolute() or ".." in Path(s).parts]
        if bad:
            print("use caminhos dentro do wiki, relativos a ele: " + ", ".join(bad), file=sys.stderr)
            return 1
        git(root, "add", "-A", "--", *a.so)
        if not git(root, "diff", "--cached", "--name-only").stdout.strip():
            print("nada para salvar")
            return 0
    else:
        git(root, "add", "-A")
        if not git(root, "status", "--porcelain").stdout.strip():
            print("nada para salvar")
            return 0
    ident: list[str] = []
    if not git(root, "config", "user.email", check=False).stdout.strip():
        ident = ["-c", "user.name=llm-wiki", "-c", "user.email=llm-wiki@local"]
    r = subprocess.run(["git", "-C", str(root), *ident, "commit", "-q", "-m", a.mensagem],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("o commit falhou: " + (r.stderr.strip() or r.stdout.strip()), file=sys.stderr)
        return 1
    print("salvo no histórico: " + git(root, "rev-parse", "--short", "HEAD").stdout.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
