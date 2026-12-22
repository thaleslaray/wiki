#!/usr/bin/env python3
"""Conector instagram: lê um post, reel ou carrossel do Instagram.

Grátis primeiro, sem conta nenhuma:
- texto: o yt-dlp lê a página pública do post (legenda, autor, data, números), sem login;
- fala (só vídeo com som): o yt-dlp baixa e o whisper transcreve neste computador (a mesma função do conector do X).
O ScrapeCreators (pago) fica de reserva para cada etapa. Medido em 20/12/2026: reel de 2.700 caracteres de fala
em 30 s; carrossel de 6 imagens com a legenda inteira. Carrossel e foto: as imagens vêm pela página pública de incorporação e o texto delas é lido pelo
Vision da Apple no Mac (83% dos trechos certos, contra 19% do tesseract) e tesseract no Windows.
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
from conectores.instagram import leitores as LI  # noqa: E402

NOME = Path(__file__).resolve().parent.name


def _F():
    import fetch_source  # só a função comum de montar o texto do post (_post_md)
    return fetch_source


codigo = LI.codigo


# pelo nome, na hora: os testes trocam as funções do módulo
TEXTO = {"yt-dlp": lambda u: LI.texto_por_ytdlp(u), "scrapecreators": lambda u: LI.texto_por_scrapecreators(u)}
FALA = {"yt-dlp+whisper": lambda u: LI.fala_por_whisper(u), "scrapecreators": lambda u: LI.fala_por_scrapecreators(u)}
IMAGENS = {"incorporacao": lambda u: LI.imagens_por_incorporacao(u),
           "scrapecreators": lambda u: LI.imagens_por_scrapecreators(u)}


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
    if t.get("carrossel"):
        _imagens(res, man, url, g)
        _fala_do_carrossel(res, man, url, g)
    elif t["video"]:
        cf, fala = _primeiro(res, man, "fala", FALA, url)
        if fala:
            g["fala"], g["caminho_fala"] = fala, cf
            N.etapa(res, "fala", "ok", cf, caracteres=len(fala))
        else:
            N.etapa(res, "fala", "falhou", cf, "a fala do vídeo não veio")
    autor = f"{g['nome']} (@{g['autor']})" if g["autor"] and g["nome"] != g["autor"] else (g["nome"] or g["autor"])
    md = _F()._post_md(f"Post de @{g['autor'] or '?'} no Instagram", url, autor, g["data"], g["numeros"], g["texto"],
                       g["fala"], images=g.get("imagens"))
    lidas = [(i, t) for i, t in enumerate(g.get("textos_das_imagens") or [], 1) if t]
    if lidas:
        md = md.rstrip() + ("\n\n## Texto das imagens\n\nLido nas imagens neste computador (Vision da Apple no Mac; tesseract no Windows): pode trocar "
                            "uma letra ou outra. As imagens estão listadas acima (os endereços do Instagram expiram em uns dias).\n")
        for i, t in lidas:
            capa = " (capa do vídeo)" if i in g["slides_em_video"] else ""
            md += f"\n### Imagem {i} de {len(g['textos_das_imagens'])}{capa}\n\n{t}\n"
    res.update(ok=True, de_onde=caminho, texto=md, titulo=f"Post do Instagram {cod}", autor=g["autor"], data=g["data"])
    return res


def _fala_do_carrossel(res: dict, man: dict, url: str, g: dict) -> None:
    """Etapa fala do carrossel: só os slides em vídeo que têm som. Animação muda não é falha."""
    if not g["video"]:
        N.etapa(res, "fala", "pulou", motivo="não é vídeo")
        return
    if not g["videos_com_som"]:
        N.etapa(res, "fala", "pulou", motivo="os vídeos do carrossel não têm som")
        return
    leitores = {**FALA, "yt-dlp+whisper": lambda u: LI.fala_do_carrossel(u, g["videos_com_som"])}
    cf, fala = _primeiro(res, man, "fala", leitores, url)
    if fala == LI.SEM_FALA:
        N.etapa(res, "fala", "pulou", cf, "ninguém fala nos vídeos do carrossel")
    elif fala:
        g["fala"], g["caminho_fala"] = fala, cf
        N.etapa(res, "fala", "ok", cf, caracteres=len(fala))
    else:
        N.etapa(res, "fala", "falhou", cf, "a fala dos vídeos do carrossel não veio")


def _imagens(res: dict, man: dict, url: str, g: dict) -> None:
    """Etapa imagens (carrossel e foto): os endereços de cada slide e o texto escrito nele."""
    regras = man.get("regras", {})
    caminho, slides = _primeiro(res, man, "imagens", IMAGENS, url)
    if not slides:
        N.etapa(res, "imagens", "falhou", caminho, "as imagens do post não vieram")
        return
    slides = slides[: int(regras.get("imagens_maximo", 20))]
    urls = [s["url"] for s in slides]
    g["slides_em_video"] = [i for i, s in enumerate(slides, 1) if s["video"]]
    g["imagens"], textos, falhas = urls, [], 0
    tem_ocr = bool(shutil.which("tesseract")) or (sys.platform == "darwin" and bool(shutil.which("swift")))
    for u in urls:
        if not tem_ocr:
            textos.append("")
            continue
        try:
            textos.append(LI.ler_texto_da_imagem(LI.baixar_imagem(u), regras.get("ocr_idiomas", "por+eng")) or "")
        except Exception:
            textos.append("")
            falhas += 1
    g["textos_das_imagens"] = textos
    lidas = sum(1 for t in textos if t)
    if not tem_ocr:
        N.etapa(res, "imagens", "parcial", caminho, "imagens listadas; o texto delas não foi lido (falta o tesseract; no Mac, o Swift)",
                imagens=len(urls))
    elif falhas:
        N.etapa(res, "imagens", "parcial", caminho, f"{falhas} de {len(urls)} imagens não baixaram", imagens=len(urls),
                com_texto=lidas)
    else:
        N.etapa(res, "imagens", "ok", caminho, imagens=len(urls), com_texto=lidas)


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
