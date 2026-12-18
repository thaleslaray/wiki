#!/usr/bin/env python3
"""How deep each source went into the wiki: lines, citations and share of lines cited.

usage: wiki_cobertura.py [FONTE ...] [--rasas] [--json] [--wiki PATH]

FONTE   raw paths (raw/articles/x.md) or file names; without them, every source.
--rasas only the sources read on the surface: 150 lines or more and at most one citation in
        the pages, not counting the blocks a page lists in `fontes_por_cima:` (light on purpose, block by block).
Blocks: each source is cut in blocks of 40 lines; every block needs a citation of up to 15 lines or to be
listed in the page's `## O que ficou de fora` ("- 81-120: licença"). With FONTE named, a source with a block
without destination fails (exit 1); without FONTE it only reports.
Repository (`tipo: repositorio` or "# Repositório ..."): only the blocks of README, docs and SKILL/AGENTS/CLAUDE.md
(the "## Arquivo: ..." sections) need a destination, up to TETO_REPO blocks; the rest is reported as informed.
Batch: with 3 or more FONTE, a source with fewer than half the batch median of citations per block fails
too (the end of the batch must not come out thinner).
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

LOTE_MIN = 3        # the batch comparison needs at least this many sources...
LOTE_FRACAO = 0.5   # ...and fails a source below this share of the median of citations per block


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
    blocks = W.block_coverage(root)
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
        b = blocks.get(s, {"blocos": [], "cobertos": [], "sem_destino": []})
        rows[-1].update({"blocos_uteis": len(b["blocos"]), "blocos_cobertos": len(b["cobertos"]),
                         "blocos_sem_destino": [f"{x}-{y}" for x, y in b["sem_destino"]],
                         "citacoes_com_linha": b.get("citacoes", 0), "blocos_informados": b.get("informados", 0),
                         "reprovada": bool(b["sem_destino"])})
    lote = [r for r in rows if r["blocos_uteis"]]
    for r in rows:
        r["citacoes_por_bloco"] = round(r["citacoes_com_linha"] / r["blocos_uteis"], 2) if r["blocos_uteis"] else None
        r["abaixo_da_mediana"] = False
    if a.fontes and len(lote) >= LOTE_MIN:
        dens = sorted(r["citacoes_por_bloco"] for r in lote)
        med = (dens[(len(dens) - 1) // 2] + dens[len(dens) // 2]) / 2
        for r in lote:
            if r["citacoes_por_bloco"] < med * LOTE_FRACAO:
                r["abaixo_da_mediana"] = r["reprovada"] = True
    rows.sort(key=lambda r: (not r["por_cima"], r["pct"], -r["linhas"]))
    code = 1 if a.fontes and any(r["reprovada"] for r in rows) else 0
    if a.json:
        print(json.dumps({"total": len(rows), "por_cima": sum(r["por_cima"] for r in rows), "fontes": rows},
                         ensure_ascii=False, indent=2))
        return code
    print(f"{len(rows)} fonte(s); lidas por cima: {sum(r['por_cima'] for r in rows)}")
    for r in rows:
        mark = "POR CIMA " if r["por_cima"] else "         "
        print(f"{mark}{r['pct']:5.1f}%  {r['linhas_citadas']:5d}/{r['linhas']:<6d} linhas  "
              f"{r['citacoes']:3d} citações  {r['blocos_cobertos']}/{r['blocos_uteis']} blocos  {r['fonte']}")
        if r["blocos_sem_destino"]:
            print(f"         sem destino: {', '.join(r['blocos_sem_destino'])}")
        if r["blocos_informados"]:
            print(f"         {r['blocos_informados']} bloco(s) informados, fora da conta: código e listas do "
                  f"repositório, ou além do teto de {W.TETO_REPO} blocos dos arquivos que o explicam")
        if r["abaixo_da_mediana"]:
            print(f"         {r['citacoes_por_bloco']} citação(ões) por bloco: bem abaixo da mediana do lote")
    if code:
        print("REPROVADA: cite cada bloco sem destino (até 15 linhas) ou liste as linhas em "
              "'## O que ficou de fora' na página de estudo, com o porquê; a fonte abaixo da mediana do lote "
              "foi estudada mais por cima que as outras: volte a ela.")
    return code


if __name__ == "__main__":
    sys.exit(main())
