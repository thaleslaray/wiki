#!/usr/bin/env python3
"""Conector instagram: lê um post, reel ou carrossel do Instagram.

Grátis primeiro, sem conta nenhuma:
- texto: o yt-dlp lê a página pública do post (legenda, autor, data, números), sem login;
- fala (só vídeo): o yt-dlp baixa e o whisper transcreve neste computador (a mesma função do conector do X).
O ScrapeCreators (pago) fica de reserva para cada etapa. Medido em 20/12/2026: reel de 2.700 caracteres de fala
em 30 s; carrossel de 6 imagens com a legenda inteira. Carrossel e foto não têm fala: o texto das imagens não vem.
Os salvos do dono entram por `entrada.py` (Chrome dele) e `exportacao.py` (exportação oficial).

  ler(url), para_markdown(res), nome_do_arquivo(res), subpasta(res)

usage: ler.py URL [--markdown]     mostra o resultado, sem gravar nada
"""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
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


def _num(n) -> str:
    return _F()._num(n) if n not in (None, "") else ""


# ---------------------------------------------------------------- caminhos do texto
def _ytdlp_info(url: str) -> dict | None:
    """O que o yt-dlp sabe do post, sem baixar nada. Os testes trocam esta função."""
    try:
        r = subprocess.run([shutil.which("yt-dlp") or "yt-dlp", "--no-warnings", "-J", url], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    saida = r.stdout or ""
    if "{" not in saida:  # carrossel sem vídeo: o yt-dlp sai com erro ("no video") mas entrega os dados do post
        return None
    try:
        d = json.loads(saida[saida.index("{"):])
    except ValueError:
        return None
    return d if isinstance(d, dict) and (d.get("description") is not None or d.get("uploader")) else None


def texto_por_ytdlp(url: str) -> dict | None:
    d = _ytdlp_info(url)
    if not d:
        return None
    filhos = [e for e in (d.get("entries") or []) if isinstance(e, dict)]
    video = d.get("_type") != "playlist" or any(e.get("vcodec") not in (None, "none") for e in filhos)
    autor = d.get("channel") or d.get("uploader_id") or ""
    nome = d.get("uploader") or autor
    quando = d.get("timestamp")
    return {"texto": (d.get("description") or "").strip(), "autor": autor, "nome": nome,
            "data": dt.datetime.fromtimestamp(quando).strftime("%Y-%m-%d %H:%M") if quando else (d.get("upload_date") or ""),
            "numeros": {"curtidas": _num(d.get("like_count")), "comentários": _num(d.get("comment_count")),
                        "visualizações": _num(d.get("view_count"))},
            "video": video, "itens": d.get("playlist_count") or len(filhos) or 1}


def texto_por_scrapecreators(url: str) -> dict | None:
    got = _F()._sc_instagram(url)
    if not got:
        return None
    md, nome, sub = got
    return {"markdown": md, "nome_arquivo": nome, "transcricao": sub == "transcripts"}


# ---------------------------------------------------------------- caminhos da fala
def fala_por_whisper(url: str) -> str | None:
    from conectores.x import ler as X  # a mesma baixa-e-transcreve do X: yt-dlp e whisper neste computador
    return X.fala_por_whisper(url)


def fala_por_scrapecreators(url: str) -> str | None:
    tr = _F().sc_get("/v2/instagram/media/transcript", url=url) or {}
    t = "\n\n".join(x.get("text", "") for x in tr.get("transcripts") or [] if x.get("text"))
    return t.strip() or None


# pelo nome, na hora: os testes trocam as funções do módulo
TEXTO = {"yt-dlp": lambda u: texto_por_ytdlp(u), "scrapecreators": lambda u: texto_por_scrapecreators(u)}
FALA = {"yt-dlp+whisper": lambda u: fala_por_whisper(u), "scrapecreators": lambda u: fala_por_scrapecreators(u)}


# ---------------------------------------------------------------- ler
def _primeiro(res: dict, man: dict, etapa: str, leitores: dict, url: str):
    """(caminho, o que ele trouxe) do primeiro caminho que deu certo, ou (último caminho, None)."""
    ultimo = None
    for c in N.caminhos(man, etapa):
        ultimo = c["caminho"]
        falta = N.requisitos(c)
        if falta:
            N.tentativa(res, etapa, ultimo, "pulou", falta)
            continue
        try:
            got = leitores[ultimo](url)
        except Exception as e:
            N.tentativa(res, etapa, ultimo, "falhou", str(e)[:200])
            continue
        if not got:
            N.tentativa(res, etapa, ultimo, "falhou", "não devolveu este post (apagado, privado ou fora do ar)")
            continue
        N.tentativa(res, etapa, ultimo, "ok")
        return ultimo, got
    return ultimo, None


def ler(url: str) -> dict:
    man = N.carregar_manifesto(NOME)
    res = N.novo_resultado(NOME, url)
    cod = codigo(url)
    if not cod:
        N.etapa(res, "texto", "falhou", motivo="o link não é de um post ou reel do Instagram")
        return res
    caminho, t = _primeiro(res, man, "texto", TEXTO, url)
    if not t:
        N.etapa(res, "texto", "falhou", caminho, "nenhum caminho devolveu o post")
        return res
    g = {"codigo": cod, "caminho_texto": caminho, **t}
    res[NOME] = g
    if caminho == "scrapecreators":  # o pago já traz a transcrição junto
        N.etapa(res, "texto", "ok", caminho, caracteres=len(t["markdown"]))
        if t["transcricao"]:
            N.etapa(res, "fala", "ok", caminho)
        res.update(ok=True, de_onde=caminho, texto=t["markdown"], titulo=f"Post do Instagram {cod}")
        return res
    N.etapa(res, "texto", "ok" if t["texto"] else "parcial", caminho,
            None if t["texto"] else "o post não tem legenda", caracteres=len(t["texto"]))
    g["fala"] = ""
    if t["video"]:
        cf, fala = _primeiro(res, man, "fala", FALA, url)
        if fala:
            g["fala"], g["caminho_fala"] = fala, cf
            N.etapa(res, "fala", "ok", cf, caracteres=len(fala))
        else:
            N.etapa(res, "fala", "falhou", cf, "a fala do vídeo não veio")
    else:
        N.etapa(res, "fala", "pulou", motivo=f"não é vídeo ({g['itens']} imagem(ns)); o texto das imagens não vem")
    autor = f"{g['nome']} (@{g['autor']})" if g["autor"] and g["nome"] != g["autor"] else (g["nome"] or g["autor"])
    md = _F()._post_md(f"Post de @{g['autor'] or '?'} no Instagram", url, autor, g["data"], g["numeros"], g["texto"],
                       g["fala"])
    res.update(ok=True, de_onde=caminho, texto=md, titulo=f"Post do Instagram {cod}", autor=g["autor"], data=g["data"])
    return res


def para_markdown(res: dict) -> str:
    linhas = [res["texto"].rstrip(), "", "## Captura", "", "| Etapa | Estado | Caminho | Observação |", "|---|---|---|---|"]
    for nome, e in res["etapas"].items():
        obs = e.get("motivo") or ", ".join(f"{k}: {v}" for k, v in (e.get("numeros") or {}).items())
        linhas.append(f"| {nome} | {e['estado']} | {e.get('caminho') or '-'} | {obs or '-'} |")
    return "\n".join(linhas).rstrip() + "\n"


def nome_do_arquivo(res: dict) -> str:
    g = res[NOME]
    base = g.get("nome_arquivo") or f"instagram-{g.get('autor') or 'post'}-{g['codigo']}"
    return re.sub(r"[^a-z0-9_-]+", "-", base.lower()).strip("-")


def subpasta(res: dict) -> str:
    g = res[NOME]
    return "transcripts" if g.get("fala") or g.get("transcricao") else "articles"


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Lê um post do Instagram (sem gravar nada).")
    ap.add_argument("url")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args()
    r = ler(a.url)
    print(para_markdown(r) if a.markdown and r["ok"] else json.dumps({k: v for k, v in r.items() if k != "texto"},
                                                                     ensure_ascii=False, indent=2))
