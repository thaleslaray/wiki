#!/usr/bin/env python3
"""Capture a web source into raw/, literally, and stamp it.

usage: fetch_source.py URL [URL...] [--lista ARQUIVO|-] [--jobs 6] [--wiki PATH] [--name slug] [--dry-run]

With several URLs, or --lista with a pasted list (every link in it), downloads them in parallel
and prints one summary: total, ok, falhas and one result per link, in the same order. One bad
link never stops the others. Exit 5 when some failed.
A link already captured (same source_url in raw/) is not downloaded again: the result points to
the existing file with "ja_existia": true. The same goes for the same content reached by another
URL (compared without the URL lines the capture adds): "ja_existia": true and "duplicata_de" with
the existing file. --de-novo downloads and saves it again.

Picks the most faithful route for each kind of URL, in this order:
  0a. A GitHub repository (root or /tree/...) -> shallow clone in a temporary folder; the README,
                                        docs, SKILL/AGENTS/CLAUDE.md, changelog and manifests are joined
                                        into one text with the commit id; the clone is deleted
  0c. A GitHub issue, PR, release or profile -> `gh api` (body and comments; title and notes; data
                                        and profile README) as clean markdown, method "gh-api"; a wiki
                                        page from the <repo>.wiki.git repository. Without gh: refused,
                                        saying how to fix it. Never the web reader.
  0b. An image (image/*)               -> saved as it is in raw/assets/
  0. A post on X, Instagram, TikTok or YouTube, when SCRAPECREATORS_API_KEY is set
                                     -> the ScrapeCreators API: author, date, numbers, the full
                                        text and, for videos, the transcript (1 to 2 credits).
                                        Without the key, social links follow the routes below,
                                        which usually hit a login wall.
  1. GitHub gist / blob / raw text  -> the raw endpoint (curl-like, exact text)
  2. PDF                             -> raw/papers/<name>.pdf + <name>.md from `pdftotext`
                                        (fallback: context-dev, then line wrapping)
  3. text/plain, text/markdown       -> saved as is
  4. HTML                            -> the web connector (conectores/web), free first: crw
                                        (local program; off with LLM_WIKI_SEM_CRW=1), then
                                        Exa's free public MCP endpoint (no key; off with
                                        LLM_WIKI_NO_KEYLESS=1), then the paid readers
                                        (context-dev, firecrawl CLI), then a stdlib
                                        HTML-to-text converter
If the site refuses the direct download, the remote readers are still tried.
Very long lines are wrapped at sentence ends so ^[file:N-M] citations stay useful.
Inline base64 images become "[IMAGE: alt]" so they do not swamp the text.
Refuses: pages that look empty or like a login wall; URLs that carry what looks like a
key, token or password (they would leak to the readers); URLs, and redirects, that point
to this machine, the local network or cloud metadata addresses.
Prints a JSON summary. Never overwrites: if the file exists, a numbered suffix is added.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import ipaddress
import json
import os
import queue
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import threading
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402
import wiki_segredos as SEG  # noqa: E402
from conectores import nucleo as C  # noqa: E402

sys.modules.setdefault("fetch_source", sys.modules[__name__])  # o conector web importa este módulo

UA = "Mozilla/5.0 (compatible; llm-wiki-skill/1.0)"
MAX_LINE = 400


# ---------------------------------------------------------------- safety (adapted from Hermes Agent)
# Hermes refuses URLs carrying secrets (agent/redaction/url.py) and blocks private/metadata
# targets, also after redirects (utils/url_safety.py). Same idea, smaller.
_KEY_SHAPES = re.compile(
    r"(?:sk-(?:proj-|ant-|or-)?[A-Za-z0-9]{20,}|sk_(?:live|test)_[A-Za-z0-9]{16,}|[pr]k_live_[A-Za-z0-9]{16,}"
    r"|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{16,}"
    r"|xox[abprs]-[A-Za-z0-9-]{10,}|A[KS]IA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|ya29\.[0-9A-Za-z_-]{20,}"
    r"|hf_[A-Za-z0-9]{20,}|ctxt_[A-Za-z0-9_]{10,}|fc-[a-f0-9]{20,}"
    r"|eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,})")
_SECRET_PARAMS = {
    "token", "access_token", "refresh_token", "id_token", "auth_token", "api_key", "apikey", "api-key",
    "key", "secret", "client_secret", "password", "passwd", "pwd", "auth", "authorization", "session",
    "sessionid", "session_id", "sig", "signature", "x-amz-signature", "x-amz-credential",
    "x-amz-security-token", "x-goog-signature", "x-goog-credential",
}
_METADATA_HOSTS = {"metadata.google.internal", "metadata.goog", "metadata"}
_METADATA_IPS = {"169.254.169.254", "169.254.170.2", "169.254.169.253", "100.100.100.200", "fd00:ec2::254"}
_CGNAT = ipaddress.ip_network("100.64.0.0/10")


def _held_secrets() -> list[str]:
    """Values of this machine's own secret-looking environment variables (as Hermes checks the
    keys the user holds): a URL carrying one would hand it to a third-party reader."""
    out = []
    for k, v in os.environ.items():
        if v and len(v) >= 12 and re.search(r"KEY|TOKEN|SECRET|PASSWORD|PAT\b|CREDENTIAL", k, re.I):
            out.append(v)
    out += [v for v in SEG._CACHE.values() if v and len(v) >= 12]  # as chaves já lidas do cofre
    return out


def secret_in_url(url: str) -> str | None:
    """Reason string when the URL looks like it carries a credential, else None."""
    for form in {url, urllib.parse.unquote(url)}:
        u = urllib.parse.urlsplit(form)
        if u.password:
            return "a URL traz usuário e senha"
        if _KEY_SHAPES.search(form):
            return "a URL traz algo com formato de chave de API ou token"
        for name, value in urllib.parse.parse_qsl(u.query, keep_blank_values=True):
            if name.lower() in _SECRET_PARAMS and len(value) >= 8:
                return f"a URL traz o parâmetro '{name}', que costuma ser credencial"
        for held in _held_secrets():
            if held in form:
                return "a URL contém o valor de uma chave configurada neste computador"
    return None


def _ip_blocked(ip: ipaddress._BaseAddress) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return (str(ip) in _METADATA_IPS or ip.is_private or ip.is_loopback or ip.is_link_local
            or ip.is_reserved or ip.is_multicast or ip.is_unspecified
            or (isinstance(ip, ipaddress.IPv4Address) and ip in _CGNAT))


def host_problem(url: str, resolve: bool = True) -> str | None:
    """Reason string when the URL points to this machine, the local network or cloud metadata."""
    u = urllib.parse.urlsplit(url)
    if u.scheme == "file":
        return None  # a local file the user chose; not a network request
    if u.scheme not in ("http", "https"):
        return f"esquema '{u.scheme}' não é permitido (use http ou https)"
    host = (u.hostname or "").rstrip(".").lower()
    if not host:
        return "a URL não tem endereço"
    if host in _METADATA_HOSTS or host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".lan")):
        return f"'{host}' é um endereço interno"
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        return f"'{host}' é um endereço interno" if _ip_blocked(literal) else None
    if not resolve:
        return None
    try:
        infos = socket.getaddrinfo(host, u.port or (443 if u.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except OSError:
        return None  # unresolvable: the download itself will fail with a clear error
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if _ip_blocked(ip):
            return f"'{host}' aponta para um endereço interno ({ip})"
    return None


class _SafeRedirects(urllib.request.HTTPRedirectHandler):
    """Check every redirect hop, so a public URL cannot bounce the download to an internal one."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        problem = host_problem(newurl) or secret_in_url(newurl)
        if problem:
            raise urllib.error.URLError(f"redirecionamento recusado: {problem}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SafeRedirects)

_B64_MD = re.compile(r"!\[([^\]]*)\]\(\s*data:image/[^)]*\)")
_B64_HTML = re.compile(r"<img\b[^>]*\bsrc\s*=\s*[\"']data:image/[^\"']*[\"'][^>]*>", re.I)


def strip_base64_images(text: str) -> str:
    """Inline base64 images (often hundreds of KB) become a short placeholder, as Hermes does."""
    text = _B64_MD.sub(lambda m: f"[IMAGE: {m.group(1).strip() or 'sem descrição'}]", text)

    def _html(m: re.Match) -> str:
        alt = re.search(r"\balt\s*=\s*[\"']([^\"']*)[\"']", m.group(0), re.I)
        return f"[IMAGE: {(alt.group(1).strip() if alt else '') or 'sem descrição'}]"
    return _B64_HTML.sub(_html, text)


# ---------------------------------------------------------------- helpers
def http_get(url: str, timeout: int = 60) -> tuple[bytes, str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with _OPENER.open(req, timeout=timeout) as r:
        return r.read(), r.headers.get("Content-Type", ""), r.geturl()


EXA_MCP_URL = "https://mcp.exa.ai/mcp"


def parse_mcp_text(body: str) -> str | None:
    """First text item of an MCP tools/call answer, plain JSON or SSE 'data:' lines (Exa uses SSE)."""
    cands = [body.strip()] if body.strip().startswith("{") else []
    cands += [l[len("data: "):] for l in re.split(r"\r\n|\r|\n", body) if l.startswith("data: ")]
    for c in cands:
        try:
            data = json.loads(c)
        except json.JSONDecodeError:
            continue
        if data.get("error"):
            return None
        res = data.get("result") or {}
        if res.get("isError"):
            return None
        for item in res.get("content") or []:
            if isinstance(item, dict) and item.get("text"):
                return str(item["text"])
    return None


EXA_CUT_RE = re.compile(r"\n*\[Showing characters (\d+) to (\d+)\. Call web_fetch_exa with this URL "
                        r"and offset=(\d+) to read more\.\]\s*$")
EXA_MAX_PAGES = 20


def exa_cortado(text: str | None) -> int | None:
    """Offset where the rest starts when the text ends with Exa's cut marker (from any reader); else None."""
    m = EXA_CUT_RE.search(text or "")
    return int(m.group(3)) if m else None


_NAO_E_PROSA_RE = re.compile(r"[#|>\-*`\d©]|\[|!\[|copyright\b", re.I)
_CORTE_MAXIMO = 400  # palavras: acima disso, um fim sem ponto é rodapé ("Artigos relacionados"), não corte


def termina_no_meio(text: str | None) -> str | None:
    """O fim do texto quando ele para no meio de uma frase (a chamada de uma matéria fechada, um trecho
    de índice); senão None.

    Sinal: texto curto cuja última linha é texto corrido sem pontuação no fim, logo depois de um
    parágrafo inteiro. Título, lista, link, tabela e linha de direitos autorais não contam."""
    linhas = [l.strip() for l in (text or "").splitlines() if l.strip()]
    if len(linhas) < 2 or _palavras(text) >= _CORTE_MAXIMO:
        return None
    ultima, anterior = linhas[-1], linhas[-2]

    def corrido(linha: str) -> bool:
        return not _NAO_E_PROSA_RE.match(linha) and "](" not in linha and "http" not in linha

    if not (corrido(ultima) and ultima[-1].islower()):
        return None
    if not (corrido(anterior) and len(anterior.split()) >= 12 and anterior[-1] in ".!?\"”)"):
        return None
    return ultima[-60:]


def _exa_call(url: str, offset: int = 0) -> str | None:
    """One POST to Exa's free MCP endpoint; the text of the answer or None."""
    args = {"urls": [url]}
    if offset:
        args["offset"] = offset
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                          "params": {"name": "web_fetch_exa", "arguments": args}}).encode()
    req = urllib.request.Request(EXA_MCP_URL, data=payload, method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return parse_mcp_text(r.read().decode("utf-8", errors="replace"))
    except Exception:
        return None


def _exa_strip_header(text: str, url: str) -> str:
    """A continuation page may repeat Exa's '# title / URL: ...' header; drop it when it does."""
    m = re.match(r"(?:#[^\n]*\n)?URL: *(\S+)[ \t]*\n\n?", text)
    return text[m.end():] if m and m.group(1).rstrip("/") == url.rstrip("/") else text


def via_exa_keyless(url: str) -> str | None:
    """Exa's free public MCP endpoint (the same keyless route Hermes uses). No key, rate limited.
    Sends only the URL. Off with LLM_WIKI_NO_KEYLESS=1. Long pages come cut with a marker at the end:
    asks for the rest by offset. If a page fails or the page limit is hit, the text keeps the marker,
    so fetch_one refuses it as cut instead of saving it as whole."""
    if os.environ.get("LLM_WIKI_NO_KEYLESS"):
        return None
    text = _exa_call(url)
    if not text or len(text.strip()) <= 200:
        return None
    for _ in range(EXA_MAX_PAGES - 1):
        offset = exa_cortado(text)
        if offset is None:
            break
        more = _exa_call(url, offset)
        if not more or not more.strip():
            break
        text = EXA_CUT_RE.sub("", text) + _exa_strip_header(more, url)
    return text


_WRITE_LOCK = threading.Lock()
SC_BASE = "https://api.scrapecreators.com"


def social_kind(url: str) -> str | None:
    """x | instagram | tiktok | youtube for a link to one post or video, else None."""
    u = urllib.parse.urlparse(url)
    host = re.sub(r"^(www|m|mobile|vm|vt)\.", "", u.netloc.lower())
    path = u.path
    if host in ("x.com", "twitter.com") and "/status/" in path:
        return "x"
    if host == "instagram.com" and re.match(r"^/(p|reel|reels|tv)/", path):
        return "instagram"
    if host == "tiktok.com" and ("/video/" in path or u.netloc.lower().startswith(("vm.", "vt."))):
        return "tiktok"
    if (host == "youtube.com" and (path == "/watch" or path.startswith("/shorts/"))) or host == "youtu.be":
        return "youtube"
    return None


def sc_get(path: str, **params: str) -> dict | None:
    key = SEG.segredo("SCRAPECREATORS_API_KEY")
    if not key:
        return None
    req = urllib.request.Request(f"{SC_BASE}{path}?{urllib.parse.urlencode(params)}",
                                 headers={"x-api-key": key, "User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
    except Exception:
        return None
    return data if isinstance(data, dict) and data.get("success") is not False else None


# ---------------------------------------------------------------- t.co, artigo do X, pasta do Drive
_TCO_RE = re.compile(r"https?://t\.co/[A-Za-z0-9]+")
_TCO_CACHE: dict[str, tuple[str | None, str | None]] = {}
TCO_MAX_HOPS = 5
TCO_MAX_IN_TEXT = 40
TCO_TEMPO_TOTAL = 15.0  # seconds to expand every t.co link of one source; what does not fit stays as it is
TCO_THREADS = 4


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # keep the 30x: we only want its Location


def tco_lookup(url: str) -> str | None:
    """Where one t.co link points (its Location, or the page's meta refresh), without following it."""
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8", "Accept": "*/*"})
    try:
        with opener.open(req, timeout=20) as r:
            body = r.read(20000).decode("utf-8", errors="replace")
            loc = r.headers.get("Location")
    except urllib.error.HTTPError as e:
        loc, body = e.headers.get("Location"), ""
    except Exception:
        return None
    if not loc:
        m = re.search(r"URL=([^\"'>\s]+)", body, re.I) or re.search(r"location\.replace\([\"']([^\"']+)", body)
        loc = m.group(1).replace("\\/", "/") if m else None
    return urllib.parse.urljoin(url, loc) if loc else None


def expand_tco(url: str, deadline: float | None = None) -> tuple[str | None, str | None]:
    """(real address, None) or (None, reason). Every hop passes the same checks as a download.
    With a deadline (time.monotonic()), no new hop starts after it, and that answer is not kept."""
    if url in _TCO_CACHE:
        return _TCO_CACHE[url]
    cur, out = url, (None, "o t.co redireciona demais")
    for _ in range(TCO_MAX_HOPS):
        if deadline is not None and time.monotonic() >= deadline:
            return None, "o tempo para expandir o t.co acabou"
        nxt = tco_lookup(cur)
        if not nxt:
            out = (None, "o t.co não devolveu o endereço")
            break
        scheme = urllib.parse.urlsplit(nxt).scheme
        problem = (None if scheme in ("http", "https") else f"esquema '{scheme}' não é permitido") \
            or secret_in_url(nxt) or host_problem(nxt)
        if problem:
            out = (None, problem)
            break
        if not _TCO_RE.fullmatch(nxt.split("?")[0]):
            out = (nxt, None)
            break
        cur = nxt
    _TCO_CACHE[url] = out
    return out


def expand_tco_in_text(text: str) -> str:
    """Swap each t.co link in the text for its real address; refused or dead ones stay as they are.

    The lookups run in a few threads and all of them share TCO_TEMPO_TOTAL seconds: the links not
    expanded by then stay short. The threads are daemons and start no new hop after the deadline,
    so a slow t.co never holds the capture (nor the end of the program)."""
    shorts = list(dict.fromkeys(_TCO_RE.findall(text or "")))[:TCO_MAX_IN_TEXT]
    if not shorts:
        return text
    deadline = time.monotonic() + TCO_TEMPO_TOTAL
    todo: queue.SimpleQueue = queue.SimpleQueue()
    for short in shorts:
        todo.put(short)
    found: dict[str, str] = {}
    lock = threading.Lock()

    def worker():
        while time.monotonic() < deadline:
            try:
                short = todo.get_nowait()
            except queue.Empty:
                return
            real, _ = expand_tco(short, deadline)
            if real:
                with lock:
                    found[short] = real
    threads = [threading.Thread(target=worker, daemon=True) for _ in range(min(TCO_THREADS, len(shorts)))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(max(0.0, deadline - time.monotonic()))
    with lock:
        got = dict(found)
    for short in shorts:  # in the text's order, so the result does not depend on which thread ended first
        if short in got:
            text = re.sub(re.escape(short) + r"(?![A-Za-z0-9])", lambda _m, r=got[short]: r, text)
    return text


def x_article(url: str) -> bool:
    u = urllib.parse.urlsplit(url)
    host = re.sub(r"^(www|mobile)\.", "", u.netloc.lower())
    return host in ("x.com", "twitter.com") and bool(re.match(r"^/i/article/\d+", u.path))


DRIVE_DOWNLOAD = "https://drive.google.com/uc?export=download&id="


def drive_folder_id(url: str) -> str | None:
    u = urllib.parse.urlsplit(url)
    if u.netloc.lower() != "drive.google.com":
        return None
    m = re.match(r"^/drive/(?:u/\d+/)?folders/([A-Za-z0-9_-]+)", u.path)
    return m.group(1) if m else None


def drive_folder_files(page_bytes: bytes) -> list[tuple[str, str]]:
    """(id, name) of each file listed in a public Drive folder page (rows <tr data-id=... data-target="doc">)."""
    page = page_bytes.decode("utf-8", errors="replace")
    out = []
    for m in re.finditer(r"<tr\b[^>]*>", page):
        tag = m.group(0)
        fid = re.search(r'\bdata-id="([A-Za-z0-9_-]{10,})"', tag)
        if not fid or 'data-target="doc"' not in tag:
            continue
        rest = page[m.end():m.end() + 20000]
        name = re.search(r'<strong class="DNoYtb">([^<]+)</strong>', rest)
        name = html.unescape(name.group(1)).strip() if name else fid.group(1)
        if (fid.group(1), name) not in out:
            out.append((fid.group(1), name))
    return out


def _drive_folder(url: str, root: Path, dry_run: bool, again: bool) -> tuple[int, dict]:
    """Each file of a public Drive folder becomes its own source (veio_de: the folder)."""
    try:
        body, _, _ = http_get(url)
    except Exception as e:
        return 2, {"ok": False, "error": f"falha ao abrir a pasta do Drive: {e}", "url": url}
    files = drive_folder_files(body)
    if not files:
        return 3, {"ok": False, "error": "nenhum arquivo encontrado na pasta do Drive (pasta vazia, privada, "
                   "só com subpastas, ou a página mudou de formato).", "url": url, "method": "drive-pasta"}
    results = []
    for fid, name in files:
        stem = name.rsplit(".", 1)[0] if "." in name else name
        code, res = fetch_one(DRIVE_DOWNLOAD + fid, root, name_arg=stem, dry_run=dry_run, again=again, veio_de=url)
        res.update({"veio_de": url, "arquivo": name})
        results.append(res)
    ok = all(r.get("ok") for r in results)
    return (0 if ok else 5), {"ok": ok, "method": "drive-pasta", "url": url, "arquivos": results}


def _num(n) -> str:
    try:
        return f"{int(n):,}".replace(",", ".")
    except (TypeError, ValueError):
        return ""


def _when(ts) -> str:
    try:
        return dt.datetime.fromtimestamp(int(ts), dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except (TypeError, ValueError, OSError):
        return str(ts or "")


def _post_md(title: str, url: str, author: str, when: str, numbers: dict, text: str,
             transcript: str = "", images: list | None = None) -> str:
    lines = [f"# {title}", "", f"- Autor: {author}", f"- Data: {when}", f"- Link: {url}"]
    shown = ", ".join(f"{k}: {v}" for k, v in numbers.items() if v)
    if shown:
        lines.append(f"- Números na captura: {shown}")
    text = expand_tco_in_text(text or "")
    lines += ["", "## Texto", "", (text or "(sem texto)").strip()]
    links = [u for u in URL_RE.findall(text or "") if "t.co/" not in u]
    if links:
        lines += ["", "## Links no post", ""] + [f"- {u.rstrip('.,;:)')}" for u in dict.fromkeys(links)]
    if images:
        lines += ["", "## Imagens", ""] + [f"- {u}" for u in dict.fromkeys(images)]
    if transcript.strip():
        lines += ["", "## Transcrição", "", transcript.strip()]
    return "\n".join(lines) + "\n"


def _sc_x(url: str):
    d = sc_get("/v1/twitter/tweet", url=url)
    if not d or "legacy" not in d:
        return None
    leg = d.get("legacy") or {}
    user = ((d.get("core") or {}).get("user_results") or {}).get("result") or {}
    core = user.get("core") or {}
    handle = core.get("screen_name") or (user.get("legacy") or {}).get("screen_name") or ""
    name = core.get("name") or (user.get("legacy") or {}).get("name") or handle
    note = (((d.get("note_tweet") or {}).get("note_tweet_results") or {}).get("result") or {}).get("text")
    text = note or leg.get("full_text") or ""
    for m in (leg.get("entities") or {}).get("urls") or []:  # t.co links -> real addresses
        if m.get("url") and m.get("expanded_url"):
            text = text.replace(m["url"], m["expanded_url"])
    when = leg.get("created_at") or ""
    try:
        when = dt.datetime.strptime(when, "%a %b %d %H:%M:%S %z %Y").strftime("%Y-%m-%d %H:%M UTC")
    except ValueError:
        pass
    nums = {"curtidas": _num(leg.get("favorite_count")), "reposts": _num(leg.get("retweet_count")),
            "respostas": _num(leg.get("reply_count")), "visualizações": _num((d.get("views") or {}).get("count"))}
    media = (leg.get("extended_entities") or leg.get("entities") or {}).get("media") or []
    images = [m.get("media_url_https") for m in media if m.get("type") == "photo" and m.get("media_url_https")]
    for m in media:  # the media's own t.co link is not part of the text
        if m.get("url"):
            text = text.replace(m["url"], "").strip()
    md = _post_md(f"Post de @{handle} no X", url, f"{name} (@{handle})", when, nums, text, images=images)
    return md, f"x-{handle}-{d.get('rest_id', '')}", "articles"


def _sc_instagram(url: str):
    d = sc_get("/v1/instagram/post", url=url)
    m = ((d or {}).get("data") or {}).get("xdt_shortcode_media")
    if not m:
        return None
    owner = m.get("owner") or {}
    edges = (m.get("edge_media_to_caption") or {}).get("edges") or []
    text = (edges[0].get("node") or {}).get("text", "") if edges else ""
    transcript = ""
    if m.get("is_video"):
        tr = sc_get("/v2/instagram/media/transcript", url=url) or {}
        transcript = "\n\n".join(x.get("text", "") for x in tr.get("transcripts") or [] if x.get("text"))
    nums = {"curtidas": _num((m.get("edge_media_preview_like") or {}).get("count")),
            "comentários": _num(m.get("comment_count")), "visualizações": _num(m.get("video_play_count"))}
    user = owner.get("username", "")
    kids = [(e.get("node") or {}) for e in (m.get("edge_sidecar_to_children") or {}).get("edges") or []]
    images = [k.get("display_url") for k in kids if k.get("display_url") and not k.get("is_video")] or \
        ([m.get("display_url")] if m.get("display_url") and not m.get("is_video") else [])
    md = _post_md(f"Post de @{user} no Instagram", url, f"{owner.get('full_name') or user} (@{user})",
                  _when(m.get("taken_at_timestamp")), nums, text, transcript, images=images)
    return md, f"instagram-{user}-{m.get('shortcode', '')}", "transcripts" if transcript else "articles"


def _sc_tiktok(url: str):
    d = sc_get("/v2/tiktok/video", url=url, get_transcript="true")
    v = (d or {}).get("aweme_detail")
    if not v:
        return None
    a, s = v.get("author") or {}, v.get("statistics") or {}
    transcript = d.get("transcript") if isinstance(d.get("transcript"), str) else ""
    if transcript.lstrip().startswith("WEBVTT"):  # keep only the spoken lines
        transcript = "\n".join(l for l in transcript.splitlines()
                               if l.strip() and "-->" not in l and l.strip() != "WEBVTT" and not l.strip().isdigit())
    nums = {"curtidas": _num(s.get("digg_count")), "comentários": _num(s.get("comment_count")),
            "visualizações": _num(s.get("play_count"))}
    user = a.get("unique_id", "")
    md = _post_md(f"Vídeo de @{user} no TikTok", url, f"{a.get('nickname') or user} (@{user})",
                  _when(v.get("create_time")), nums, v.get("desc", ""), transcript)
    return md, f"tiktok-{user}-{v.get('aweme_id', '')}", "transcripts" if transcript else "articles"


def _sc_youtube(url: str):
    d = sc_get("/v1/youtube/video", url=url)
    if not d or not d.get("title"):
        return None
    tr = sc_get("/v1/youtube/video/transcript", url=url) or {}
    transcript = "\n".join(f"[{x.get('startTimeText', '')}] {x.get('text', '').strip()}"
                           for x in tr.get("transcript") or [] if isinstance(x, dict) and x.get("text"))
    ch = d.get("channel") or {}
    nums = {"curtidas": _num(d.get("likeCountInt")), "comentários": _num(d.get("commentCountInt")),
            "visualizações": _num(d.get("viewCountInt")), "duração": d.get("durationFormatted") or ""}
    md = _post_md(d["title"], url, f"{ch.get('title') or ''} ({ch.get('url') or ''})",
                  d.get("publishDate") or d.get("publishDateText") or "", nums, d.get("description") or "",
                  transcript)
    return md, f"youtube-{W.slugify(d['title'])[:50]}-{d.get('id', '')}", "transcripts" if transcript else "articles"


def via_conector(nome: str, url: str):
    """(markdown, nome do arquivo, subpasta, ficha, resultado) pelo conector que aceita o link, ou None.

    None quando o conector não trouxe o texto principal: aí o fetch_one segue para as reservas
    (ScrapeCreators, leitores web). O contrato do `ler.py` está em conectores/CLAUDE.md."""
    try:
        mod = C.modulo(nome, "ler")
        res = mod.ler(url) if mod else None
    except Exception:
        return None
    if not res or not res.get("ok"):
        return None
    inteiro, motivo = C.completo(res)
    ficha = {"completa": inteiro, **({} if inteiro else {"motivo_incompleta": motivo})}
    subpasta = mod.subpasta(res) if hasattr(mod, "subpasta") else "articles"
    return mod.para_markdown(res), mod.nome_do_arquivo(res), subpasta, ficha, res


def via_leitor_web(url: str, html):
    """(texto, método, resultado) de uma página comum pelo conector geral (hoje, `conectores/web`).

    `html`: os bytes do HTML já baixado, ou False quando o site recusou o pedido direto. O conector tenta
    os caminhos do manifesto na ordem (grátis primeiro) e recusa o que não é leitura. Sem leitura inteira
    mas com uma leitura recusada, devolve a recusada: as checagens do `fetch_one` (espelho da
    documentação, página de erro, login) decidem o que dizer. (None, None, resultado) quando nada veio."""
    nome = C.geral(url)
    try:
        mod = C.modulo(nome, "ler") if nome else None
        res = mod.ler(url, html=html) if mod else None
    except Exception:
        res = None
    if not res:
        return None, None, None
    if res.get("ok"):
        return res["texto"], res["de_onde"], res
    recusada = (res.get(nome) or {}).get("recusada")
    if recusada:
        return recusada["texto"], recusada["caminho"], res
    return None, None, res


def via_scrapecreators(url: str):
    """(markdown, name, raw subfolder) for a social post, or None without the key or on failure."""
    kind = social_kind(url)
    if not kind or not SEG.segredo("SCRAPECREATORS_API_KEY"):
        return None
    try:
        return {"x": _sc_x, "instagram": _sc_instagram, "tiktok": _sc_tiktok, "youtube": _sc_youtube}[kind](url)
    except Exception:
        return None


REPO_TEXT_LIMIT = 60_000      # characters kept from one file
REPO_LOW_LIMIT = 8_000        # characters kept from one low-weight file (changelog, license, old docs)
REPO_LOW_TOTAL = 30_000       # characters kept from all low-weight files together
REPO_TOTAL_LIMIT = 600_000    # characters kept from one repository
REPO_TREE_LIMIT = 300         # paths listed in the structure section
_LOW_NAMES = ("changelog", "changes", "history", "news", "license", "licence", "copying", "notice", "authors")
_LOW_DIRS = {"changelog", "changelogs", "changes", "releases", "release-notes", "release_notes", "versioned_docs",
             "versioned_sidebars", "archive", "archived", "legacy", "old"}
_TEXT_SUFFIXES = (".md", ".mdx", ".txt", ".rst", "")


def repo_url(url: str) -> str | None:
    """The clone URL for a link to a GitHub repository (its root or /tree/...), else None."""
    u = urllib.parse.urlparse(url)
    if u.netloc.lower() not in ("github.com", "www.github.com"):
        return None
    parts = [p for p in u.path.split("/") if p]
    if len(parts) == 2 or (len(parts) >= 3 and parts[2] == "tree"):
        return f"https://github.com/{parts[0]}/{parts[1].removesuffix('.git')}.git"
    return None


def github_page(url: str) -> bool:
    """A github.com page that is not a repository nor a file (issue, PR, release, wiki, profile...)."""
    u = urllib.parse.urlparse(url)
    return (u.netloc.lower() in ("github.com", "www.github.com") and not repo_url(url)
            and "/blob/" not in u.path and "/raw/" not in u.path)


# ---------------------------------------------------------------- issue, PR, release, wiki e perfil do GitHub
class GhErro(Exception):
    """`gh api` answered with an error (404, no permission, not signed in...)."""


class GhAusente(GhErro):
    """The GitHub CLI is not installed."""


def gh_api(path: str, accept: str | None = None):
    """The answer of `gh api <path>`: parsed JSON, or the text itself when `accept` asks for a raw body."""
    if not shutil.which("gh"):
        raise GhAusente("o gh (GitHub CLI) não está instalado")
    cmd = ["gh", "api", path] + (["-H", f"Accept: {accept}"] if accept else [])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1"))
    except subprocess.TimeoutExpired:
        raise GhErro("o gh api não respondeu em 60 s")
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip().splitlines()
        raise GhErro(msg[0] if msg else f"gh api saiu com o código {r.returncode}")
    return r.stdout if accept else json.loads(r.stdout or "null")


def _clonar(clone: str, dest: Path) -> bool:
    """Shallow clone of a git repository into dest. False on any failure."""
    if not shutil.which("git"):
        return False
    try:
        r = subprocess.run(["git", "clone", "--depth", "1", "--quiet", clone, str(dest)], capture_output=True,
                           text=True, timeout=240, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    except subprocess.TimeoutExpired:
        return False
    return r.returncode == 0


_GH_NOME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# first path segments of github.com that are pages of the site, not a user or an organization
_GH_SITE = {"about", "apps", "collections", "contact", "codespaces", "customer-stories", "dashboard", "discussions",
            "education", "enterprise", "events", "explore", "features", "home", "issues", "join", "login",
            "logout", "marketplace", "mobile", "new", "nonprofit", "notifications", "orgs", "organizations",
            "pricing", "pulls", "readme", "resources", "search", "security", "sessions", "settings", "signup",
            "site", "solutions", "sponsors", "stars", "team", "topics", "trending", "users", "watching",
            "why-github", "copilot", "premium-support"}
_GH_POR_PAGINA = 100
_GH_MAX_PAGINAS = 10  # up to 1.000 comments per list


def github_alvo(url: str) -> tuple[str, ...] | None:
    """What a github.com page is, read from its path: ("issue"|"pull", owner, repo, n), ("release", owner,
    repo, tag or "" for the list or "latest"), ("wiki", owner, repo, page), ("perfil", owner); None when
    it is none of these (the site's own pages, discussions, actions...)."""
    parts = [urllib.parse.unquote(p) for p in urllib.parse.urlparse(url).path.split("/") if p]
    if not parts or not all(_GH_NOME.fullmatch(p) for p in parts[:2]) or ".." in parts[:2]:
        return None
    if len(parts) == 1:
        return None if parts[0].lower() in _GH_SITE else ("perfil", parts[0])
    owner, repo, rest = parts[0], parts[1].removesuffix(".git"), parts[2:]
    if owner.lower() in _GH_SITE:
        return None
    if len(rest) >= 2 and rest[0] in ("issues", "pull") and rest[1].isdigit():
        return ("issue" if rest[0] == "issues" else "pull", owner, repo, rest[1])
    if rest and rest[0] == "releases":
        if len(rest) == 1:
            return ("release", owner, repo, "")
        if rest[1] == "latest" and len(rest) == 2:
            return ("release", owner, repo, "latest")
        if rest[1] == "tag" and len(rest) >= 3:
            return ("release", owner, repo, "/".join(rest[2:]))
        return None
    if rest and rest[0] == "wiki":
        if len(rest) == 1:
            return ("wiki", owner, repo, "Home")
        return ("wiki", owner, repo, rest[1]) if len(rest) == 2 and not rest[1].startswith("_") else None
    return None


def _gh_lista(path: str) -> list:
    """Every item of a paged list of the API (comments), up to _GH_MAX_PAGINAS pages."""
    out = []
    for page in range(1, _GH_MAX_PAGINAS + 1):
        sep = "&" if "?" in path else "?"
        got = gh_api(f"{path}{sep}per_page={_GH_POR_PAGINA}&page={page}") or []
        out += got
        if len(got) < _GH_POR_PAGINA:
            break
    return out


def _gh_quem(d: dict | None) -> str:
    return "@" + ((d or {}).get("user") or (d or {}).get("author") or {}).get("login", "?")


def _gh_dia(ts: str | None) -> str:
    return (ts or "")[:10] or "?"


def _gh_corpo(body: str | None) -> str:
    return (body or "").replace("\r\n", "\n").strip() or "(sem texto)"


def _gh_comentarios(titulo: str, itens: list, com_arquivo: bool = False) -> str:
    if not itens:
        return f"## {titulo}\n\nNenhum.\n"
    blocos = []
    for c in itens:
        onde = f", em `{c.get('path')}`" if com_arquivo and c.get("path") else ""
        blocos.append(f"### {_gh_quem(c)}, {_gh_dia(c.get('created_at'))}{onde}\n\n{_gh_corpo(c.get('body'))}\n")
    return f"## {titulo} ({len(itens)})\n\n" + "\n".join(blocos)


def _gh_issue(kind: str, owner: str, repo: str, n: str, url: str) -> tuple[str, str]:
    if kind == "pull":
        d = gh_api(f"repos/{owner}/{repo}/pulls/{n}")
        estado = "mesclado" if d.get("merged") else d.get("state", "?")
        head = (f"# Pull request #{n}: {d.get('title', '')}\n\n- Link: {url}\n- Repositório: {owner}/{repo}\n"
                f"- Estado: {estado}\n- Autor: {_gh_quem(d)}\n- Aberto em: {_gh_dia(d.get('created_at'))}\n"
                f"- Ramos: {(d.get('head') or {}).get('ref', '?')} → {(d.get('base') or {}).get('ref', '?')}\n")
        extra = "\n" + _gh_comentarios("Comentários de revisão no código",
                                         _gh_lista(f"repos/{owner}/{repo}/pulls/{n}/comments"), com_arquivo=True)
    else:
        d = gh_api(f"repos/{owner}/{repo}/issues/{n}")
        rotulos = ", ".join(l.get("name", "") for l in d.get("labels") or []) or "nenhum"
        head = (f"# Issue #{n}: {d.get('title', '')}\n\n- Link: {url}\n- Repositório: {owner}/{repo}\n"
                f"- Estado: {d.get('state', '?')}\n- Autor: {_gh_quem(d)}\n- Aberta em: {_gh_dia(d.get('created_at'))}\n"
                f"- Rótulos: {rotulos}\n")
        extra = ""
    comentarios = _gh_comentarios("Comentários", _gh_lista(f"repos/{owner}/{repo}/issues/{n}/comments"))
    text = f"{head}\n## Descrição\n\n{_gh_corpo(d.get('body'))}\n\n{comentarios}{extra}"
    nome = "issue" if kind == "issue" else "pr"
    return text, f"github-{owner}-{repo}-{nome}-{n}-{d.get('title', '')}"


def _gh_release(owner: str, repo: str, tag: str, url: str) -> tuple[str, str]:
    def uma(r: dict, nivel: str) -> str:
        return (f"{nivel} {r.get('name') or r.get('tag_name', '')}\n\n- Tag: {r.get('tag_name', '?')}\n"
                f"- Publicada em: {_gh_dia(r.get('published_at'))}\n\n{_gh_corpo(r.get('body'))}\n")
    if tag:
        path = (f"repos/{owner}/{repo}/releases/latest" if tag == "latest"
                else f"repos/{owner}/{repo}/releases/tags/{urllib.parse.quote(tag, safe='')}")
        r = gh_api(path)
        titulo = r.get("name") or r.get("tag_name", "")
        return (f"# Release de {owner}/{repo}: {titulo}\n\n- Link: {url}\n- Autor: {_gh_quem(r)}\n\n"
                + uma(r, "##"), f"github-{owner}-{repo}-release-{r.get('tag_name') or titulo}")
    rs = gh_api(f"repos/{owner}/{repo}/releases?per_page=30") or []
    corpo = "\n".join(uma(r, "##") for r in rs) or "Nenhuma release publicada.\n"
    return (f"# Releases de {owner}/{repo}\n\n- Link: {url}\n- Mostradas: as {len(rs)} mais recentes\n\n"
            + corpo, f"github-{owner}-{repo}-releases")


def _gh_perfil(owner: str, url: str) -> tuple[str, str]:
    d = gh_api(f"users/{owner}")
    login = d.get("login", owner)
    linhas = [f"- {rot}: {d[k]}" for rot, k in (("Tipo", "type"), ("Bio", "bio"), ("Empresa", "company"),
                                                 ("Local", "location"), ("Site", "blog"),
                                                 ("Repositórios públicos", "public_repos"),
                                                 ("Seguidores", "followers")) if d.get(k) not in (None, "")]
    readme = None
    caminhos = [f"repos/{login}/{login}/readme"]
    if d.get("type") == "Organization":
        caminhos.insert(0, f"repos/{login}/.github/contents/profile/README.md")
    for c in caminhos:
        try:
            readme = gh_api(c, accept="application/vnd.github.raw")
            break
        except GhAusente:
            raise
        except GhErro:
            continue
    nome = f"{d['name']} (@{login})" if d.get("name") else f"@{login}"
    text = (f"# Perfil do GitHub: {nome}\n\n- Link: {url}\n" + "\n".join(linhas) + "\n\n## README do perfil\n\n"
            + ((readme or "").strip() or "O perfil não tem README.") + "\n")
    return text, f"github-perfil-{login}"


_WIKI_EXT = (".md", ".markdown", ".mediawiki", ".wiki", ".textile", ".rst", ".asciidoc", ".adoc", ".org",
             ".creole", ".pod", ".rdoc", ".txt")


def _gh_wiki(owner: str, repo: str, page: str, url: str) -> tuple[str, str]:
    clone = f"https://github.com/{owner}/{repo}.wiki.git"
    with tempfile.TemporaryDirectory() as td:
        dest = Path(td) / "wiki"
        if not _clonar(clone, dest):
            raise GhErro(f"não consegui clonar a wiki pelo repositório {clone} (wiki vazia, privada, inexistente, "
                         "sem git ou sem rede)")
        want = page.replace(" ", "-").lower()
        files = [f for f in dest.rglob("*") if f.is_file() and ".git" not in f.relative_to(dest).parts
                 and f.suffix.lower() in _WIKI_EXT]
        hit = next((f for f in files if f.stem.replace(" ", "-").lower() == want), None)
        if not hit:
            nomes = ", ".join(sorted(f.stem for f in files)[:20]) or "nenhuma"
            raise GhErro(f"a página '{page}' não está no repositório {clone} (páginas: {nomes})")
        body = hit.read_text(encoding="utf-8", errors="replace").strip()
    return (f"# Wiki de {owner}/{repo}: {page.replace('-', ' ')}\n\n- Link: {url}\n- Arquivo: {hit.name}\n\n"
            f"{body}\n", f"github-{owner}-{repo}-wiki-{page}")


def via_github_page(url: str) -> tuple[int, str, str, str]:
    """A github.com page other than a repository or a file, through `gh api` (the wiki through its own
    repository), as clean markdown without the site's interface. (0, text, name, method) or
    (code, "", reason, method). Never goes to the web reader."""
    alvo = github_alvo(url)
    if not alvo:
        return 4, "", ("URL recusada: página do GitHub que não sei ler pela API (só repositório, arquivo, issue, "
                       "PR, release, wiki e perfil); o leitor web traria a interface do site. Mande o link do "
                       "repositório, do arquivo ou cole o texto."), "gh-api"
    method = "git-clone (wiki)" if alvo[0] == "wiki" else "gh-api"
    try:
        if alvo[0] in ("issue", "pull"):
            text, name = _gh_issue(*alvo, url)
        elif alvo[0] == "release":
            text, name = _gh_release(*alvo[1:], url)
        elif alvo[0] == "wiki":
            text, name = _gh_wiki(*alvo[1:], url)
        else:
            text, name = _gh_perfil(alvo[1], url)
    except GhAusente:
        return 2, "", ("esta página do GitHub é lida pelo gh (GitHub CLI), que não está instalado: instale "
                       "(brew install gh) e entre com `gh auth login`, ou cole o texto da página."), method
    except GhErro as e:
        dica = " Se o gh não estiver conectado, rode `gh auth login`." if method == "gh-api" else ""
        return 2, "", f"não consegui ler a página do GitHub: {e}.{dica}", method
    except (ValueError, AttributeError, TypeError) as e:  # an answer of an unexpected shape
        return 2, "", f"o gh api devolveu uma resposta inesperada ({e}).", method
    return 0, text, name, method


def _repo_low(rel: Path) -> bool:
    """Changelog, license and docs of old versions: read last, with a smaller limit."""
    name = rel.name.lower()
    if name.startswith(_LOW_NAMES) or name.endswith(".license.txt"):
        return True
    return any(d.lower() in _LOW_DIRS or re.fullmatch(r"v?\d+(\.(\d+|x))*", d.lower()) for d in rel.parts[:-1])


_LANGS = ("ar", "bn", "cn", "cs", "de", "el", "es", "fa", "fr", "he", "hi", "id", "it", "ja", "jp", "ko", "kr",
          "nl", "pl", "ru", "sv", "th", "tr", "tw", "uk", "ur", "vi", "zh")
_LANG_RE = "(?:" + "|".join(_LANGS) + r")(?:[-_][a-z]{2,4})?"


def _repo_traducao(rel: Path) -> bool:
    """A README or doc translated into another language (README.ja.md, README_CN.md, docs/zh-cn/...).
    The original (English) and Portuguese stay; the others repeat the same text."""
    if re.fullmatch(r"readme[._-]" + _LANG_RE + r"\.(md|mdx|rst|txt)", rel.name.lower()):
        return True
    return any(re.fullmatch(_LANG_RE, d.lower()) for d in rel.parts[:-1])


def _repo_pick(root: Path) -> list[Path]:
    """README first, then the files that explain the project: docs, SKILL/AGENTS/CLAUDE, manifests;
    changelog, license and old docs last (weight 6)."""
    files = [f for f in root.rglob("*") if f.is_file() and ".git" not in f.relative_to(root).parts]
    def rank(f: Path):
        rel = f.relative_to(root)
        name = f.name.lower()
        if len(rel.parts) == 1 and name.startswith("readme"):
            return 0
        if _repo_low(rel):
            return 6 if f.suffix.lower() in _TEXT_SUFFIXES else None
        if name in ("skill.md", "agents.md", "claude.md"):
            return 1
        if rel.parts[0].lower() in ("docs", "doc", "documentation") and f.suffix.lower() in (".md", ".mdx", ".txt", ".rst"):
            return 2
        if len(rel.parts) == 1 and (name.startswith(("install", "usage")) or f.suffix.lower() in (".md", ".rst")):
            return 3
        if len(rel.parts) == 1 and name in ("package.json", "pyproject.toml", "cargo.toml", "plugin.json"):
            return 4
        if name.startswith("readme") and f.suffix.lower() in (".md", ".rst", ""):
            return 5
        return None
    picked = [(rank(f), str(f.relative_to(root)), f) for f in files]
    return [f for r, _, f in sorted(x for x in picked if x[0] is not None)]


def _n(x: int) -> str:
    return f"{x:,}".replace(",", ".")


def via_repo(clone: str, url: str):
    """(text, name) for a GitHub repository: a shallow clone in a temporary folder, the files that
    explain it joined into one text with the commit id, the list of what was read and of what was
    left out (and why), then the clone is deleted. None on failure."""
    if not shutil.which("git"):
        return None
    with tempfile.TemporaryDirectory() as td:
        dest = Path(td) / "repo"
        r = subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:limit=2m", "--quiet", clone, str(dest)],
                           capture_output=True, text=True, timeout=240,
                           env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
        if r.returncode != 0:
            return None
        sha = subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        all_files = sorted(str(f.relative_to(dest)) for f in dest.rglob("*")
                           if f.is_file() and ".git" not in f.relative_to(dest).parts)
        parts, total, low_total, read, out = [], 0, 0, [], []
        for f in _repo_pick(dest):
            rel = str(f.relative_to(dest))
            low = _repo_low(f.relative_to(dest))
            if _repo_traducao(f.relative_to(dest)):
                out.append(f"{rel}: tradução (fica o original e o português)")
                continue
            if total >= REPO_TOTAL_LIMIT:
                out.append(f"{rel}: limite total do repositório ({_n(REPO_TOTAL_LIMIT)} caracteres)")
                continue
            if low and low_total >= REPO_LOW_TOTAL:
                out.append(f"{rel}: peso baixo (changelog, licença ou docs antigos), "
                           f"acima de {_n(REPO_LOW_TOTAL)} caracteres desse tipo")
                continue
            body = f.read_text(encoding="utf-8", errors="replace")
            if "\x00" in body[:2000]:
                out.append(f"{rel}: binário")
                continue
            limit = min(REPO_LOW_LIMIT if low else REPO_TEXT_LIMIT, REPO_TOTAL_LIMIT - total)
            if low:
                limit = min(limit, REPO_LOW_TOTAL - low_total)
            if limit <= 0 or (len(body) > limit and limit < 200):
                out.append(f"{rel}: limite total do repositório ({_n(REPO_TOTAL_LIMIT)} caracteres)")
                continue
            cut = body[:limit]
            if len(body) > limit:
                out.append(f"{rel}: cortado em {_n(limit)} de {_n(len(body))} caracteres")
            read.append(rel)
            parts.append(f"## Arquivo: {rel}\n\n{cut.strip()}\n")
            total += len(cut)
            if low:
                low_total += len(cut)
    owner_repo = clone.removeprefix("https://github.com/").removesuffix(".git")
    tree = "\n".join(all_files[:REPO_TREE_LIMIT]) + ("\n…" if len(all_files) > REPO_TREE_LIMIT else "")
    listed = lambda xs: "\n".join(f"- {x}" for x in xs) or "- nada"
    head = (f"# Repositório {owner_repo}\n\n- Link: {url}\n- Commit: {sha}\n- Arquivos no repositório: {len(all_files)}\n"
            f"- Lidos: {len(read)}\n\n## Arquivos lidos\n\n{listed(read)}\n\n"
            f"## Ficou de fora\n\n{listed(out)}\n\n## Estrutura\n\n```text\n{tree}\n```\n\n")
    return head + "\n".join(parts), "repo-" + W.slugify(owner_repo.replace("/", "-"))


def raw_endpoint(url: str) -> str | None:
    u = urllib.parse.urlparse(url)
    if u.netloc == "gist.github.com":
        parts = [p for p in u.path.split("/") if p]
        if len(parts) >= 2:
            return f"https://gist.githubusercontent.com/{parts[0]}/{parts[1]}/raw"
    if u.netloc == "github.com" and "/blob/" in u.path:
        owner_repo, rest = u.path.split("/blob/", 1)
        return f"https://raw.githubusercontent.com{owner_repo}/{rest}"
    if u.netloc in ("raw.githubusercontent.com", "gist.githubusercontent.com"):
        return url
    return None


def wrap_long_lines(text: str, width: int = MAX_LINE) -> str:
    out = []
    for line in text.splitlines():
        if len(line) <= width or line.lstrip().startswith(("|", "```", "    ")):
            out.append(line)
            continue
        parts = re.split(r"(?<=[.!?;:])\s+(?=[A-ZÀ-Ý0-9\"'(\[])", line)
        buf = ""
        for p in parts:
            if buf and len(buf) + 1 + len(p) > width:
                out.append(buf)
                buf = p
            else:
                buf = f"{buf} {p}" if buf else p
        if buf:
            out.append(buf)
    return "\n".join(out).strip() + "\n"


def looks_like_login_wall(text: str) -> bool:
    visible = re.sub(r"\s+", " ", text).strip()
    if len(visible) >= 1500:
        return False
    fam = [r"\b(log ?in|sign ?in|entrar|fazer login)\b",
           r"\b(sign ?up|create (an )?account|criar conta|cadastre-se)\b",
           r"\b(continue with (google|apple|facebook)|continuar com)\b"]
    return sum(1 for f in fam if re.search(f, visible, re.I)) >= 2


# Phrases that only an error, block or bot-check page says. They only count in a short text: a long
# article that cites "404 Not Found" or a "404.3k" view counter is still a real reading.
_ERRO_RE = re.compile(
    r"^#{1,3}\s*(404|403|410|500)\b|\b(404|403|410)\s*[-:–]?\s*(not found|forbidden|gone)\b|"
    r"\bpage (was )?not found\b|\bp[áa]gina n[ãa]o (encontrada|existe)\b|\b403 forbidden\b|"
    r"\baccess (is )?denied\b|\bacesso negado\b|\bjust a moment\.\.\.|"
    r"\benable javascript and cookies\b|\bverify you are human\b|\bchecking your browser\b|"
    r"\battention required\b",
    re.I | re.M)
# Methods whose text came from a web reader or the HTML converter (not a file, a repo or an API).
WEB_READERS = {"crw", "context-dev", "firecrawl", "exa (grátis)", "stdlib-html"}
_CURTO = 2000  # visible characters; error and shell pages are short, articles are not


def nao_leitura(text: str) -> str | None:
    """Why the text a reader returned is not a reading of the page (error, login, menu), or None.

    Readers answer 200 with the text of an error page, a login page or only the site menu. None of it
    may be cited, so the caller refuses it with this reason."""
    visible = re.sub(r"\s+", " ", text).strip()
    if len(visible) < _CURTO and _ERRO_RE.search(text):
        return "parece uma página de erro (não encontrada, bloqueada ou checagem de robô), não o conteúdo."
    if looks_like_login_wall(text):
        return "parece uma página de login, não o conteúdo."
    prosa = _palavras_de_prosa(text)
    if prosa < _PROSA_VAZIA or (prosa < _PROSA_MINIMA and _sinal_de_menu(text, prosa)):
        return "parece só o menu do site ou uma página vazia (quase nada de texto corrido), não o conteúdo."
    return None


def _espelho_baixar(url: str, indice: bool = False) -> tuple[str | None, str]:
    """Download one mirror candidate. (text, "") when it is a whole markdown reading, else (None, why).

    An index (llms.txt) is only a list of links, so it is not held to the reading test."""
    refused = secret_in_url(url) or host_problem(url)
    if refused:
        return None, f"recusado: {refused}"
    try:
        body, ctype, _ = http_get(url)
    except Exception as e:  # 404, timeout, refused redirect: just not a mirror
        return None, f"falhou ({e})"
    text = body.decode("utf-8", errors="replace")
    if not re.search(r"text/(plain|markdown)", ctype, re.I) or re.match(r"\s*<(!doctype|html)", text, re.I):
        return None, "não é markdown"
    if not indice and (exa_cortado(text) is not None or nao_leitura(text)):
        return None, "não serve (vazio, erro ou cortado)"
    return text, ""


def _sem_md(path: str) -> str:
    path = re.sub(r"\.md$", "", path)
    return re.sub(r"/index$", "", path).rstrip("/") or "/"


def _llms_link(indice: str, indice_url: str, page: str) -> str | None:
    """The link in an llms.txt index that points to this same page (same site and path, as .md)."""
    want = urllib.parse.urlsplit(page)
    for raw in re.findall(r"\]\(\s*([^)\s]+)", indice) + re.findall(r"(?<!\()https?://[^\s)\]>]+", indice):
        link = urllib.parse.urljoin(indice_url, raw)
        got = urllib.parse.urlsplit(link)
        if (got.netloc == want.netloc and got.path.endswith(".md")
                and _sem_md(got.path) == _sem_md(want.path)):
            return urllib.parse.urlunsplit((got.scheme, got.netloc, got.path, "", ""))
    return None


def docs_espelho(url: str) -> tuple[str | None, str]:
    """A documentation page in markdown when the reader brought only its menu or a cut text.

    Tries <url>.md, then <origin>/llms.txt (only the link in it that points to this same page).
    Returns (text, "") or (None, a sentence saying what was tried)."""
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("http", "https"):
        return None, ""
    page = urllib.parse.urlunsplit((u.scheme, u.netloc, u.path.rstrip("/") or "/", "", ""))
    tried = []
    if not page.endswith(".md") and u.path.strip("/"):
        cand = page + ".md"
        text, why = _espelho_baixar(cand)
        if text:
            return text, ""
        tried.append(f"{cand} ({why})")
    indice_url = f"{u.scheme}://{u.netloc}/llms.txt"
    indice, why = _espelho_baixar(indice_url, indice=True)
    if not indice:
        tried.append(f"{indice_url} ({why})")
    else:
        link = _llms_link(indice, indice_url, page)
        if not link:
            tried.append(f"{indice_url} (não aponta para esta página)")
        elif link == page + ".md":
            pass  # already tried above
        else:
            text, why = _espelho_baixar(link)
            if text:
                return text, ""
            tried.append(f"{link}, indicado no llms.txt ({why})")
    return None, " Tentei o espelho em markdown: " + "; ".join(tried) + "." if tried else ""


def _tentar_espelho(url: str, text: str | None, method: str | None) -> tuple[str | None, str | None, str]:
    """When a web reader brought a non-reading or a cut text, swap it for the docs mirror if there is one."""
    if method not in WEB_READERS or not text or (exa_cortado(text) is None and not nao_leitura(text)):
        return text, method, ""
    got, tried = docs_espelho(url)
    return (got, "espelho-md", "") if got else (text, method, tried)


_PROSA_MINIMA = 30  # words of running text outside headings and links; below it, a menu is refused
_PROSA_VAZIA = 10  # below this, an empty shell: refused even without links
_LINKS_DE_MENU = 6  # a menu has at least this many links...
_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\([^)]*\)|(?<!\()https?://\S+")


def _sinal_de_menu(text: str, prosa: int) -> bool:
    """The links rule the text: at least _LINKS_DE_MENU of them and either most non-empty lines are
    links or headings, or there is a link for every 3 words of prose (a menu laid out on one line).
    A short real page (a title, a paragraph, a few links) has no such sign."""
    linhas = [l for l in text.splitlines() if l.strip()]
    links = len(_LINK_RE.findall(text))
    if links < _LINKS_DE_MENU:
        return False
    def de_navegacao(l: str) -> bool:
        if re.match(r"\s*#", l):
            return True
        resto = _LINK_RE.sub(" ", l)
        return bool(_LINK_RE.search(l)) and len(re.findall(r"[^\W\d_]{2,}", resto)) < 3
    nav = sum(1 for l in linhas if de_navegacao(l))
    return nav * 2 > len(linhas) or links * 3 >= prosa


def _palavras_de_prosa(text: str) -> int:
    """Words of running text: link markup, bare URLs, headings and image tags do not count."""
    n = 0
    for line in text.splitlines():
        if re.match(r"\s*#", line):
            continue
        line = re.sub(r"!?\[[^\]]*\]\([^)]*\)|https?://\S+|\[IMAGE:[^\]]*\]", " ", line)
        n += len(re.findall(r"[^\W\d_]{2,}", line))
    return n


class _Text(HTMLParser):
    SKIP = {"script", "style", "nav", "footer", "header", "aside", "form", "noscript", "svg"}
    BLOCK = {"p", "div", "section", "article", "br", "tr", "table", "blockquote"}

    def __init__(self):
        super().__init__()
        self.out, self.skip, self.title, self._in_title = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag == "title":
            self._in_title = True
        elif re.fullmatch(r"h[1-6]", tag):
            self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag == "pre":
            self.out.append("\n```\n")
        elif tag in self.BLOCK:
            self.out.append("\n\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag == "title":
            self._in_title = False
        elif tag == "pre":
            self.out.append("\n```\n")
        elif re.fullmatch(r"h[1-6]", tag) or tag in self.BLOCK:
            self.out.append("\n\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.out.append(data)


def html_to_text(raw: bytes) -> tuple[str, str]:
    p = _Text()
    p.feed(raw.decode("utf-8", errors="replace"))
    text = html.unescape("".join(p.out))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n", p.title.strip()


_HTML_MINIMO = 300  # words in the page's own text below which the HTML says nothing about size
_FRACAO_MINIMA = 0.5  # the reader must bring at least this share of the page's words


def _palavras(text: str) -> int:
    return len(re.findall(r"[^\W\d_]{2,}", text))


def fracao_do_html(text: str, html_bytes: bytes) -> float | None:
    """Share of the page's words (stdlib text of the HTML, menus skipped) that the reader brought.

    None when the HTML has too few words to judge (a JavaScript shell, a tiny page)."""
    base = _palavras(_sem_blocos_de_dados(html_to_text(html_bytes)[0]))
    if base < _HTML_MINIMO:
        return None
    return _palavras(text) / base


_BLOCO_DE_DADOS_RE = re.compile(r'^\s*(?:self\.__next_f\.push\(|[\[{]\s*["\[{])')


def _sem_blocos_de_dados(texto: str) -> str:
    """O texto do HTML sem os blocos de dados (JSON de configuração que o site embute na página).

    Um site de documentação chega a embutir 400 mil caracteres de JSON; contado como texto, faz toda
    leitura certa parecer que perdeu 90% da página."""
    return "\n".join(l for l in texto.split("\n") if not (len(l) > 500 and _BLOCO_DE_DADOS_RE.match(l)))


def conferir_tamanho(text: str, html_bytes: bytes) -> dict:
    """{"completa": bool} plus "motivo_incompleta" when the reader lost most of the page."""
    f = fracao_do_html(text, html_bytes)
    if f is None or f >= _FRACAO_MINIMA:
        return {"completa": True}
    return {"completa": False,
            "motivo_incompleta": f"o leitor trouxe {round(f * 100)}% do texto da página (HTML); "
                                 "o corpo pode ter ficado de fora."}


_CRW_BLOQUEIO_RE = re.compile(r"anti-?bot|captcha|forbidden|too many requests|blocked", re.I)


def via_crw(url: str, raw: bool = False, espera: int = 120) -> dict | None:
    """A página lida neste computador pelo crw (github.com/fastcrw/crw), ou None.

    Devolve {"texto", "status", "avisos", "renderizado", "titulo"}. `raw` pede a página inteira, sem o
    corte de "conteúdo principal". None quando o programa não existe, foi desligado
    (LLM_WIKI_SEM_CRW=1), deu erro ou demorou demais.
    O crw recusa redirecionamento para endereço interno, mas não o endereço dado: quem chama já
    passou a URL pelo `host_problem`."""
    prog = None if os.environ.get("LLM_WIKI_SEM_CRW") == "1" else shutil.which("crw")
    if not prog:
        return None
    try:
        r = subprocess.run([prog, "scrape", url, "--format", "json"] + (["--raw"] if raw else []),
                           capture_output=True, text=True, timeout=espera)
        d = json.loads(r.stdout[r.stdout.index("{"):]) if r.returncode == 0 else None
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return None
    if not isinstance(d, dict) or not isinstance(d.get("markdown"), str):
        return None
    meta = d.get("metadata") if isinstance(d.get("metadata"), dict) else {}
    avisos = [a for a in [d.get("warning"), *(d.get("warnings") or [])] if isinstance(a, str) and a]
    return {"texto": d["markdown"], "status": meta.get("statusCode"), "avisos": avisos,
            "renderizado": meta.get("renderedWith") or "", "titulo": meta.get("title") or ""}


# O que sai da "página inteira, sem os menus": o que quase todo site usa para navegação e rodapé.
CRW_FORA = ["nav", "header", "footer", "aside", "script", "style", "noscript", "form", "[role=navigation]",
            "[role=banner]", "[role=contentinfo]", "[role=search]", "[aria-hidden=true]"]


def via_crw_leituras(url: str, espera: int = 120, com_html: bool = False) -> dict | None:
    """A página lida pelo crw de dois jeitos, numa conversa só com o programa (`crw mcp`, sem rede própria).

    Devolve {"principal": leitura, "limpa": leitura | None}: `principal` é o corte de "conteúdo principal"
    (o padrão do crw); `limpa` é a página inteira sem menus, cabeçalho e rodapé (CRW_FORA). Cada leitura
    tem a forma do `via_crw`. Site que barrou o crw: {"bloqueio": "motivo"}.
    Com `com_html`, a segunda leitura traz também o HTML cru da página, na mesma busca, e ele volta em
    "html" (texto; "" quando não veio): é o que o `via_defuddle` extrai.
    None quando o programa não existe, foi desligado, não fala esse protocolo ou demorou demais: quem
    chama cai no `via_crw`. A linha de comando do crw não tem a opção de tirar os menus; por isso o MCP."""
    prog = None if os.environ.get("LLM_WIKI_SEM_CRW") == "1" else shutil.which("crw")
    if not prog:
        return None
    pedidos = {2: {"url": url, "maxLength": 0},
               3: {"url": url, "maxLength": 0, "onlyMainContent": False, "excludeTags": CRW_FORA}}
    if com_html:
        pedidos[3]["formats"] = ["markdown", "rawHtml"]
    linhas = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
               "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                          "clientInfo": {"name": "wiki", "version": "1"}}},
              {"jsonrpc": "2.0", "method": "notifications/initialized"}]
    linhas += [{"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": "crw_scrape", "arguments": a}}
               for i, a in pedidos.items()]
    try:
        p = subprocess.Popen([prog, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return None
    respostas: dict = {}

    def ouvir():
        for linha in p.stdout:
            try:
                d = json.loads(linha)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("id") in pedidos:
                respostas[d["id"]] = d
                barrado = d["id"] == 2 and isinstance(d.get("result"), dict) and d["result"].get("isError")
                if barrado or len(respostas) == len(pedidos):  # a primeira leitura falhou: não espera a outra
                    return

    try:
        p.stdin.write("".join(json.dumps(l) + "\n" for l in linhas))
        p.stdin.flush()
        escuta = threading.Thread(target=ouvir, daemon=True)
        escuta.start()
        escuta.join(espera)
    except OSError:
        pass
    finally:
        p.kill()
        p.wait()
        for cano in (p.stdin, p.stdout):
            try:
                cano.close()
            except OSError:
                pass

    def leitura(resposta) -> dict | None:
        r = (resposta or {}).get("result")
        if not isinstance(r, dict):
            return None
        texto = "".join(c.get("text", "") for c in r.get("content") or [] if isinstance(c, dict))
        if r.get("isError"):
            return {"bloqueio": " ".join(texto.split())[:200]} if _CRW_BLOQUEIO_RE.search(texto) else None
        try:
            d = json.loads(texto)
        except ValueError:
            return None
        if not isinstance(d, dict) or not isinstance(d.get("markdown"), str):
            return None
        meta = d.get("metadata") if isinstance(d.get("metadata"), dict) else {}
        avisos = [a for a in [d.get("warning"), *(d.get("warnings") or [])] if isinstance(a, str) and a]
        return {"texto": d["markdown"], "status": meta.get("statusCode"), "avisos": avisos,
                "renderizado": meta.get("renderedWith") or "", "titulo": meta.get("title") or "",
                "html": d["rawHtml"] if isinstance(d.get("rawHtml"), str) else ""}

    principal = leitura(respostas.get(2))
    if principal is None:
        return None
    if "bloqueio" in principal:
        return principal
    limpa = leitura(respostas.get(3))
    limpa = limpa if limpa and "texto" in limpa else None
    return {"principal": principal, "limpa": limpa, "html": (limpa or {}).get("html") or ""}


# ---------------------------------------------------------------- defuddle: extrator opcional
_DEFUDDLE_JS = Path(__file__).resolve().parent / "defuddle_extrair.cjs"


def _defuddle() -> tuple[str, str] | None:
    """(node, pasta do pacote defuddle) quando os dois estão instalados; None sem eles ou desligado.

    O pacote é achado a partir do comando `defuddle` do PATH (`npm install -g defuddle`): no Mac o comando
    é um atalho para dentro do pacote; no Windows fica ao lado da pasta `node_modules`."""
    if os.environ.get("LLM_WIKI_SEM_DEFUDDLE") == "1":
        return None
    prog, node = shutil.which("defuddle"), shutil.which("node")
    if not (prog and node):
        return None
    real = Path(os.path.realpath(prog))
    for pasta in (*list(real.parents)[:3], Path(prog).parent / "node_modules" / "defuddle",
                  Path(prog).parent.parent / "lib" / "node_modules" / "defuddle"):
        if (pasta / "package.json").is_file() and (pasta / "dist" / "node.js").is_file():
            return node, str(pasta)
    return None


def defuddle_disponivel() -> bool:
    return _defuddle() is not None


def via_defuddle(html: str, url: str, espera: int = 60) -> dict | None:
    """O texto da página extraído do HTML pelo defuddle, neste computador e sem rede.

    Devolve {"texto", "titulo", "autor", "data", "site", "regra"} (`regra`: a regra por site que rodou,
    como "reddit" ou "wikipedia"; "" quando foi a extração comum). None quando o defuddle não está
    instalado, foi desligado (LLM_WIKI_SEM_DEFUDDLE=1), quebrou, demorou ou não tirou texto: quem chama
    segue com a leitura que já tinha. O defuddle só extrai; quem busca a página é o crw."""
    achado = _defuddle()
    if not achado or not (html or "").strip():
        return None
    node, pasta = achado
    try:
        r = subprocess.run([node, str(_DEFUDDLE_JS), pasta, url], input=html, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=espera)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return None
    if not isinstance(d, dict) or not isinstance(d.get("texto"), str) or not d["texto"].strip():
        return None
    campo = lambda k: " ".join(d[k].split()) if isinstance(d.get(k), str) else ""  # noqa: E731
    texto = d["texto"].strip() + "\n"
    if campo("titulo") and not texto.lstrip().startswith("# "):  # o defuddle entrega o título à parte
        texto = f"# {campo('titulo')}\n\n{texto}"
    return {"texto": texto, "titulo": campo("titulo"), "autor": campo("autor"), "data": campo("publicado"),
            "site": campo("site"), "regra": campo("regra")}


def via_context_dev(url: str) -> str | None:
    chave = SEG.segredo("CONTEXT_DEV_API_KEY")
    if not (chave and shutil.which("context-dev")):
        return None
    r = subprocess.run(["context-dev", "web", "web-crawl-md", "--url", url, "--max-depth", "0", "--max-pages", "1",
                        "--use-main-content-only", "--transform", "results.0.markdown", "-r"],
                       capture_output=True, text=True, timeout=180, env=dict(os.environ, CONTEXT_DEV_API_KEY=chave))
    return r.stdout if r.returncode == 0 and len(r.stdout.strip()) > 200 else None


def via_firecrawl(url: str) -> str | None:
    if not shutil.which("firecrawl"):
        return None
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "page.md"
        r = subprocess.run(["firecrawl", "scrape", url, "--format", "markdown", "--only-main-content", "-o", str(out)],
                           capture_output=True, text=True, timeout=180)
        if r.returncode == 0 and out.exists() and len(out.read_text(errors="replace").strip()) > 200:
            return out.read_text(errors="replace")
    return None


def unique(path: Path) -> Path:
    if not path.exists():
        return path
    i = 2
    while True:
        cand = path.with_name(f"{path.stem}-{i}{path.suffix}")
        if not cand.exists():
            return cand
        i += 1


def default_name(url: str, title: str = "") -> str:
    if title:
        s = W.slugify(title)[:70]
        if s:
            return s
    u = urllib.parse.urlparse(url)
    tail = [p for p in u.path.split("/") if p]
    base = W.slugify((u.netloc.replace("www.", "").split(".")[0]) + "-" + "-".join(tail[-2:]))
    return base[:70] or "fonte"


# ---------------------------------------------------------------- main
def already_in(root: Path, url: str) -> Path | None:
    """The raw source already captured from this URL (same source_url), if any."""
    want = url.strip().rstrip("/")
    for f in sorted((root / "raw").rglob("*")):
        if f.suffix not in (".md", ".txt") or not f.is_file():
            continue
        head = f.read_text(encoding="utf-8", errors="replace")[:1000]
        m = re.search(r"^source_url:\s*(\S+)\s*$", head, re.M)
        if m and m.group(1).rstrip("/") == want:
            return f
    return None


_CAPTURE_LINE = re.compile(r"^(?:URL:|- Link:)\s*\S+\s*$")  # Exa's header / the repository header
_EXA_MORE = re.compile(r"\[Showing characters \d+ to \d+\. Call web_fetch_exa with this URL and offset=\d+ "
                       r"to read more\.\]\s*$")


def content_key(text: str) -> str:
    """sha256 of what the source says, without what only the capture adds: the URL line the Exa
    reader and the repository header put near the top, and Exa's "read more" marker at the end.
    So the same source reached by two URLs has the same key."""
    lines = text.replace("\r\n", "\n").strip().split("\n")
    head = [l for l in lines[:8] if not _CAPTURE_LINE.match(l)]
    body = _EXA_MORE.sub("", "\n".join(head + lines[8:]))
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def same_content_in(root: Path, text: str) -> Path | None:
    """The raw source already captured with this same content (from another URL), if any."""
    want = content_key(text)
    for f in sorted((root / "raw").rglob("*")):
        if f.suffix not in (".md", ".txt") or not f.is_file():
            continue
        _, body = W.split_frontmatter(f.read_text(encoding="utf-8", errors="replace"))
        if content_key(body) == want:
            return f
    return None


def _save_image(root: Path, url: str, body: bytes, ctype: str, name_arg, dry_run: bool) -> tuple[int, dict]:
    """An image goes to raw/assets/ as it is. The skill then looks at it: a chart stays as an image,
    an image of text also gets its text written out as a source."""
    sub = ctype.split("/", 1)[1].split(";")[0].strip().lower() if "/" in ctype else "img"
    ext = "." + {"jpeg": "jpg", "svg+xml": "svg"}.get(sub, sub or "img")
    with _WRITE_LOCK:
        stem = W.slugify(name_arg) if name_arg else re.sub(r"-(png|jpe?g|gif|webp|svg)$", "", default_name(url))
        target = unique(root / "raw" / "assets" / f"{stem}{ext}")
        summary = {"ok": True, "method": "imagem", "path": str(target), "url": url, "bytes": len(body), "tipo": "imagem"}
        if dry_run:
            summary["dry_run"] = True
            return 0, summary
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
    return 0, summary


def fetch_one(url: str, root: Path, name_arg: str | None = None, dry_run: bool = False,
              again: bool = False, veio_de: str | None = None) -> tuple[int, dict]:
    """Capture one URL. Returns (exit code, JSON summary); never prints."""
    url = url.strip()
    if _TCO_RE.fullmatch(url.split("?")[0]):
        real, problem = expand_tco(url)
        if problem and not real and "não devolveu" in problem:
            return 2, {"ok": False, "error": f"não consegui abrir o t.co: {problem}.", "url": url}
        if not real:
            return 4, {"ok": False, "error": f"URL recusada: o t.co leva a um endereço recusado ({problem}). "
                       "Nada foi baixado.", "url": None}
        url = real
    if not again:
        old = already_in(root, url)
        if old:  # do not download (or pay for) the same link twice
            return 0, {"ok": True, "method": "já estava no wiki", "path": str(old), "url": url,
                       "ja_existia": True}
    method, text, title, pdf_bytes = None, None, "", None
    web = None  # o resultado do conector geral, quando a página passou por ele: vai para o placar dos caminhos
    html_body = None  # the page's HTML when a web reader replaced it: its size is checked against the text

    refused = secret_in_url(url) or host_problem(url)
    if refused:
        return 4, {"ok": False, "error": f"URL recusada: {refused}. Nada foi baixado.", "url": None}

    gh = None
    if github_page(url):  # never the web reader: it would bring the site's interface (sign-in, stars, menus)
        code, gtext, gname, gmethod = via_github_page(url)
        if code:
            return code, {"ok": False, "method": gmethod, "url": url, "error": gname + " Nada foi guardado."}
        gh = (gtext, gname, "articles", gmethod)
    if x_article(url):
        return 3, {"ok": False, "error": "artigo do X (x.com/i/article/...): formato não suportado ainda. "
                   "Cole o texto do artigo ou mande o link do post que o publicou.", "url": url}
    if drive_folder_id(url):
        return _drive_folder(url, root, dry_run, again)

    nome_conector = None if gh else C.escolher(url)
    conector = via_conector(nome_conector, url) if nome_conector else None
    social = gh[:3] if gh else conector[:3] if conector else via_scrapecreators(url)
    sub_override = None
    if not social and repo_url(url):
        got = via_repo(repo_url(url), url)
        if not got:  # never fall back to the web reader for a GitHub page
            return 2, {"ok": False, "method": "git-clone", "url": url,
                       "error": f"não consegui clonar {repo_url(url)} (repositório privado, inexistente, "
                                "sem git ou sem rede); a página do GitHub não vai ao leitor web. Nada foi guardado."}
        social = (got[0], got[1], "articles")
    try:
        if social:
            text, title, sub_override = social
            method = (gh[3] if gh else f"conector-{nome_conector}" if conector
                      else "scrapecreators" if social_kind(url) else "git-clone")
        raw = None if social else raw_endpoint(url)
        if social:
            pass
        elif raw:
            body, ctype, _ = http_get(raw)
            if ctype.lower().startswith("image/") or re.search(r"\.(png|jpe?g|gif|webp|svg)$", raw, re.I):
                return _save_image(root, url, body, ctype or "image/" + raw.rsplit(".", 1)[-1], name_arg, dry_run)
            if b"\x00" in body[:4096]:
                return 3, {"ok": False, "error": "arquivo binário, não é texto nem imagem; nada foi guardado", "url": url}
            text, method = body.decode("utf-8", errors="replace"), "raw-endpoint"
        else:
            direct_error = None
            try:
                body, ctype, final = http_get(url)
            except urllib.error.URLError as e:
                if "redirecionamento recusado" in str(e):
                    raise
                body, ctype, direct_error = b"", "", e  # the site refused us: the remote readers may still get it
            if direct_error is not None:
                text, method, web = via_leitor_web(url, False)
                if web and not dry_run:
                    C.registrar(root, web)  # o placar conta o que falhou também
                if not text:
                    nao_existe = web and (web.get(web["conector"]) or {}).get("nao_existe")
                    if nao_existe:
                        return 3, {"ok": False, "url": url, "method": "crw",
                                   "error": web["etapas"]["texto"]["motivo"] + "; nada foi guardado."}
                    raise direct_error
            elif ctype.lower().startswith("image/"):
                return _save_image(root, url, body, ctype, name_arg, dry_run)
            elif body[:5] == b"%PDF-" or "pdf" in ctype.lower():
                pdf_bytes = body
                if shutil.which("pdftotext"):
                    with tempfile.TemporaryDirectory() as td:
                        pf = Path(td) / "a.pdf"
                        pf.write_bytes(body)
                        subprocess.run(["pdftotext", "-enc", "UTF-8", str(pf), str(pf.with_suffix(".txt"))], check=True)
                        text = pf.with_suffix(".txt").read_text(errors="replace")
                    method = "pdftotext"
                if not text or len(text.strip()) < 200:
                    crw = via_crw(url)
                    text, method = (crw["texto"] if crw and crw.get("renderizado") == "pdf" else None), "crw (pdf)"
                if not text or len(text.strip()) < 200:
                    text, method = via_context_dev(url), "context-dev (pdf)"
                if not text or len(text.strip()) < 200:
                    text, method = via_exa_keyless(url), "exa (grátis, pdf)"
                if not text or len(text.strip()) < 200:
                    return 3, {"ok": False, "error": "PDF sem camada de texto (provavelmente imagem escaneada); use OCR (context-dev parse handle --ocr) ou leia com o Read"}
            elif re.search(r"text/(plain|markdown)|application/(json|xml)", ctype, re.I):
                text, method = body.decode("utf-8", errors="replace"), "direct"
            elif url.startswith(DRIVE_DOWNLOAD):
                return 3, {"ok": False, "error": "o Drive devolveu uma página em vez do arquivo (arquivo grande "
                           "pede confirmação, ou o arquivo não é público); nada foi guardado.", "url": url}
            else:
                _, title = html_to_text(body)
                html_body = body
                text, method, web = via_leitor_web(url, body)
                if web and not dry_run:
                    C.registrar(root, web)
                if not text:  # sem o conector geral, ou nenhum caminho devolveu nada: o conversor próprio
                    text, _ = html_to_text(body)
                    method = "stdlib-html"
    except Exception as e:
        hint = (" Redes sociais costumam bloquear; com SCRAPECREATORS_API_KEY no ambiente, o post vem pela API."
                if social_kind(url) else "")
        return 2, {"ok": False, "error": f"falha ao baixar: {e}.{hint}"}

    hint = ""
    if social_kind(url) and method != "scrapecreators":
        hint = (" Redes sociais costumam pedir login; com a chave SCRAPECREATORS_API_KEY no ambiente, o post "
                "vem completo. Outra saída: colar o texto do post.")
    if not text or len(text.strip()) < 50:
        return 3, {"ok": False, "error": "conteúdo vazio ou curto demais." + hint, "method": method}
    text, method, tentou = _tentar_espelho(url, text, method)
    hint += tentou
    if exa_cortado(text) is not None:  # never save a cut text as if it were whole
        return 3, {"ok": False, "error": f"cortada: o leitor parou no caractere {exa_cortado(text)} e o resto não "
                   "veio; nada foi guardado." + hint, "method": method}
    if (method not in ("scrapecreators", "git-clone", "gh-api", "git-clone (wiki)")
            and not (method or "").startswith("conector-") and looks_like_login_wall(text)):
        return 3, {"ok": False, "error": "parece uma página de login, não o conteúdo." + hint, "method": method}
    motivo = nao_leitura(text) if method in WEB_READERS else None
    if motivo:
        return 3, {"ok": False, "error": motivo + hint, "method": method}
    # only an HTML page read by a web reader is judged by size (not PDF, repo, raw, file, ScrapeCreators)
    tamanho = None
    if html_body is not None:
        tamanho = conferir_tamanho(text, html_body) if method != "stdlib-html" else {"completa": True}
    if conector:
        tamanho = conector[3]
        if not dry_run:
            C.registrar(root, conector[4])
    if web and method != "espelho-md":
        parcial = web["etapas"].get("texto", {})
        if parcial.get("estado") == "parcial" and (tamanho or {}).get("completa", True):
            tamanho = {"completa": False, "motivo_incompleta": parcial.get("motivo", "")}

    text = wrap_long_lines(strip_base64_images(expand_tco_in_text(text.replace("\r\n", "\n"))))
    # sources that are not clean markdown must not be .md (Obsidian would parse their [[...]])
    is_wikitext = W.needs_txt(text)
    name = W.slugify(name_arg) if name_arg else (W.slugify(title)[:70] if social else default_name(url, title))
    sub = sub_override or ("papers" if pdf_bytes else "articles")
    ext = ".txt" if is_wikitext else ".md"
    with _WRITE_LOCK:  # parallel downloads must not pick the same file name
        dup = None if again else same_content_in(root, text)
        if dup:  # the same source reached by another URL
            return 0, {"ok": True, "method": "já estava no wiki", "path": str(dup), "url": url,
                       "ja_existia": True, "duplicata_de": str(dup)}
        return _save(root, url, text, name, sub, ext, method, pdf_bytes, dry_run, tamanho, veio_de)


def _docx_para_texto(dados: bytes) -> str:
    """O texto de um .docx (biblioteca padrão: é um zip com word/document.xml)."""
    import io
    import zipfile
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="replace")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def guardar_arquivo(root: Path, nome: str, dados: bytes, tipo: str, url: str, veio_de: str | None = None,
                    dry_run: bool = False) -> tuple[int, dict]:
    """Guarda no raw/ um arquivo que já está na mão (ex.: anexo de e-mail): PDF vira .pdf + texto, Word e
    texto viram .md, imagem vai para raw/assets/. Devolve (código, resumo) como o fetch_one."""
    ext = Path(nome).suffix.lower()
    nome_base = W.slugify(Path(nome).stem)[:70] or "anexo"
    if tipo.startswith("image/") or ext in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
        return _save_image(root, url, dados, tipo if tipo.startswith("image/") else "image/" + ext[1:], nome_base,
                           dry_run)
    text, pdf_bytes, metodo = None, None, "anexo"
    if dados[:5] == b"%PDF-" or ext == ".pdf":
        pdf_bytes, metodo = dados, "anexo (pdftotext)"
        if not shutil.which("pdftotext"):
            return 3, {"ok": False, "error": "anexo em PDF, mas falta o pdftotext para tirar o texto", "url": url}
        with tempfile.TemporaryDirectory() as td:
            pf = Path(td) / "a.pdf"
            pf.write_bytes(dados)
            subprocess.run(["pdftotext", "-enc", "UTF-8", str(pf), str(pf.with_suffix(".txt"))], check=True)
            text = pf.with_suffix(".txt").read_text(errors="replace")
        if len(text.strip()) < 200:
            return 3, {"ok": False, "error": "anexo em PDF sem camada de texto (escaneado): leia com o Read",
                       "url": url}
    elif ext == ".docx" or "wordprocessingml" in tipo:
        text, metodo = _docx_para_texto(dados), "anexo (docx)"
    elif ext in (".htm", ".html") or tipo == "text/html":
        text, _ = html_to_text(dados)
    elif tipo.startswith("text/") or ext in (".md", ".txt", ".csv", ".json"):
        text = dados.decode("utf-8", errors="replace")
    else:
        return 3, {"ok": False, "error": f"anexo de tipo não suportado ({tipo or ext}): {nome}", "url": url}
    if not text or len(text.strip()) < 50:
        return 3, {"ok": False, "error": f"anexo vazio ou curto demais: {nome}", "url": url}
    text = wrap_long_lines(strip_base64_images(text.replace("\r\n", "\n")))
    ext_md = ".txt" if W.needs_txt(text) else ".md"
    with _WRITE_LOCK:
        dup = same_content_in(root, text)
        if dup:
            return 0, {"ok": True, "method": "já estava no wiki", "path": str(dup), "url": url, "ja_existia": True}
        return _save(root, url, text, nome_base, "papers" if pdf_bytes else "articles", ext_md, metodo, pdf_bytes,
                     dry_run, None, veio_de)


def tipo_da_fonte(method: str, sub: str, pdf_bytes) -> str:
    """The ficha's tipo for a captured source (raw_hash.py stamp --tipo)."""
    if method == "git-clone":
        return "repositorio"
    if sub == "transcripts":
        return "transcricao"
    if method == "scrapecreators" or (method or "").startswith("conector-"):
        return "post"
    if pdf_bytes or "pdf" in (method or ""):
        return "pdf"
    return "pagina"


def _ficha_args(method, sub, pdf_bytes, tamanho, veio_de) -> list[str]:
    args = ["--tipo", tipo_da_fonte(method, sub, pdf_bytes)]
    c = (tamanho or {}).get("completa")
    args += ["--completa", "sim" if c is True else "nao" if c is False else "nao-conferido"]
    if c is False and (tamanho or {}).get("motivo_incompleta"):
        args += ["--motivo", tamanho["motivo_incompleta"]]
    if veio_de:
        args += ["--veio-de", veio_de]
    return args


def _save(root, url, text, name, sub, ext, method, pdf_bytes, dry_run, tamanho=None, veio_de=None) -> tuple[int, dict]:
    target = unique(root / "raw" / sub / f"{name}{ext}")
    summary = {"ok": True, "method": method, "path": str(target), "lines": text.count("\n"),
               "chars": len(text), "url": url, **(tamanho or {})}
    if dry_run:
        summary["dry_run"] = True
        return 0, summary
    target.parent.mkdir(parents=True, exist_ok=True)
    if pdf_bytes:
        pdf_path = unique(target.with_suffix(".pdf"))
        pdf_path.write_bytes(pdf_bytes)
        summary["pdf"] = str(pdf_path)
    target.write_text(text, encoding="utf-8")
    subprocess.run([sys.executable, str(Path(__file__).with_name("raw_hash.py")), "stamp", str(target), "--url", url,
                    "--date", dt.date.today().isoformat(), *_ficha_args(method, sub, pdf_bytes, tamanho, veio_de)], check=True, stdout=subprocess.DEVNULL)
    summary["sha256"] = W.body_sha256(target.read_text(encoding="utf-8"))
    return 0, summary

URL_RE = re.compile(r"(?:https?|file)://[^\s<>()\[\]\"'`]+")


def urls_in(text: str) -> list[str]:
    """Every http(s) link in a pasted list (markdown or plain), in order, without repeats."""
    seen, out = set(), []
    for u in URL_RE.findall(text or ""):
        u = u.rstrip(".,;:!?*_")
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="*", help="one or more URLs")
    ap.add_argument("--lista", help="file (or - for stdin) with a pasted list; every link in it is captured")
    ap.add_argument("--jobs", type=int, default=6, help="parallel downloads for a list (default 6)")
    ap.add_argument("--wiki")
    ap.add_argument("--name")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--de-novo", action="store_true",
                    help="download again even if the link is already in raw/ (to compare versions)")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    urls = list(a.urls)
    if a.lista:
        pasted = sys.stdin.read() if a.lista == "-" else Path(a.lista).read_text(encoding="utf-8", errors="replace")
        urls += [u for u in urls_in(pasted) if u not in urls]
    if not urls:
        print(json.dumps({"ok": False, "error": "nenhum link para baixar"}, ensure_ascii=False))
        return 2
    if len(urls) == 1 and not a.lista:
        code, summary = fetch_one(urls[0], root, a.name, a.dry_run, a.de_novo)
        print(json.dumps(summary, ensure_ascii=False, indent=2 if summary.get("ok") else None))
        return code
    if a.name:
        print(json.dumps({"ok": False, "error": "--name vale só para um link"}, ensure_ascii=False))
        return 2
    from concurrent.futures import ThreadPoolExecutor

    def one(u):
        try:
            code, s = fetch_one(u, root, None, a.dry_run, a.de_novo)
        except Exception as e:  # one bad link never stops the batch
            code, s = 2, {"ok": False, "error": f"falha inesperada: {e}"}
        s.setdefault("url", u)
        s["url"] = s["url"] or u
        return s
    with ThreadPoolExecutor(max_workers=max(1, min(a.jobs, 12))) as pool:
        results = list(pool.map(one, urls))
    ok = sum(1 for r in results if r.get("ok"))
    print(json.dumps({"total": len(results), "ok": ok, "falhas": len(results) - ok,
                      "por_metodo": {m: sum(1 for r in results if r.get("method") == m)
                                     for m in sorted({r.get("method") for r in results if r.get("ok")})},
                      "resultados": results}, ensure_ascii=False, indent=2))
    return 0 if ok == len(results) else 5


if __name__ == "__main__":
    sys.exit(main())
