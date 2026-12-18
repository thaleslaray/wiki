#!/usr/bin/env python3
"""Show each cited claim next to the source lines it cites, so the agent (or
the owner) can check that the lines really say what the sentence says.
Read-only: the judgement is human or agent work; this only lays it out.

usage:
  wiki_citations.py PAGE [PAGE...]      every citation of the given pages
  wiki_citations.py --sample 10         a random sample across the whole wiki
  options: --wiki PATH  --max-lines 12  --seed N
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402


def collect(root: Path, pages: list[Path]) -> list[tuple[str, dict, str]]:
    items = []
    for p in pages:
        _, body, _ = W.parse_frontmatter(W.read(p))
        for cit in W.extract_citations(body):
            for entry in cit["marker"].split(", raw/"):
                entry = entry if entry.startswith("raw/") else "raw/" + entry
                items.append((W.rel(root, p), cit, entry.strip()))
    return items


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pages", nargs="*")
    ap.add_argument("--wiki")
    ap.add_argument("--sample", type=int)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--max-lines", type=int, default=12)
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    if a.pages:
        pages = [(Path(p) if Path(p).is_absolute() else (root / p)).resolve() for p in a.pages]
    else:
        pages = W.wiki_pages(root)
    items = collect(root, pages)
    if a.sample:
        random.seed(a.seed)
        items = random.sample(items, min(a.sample, len(items)))
    print(f"{len(items)} citação(ões)\n")
    for n, (page, cit, entry) in enumerate(items, 1):
        print(f"### {n}. {page} (linha {cit['line']}) → ^[{entry}]")
        print("AFIRMAÇÃO:", cit["claim"][-500:] or "(nenhuma: marcador solto)")
        parsed = W.parse_citation_entry(entry)
        if not parsed or not (root / parsed[0]).is_file():
            print("   (fonte inexistente ou citação malformada)\n")
            continue
        src, start, end = parsed
        lines = W.read(root / src).splitlines()
        if start is None:
            print("   (citação sem intervalo de linhas: confira o arquivo inteiro)\n")
            continue
        for i in range(start, min(end, start + a.max_lines - 1, len(lines)) + 1):
            print(f"   {i:>5}| {lines[i - 1][:300]}")
        if end - start + 1 > a.max_lines:
            print(f"   ... (+{end - start + 1 - a.max_lines} linhas)")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
