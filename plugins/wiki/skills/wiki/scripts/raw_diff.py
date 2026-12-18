#!/usr/bin/env python3
"""Compare two captures of the same source, block by block, for a re-ingest.

usage:
  raw_diff.py ANTES DEPOIS [--json]
  raw_diff.py DIR --url URL [--json]
      With a directory, takes the two newest captures whose source_url is URL
      (by ingested, then by name) and compares the older with the newer.

A block is a heading or a paragraph (lines between blank lines). Each change comes
out as one of: entrou, saiu, mudou, mudou-de-lugar, with the lines on disk of each
side (they match raw_hash.py numbered, so the agent can cite them). The frontmatter
is not compared. The script only shows the changes: classifying them (novo,
aprofunda, reorganiza, supera, não muda) is the agent's job, as SKILL.md says.
"""
from __future__ import annotations

import argparse
import bisect
import difflib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402

SIMILAR = 0.5  # a removed and an added block this alike are one block that changed
LIMITE_PARES = 20_000  # removed × added pairs tried with ratio(); past it, only the nearest ones (with a warning)


def blocks(path: Path) -> list[dict]:
    """Headings and paragraphs of the body, each with its lines on disk."""
    text = W.read(path)
    _, body = W.split_frontmatter(text)
    offset = text[:len(text) - len(body)].count("\n") if body else text.count("\n")
    out, cur = [], []

    def close():
        if cur:
            out.append({"linhas": [cur[0][0], cur[-1][0]], "texto": "\n".join(t for _, t in cur)})
            cur.clear()

    for i, line in enumerate(body.splitlines(), start=offset + 1):
        if not line.strip():
            close()
        elif re.match(r"^\s{0,3}#{1,6}\s", line):
            close()
            cur.append((i, line))
            close()
        else:
            cur.append((i, line))
    close()
    return out


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip()


def _pairs(na: list, nb: list, gone: list, came: list, avisos: list | None) -> list:
    """(ratio, i, j) of the removed × added pairs at least SIMILAR alike. A recaptured repository has thousands
    of blocks on each side: the cheap upper bounds (real_quick_ratio, quick_ratio) drop most pairs before
    ratio(), and past LIMITE_PARES only the nearest added blocks (by relative position) are tried for each one."""
    total = len(gone) * len(came)
    if not total:
        return []
    if total <= LIMITE_PARES:
        cand = {i: came for i in gone}
    else:
        k = max(1, LIMITE_PARES // len(gone))
        pos = sorted(came, key=lambda j: j / max(len(nb), 1))
        keys = [j / max(len(nb), 1) for j in pos]
        cand = {}
        for i in gone:
            at = bisect.bisect_left(keys, i / max(len(na), 1))
            lo = max(0, min(at - k // 2, len(pos) - k))
            cand[i] = pos[lo:lo + k]
        msg = (f"{len(gone)} bloco(s) saíram e {len(came)} entraram ({total} pares): comparei cada um só com os "
               f"{k} mais próximos de lugar; um bloco que mudou e foi para longe pode sair como saiu + entrou")
        if avisos is not None:
            avisos.append(msg)
    by_j: dict = {}
    for i, js in cand.items():
        for j in js:
            by_j.setdefault(j, []).append(i)
    out, sm = [], difflib.SequenceMatcher(None, "", "", autojunk=False)
    for j, iss in by_j.items():
        sm.set_seq2(nb[j])
        lb = len(nb[j])
        for i in iss:
            la = len(na[i])
            if la + lb == 0 or 2.0 * min(la, lb) / (la + lb) < SIMILAR:  # real_quick_ratio, without the object
                continue
            sm.set_seq1(na[i])
            if sm.quick_ratio() < SIMILAR:
                continue
            r = sm.ratio()
            if r >= SIMILAR:
                out.append((r, i, j))
    return sorted(out, reverse=True)


def compare(a: list[dict], b: list[dict], avisos: list | None = None) -> tuple[int, list[dict]]:
    na, nb = [norm(x["texto"]) for x in a], [norm(x["texto"]) for x in b]
    sm = difflib.SequenceMatcher(None, na, nb, autojunk=False)
    gone, came, same = [], [], 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            same += i2 - i1
        gone += list(range(i1, i2)) if op in ("delete", "replace") else []
        came += list(range(j1, j2)) if op in ("insert", "replace") else []
    units = []  # (tipo, i or None, j or None)
    free: dict = {}
    for j in came:
        free.setdefault(nb[j], []).append(j)
    left_gone = []
    for i in gone:  # the same text somewhere else: it moved
        js = free.get(na[i])
        if js:
            units.append(("mudou-de-lugar", i, js.pop(0)))
        else:
            left_gone.append(i)
    used = {u[2] for u in units}
    gone, came = set(left_gone), {j for j in came if j not in used}
    for r, i, j in _pairs(na, nb, sorted(gone), sorted(came), avisos):  # the most alike first
        if i in gone and j in came:
            units.append(("mudou", i, j))
            gone.remove(i)
            came.remove(j)
    units += [("saiu", i, None) for i in sorted(gone)] + [("entrou", None, j) for j in sorted(came)]

    near = _nearness(units)
    units.sort(key=lambda u: (u[2] if u[2] is not None else near(u[1]), u[1] if u[1] is not None else -1))
    groups: list[list] = []
    for u in units:  # neighbours of the same kind make one block
        g = groups[-1] if groups else None
        if g and g[-1][0] == u[0] and all(
                (x is None and y is None) or (x is not None and y is not None and y == x + 1)
                for x, y in ((g[-1][1], u[1]), (g[-1][2], u[2]))):
            g.append(u)
        else:
            groups.append([u])
    out = []
    for g in groups:
        item = {"tipo": g[0][0]}
        for side, idx, src in (("antes", 1, a), ("depois", 2, b)):
            ids = [u[idx] for u in g if u[idx] is not None]
            if ids:
                item[side] = {"linhas": [src[ids[0]]["linhas"][0], src[ids[-1]]["linhas"][1]],
                              "texto": "\n\n".join(src[k]["texto"] for k in ids)}
        out.append(item)
    return same, out


def _nearness(units: list):
    """Where a removed block sits in the new capture: just after what came before it (sorted once, not per block)."""
    both = sorted((u[1], u[2]) for u in units if u[1] is not None and u[2] is not None)
    keys, best, m = [x for x, _ in both], [], -1
    for _, j in both:
        m = max(m, j)
        best.append(m)

    def near(i: int) -> float:
        k = bisect.bisect_left(keys, i)
        return (best[k - 1] if k else -1) + 0.5
    return near


def captures(root: Path, url: str) -> list[Path]:
    found = []
    for p in root.rglob("*"):
        if p.suffix not in (".md", ".txt") or not p.is_file():
            continue
        data, _, _ = W.parse_frontmatter(W.read(p))
        if data and str(data.get("source_url", "")).rstrip("/") == url.rstrip("/"):
            found.append((str(data.get("ingested", "")), len(p.name), p.name, p))
    return [x[-1] for x in sorted(found)]


def show(p: Path) -> str:
    parts = p.resolve().parts
    if "raw" in parts:
        return "/".join(parts[len(parts) - 1 - parts[::-1].index("raw"):])
    return str(p)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--url")
    ap.add_argument("--json", action="store_true")
    x = ap.parse_args()
    ps = [Path(p).expanduser() for p in x.paths]
    if len(ps) == 1 and ps[0].is_dir() and x.url:
        found = captures(ps[0], x.url)
        if len(found) < 2:
            print(f"só achei {len(found)} captura(s) de {x.url}: não há com o que comparar", file=sys.stderr)
            return 1
        ps = found[-2:]
    elif len(ps) != 2:
        print("use: raw_diff.py ANTES DEPOIS, ou raw_diff.py DIR --url URL", file=sys.stderr)
        return 2
    avisos: list = []
    same, out = compare(blocks(ps[0]), blocks(ps[1]), avisos)
    for m in avisos:
        print(f"aviso: {m}", file=sys.stderr)
    if x.json:
        d = {"antes": show(ps[0]), "depois": show(ps[1]), "iguais": same, "blocos": out}
        if avisos:
            d["aviso"] = " ".join(avisos)
        print(json.dumps(d, ensure_ascii=False, indent=2))
        return 0
    print(f"antes:  {show(ps[0])}\ndepois: {show(ps[1])}")
    if not out:
        print(f"nenhuma mudança no texto ({same} blocos iguais)")
        return 0
    n = {t: sum(1 for o in out if o["tipo"] == t) for t in ("entrou", "saiu", "mudou", "mudou-de-lugar")}
    print(f"{same} blocos iguais; " + ", ".join(f"{v} {k.replace('-', ' ')}" for k, v in n.items() if v))
    for k, o in enumerate(out, 1):
        where = " · ".join(f"{s} {o[s]['linhas'][0]}-{o[s]['linhas'][1]}" for s in ("antes", "depois") if s in o)
        print(f"\n### {k}. {o['tipo'].replace('-', ' ')} · {where}")
        if o["tipo"] == "mudou-de-lugar":
            print("  " + o["depois"]["texto"].replace("\n", "\n  "))
            continue
        if "antes" in o:
            print("\n".join("- " + l for l in o["antes"]["texto"].splitlines()))
        if "depois" in o:
            print("\n".join("+ " + l for l in o["depois"]["texto"].splitlines()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
