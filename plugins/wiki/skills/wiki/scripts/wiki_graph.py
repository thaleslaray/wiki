#!/usr/bin/env python3
"""Typed-graph helper (graph mode only). Read-only, derived data.

usage:
  wiki_graph.py edges [--wiki PATH]          subject|rel|object|source|since rows
  wiki_graph.py paths A B [--hops 2]         paths between two pages (names or aliases)
  wiki_graph.py neighbors A                  typed relations in and out of a page
  wiki_graph.py aliases                      pages sharing a name or alias (merge candidates)
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402


def load(root: Path):
    pages = {}
    alias = defaultdict(set)
    for p in W.wiki_pages(root):
        data, _, _ = W.parse_frontmatter(W.read(p))
        data = data or {}
        key = W.link_key(p.name)
        pages[key] = data
        for n in [key, str(data.get("title", ""))] + [str(x) for x in W.as_list(data.get("aliases"))]:
            if n:
                alias[n.lower()].add(key)
                alias[W.slugify(n)].add(key)
    edges = []
    for key, data in pages.items():
        for r in W.as_list(data.get("relations")):
            if isinstance(r, dict):
                edges.append((key, str(r.get("rel")), W.link_key(str(r.get("to", "")).strip("[]")),
                              str(r.get("source", "")), str(r.get("since", "") or "")))
    return pages, alias, edges


def resolve(alias, name):
    hits = alias.get(name.lower()) or alias.get(W.slugify(name)) or set()
    return sorted(hits)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["edges", "paths", "neighbors", "aliases"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--wiki")
    ap.add_argument("--hops", type=int, default=2)
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    pages, alias, edges = load(root)

    if a.cmd == "edges":
        print("subject|rel|object|source|since")
        for e in edges:
            print("|".join(e))
    elif a.cmd == "aliases":
        for name, keys in sorted(alias.items()):
            if len(keys) > 1:
                print(f"{name}: {', '.join(sorted(keys))}")
    elif a.cmd == "neighbors":
        for k in resolve(alias, a.args[0]):
            for e in edges:
                if e[0] == k or e[2] == k:
                    print(f"[[{e[0]}]] {e[1]} [[{e[2]}]]  ({e[3]})")
    else:
        src, dst = resolve(alias, a.args[0]), resolve(alias, a.args[1])
        if not src or not dst:
            print(f"não resolvido: {a.args[0] if not src else a.args[1]}")
            return 1
        adj = defaultdict(list)
        for e in edges:  # traverse both directions, keep the direction in the label
            adj[e[0]].append((e[2], f"{e[1]}", e[3]))
            adj[e[2]].append((e[0], f"←{e[1]}", e[3]))
        found = 0
        stack = [(s, [s], []) for s in src]
        while stack:
            node, path, rels = stack.pop()
            if node in dst and len(path) > 1:
                found += 1
                hop = " ".join(f"[[{path[i]}]] {rels[i][0]}" for i in range(len(rels)))
                print(f"{hop} [[{path[-1]}]]   fontes: {', '.join(r[1] for r in rels)}")
                continue
            if len(rels) >= a.hops:
                continue
            for nxt, label, source in adj[node]:
                if nxt not in path:
                    stack.append((nxt, path + [nxt], rels + [(label, source)]))
        if not found:
            print(f"nenhum caminho de até {a.hops} saltos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
