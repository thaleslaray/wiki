#!/usr/bin/env python3
"""Os leitores do conector youtube, um por caminho do manifesto. O `ler.py` decide a ordem; aqui só se lê.

  texto: info_por_ytdlp (yt-dlp -J, sem conta) · via_scrapecreators (pago)
  fala:  fala_por_legenda (a legenda do YouTube, formato json3, sem repetição) · fala_por_whisper (comum) ·
         fala_por_scrapecreators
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
from conectores import comum as C  # noqa: E402
from conectores import nucleo as N  # noqa: E402

ID_RE = re.compile(r"(?:v=|youtu\.be/|shorts/|live/)([A-Za-z0-9_-]{6,})")


def _F():
    import fetch_source  # só o que é comum: o cliente do ScrapeCreators e a montagem do texto
    return fetch_source


def video_id(url: str) -> str | None:
    m = ID_RE.search(url)
    return m.group(1) if m else None


# ---------------------------------------------------------------- texto
def _ytdlp_info(url: str) -> dict | None:
    """O que o yt-dlp sabe do vídeo, sem baixar nada. Os testes trocam esta função."""
    try:
        r = subprocess.run([shutil.which("yt-dlp") or "yt-dlp", "--no-warnings", "--no-playlist", "-J", url],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    except (OSError, subprocess.TimeoutExpired):
        return None
    saida = r.stdout or ""
    if "{" not in saida:
        return None
    try:
        d = json.loads(saida[saida.index("{"):])
    except ValueError:
        return None
    return d if isinstance(d, dict) and d.get("title") else None


def info_por_ytdlp(url: str) -> dict | None:
    return _ytdlp_info(url)


# ---------------------------------------------------------------- fala
def json3_para_texto(dados: dict) -> str:
    """A legenda json3 do YouTube em linhas "[m:ss] texto". O json3 não repete as falas, ao contrário do .vtt."""
    linhas = []
    for ev in dados.get("events") or []:
        txt = "".join(s.get("utf8", "") for s in ev.get("segs") or []).replace("\n", " ").strip()
        if not txt:
            continue
        s = int(ev.get("tStartMs", 0)) // 1000
        linhas.append(f"[{s // 60}:{s % 60:02d}] {txt}")
    return "\n".join(linhas)


def escolher_legenda(info: dict) -> tuple[str, str] | None:
    """(endereço json3, de onde) da melhor legenda: a escrita pelo autor no idioma do vídeo, depois a automática
    original desse idioma. Nunca uma tradução automática (outra língua que não a falada)."""
    lang = (info.get("language") or "").split("-")[0]
    subs, auto = info.get("subtitles") or {}, info.get("automatic_captions") or {}
    def json3(lista):
        return next((f["url"] for f in lista or [] if f.get("ext") == "json3" and f.get("url")), None)
    ordem = []
    if lang:
        ordem += [(subs, k, "legenda do autor") for k in subs if k.split("-")[0] == lang]
        ordem += [(auto, f"{lang}-orig", "legenda automática"), (auto, lang, "legenda automática")]
    ordem += [(auto, k, "legenda automática") for k in auto if k.endswith("-orig")]
    if not lang:
        ordem += [(subs, k, "legenda do autor") for k in subs]
    for fonte, chave, de_onde in ordem:
        u = json3(fonte.get(chave))
        if u:
            return u, de_onde
    return None


def fala_por_legenda(url: str, info: dict | None = None) -> str | None:
    info = info or _ytdlp_info(url)
    esc = escolher_legenda(info or {})
    if not esc:
        return None
    dados = json.loads(N.abrir(esc[0], {"User-Agent": "Mozilla/5.0"}, timeout=60).decode("utf-8", errors="replace"))
    return json3_para_texto(dados) or None


def fala_por_whisper(url: str, info: dict | None = None) -> str | None:
    return C.fala_por_whisper(url)


def sc(caminho: str, **params: str) -> dict | None:
    return _F().sc_get(caminho, **params)


def fala_por_scrapecreators(url: str, info: dict | None = None) -> str | None:
    tr = sc("/v1/youtube/video/transcript", url=url) or {}
    t = "\n".join(f"[{x.get('startTimeText', '')}] {x.get('text', '').strip()}"
                  for x in tr.get("transcript") or [] if isinstance(x, dict) and x.get("text"))
    return t.strip() or None


def via_scrapecreators(url: str):
    """(markdown, nome, subpasta) do vídeo pelo ScrapeCreators, ou None. A captura chama este para link de YouTube
    que não passa pelo conector."""
    F = _F()
    d = sc("/v1/youtube/video", url=url)
    if not d or not d.get("title"):
        return None
    transcript = fala_por_scrapecreators(url) or ""
    ch = d.get("channel") or {}
    nums = {"curtidas": F._num(d.get("likeCountInt")), "comentários": F._num(d.get("commentCountInt")),
            "visualizações": F._num(d.get("viewCountInt")), "duração": d.get("durationFormatted") or ""}
    md = F._post_md(d["title"], url, f"{ch.get('title') or ''} ({ch.get('url') or ''})",
                    d.get("publishDate") or d.get("publishDateText") or "", nums, d.get("description") or "", transcript)
    return md, f"youtube-{F.W.slugify(d['title'])[:50]}-{d.get('id', '')}", "transcripts" if transcript else "articles"


def duracao(seg) -> str:
    try:
        s = int(seg)
    except (TypeError, ValueError):
        return ""
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def data_de(info: dict) -> str:
    d = info.get("upload_date") or ""
    return f"{d[:4]}-{d[4:6]}-{d[6:]}" if re.fullmatch(r"\d{8}", d) else (
        dt.datetime.fromtimestamp(info["timestamp"]).strftime("%Y-%m-%d") if info.get("timestamp") else "")

