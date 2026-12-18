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
      confiabilidade comes from the SCHEMA's fixed rule (tipo + origin) when the source has
      no confiabilidade line yet, or when the tipo or the origin change; --confiabilidade
      overrides it and marks it (confiabilidade_manual: sim), and later stamps keep it.
      Without ficha options an old source keeps its header line for line, so the
      ^[raw/...:N] citations into it do not move.
  raw_hash.py check FILE [--url URL]
      Prints one of: new | unchanged | changed (exit 0) for a re-ingest decision.
      With --url and a directory instead of FILE, finds the raw file whose
      source_url matches.
  raw_hash.py numbered FILE [--from N] [--to M]
      Prints the body with line numbers that match the file on disk, so the
      agent can write ^[raw/...:N-M] citations. It also notes the lines shown in
      .wiki/leituras.json, for escopo.
  raw_hash.py escopo FILE [FILE...]
      Says, per source, how much of the body was shown by numbered and which
      lines were never shown ("sem ler: 12-80"), so the report never claims a
      whole reading of a source read only in part.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402


TIPOS = {"pagina": "pagina", "página": "pagina", "post": "post", "repositorio": "repositorio",
         "repositório": "repositorio", "pdf": "pdf", "texto-colado": "texto-colado", "texto colado": "texto-colado",
         "transcricao": "transcricao", "transcrição": "transcricao"}
COMPLETA = ("sim", "nao", "nao-conferido")
FICHA = ("autor", "publicado", "tipo", "tamanho", "completa", "motivo_incompleta", "veio_de", "confiabilidade",
         "confiabilidade_manual")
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
        oldv = lambda k: old_lines.get(k, "").split(":", 1)[-1].strip() or None
        tipo = ficha.get("tipo") or oldv("tipo")
        vd = ficha.get("veio_de") or oldv("veio_de")
        if "confiabilidade" in ficha:  # a correção do dono: fica marcada, e nenhum carimbo depois a desfaz
            ficha["confiabilidade"] = ficha["confiabilidade"].strip().lower().replace("é", "e")
            ficha["confiabilidade_manual"] = "sim"
        elif oldv("confiabilidade_manual") == "sim":
            pass  # corrigida à mão antes: a linha antiga fica
        elif "confiabilidade" not in old_lines:
            if ficha.keys() - {"tamanho"}:  # ficha nova: a régua roda; sem opções, nada se move
                ficha["confiabilidade"] = regua_confiabilidade(tipo, src or vd)
        elif tipo != oldv("tipo") or src != old.get("source_url") or vd != oldv("veio_de"):
            ficha["confiabilidade"] = regua_confiabilidade(tipo, src or vd)  # o tipo ou a origem mudaram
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
    _note_read(path, a, min(b, len(lines)))


def _readings(path: Path) -> tuple[Path | None, str]:
    """The wiki's .wiki/leituras.json and the source's key in it (raw/...), or None outside a wiki."""
    parts = path.resolve().parts
    if "raw" not in parts:
        return None, ""
    k = len(parts) - 1 - parts[::-1].index("raw")
    return Path(*parts[:k]) / ".wiki" / "leituras.json", "/".join(parts[k:])


def _merge(ranges: list) -> list:
    out = []
    for a, b in sorted(ranges):
        if out and a <= out[-1][1] + 1:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _note_read(path: Path, a: int, b: int) -> None:
    """Notes lines a-b of the source as shown. Subagents read in parallel: the read-modify-write runs under a
    lock (.wiki/leituras.lock) and the new JSON goes to a temporary file swapped in with os.replace, so no
    reading is lost and a half-written file never exists."""
    store, key = _readings(path)
    if store is None or b < a:
        return
    digest = W.body_sha256(W.read(path))
    try:
        store.parent.mkdir(parents=True, exist_ok=True)
        with open(store.with_name(store.name + ".lock"), "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                data = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
            except ValueError:
                store.replace(store.with_name(store.name + ".corrompido"))  # kept aside, never wiped
                data = {}
            if not isinstance(data, dict):
                data = {}
            item = data.get(key) if isinstance(data.get(key), dict) and data[key].get("sha256") == digest else None
            item = item or {"sha256": digest, "lidas": []}
            item["lidas"] = _merge(item["lidas"] + [[a, b]])
            data[key] = item
            fd, tmp = tempfile.mkstemp(dir=store.parent, prefix=store.name + ".", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(data, fh, ensure_ascii=False, indent=1)
                os.replace(tmp, store)
            except BaseException:
                Path(tmp).unlink(missing_ok=True)
                raise
    except OSError:
        pass  # a reading note never blocks the reading


def escopo(path: Path) -> str:
    text = W.read(path)
    _, body = W.split_frontmatter(text)
    first = text[:len(text) - len(body)].count("\n") + 1
    last = first + len(body.splitlines()) - 1
    store, key = _readings(path)
    lidas = []
    if store is not None and store.exists():
        try:
            item = json.loads(store.read_text(encoding="utf-8")).get(key) or {}
        except (OSError, ValueError):
            item = {}
        if item.get("sha256") == W.body_sha256(text):
            lidas = item.get("lidas", [])
    seen = _merge([[max(a, first), min(b, last)] for a, b in lidas if b >= first and a <= last])
    total = last - first + 1
    n = sum(b - a + 1 for a, b in seen)
    gaps, cur = [], first
    for a, b in seen:
        if a > cur:
            gaps.append(f"{cur}-{a - 1}" if a - 1 > cur else str(cur))
        cur = b + 1
    if cur <= last:
        gaps.append(f"{cur}-{last}" if last > cur else str(cur))
    name = key or str(path)
    if not gaps:
        return f"{name}: lida inteira ({total} linhas)"
    return f"{name}: lidas {n} de {total} linhas; sem ler: {', '.join(gaps)}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["stamp", "check", "numbered", "escopo"])
    ap.add_argument("path")
    ap.add_argument("more", nargs="*", help="escopo: more sources")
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
    elif x.cmd == "escopo":
        for q in [p] + [Path(m).expanduser() for m in x.more]:
            print(escopo(q))
    else:
        numbered(p, x.a, x.b)
    return 0


if __name__ == "__main__":
    sys.exit(main())
