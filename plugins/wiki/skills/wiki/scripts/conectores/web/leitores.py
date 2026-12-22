#!/usr/bin/env python3
"""Os leitores do conector web: cada função vai a um programa ou serviço e devolve a página lida.

  via_crw, via_crw_leituras   o crw, neste computador (grátis)
  via_defuddle                o defuddle, sobre o HTML que o crw baixou (opcional, sem rede)
  via_exa_keyless             o Exa grátis, sem chave
  via_context_dev             o context.dev (pago, com chave)
  via_firecrawl               o Firecrawl (pago, com a CLI dele)

Aqui só se busca. Quem decide se a leitura vale é o `ler.py` (`julgar`), com as réguas do
`fetch_source.py`. Este módulo não importa o `fetch_source`: a captura é que importa daqui o que usa
(o caminho de PDF e o `exa_cortado`). Os testes trocam cada leitor por nome neste módulo.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
import wiki_segredos as SEG  # noqa: E402

UA = "Mozilla/5.0 (compatible; llm-wiki-skill/1.0)"

# ---------------------------------------------------------------- Exa grátis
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


# ---------------------------------------------------------------- crw
_CRW_BLOQUEIO_RE = re.compile(r"anti-?bot|captcha|forbidden|too many requests|blocked", re.I)


def _encerrar_crw(p) -> None:
    """Encerra o crw dando tempo para ele fechar o Chrome e o lightpanda que abriu.

    Matar direto (`kill`) deixa os dois abertos para sempre: em 21/12/2026 sobraram mais de 400 Chromes
    invisíveis. Fechar a entrada basta para o `crw mcp` sair sozinho, também no Windows; `terminate` e
    `kill` só entram se ele não sair."""
    try:
        if p.stdin:
            p.stdin.close()
    except OSError:
        pass
    for forcar in (None, p.terminate, p.kill):
        if forcar is None and not p.stdin and p.poll() is None:
            continue  # sem entrada para fechar: não há o que esperar
        if forcar and p.poll() is None:
            forcar()
        try:
            p.wait(5)
            break
        except subprocess.TimeoutExpired:
            continue
    try:
        if p.stdout:
            p.stdout.close()
    except OSError:
        pass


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
        p = subprocess.Popen([prog, "scrape", url, "--format", "json"] + (["--raw"] if raw else []),
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             text=True, encoding="utf-8", errors="replace")
    except OSError:
        return None
    try:
        saida, _ = p.communicate(timeout=espera)
        d = json.loads(saida[saida.index("{"):]) if p.returncode == 0 else None
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return None
    finally:
        _encerrar_crw(p)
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
        _encerrar_crw(p)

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
_DEFUDDLE_JS = Path(__file__).resolve().parent / "defuddle_extrair.cjs"  # mora ao lado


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
    prog = shutil.which("context-dev")  # no Windows é um .cmd: só roda pelo caminho inteiro
    if not (chave and prog):
        return None
    r = subprocess.run([prog, "web", "web-crawl-md", "--url", url, "--max-depth", "0", "--max-pages", "1",
                        "--use-main-content-only", "--transform", "results.0.markdown", "-r"],
                       capture_output=True, text=True, timeout=180, env=dict(os.environ, CONTEXT_DEV_API_KEY=chave), encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 and len(r.stdout.strip()) > 200 else None


def via_firecrawl(url: str) -> str | None:
    prog = shutil.which("firecrawl")  # no Windows é um .cmd: só roda pelo caminho inteiro
    if not prog:
        return None
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "page.md"
        r = subprocess.run([prog, "scrape", url, "--format", "markdown", "--only-main-content", "-o", str(out)],
                           capture_output=True, text=True, timeout=180, encoding="utf-8", errors="replace")
        if r.returncode == 0 and out.exists() and len(out.read_text(errors="replace", encoding="utf-8").strip()) > 200:
            return out.read_text(errors="replace", encoding="utf-8")
    return None
