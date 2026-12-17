#!/usr/bin/env python3
"""The wiki's tag list (the Tag Taxonomy in SCHEMA.md): show it, or add one new tag.

usage: wiki_tags.py list [--wiki PATH]
       wiki_tags.py add "Grupo" tag [--wiki PATH] [--today AAAA-MM-DD]

`add` is how a new tag enters the list, always: never edit the list by hand. It
- checks the format (lowercase, no accents, words joined by hyphens);
- refuses a tag that is already there, or one that looks like a tag already there
  (`claudecode` or `claude-codes` when `claude-code` exists), and names that tag;
- appends the tag to the group, or creates the group just before the Meta group;
- refuses the fixed Meta group;
- appends `## [date] update | Tag nova: <tag> (<grupo>)` to log.md.
It does not save a git snapshot: the ingest that needed the tag does that at the end.
Exit codes: 0 done, 1 no wiki or wiki without tags yet, 2 tag refused.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402

SECTION_RE = re.compile(r"^##\s+(?:Tag Taxonomy|Taxonomia(?: de| das)? [Tt]ags)\s*$", re.M | re.I)
GROUP_RE = re.compile(r"^- (?P<name>[^:\n]+):\s*(?P<tags>.*)$")


def section_bounds(text: str) -> tuple[int, int] | None:
    m = SECTION_RE.search(text)
    if not m:
        return None
    nxt = re.search(r"^##\s", text[m.end():], re.M)
    return m.end(), (m.end() + nxt.start()) if nxt else len(text)


def groups_of(text: str) -> list[tuple[str, list[str]]]:
    b = section_bounds(text)
    if not b:
        return []
    out = []
    for line in text[b[0]:b[1]].splitlines():
        g = GROUP_RE.match(line.strip())
        if g:
            out.append((g["name"].strip(), [t.strip() for t in g["tags"].split(",") if t.strip()]))
    return out


def key(tag: str) -> str:
    k = tag.replace("-", "")
    return k[:-1] if len(k) > 3 and k.endswith("s") else k


def one_edit_apart(a: str, b: str) -> bool:
    if abs(len(a) - len(b)) > 1 or a == b:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long_ = sorted((a, b), key=len)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def look_alike(tag: str, existing: list[str]) -> str | None:
    for e in existing:
        if key(e) == key(tag) or (min(len(e), len(tag)) >= 6 and one_edit_apart(key(e), key(tag))):
            return e
    return None


def page_tag_use(root: Path) -> Counter:
    use: Counter = Counter()
    for p in W.wiki_pages(root):
        data, _, _ = W.parse_frontmatter(W.read(p))
        for t in W.as_list((data or {}).get("tags")):
            use[str(t)] += 1
    return use


def cmd_list(root: Path) -> int:
    text = (root / "SCHEMA.md").read_text(encoding="utf-8")
    groups = groups_of(text)
    use = page_tag_use(root)
    n = sum(len(ts) for g, ts in groups if g != W.META_GROUP[0])
    print(f"{n} tags (fora o grupo Meta), em {sum(1 for g, _ in groups if g != W.META_GROUP[0])} grupos:")
    for g, ts in groups:
        print(f"- {g}: " + ", ".join(f"{t} ({use.get(t, 0)})" for t in ts))
    return 0


def cmd_add(root: Path, group: str, tag: str, today: str) -> int:
    schema = root / "SCHEMA.md"
    text = schema.read_text(encoding="utf-8")
    group = " ".join(group.split())
    if not group:
        print("o grupo está vazio; nada foi alterado", file=sys.stderr)
        return 2
    if group.lower() == W.META_GROUP[0].lower():
        print("o grupo Meta é fixo; escolha um grupo de assunto. Nada foi alterado.", file=sys.stderr)
        return 2
    if not W.TAG_RE.fullmatch(tag):
        print(f"tag '{tag}' fora do formato: minúsculas, sem acento, palavras separadas por hífen. "
              "Nada foi alterado.", file=sys.stderr)
        return 2
    groups = groups_of(text)
    existing = [t for _, ts in groups for t in ts]
    if tag in existing:
        print(f"a tag '{tag}' já está na lista; use-a. Nada foi alterado.", file=sys.stderr)
        return 2
    similar = look_alike(tag, existing)
    if similar:
        print(f"a tag '{tag}' é parecida com '{similar}', que já está na lista; use '{similar}'. "
              "Nada foi alterado.", file=sys.stderr)
        return 2
    start, end = section_bounds(text)
    body = text[start:end]
    lines = body.split("\n")
    target = next((i for i, l in enumerate(lines)
                   if (m := GROUP_RE.match(l.strip())) and m["name"].strip().lower() == group.lower()), None)
    if target is not None:
        lines[target] = lines[target].rstrip() + f", {tag}"
        where = f"no grupo {GROUP_RE.match(lines[target].strip())['name'].strip()}"
    else:
        meta = next((i for i, l in enumerate(lines)
                     if (m := GROUP_RE.match(l.strip())) and m["name"].strip() == W.META_GROUP[0]), None)
        at = meta if meta is not None else max(i for i, l in enumerate(lines) if l.strip()) + 1
        lines.insert(at, f"- {group}: {tag}")
        where = f"no grupo novo {group}"
    schema.write_text(text[:start] + "\n".join(lines) + text[end:], encoding="utf-8")
    with (root / "log.md").open("a", encoding="utf-8") as f:
        f.write(f"\n## [{today}] update | Tag nova: {tag} ({group})\n")
    print(f"tag nova: {tag}, {where}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "add"])
    ap.add_argument("group", nargs="?")
    ap.add_argument("tag", nargs="?")
    ap.add_argument("--wiki")
    ap.add_argument("--today")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    if not W.is_wiki(root):
        print(f"não há wiki em {root}", file=sys.stderr)
        return 1
    if not W.is_configured((root / "SCHEMA.md").read_text(encoding="utf-8")):
        print("o wiki ainda não tem assunto e tags; defina primeiro com wiki_config.py", file=sys.stderr)
        return 1
    if a.cmd == "list":
        return cmd_list(root)
    if not (a.group and a.tag):
        print('use: wiki_tags.py add "Grupo" tag', file=sys.stderr)
        return 2
    return cmd_add(root, a.group, a.tag, a.today or dt.date.today().isoformat())


if __name__ == "__main__":
    sys.exit(main())
