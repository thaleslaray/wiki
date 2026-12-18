#!/usr/bin/env python3
"""Stamp and check the frontmatter of raw sources (source_url, ingested, sha256).

usage:
  raw_hash.py stamp FILE [--url URL] [--date YYYY-MM-DD]
                  [--autor NOME] [--publicado AAAA-MM-DD] [--tipo TIPO]
                  [--completa sim|nao|nao-conferido] [--motivo TEXTO] [--veio-de URL]
                  [--confiabilidade alta|media|baixa]
      Adds or refreshes source_url / ingested / sha256 on a raw file.
      The hash covers only the body (everything after the closing ---).
      The ficha (autor, publicado, tipo, tamanho, completa, motivo_incompleta, veio_de)
      is written when any ficha option is given or the file already has one; then
      tamanho (lines of the body) is recounted and completa defaults to nao-conferido.
      confiabilidade comes from the SCHEMA's fixed rule (tipo + origin) whenever a ficha
      option is given; --confiabilidade overrides it.
      Without ficha options an old source keeps its header line for line, so the
      ^[raw/...:N] citations into it do not move.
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


TIPOS = {"pagina": "pagina", "página": "pagina", "post": "post", "repositorio": "repositorio",
         "repositório": "repositorio", "pdf": "pdf", "texto-colado": "texto-colado", "texto colado": "texto-colado",
         "transcricao": "transcricao", "transcrição": "transcricao"}
COMPLETA = ("sim", "nao", "nao-conferido")
FICHA = ("autor", "publicado", "tipo", "tamanho", "completa", "motivo_incompleta", "veio_de", "confiabilidade")
CONFIABILIDADE = ("alta", "media", "baixa")
# A régua fixa do SCHEMA ("Confiabilidade da fonte"): pelo tipo e pela origem (source_url, ou veio_de).
_SOCIAL = ("x.com", "twitter.com", "instagram.com", "tiktok.com", "youtube.com", "youtu.be", "facebook.com",
           "linkedin.com", "threads.net", "threads.com", "reddit.com", "bsky.app")
_REPO = ("github.com", "gitlab.com", "codeberg.org", "bitbucket.org")
_ARTIGO = ("arxiv.org", "doi.org", "openreview.net", "aclanthology.org", "acm.org", "ieee.org", "nature.com",
           "science.org", "sciencedirect.com", "springer.com", "ncbi.nlm.nih.gov", "biorxiv.org", "medrxiv.org")
_DOC_PATH = re.compile(r"/(docs?|documentation|reference|api-reference|manual|guides?)(/|$)", re.I)


def _host_in(host: str, hosts: tuple) -> bool:
    return any(host == h or host.endswith("." + h) for h in hosts)


def regua_confiabilidade(tipo: str | None, origem: str | None) -> str:
    """alta | media | baixa, pela régua fixa: documentação, repositório e artigo científico são alta;
    post, rede social e texto colado sem origem são baixa; o resto (blog, página, PDF qualquer) é media."""
    from urllib.parse import urlparse
    u = urlparse(origem or "")
    host = (u.hostname or "").lower().removeprefix("www.")
    if tipo == "post" or _host_in(host, _SOCIAL):
        return "baixa"
    if tipo == "repositorio" or _host_in(host, _REPO) or _host_in(host, _ARTIGO):
        return "alta"
    if host.split(".")[0] in ("docs", "developer", "developers", "learn") or host.endswith("readthedocs.io") \
            or _DOC_PATH.search(u.path or ""):
        return "alta"
    if tipo == "texto-colado":
        return "baixa"
    return "media"
_OWN = re.compile(r"^(source_url|ingested|sha256|" + "|".join(FICHA) + r"):")


def check_ficha(ficha: dict) -> str | None:
    """The reason a ficha value is refused, or None."""
    t = ficha.get("tipo")
    if t is not None and t.strip().lower() not in TIPOS:
        return f"--tipo deve ser um de: {', '.join(sorted(set(TIPOS.values())))}"
    c = ficha.get("completa")
    if c is not None and c.strip().lower().replace("ã", "a") not in COMPLETA:
        return "--completa deve ser sim, nao ou nao-conferido"
    d = ficha.get("publicado")
    if d is not None and not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", d.strip()):
        return "--publicado deve ser AAAA-MM-DD (ou AAAA-MM, ou AAAA), a data que a própria fonte diz"
    k = ficha.get("confiabilidade")
    if k is not None and k.strip().lower().replace("é", "e") not in CONFIABILIDADE:
        return "--confiabilidade deve ser alta, media ou baixa"
    return None


def stamp(path: Path, url: str | None, date: str | None, ficha: dict | None = None) -> None:
    ficha = {k: v for k, v in (ficha or {}).items() if v is not None}
    text = W.read(path)
    fm, body = W.split_frontmatter(text)
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    lines = fm.splitlines() if fm is not None else []
    keep = [l for l in lines if not _OWN.match(l)]
    old_lines = {m.group(1): l for l in lines if (m := re.match(r"^(\w+):", l))}
    old = {m.group(1): m.group(2) for l in lines if (m := re.match(r"^(source_url|ingested):\s*(.*)$", l))}
    new = []
    src = url or old.get("source_url")
    if src:
        new.append(f"source_url: {src}")
    new.append(f"ingested: {date or old.get('ingested') or dt.date.today().isoformat()}")
    new.append(f"sha256: {digest}")
    if ficha or any(k in old_lines for k in FICHA):
        if "tipo" in ficha:
            ficha["tipo"] = TIPOS[ficha["tipo"].strip().lower()]
        if "completa" in ficha:
            ficha["completa"] = ficha["completa"].strip().lower().replace("ã", "a")
            if ficha["completa"] != "nao":
                ficha["motivo_incompleta"] = None  # the reason goes away with the problem
        ficha["tamanho"] = len(body.splitlines())
        if "confiabilidade" in ficha:
            ficha["confiabilidade"] = ficha["confiabilidade"].strip().lower().replace("é", "e")
        elif ficha.keys() - {"tamanho"}:  # a ficha mudou: a régua roda de novo; sem opções, nada se move
            tipo = ficha.get("tipo") or (old_lines.get("tipo", "").split(":", 1)[-1].strip() or None)
            vd = ficha.get("veio_de") or (old_lines.get("veio_de", "").split(":", 1)[-1].strip() or None)
            ficha["confiabilidade"] = regua_confiabilidade(tipo, src or vd)
        for k in FICHA:
            if k in ficha:
                if ficha[k] is not None and str(ficha[k]).strip() != "":
                    new.append(f"{k}: {W.yaml_value(ficha[k] if k == 'tamanho' else str(ficha[k]).strip())}")
            elif k in old_lines:
                new.append(old_lines[k])
            elif k == "completa":
                new.append("completa: nao-conferido")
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
    ap.add_argument("--autor", help="who wrote the source, as the source says")
    ap.add_argument("--publicado", help="publication date the source states (AAAA-MM-DD)")
    ap.add_argument("--tipo", help="pagina | post | repositorio | pdf | texto-colado | transcricao")
    ap.add_argument("--completa", help="sim | nao | nao-conferido")
    ap.add_argument("--motivo", help="why the source is incomplete (with --completa nao)")
    ap.add_argument("--veio-de", dest="veio_de", help="the source this one was downloaded from (post, Drive folder)")
    ap.add_argument("--confiabilidade", help="alta | media | baixa: só quando a régua do SCHEMA erra")
    x = ap.parse_args()
    p = Path(x.path).expanduser()
    if x.cmd == "stamp":
        ficha = {"autor": x.autor, "publicado": x.publicado, "tipo": x.tipo, "completa": x.completa,
                 "motivo_incompleta": x.motivo, "veio_de": x.veio_de, "confiabilidade": x.confiabilidade}
        problem = check_ficha(ficha)
        if problem:
            print(problem, file=sys.stderr)
            return 2
        stamp(p, x.url, x.date, ficha)
    elif x.cmd == "check":
        check(p, x.url)
    else:
        numbered(p, x.a, x.b)
    return 0


if __name__ == "__main__":
    sys.exit(main())
