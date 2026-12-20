#!/usr/bin/env python3
"""Conector instagram: lê um post ou reel do Instagram.

O caminho é o ScrapeCreators (legenda, autor, data, números e a transcrição do reel), o mesmo que a captura
já usava; a leitura em si mora na captura (`fetch_source._sc_instagram`), que também atende TikTok e YouTube.
Os salvos do dono entram por `entrada.py` (Chrome dele) e `exportacao.py` (exportação oficial).

  ler(url), para_markdown(res), nome_do_arquivo(res), subpasta(res)

usage: ler.py URL [--markdown]     mostra o resultado, sem gravar nada
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402

NOME = Path(__file__).resolve().parent.name
CODIGO_RE = re.compile(r"instagram\.com/(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)")


def _F():
    import fetch_source
    return fetch_source


def codigo(url: str) -> str | None:
    m = CODIGO_RE.search(url)
    return m.group(1) if m else None


def _scrapecreators(url: str):
    return _F()._sc_instagram(url)


LEITORES = {"scrapecreators": _scrapecreators}


def ler(url: str) -> dict:
    man = N.carregar_manifesto(NOME)
    res = N.novo_resultado(NOME, url)
    cod = codigo(url)
    if not cod:
        N.etapa(res, "texto", "falhou", motivo="o link não é de um post ou reel do Instagram")
        return res
    ultimo = None
    for c in N.caminhos(man, "texto"):
        ultimo = c["caminho"]
        falta = N.requisitos(c)
        if falta:
            N.tentativa(res, "texto", ultimo, "pulou", falta)
            continue
        try:
            got = LEITORES[ultimo](url)
        except Exception as e:  # a API caiu, respondeu fora do formato
            N.tentativa(res, "texto", ultimo, "falhou", str(e)[:200])
            continue
        if not got:
            N.tentativa(res, "texto", ultimo, "falhou", "não devolveu este post (apagado, privado ou sem crédito)")
            continue
        md, nome, sub = got
        N.tentativa(res, "texto", ultimo, "ok")
        res.update(ok=True, de_onde=ultimo, texto=md, titulo=f"Post do Instagram {cod}")
        res[NOME] = {"codigo": cod, "nome": nome, "subpasta": sub, "transcricao": sub == "transcripts"}
        N.etapa(res, "texto", "ok", ultimo, caracteres=len(md))
        return res
    N.etapa(res, "texto", "falhou", ultimo, "nenhum caminho devolveu o post")
    return res


def para_markdown(res: dict) -> str:
    linhas = [res["texto"].rstrip(), "", "## Captura", "", "| Etapa | Estado | Caminho | Observação |", "|---|---|---|---|"]
    for nome, e in res["etapas"].items():
        obs = e.get("motivo") or ", ".join(f"{k}: {v}" for k, v in (e.get("numeros") or {}).items())
        linhas.append(f"| {nome} | {e['estado']} | {e.get('caminho') or '-'} | {obs or '-'} |")
    return "\n".join(linhas).rstrip() + "\n"


def nome_do_arquivo(res: dict) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", res[NOME]["nome"].lower()).strip("-")


def subpasta(res: dict) -> str:
    return res[NOME]["subpasta"]


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Lê um post do Instagram (sem gravar nada).")
    ap.add_argument("url")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args()
    r = ler(a.url)
    print(para_markdown(r) if a.markdown and r["ok"] else json.dumps({k: v for k, v in r.items() if k != "texto"},
                                                                     ensure_ascii=False, indent=2))
