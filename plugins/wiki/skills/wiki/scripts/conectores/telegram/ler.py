#!/usr/bin/env python3
"""Conector telegram: um post público de canal (t.me/canal/123), pela página de incorporação, sem conta.

As Mensagens salvas do dono não passam por aqui: são a entrada (entrada.py), que lista os links e manda cada um
para o conector dele. Um post de canal que o dono salvou vira fonte por este arquivo.

  ler.py URL [--markdown]     mostra o resultado, sem gravar nada
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402

NOME = Path(__file__).resolve().parent.name
POST = re.compile(r"(?:t\.me|telegram\.me)/(?:s/)?([A-Za-z][A-Za-z0-9_]{3,})/(\d+)", re.I)


def post_id(url: str) -> tuple[str, str] | None:
    m = POST.search(url)
    return (m.group(1), m.group(2)) if m else None


def _texto(fragmento: str) -> str:
    """O HTML do texto do post em texto simples: quebras viram linha, links ficam como [texto](endereço)."""
    f = re.sub(r"<br\s*/?>", "\n", fragmento)
    f = re.sub(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>',
               lambda m: m.group(2) if re.sub("<[^>]+>", "", m.group(2)).strip() == m.group(1) else f"[{m.group(2)}]({m.group(1)})", f, flags=re.S)
    f = re.sub(r"</?b>", "**", f)
    f = re.sub(r"</?i>", "_", f)
    return html.unescape(re.sub(r"<[^>]+>", "", f)).strip()


def _incorporacao(canal: str, num: str) -> dict | None:
    pagina = N.abrir(f"https://t.me/{canal}/{num}?embed=1&mode=tme", {"User-Agent": "Mozilla/5.0"}).decode("utf-8", "replace")
    if f'data-post="{canal}/{num}"'.lower() not in pagina.lower():
        return None
    m = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', pagina, re.S)
    dono = re.search(r'tgme_widget_message_owner_name"[^>]*><span[^>]*>([^<]*)', pagina)
    quando = re.search(r'datetime="([^"]+)"', pagina)
    vistas = re.search(r'tgme_widget_message_views">([^<]*)', pagina)
    imagens = re.findall(r"background-image:url\('([^']+)'\)", pagina)
    return {"texto": _texto(m.group(1)) if m else "", "autor": html.unescape(dono.group(1)).strip() if dono else canal,
            "data": (quando.group(1) if quando else "")[:10], "vistas": vistas.group(1).strip() if vistas else "",
            "imagens": [i for i in imagens if "/file/" in i]}


LEITORES = {"incorporacao": lambda c, n: _incorporacao(c, n)}


def ler(url: str) -> dict:
    man = N.carregar_manifesto(NOME)
    minimo = man.get("regras", {}).get("texto_minimo_caracteres", 1)
    res = N.novo_resultado(NOME, url)
    pid = post_id(url)
    if not pid:
        N.etapa(res, "texto", "falhou", motivo="link sem t.me/<canal>/<número>")
        return res
    canal, num = pid
    ultimo = None
    for c in N.caminhos(man, "texto"):
        ultimo = c["caminho"]
        falta = N.requisitos(c)
        if falta:
            N.tentativa(res, "texto", ultimo, "pulou", falta)
            continue
        try:
            d = LEITORES[ultimo](canal, num)
        except Exception as e:  # noqa: BLE001
            N.tentativa(res, "texto", ultimo, "falhou", f"{type(e).__name__}"[:80])
            continue
        texto = ((d or {}).get("texto") or "").strip()
        if not d or len(texto) < minimo:
            N.tentativa(res, "texto", ultimo, "falhou", "não devolveu este post (apagado, privado ou só mídia)")
            continue
        N.tentativa(res, "texto", ultimo, "ok")
        primeira = re.sub(r"\*\*|\[([^\]]*)\]\([^)]*\)", r"\1", texto.splitlines()[0]).strip(" _")[:90]
        res.update(ok=True, de_onde=ultimo, texto=texto, titulo=primeira or f"{d['autor']} · post {num}",
                   autor=d["autor"], data=d["data"], numeros={"visualizações": d["vistas"]} if d["vistas"] else {})
        res[NOME] = {"canal": canal, "id": num, "imagens": d["imagens"]}
        N.etapa(res, "texto", "ok", ultimo, caracteres=len(texto))
        break
    else:
        N.etapa(res, "texto", "falhou", ultimo, "nenhum caminho devolveu o post")
    return res


def para_markdown(res: dict) -> str:
    t = res[NOME]
    linhas = [f"# {res['titulo']}", "", f"- Canal: {res['autor']} (https://t.me/{t['canal']})", f"- Data: {res['data']}",
              f"- Link: {res['url']}"]
    if res.get("numeros"):
        linhas.append("- " + ", ".join(f"{k}: {v}" for k, v in res["numeros"].items()))
    linhas += ["", "## Texto", "", res["texto"] or "(sem texto)"]
    if t.get("imagens"):
        linhas += ["", "## Imagens", ""] + [f"- {u}" for u in t["imagens"]]
    linhas += ["", "## Captura", "", "| Etapa | Estado | Caminho | Observação |", "|---|---|---|---|"]
    for nome, e in res["etapas"].items():
        obs = e.get("motivo") or ", ".join(f"{k}: {v}" for k, v in (e.get("numeros") or {}).items())
        linhas.append(f"| {nome} | {e['estado']} | {e.get('caminho') or '-'} | {obs or '-'} |")
    return "\n".join(linhas).rstrip() + "\n"


def nome_do_arquivo(res: dict) -> str:
    t = res[NOME]
    return f"telegram-{t['canal'].lower()}-{t['id']}"


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Lê um post público do Telegram e mostra o resultado (sem gravar nada).")
    ap.add_argument("url")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args()
    r = ler(a.url)
    print(para_markdown(r) if a.markdown and r["ok"] else json.dumps({k: v for k, v in r.items() if k != "texto"},
                                                                     ensure_ascii=False, indent=2))
