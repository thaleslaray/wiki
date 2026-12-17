#!/usr/bin/env python3
"""Stamp and check the frontmatter of raw sources (source_url, ingested, sha256).

usage:
  raw_hash.py stamp FILE [--url URL] [--date YYYY-MM-DD]
      Adds or refreshes source_url / ingested / sha256 on a raw file.
      The hash covers only the body (everything after the closing ---).
  raw_hash.py check FILE [--url URL]
      Prints one of: new | unchanged | changed (exit 0) for a re-ingest decision.
      With --url and a directory instead of FILE, finds the raw file whose
      source_url matches.
  raw_hash.py numbered FILE [--from N] [--to M]
      Prints the body with line numbers that match the file on disk, so the
      agent can write ^[raw/...:N-M] citations.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402


def stamp(path: Path, url: str | None, date: str | None) -> None:
    text = W.read(path)
    fm, body = W.split_frontmatter(text)
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    lines = fm.splitlines() if fm is not None else []
    keep = [l for l in lines if not re.match(r"^(source_url|ingested|sha256):", l)]
    old = {m.group(1): m.group(2) for l in lines if (m := re.match(r"^(source_url|ingested):\s*(.*)$", l))}
    new = []
    src = url or old.get("source_url")
    if src:
        new.append(f"source_url: {src}")
    new.append(f"ingested: {date or old.get('ingested') or dt.date.today().isoformat()}")
    new.append(f"sha256: {digest}")
    out = "---\n" + "\n".join(new + keep) + "\n---\n" + body
    path.write_text(out, encoding="utf-8")
    print(f"stamped {path} sha256={digest[:12]}…")


def check(target: Path, url: str | None) -> None:
    files = [target]
    if target.is_dir():
        files = [p for p in target.rglob("*.md")]
    for p in files:
        data, body, _ = W.parse_frontmatter(W.read(p))
        if not data:
            continue
        if url and str(data.get("source_url", "")).rstrip("/") != url.rstrip("/"):
            continue
        stored = str(data.get("sha256", "")).strip()
        actual = W.body_sha256(W.read(p))
        state = "unchanged" if stored == actual else "changed"
        print(f"{state}\t{p}")
        return
    print("new")


def numbered(path: Path, a: int | None, b: int | None) -> None:
    lines = W.read(path).splitlines()
    a = a or 1
    b = b or len(lines)
    for i in range(a, min(b, len(lines)) + 1):
        print(f"{i:>5} | {lines[i - 1]}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["stamp", "check", "numbered"])
    ap.add_argument("path")
    ap.add_argument("--url")
    ap.add_argument("--date")
    ap.add_argument("--from", dest="a", type=int)
    ap.add_argument("--to", dest="b", type=int)
    x = ap.parse_args()
    p = Path(x.path).expanduser()
    if x.cmd == "stamp":
        stamp(p, x.url, x.date)
    elif x.cmd == "check":
        check(p, x.url)
    else:
        numbered(p, x.a, x.b)
    return 0


if __name__ == "__main__":
    sys.exit(main())
