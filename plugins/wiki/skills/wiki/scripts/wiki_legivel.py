#!/usr/bin/env python3
"""Deixa as páginas legíveis no Obsidian, sem mudar o que elas dizem.

uso: wiki_legivel.py [PAGINA...] [--aplicar] [--wiki CAMINHO]

Duas mudanças, só na forma:
- junta as linhas quebradas no meio de um parágrafo ou de um item de lista (o texto era gravado em
  linhas de ~120 caracteres, e o Obsidian mostra cada quebra);
- troca a citação no meio do texto, ^[raw/x.md:10-20], por nota de rodapé: [^n] no fim da frase e
  [^n]: raw/x.md:10-20 no fim da página (no Obsidian, vira um número pequeno).
Código, tabelas, citações em bloco e o cabeçalho ficam como estão. Sem --aplicar, só diz o que faria.
Depois de aplicar, as mesmas citações continuam ligadas às mesmas frases (o lint lê as duas formas).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402

FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
INLINE = re.compile(r"[ \t]*\^\[(raw/[^\]]+)\]")
FOOTREF = re.compile(r"\[\^(\d+)\]")
# a line that starts a block of its own (never glued to the line above)
BLOCK = re.compile(r"^\s*(#{1,6}\s|[-*+]\s|\d+[.)]\s|>|\||\[\^[^\]]+\]:|<|!\[|---\s*$|\*\*\*\s*$|```|~~~)")


def unwrap(body: str) -> tuple[str, int]:
    out: list[str] = []
    fence = False
    joined = 0
    for line in body.split("\n"):
        if FENCE.match(line):
            fence = not fence
            out.append(line)
            continue
        prev = out[-1] if out else ""
        can_join = (not fence and line.strip() and prev.strip() and not BLOCK.match(line)
                    and not prev.lstrip().startswith(("|", ">", "#")) and not FENCE.match(prev)
                    and not re.match(r"^\s*\[\^[^\]]+\]:", prev) and not prev.endswith("  "))
        if can_join:
            out[-1] = prev.rstrip() + " " + line.strip()
            joined += 1
        else:
            out.append(line)
    return "\n".join(out), joined


def to_footnotes(body: str) -> tuple[str, int]:
    nums = [int(n) for n in FOOTREF.findall(body)]
    nxt = max(nums, default=0) + 1
    defs: list[str] = []
    out: list[str] = []
    fence = False
    for line in body.split("\n"):
        if FENCE.match(line):
            fence = not fence
        if fence:
            out.append(line)
            continue

        def sub(m: re.Match) -> str:
            nonlocal nxt
            n = nxt
            nxt += 1
            defs.append(f"[^{n}]: {m.group(1).strip()}")
            return f"[^{n}]"
        out.append(INLINE.sub(sub, line))
    text = "\n".join(out)
    if defs:
        text = text.rstrip("\n") + "\n\n" + "\n".join(defs) + "\n"
    return text, len(defs)


def tornar_legivel(text: str) -> tuple[str, int, int]:
    fm, body = W.split_frontmatter(text)
    head = text[: len(text) - len(body)]
    body, joined = unwrap(body)
    body, notes = to_footnotes(body)
    return head + body, joined, notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paginas", nargs="*")
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--wiki")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    pages = [Path(p) if Path(p).is_absolute() else root / p for p in a.paginas] or W.wiki_pages(root)
    total_j = total_n = mudou = 0
    for p in pages:
        old = W.read(p)
        new, j, n = tornar_legivel(old)
        if new != old:
            mudou += 1
            total_j += j
            total_n += n
            print(f"{W.rel(root, p)}: {j} quebra(s) de linha juntada(s), {n} citação(ões) viraram nota")
            if a.aplicar:
                p.write_text(new, encoding="utf-8")
    verbo = "mudei" if a.aplicar else "mudaria"
    print(f"{verbo} {mudou} página(s): {total_j} quebras juntadas, {total_n} citações em nota de rodapé")
    return 0


if __name__ == "__main__":
    sys.exit(main())
