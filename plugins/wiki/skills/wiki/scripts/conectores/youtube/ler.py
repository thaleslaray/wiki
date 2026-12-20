#!/usr/bin/env python3
"""Conector youtube: lê um vídeo do YouTube.

Grátis primeiro, sem conta:
- texto: o yt-dlp traz título, canal, data, duração, descrição, capítulos e números;
- fala: a legenda do próprio YouTube (a escrita pelo autor ou a automática no idioma falado, em json3, sem as
  repetições do .vtt); sem legenda, o yt-dlp baixa e o whisper transcreve neste computador (até 2 horas).
O ScrapeCreators (pago) fica de reserva para cada etapa. Os vídeos que o dono curte entram por `entrada.py`.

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
from conectores.youtube import leitores as LY  # noqa: E402

NOME = Path(__file__).resolve().parent.name


def _F():
    import fetch_source  # só a montagem do texto do post (_post_md, _num)
    return fetch_source


def _palavras(texto: str) -> int:
    return len(re.sub(r"\[\d+:\d+(?::\d+)?\]", "", texto).split())


def ler(url: str) -> dict:
    man = N.carregar_manifesto(NOME)
    regras = man.get("regras", {})
    res = N.novo_resultado(NOME, url)
    vid = LY.video_id(url)
    if not vid:
        N.etapa(res, "texto", "falhou", motivo="o link não é de um vídeo do YouTube")
        return res
    info, caminho = None, None
    for c in N.caminhos(man, "texto"):
        caminho = c["caminho"]
        falta = N.requisitos(c)
        if falta:
            N.tentativa(res, "texto", caminho, "pulou", falta)
            continue
        if caminho == "yt-dlp":
            info = LY.info_por_ytdlp(url)
            if info:
                N.tentativa(res, "texto", caminho, "ok")
                break
            N.tentativa(res, "texto", caminho, "falhou", "o yt-dlp não leu o vídeo (privado, removido ou fora do ar)")
        else:  # scrapecreators: traz o vídeo inteiro, com a transcrição
            got = LY.via_scrapecreators(url)
            if got:
                N.tentativa(res, "texto", caminho, "ok")
                md, nome, sub = got
                res[NOME] = {"id": vid, "nome_arquivo": nome, "fala": "transcripts" == sub}
                N.etapa(res, "texto", "ok", caminho, caracteres=len(md))
                if sub == "transcripts":
                    N.etapa(res, "fala", "ok", caminho)
                res.update(ok=True, de_onde=caminho, texto=md, titulo=md.splitlines()[0].lstrip("# "))
                return res
            N.tentativa(res, "texto", caminho, "falhou", "não devolveu este vídeo")
    if not info:
        N.etapa(res, "texto", "falhou", caminho, "nenhum caminho devolveu o vídeo")
        return res
    g = {"id": vid, "titulo": info.get("title") or "", "canal": info.get("channel") or info.get("uploader") or "",
         "canal_url": info.get("channel_url") or "", "data": LY.data_de(info), "duracao": info.get("duration"),
         "descricao": (info.get("description") or "").strip(), "capitulos": info.get("chapters") or [],
         "numeros": {"visualizações": _F()._num(info.get("view_count")), "curtidas": _F()._num(info.get("like_count")),
                     "comentários": _F()._num(info.get("comment_count")), "duração": LY.duracao(info.get("duration"))},
         "fala": "", "fala_de": ""}
    res[NOME] = g
    N.etapa(res, "texto", "ok", "yt-dlp", caracteres=len(g["descricao"]))
    # fala: a primeira que vier com fala de verdade
    minimo = float(regras.get("fala_palavras_por_minuto_minimo", 20))
    minutos = max((g["duracao"] or 60) / 60, 1)
    ultimo, motivo = None, "o vídeo não tem legenda e a transcrição não rodou"
    for c in N.caminhos(man, "fala"):
        ultimo = c["caminho"]
        falta = N.requisitos(c)
        if falta:
            N.tentativa(res, "fala", ultimo, "pulou", falta)
            continue
        if ultimo == "yt-dlp+whisper" and (g["duracao"] or 0) > regras.get("whisper_duracao_maxima_segundos", 7200):
            N.tentativa(res, "fala", ultimo, "pulou", "vídeo longo demais para transcrever aqui")
            continue
        try:
            fala = {"legenda-do-youtube": LY.fala_por_legenda, "yt-dlp+whisper": LY.fala_por_whisper,
                    "scrapecreators": LY.fala_por_scrapecreators}[ultimo](url, info)
        except Exception as e:
            N.tentativa(res, "fala", ultimo, "falhou", str(e)[:200])
            continue
        if not fala or _palavras(fala) / minutos < minimo:
            N.tentativa(res, "fala", ultimo, "falhou", "sem legenda" if not fala else "fala curta demais para o vídeo")
            if fala and ultimo == "yt-dlp+whisper":  # o whisper ouviu o vídeo inteiro: ele é assim, quase sem fala
                g["fala"], g["fala_de"] = fala, ultimo
                N.etapa(res, "fala", "ok", ultimo, motivo="vídeo com pouca fala", palavras=_palavras(fala))
                break
            continue
        N.tentativa(res, "fala", ultimo, "ok")
        g["fala"], g["fala_de"] = fala, ultimo
        N.etapa(res, "fala", "ok", ultimo, palavras=_palavras(fala))
        break
    else:
        N.etapa(res, "fala", "falhou", ultimo, motivo)
    corpo = g["descricao"]
    if g["capitulos"]:
        corpo += "\n\n## Capítulos\n\n" + "\n".join(f"- {LY.duracao(c.get('start_time'))} {c.get('title', '')}"
                                                   for c in g["capitulos"])
    autor = f"{g['canal']} ({g['canal_url']})" if g["canal_url"] else g["canal"]
    md = _F()._post_md(g["titulo"], url, autor, g["data"], g["numeros"], corpo, g["fala"])
    if g["fala"]:
        de = {"legenda-do-youtube": "legenda do próprio YouTube", "yt-dlp+whisper": "transcrição neste computador (whisper)",
              "scrapecreators": "transcrição do ScrapeCreators"}[g["fala_de"]]
        md = md.replace("## Transcrição\n", f"## Transcrição\n\nDe onde veio: {de}.\n", 1)
    res.update(ok=True, de_onde="yt-dlp", texto=md, titulo=g["titulo"], autor=g["canal"], data=g["data"])
    return res


def para_markdown(res: dict) -> str:
    linhas = [res["texto"].rstrip(), "", "## Captura", "", "| Etapa | Estado | Caminho | Observação |", "|---|---|---|---|"]
    for nome, e in res["etapas"].items():
        obs = e.get("motivo") or ", ".join(f"{k}: {v}" for k, v in (e.get("numeros") or {}).items())
        linhas.append(f"| {nome} | {e['estado']} | {e.get('caminho') or '-'} | {obs or '-'} |")
    return "\n".join(linhas).rstrip() + "\n"


def nome_do_arquivo(res: dict) -> str:
    g = res[NOME]
    base = g.get("nome_arquivo") or f"youtube-{_F().W.slugify(g.get('titulo') or 'video')[:50]}-{g['id']}"
    return re.sub(r"[^a-z0-9_-]+", "-", base.lower()).strip("-")


def subpasta(res: dict) -> str:
    return "transcripts" if res[NOME].get("fala") else "articles"


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Lê um vídeo do YouTube (sem gravar nada).")
    ap.add_argument("url")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args()
    r = ler(a.url)
    print(para_markdown(r) if a.markdown and r["ok"] else json.dumps({k: v for k, v in r.items() if k != "texto"},
                                                                     ensure_ascii=False, indent=2))
