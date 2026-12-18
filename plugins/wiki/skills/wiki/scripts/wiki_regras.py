#!/usr/bin/env python3
"""The owner's rules (the "Preferências / Não fazer" section of SCHEMA.md): show, add, check.

usage: wiki_regras.py list [--wiki PATH]
       wiki_regras.py add "texto da regra" [--procura TERMO ...] [--wiki PATH] [--today AAAA-MM-DD]
       wiki_regras.py check [--wiki PATH]

When the owner corrects something that should hold for the whole wiki, `add` is how it
becomes a rule, always: never edit the section by hand. It
- refuses an empty rule, or one already there (ignoring case), and changes nothing;
- appends `- texto (procura: a | b)` to the section, creating it if the SCHEMA has none;
- appends `## [date] update | Regra nova: <texto>` to log.md;
- lists the pages that break the rule: those whose title or text has one of the
  --procura terms (case ignored, code blocks skipped). Without --procura there is no
  term to look for: the agent reads the pages the rule could touch.
`check` lists, for every rule with terms, the pages that break it (the lint does the same).
It does not change pages and does not save a git snapshot: the agent shows the list to
the owner and fixes the pages with the owner's OK.
Exit codes: 0 done, 1 no wiki, 2 rule refused.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402

HEADING = "## Preferências / Não fazer"
SECTION_RE = re.compile(r"^##\s+(?:Prefer[êe]ncias\s*/\s*N[ãa]o fazer|Preferences)\s*$", re.M | re.I)
RULE_RE = re.compile(r"^- (?P<texto>.+?)(?:\s+\(procura:\s*(?P<termos>[^)]*)\))?\s*$")


def section_bounds(text: str) -> tuple[int, int] | None:
    m = SECTION_RE.search(text)
    if not m:
        return None
    nxt = re.search(r"^##\s", text[m.end():], re.M)
    return m.end(), (m.end() + nxt.start()) if nxt else len(text)


def rules_of(text: str) -> list[tuple[str, list[str]]]:
    b = section_bounds(text)
    if not b:
        return []
    out = []
    for line in text[b[0]:b[1]].splitlines():
        m = RULE_RE.match(line.strip())
        if m:
            termos = [t.strip() for t in (m["termos"] or "").split("|") if t.strip()]
            out.append((m["texto"].strip(), termos))
    return out


def breaking_pages(root: Path, termos: list[str]) -> list[str]:
    if not termos:
        return []
    low = [t.lower() for t in termos]
    out = []
    for p in W.wiki_pages(root):
        data, body, _ = W.parse_frontmatter(W.read(p))
        hay = (str((data or {}).get("title", "")) + "\n" + W.strip_code(body)).lower()
        if any(t in hay for t in low):
            out.append(W.rel(root, p))
    return sorted(out)


def schema_rules(root: Path) -> list[tuple[str, list[str]]]:
    s = root / "SCHEMA.md"
    return rules_of(s.read_text(encoding="utf-8")) if s.exists() else []


def cmd_add(root: Path, texto: str, termos: list[str], today: str) -> int:
    schema = root / "SCHEMA.md"
    text = schema.read_text(encoding="utf-8")
    texto = " ".join(texto.split())
    termos = [" ".join(t.split()) for t in termos if t.strip()]
    if not texto:
        print("a regra está vazia; nada foi alterado", file=sys.stderr)
        return 2
    if any(t.lower() == texto.lower() for t, _ in rules_of(text)):
        print(f"a regra '{texto}' já está no SCHEMA; nada foi alterado", file=sys.stderr)
        return 2
    if any(c in t for t in termos for c in "|()"):
        print("o termo de --procura não pode ter |, ( ou ); nada foi alterado", file=sys.stderr)
        return 2
    line = f"- {texto}" + (f" (procura: {' | '.join(termos)})" if termos else "")
    b = section_bounds(text)
    if b is None:
        text = text.rstrip("\n") + f"\n\n{HEADING}\n\n<!-- Correções do dono que valem para o wiki todo. "\
            "Regra nova entra só pelo scripts/wiki_regras.py add. -->\n\n" + line + "\n"
    else:
        start, end = b
        body = text[start:end].rstrip("\n")
        text = text[:start] + body + "\n" + line + "\n" + ("\n" if end < len(text) else "") + text[end:].lstrip("\n")
    schema.write_text(text, encoding="utf-8")
    with (root / "log.md").open("a", encoding="utf-8") as f:
        f.write(f"\n## [{today}] update | Regra nova: {texto}\n")
    print(f"regra nova no SCHEMA: {texto}")
    if not termos:
        print("sem --procura: confira lendo as páginas que a regra pode tocar")
        return 0
    pages = breaking_pages(root, termos)
    print(f"{len(pages)} página(s) quebram a regra" + (":" if pages else "."))
    for p in pages:
        print(f"- {p}")
    return 0


def cmd_list(root: Path) -> int:
    rules = schema_rules(root)
    print(f"{len(rules)} regra(s) do dono:")
    for t, termos in rules:
        print(f"- {t}" + (f" (procura: {' | '.join(termos)})" if termos else ""))
    return 0


def cmd_check(root: Path) -> int:
    for t, termos in schema_rules(root):
        if termos:
            pages = breaking_pages(root, termos)
            print(f"{t}: {len(pages)} página(s)")
            for p in pages:
                print(f"- {p}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "add", "check"])
    ap.add_argument("texto", nargs="?")
    ap.add_argument("--procura", action="append", default=[])
    ap.add_argument("--wiki")
    ap.add_argument("--today")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    if not W.is_wiki(root):
        print(f"não há wiki em {root}", file=sys.stderr)
        return 1
    if a.cmd == "list":
        return cmd_list(root)
    if a.cmd == "check":
        return cmd_check(root)
    return cmd_add(root, a.texto or "", a.procura, a.today or dt.date.today().isoformat())


if __name__ == "__main__":
    sys.exit(main())
