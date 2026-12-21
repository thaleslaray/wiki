#!/usr/bin/env python3
"""Dá às páginas de estudo (sources/) um nome descritivo tirado do título, no padrão do Hermes, e atualiza os links.

uso: wiki_renomear.py [--aplicar] [--wiki W]

Sem --aplicar, só mostra o que mudaria. O nome: o título sem o parêntese do fim, minúsculo, sem acento, com hífen,
o que vem antes dos dois-pontos (o nome da
ferramenta, `hexstrike-ai`) ou até 6 palavras do título. Nome repetido ganha -2, -3. A fonte em raw/ não
muda. Os links [[nome-antigo]] e [[nome-antigo|texto]] viram o nome novo em todas as páginas (inclusive
_archive/) e nas propostas de tema; o log.md não muda (é histórico). No fim, refaz o índice.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wikilib as W  # noqa: E402

MAX_PALAVRAS = 6


LIGACOES = {"e", "o", "a", "os", "as", "de", "do", "da", "dos", "das", "com", "para", "em", "no", "na", "um",
            "uma", "que", "por", "ao", "à", "the", "of", "and", "to", "in", "for"}


def nome_descritivo(titulo: str) -> str:
    """O nome do assunto: o que vem antes dos dois-pontos (o nome da ferramenta) ou até 6 palavras do título,
    sem terminar em palavra de ligação."""
    t = re.sub(r"\s*\([^()]*\)\s*$", "", titulo or "").strip()
    antes, sep, _ = t.partition(":")
    if sep and len(W.slugify(antes)) >= 3:
        t = antes
    palavras = W.slugify(t).split("-")[:MAX_PALAVRAS]
    while len(palavras) > 1 and palavras[-1] in LIGACOES:
        palavras.pop()
    return "-".join(p for p in palavras if p)


def plano(root: Path) -> dict[str, str]:
    paginas = sorted((root / "sources").glob("*.md"))
    usados = {p.stem for p in paginas}
    mapa: dict[str, str] = {}
    for p in paginas:
        fm, _, _ = W.parse_frontmatter(W.read(p))
        novo = nome_descritivo((fm or {}).get("title") or "")
        if not novo or novo == p.stem:
            continue
        base, n = novo, 2
        while novo in usados or (root / "entities" / f"{novo}.md").exists() or (root / "concepts" / f"{novo}.md").exists():
            novo, n = f"{base}-{n}", n + 1
        usados.discard(p.stem)
        usados.add(novo)
        mapa[p.stem] = novo
    return mapa


def aplicar(root: Path, mapa: dict[str, str]) -> int:
    if not mapa:
        return 0
    rx = re.compile(r"\[\[(" + "|".join(re.escape(k) for k in sorted(mapa, key=len, reverse=True)) + r")(\|[^\]]*)?\]\]")
    trocas = 0
    for p in root.rglob("*.md"):
        rel = p.relative_to(root).as_posix()
        if rel.startswith(("raw/", ".wiki/", ".obsidian/")) or rel == "log.md":
            continue
        t = W.read(p)
        novo, n = rx.subn(lambda m: f"[[{mapa[m.group(1)]}{m.group(2) or ''}]]", t)
        if n:
            p.write_text(novo, encoding="utf-8")
            trocas += n
    for velho, novo in mapa.items():
        (root / "sources" / f"{velho}.md").rename(root / "sources" / f"{novo}.md")
    props = root / ".wiki" / "temas-propostos.json"
    if props.exists():
        d = json.loads(props.read_text(encoding="utf-8"))
        for pr in d:
            pr["fontes"] = sorted(mapa.get(f, f) for f in pr.get("fontes", []))
        props.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    subprocess.run([sys.executable, str(Path(__file__).parent / "wiki_index.py"), "--wiki", str(root)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
    return trocas


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--wiki")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    mapa = plano(root)
    for velho, novo in mapa.items():
        print(f"{velho} -> {novo}")
    if not a.aplicar:
        print(f"{len(mapa)} página(s) mudariam de nome. Rode com --aplicar para fazer.")
        return 0
    n = aplicar(root, mapa)
    print(f"{len(mapa)} página(s) renomeada(s); {n} link(s) atualizado(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
