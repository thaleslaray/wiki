#!/usr/bin/env python3
"""Interesses recentes do dono, tirados só do wiki: o domínio do SCHEMA, o que entrou por último no log,
as tags mais usadas e as páginas mexidas por último. Só lê; não altera nada.
uso: wiki_interesses.py [--wiki CAMINHO] [--n 15]"""
import argparse, re, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import wikilib as W

a = argparse.ArgumentParser(); a.add_argument("--wiki"); a.add_argument("--n", type=int, default=15)
a = a.parse_args()
root = W.wiki_root(a.wiki)
schema = (root / "SCHEMA.md").read_text(errors="ignore", encoding="utf-8")
m = re.search(r"^## Domain\s*\n(.*?)(?=^## )", schema, re.S | re.M)
print("## Domínio (do SCHEMA)\n\n" + (m.group(1).strip() if m else "(sem domínio)") + "\n")
log = (root / "log.md").read_text(errors="ignore", encoding="utf-8") if (root / "log.md").exists() else ""
ent = re.findall(r"^## \[(\d{4}-\d{2}-\d{2})\] (ingest|query|update) \| (.+)$", log, re.M)
print(f"## O que entrou por último (log, {min(a.n, len(ent))} de {len(ent)})\n")
for d, op, t in ent[-a.n:][::-1]:
    print(f"- {d} {op}: {t}")
tags, pags = Counter(), []
for d in W.WIKI_DIRS:
    for p in sorted((root / d).glob("*.md")):
        t = p.read_text(errors="ignore", encoding="utf-8")
        mt = re.search(r"^tags:\s*\[(.*?)\]", t, re.M)
        if mt: tags.update(x.strip() for x in mt.group(1).split(",") if x.strip())
        mu = re.search(r"^updated:\s*(\S+)", t, re.M); ms = re.search(r"^summary:\s*(.+)$", t, re.M)
        pags.append(((mu.group(1) if mu else ""), f"{d}/{p.stem}", ms.group(1).strip() if ms else ""))
print("\n## Tags mais usadas\n\n" + ", ".join(f"{k} ({v})" for k, v in tags.most_common(12)))
print("\n## Páginas mexidas por último\n")
for u, nome, s in sorted(pags, reverse=True)[:12]:
    print(f"- [[{nome.split('/')[1]}]] ({u}): {s}")
