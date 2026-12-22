#!/usr/bin/env python3
"""Rebuild index.md from the pages' frontmatter (title, type, summary).

usage: wiki_index.py [--wiki PATH] [--check] [--today YYYY-MM-DD]

The index is derived data: never edit it by hand. Each page needs a one-line
`summary:` in its frontmatter; pages without one are listed with a TODO so
lint and the agent see the gap. Sections follow the page `type`.
Study pages (sources/) are only counted, not listed: with hundreds of them the
index got too big to read at every question. wiki_buscar.py finds them.
--check prints the differences and exits 1 when index.md is out of date,
without writing.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402

SECTIONS = [
    ("entity", "Entities"),
    ("concept", "Concepts"),
    ("comparison", "Comparisons"),
    ("query", "Queries"),
]


def old_summaries(root: Path) -> dict[str, str]:
    """Summaries already written in index.md lines like '- [[key|T]] — text'.
    Used when a page has no summary: field, so a wiki made by the original
    Hermes skill migrates without losing its one-line summaries."""
    idx = root / "index.md"
    out = {}
    if idx.exists():
        for m in re.finditer(r"^\s*[-*]\s*\**\[\[([^\]|#]+)[^\]]*\]\]\**\s*[—–:-]\s*(.+)$", W.read(idx), re.M):
            if not m.group(2).startswith("TODO"):
                out[W.link_key(m.group(1))] = m.group(2).strip()
    return out


def build(root: Path, today: str) -> str:
    rows: dict[str, list[tuple[str, str]]] = {t: [] for t, _ in SECTIONS}
    other, sem_resumo = [], []
    estudo = set()       # study pages, by file name
    lista: dict[str, set[str]] = {}   # theme -> pages it links to
    pages = W.wiki_pages(root)
    previous = old_summaries(root)
    for p in pages:
        data, body, _ = W.parse_frontmatter(W.read(p))
        data = data or {}
        key = p.stem
        t = data.get("type")
        if t == "concept":
            lista[key.lower()] = {W.link_key(l["target"]) for l in W.extract_links(body)}
        if t == "summary":
            estudo.add(key.lower())
            if str(data.get("summary") or "").strip():
                continue
        summary = (str(data.get("summary") or "").strip().replace("\n", " ")
                   or previous.get(key.lower())
                   or "TODO: falta summary no frontmatter")
        title = str(data.get("title") or key)
        line = f"- [[{key}]] — {summary}" if title.lower() == key.lower() else f"- [[{key}|{title}]] — {summary}"
        if t == "concept":
            line = (key.lower(), line)  # the count goes in below, when every page is known
        (sem_resumo if t == "summary" else rows[t] if t in rows else other).append((title.lower(), line))
    n_fontes = {c: len(estudo & alvos) for c, alvos in lista.items()}
    rows["concept"] = [(k, f"{line} ({n_fontes[c]} {'fonte' if n_fontes[c] == 1 else 'fontes'})")
                       for k, (c, line) in rows["concept"]]
    soltas = len(estudo - set().union(*lista.values()))
    out = [
        "# Wiki Index",
        "",
        "> Gerado por scripts/wiki_index.py a partir do frontmatter. Não edite à mão.",
        "> Mapa curto: temas, entidades, comparações e respostas guardadas.",
        f"> Last updated: {today} | Total pages: {len(pages)}",
        "",
    ]
    for t, label in SECTIONS:
        out.append(f"## {label}")
        out.append("")
        items = sorted(rows[t])
        if len(items) > 50:  # split by first letter, as the original skill asks
            letter = None
            for k, line in items:
                if k[:1].upper() != letter:
                    letter = k[:1].upper()
                    out += ["", f"### {letter}"]
                out.append(line)
        else:
            out += [line for _, line in items]
        out.append("")
    out += ["## Fontes", "",
            f"{len(estudo)} páginas de estudo em `sources/`, {soltas} sem tema. Não são listadas aqui: "
            "ache com `wiki_buscar.py \"palavras\"` (ou a busca do Obsidian).", ""]
    if sem_resumo:
        out += ["### Sem resumo no cabeçalho", ""] + [line for _, line in sorted(sem_resumo)] + [""]
    if other:
        out += ["## Sem tipo válido", ""] + [line for _, line in sorted(other)] + [""]
    return "\n".join(out).rstrip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--today")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    idx = root / "index.md"
    old = W.read(idx) if idx.exists() else ""
    # keep the date if nothing else changed, so --check is stable
    today = a.today or dt.date.today().isoformat()
    new = build(root, today)
    strip = lambda s: "\n".join(l for l in s.splitlines() if "Last updated:" not in l)
    if a.check:
        if strip(old) == strip(new):
            print("index.md em dia")
            return 0
        import difflib
        sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True), "index.md", "esperado"))
        return 1
    if strip(old) == strip(new):
        print("index.md já estava em dia")
        return 0
    idx.write_text(new, encoding="utf-8")
    print(f"index.md reconstruído: {len(W.wiki_pages(root))} páginas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
