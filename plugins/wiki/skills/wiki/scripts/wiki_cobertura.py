#!/usr/bin/env python3
"""How deep each source went into the wiki: lines, citations and share of lines cited.

usage: wiki_cobertura.py [FONTE ...] [--rasas] [--json] [--wiki PATH]

FONTE   raw paths (raw/articles/x.md) or file names; without them, every source.
--rasas only the sources read on the surface: 150 lines or more and at most one citation in
        the pages, not counting the blocks a page lists in `fontes_por_cima:` (light on purpose, block by block).
A low share of lines is not a problem by itself (a README has install steps, licence and code);
a long source with zero or one citation is the sign that it was not studied.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("fontes", nargs="*")
    ap.add_argument("--rasas", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--wiki")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    if not W.is_wiki(root):
        print(f"não há wiki em {root}", file=sys.stderr)
        return 1
    cov = W.citation_coverage(root)
    shallow = set(W.shallow_sources(cov))
    want = {f if f.startswith("raw/") else None for f in a.fontes}
    names = {Path(f).name for f in a.fontes}
    rows = []
    for s, v in cov["sources"].items():
        if a.fontes and s not in want and Path(s).name not in names:
            continue
        if a.rasas and s not in shallow:
            continue
        pct = round(100 * len(v["lines_cited"]) / max(v["lines"], 1), 1)
        rows.append({"fonte": s, "linhas": v["lines"], "citacoes": v["cites"],
                     "linhas_citadas": len(v["lines_cited"]), "pct": pct, "por_cima": s in shallow})
    rows.sort(key=lambda r: (not r["por_cima"], r["pct"], -r["linhas"]))
    if a.json:
        print(json.dumps({"total": len(rows), "por_cima": sum(r["por_cima"] for r in rows), "fontes": rows},
                         ensure_ascii=False, indent=2))
        return 0
    print(f"{len(rows)} fonte(s); lidas por cima: {sum(r['por_cima'] for r in rows)}")
    for r in rows:
        mark = "POR CIMA " if r["por_cima"] else "         "
        print(f"{mark}{r['pct']:5.1f}%  {r['linhas_citadas']:5d}/{r['linhas']:<6d} linhas  "
              f"{r['citacoes']:3d} citações  {r['fonte']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
