#!/usr/bin/env python3
"""Os leitores do conector instagram, um por caminho do manifesto. O `ler.py` decide a ordem; aqui só se lê.

  texto:   texto_por_ytdlp (página pública, sem login) · texto_por_scrapecreators (pago)
  fala:    fala_por_whisper (yt-dlp e whisper neste computador, do `conectores/comum.py`) · fala_por_scrapecreators
  imagens: imagens_por_incorporacao (página pública de incorporação) · imagens_por_scrapecreators
           e o texto de cada imagem: baixar_imagem + ler_texto_da_imagem (tesseract neste computador)
  via_scrapecreators(url): o post inteiro pelo ScrapeCreators; a captura usa este para link que não passa pelo conector
"""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import comum as C  # noqa: E402
from conectores import nucleo as N  # noqa: E402

CODIGO_RE = re.compile(r"instagram\.com/(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)")


def _F():
    import fetch_source  # só o que é comum: o cliente do ScrapeCreators e a montagem do texto do post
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
    carrossel = d.get("_type") == "playlist"
    entradas = d.get("entries") or []  # slide de foto vem como None: a posição na lista é a do slide
    filhos = [e for e in entradas if isinstance(e, dict)]
    videos = [i for i, e in enumerate(entradas, 1) if isinstance(e, dict) and e.get("vcodec") not in (None, "none")]
    com_som = [i for i in videos if entradas[i - 1].get("acodec") != "none"]  # sem a informação, tenta ouvir
    autor = d.get("channel") or d.get("uploader_id") or ""
    nome = d.get("uploader") or autor
    quando = d.get("timestamp")
    return {"texto": (d.get("description") or "").strip(), "autor": autor, "nome": nome,
            "data": dt.datetime.fromtimestamp(quando).strftime("%Y-%m-%d %H:%M") if quando else (d.get("upload_date") or ""),
            "numeros": {"curtidas": _num(d.get("like_count")), "comentários": _num(d.get("comment_count")),
                        "visualizações": _num(d.get("view_count"))},
            "video": not carrossel or bool(videos), "carrossel": carrossel, "videos_com_som": com_som,
            "itens": d.get("playlist_count") or len(filhos) or 1}


def _slides(m: dict) -> list[dict]:
    """Os slides do post na resposta do ScrapeCreators, em ordem: {"url", "video"}. Slide em vídeo entra pela capa."""
    kids = [(e.get("node") or {}) for e in (m.get("edge_sidecar_to_children") or {}).get("edges") or []]
    if not kids and not m.get("is_video"):
        kids = [m]
    return [{"url": k["display_url"], "video": bool(k.get("is_video"))} for k in kids if k.get("display_url")]


def sc(caminho: str, **params: str) -> dict | None:
    """Um pedido à API do ScrapeCreators pelo cliente comum da captura (o mesmo do X, TikTok e YouTube), com a chave
    do cofre. None sem chave ou com erro."""
    return _F().sc_get(caminho, **params)


def via_scrapecreators(url: str):
    """(markdown, nome do arquivo, subpasta) do post pelo ScrapeCreators, ou None. A captura também chama este,
    para link de Instagram que chega sem passar pelo conector."""
    F = _F()
    d = sc("/v1/instagram/post", url=url)
    m = ((d or {}).get("data") or {}).get("xdt_shortcode_media")
    if not m:
        return None
    owner = m.get("owner") or {}
    edges = (m.get("edge_media_to_caption") or {}).get("edges") or []
    text = (edges[0].get("node") or {}).get("text", "") if edges else ""
    transcript = fala_por_scrapecreators(url) if m.get("is_video") else ""
    nums = {"curtidas": F._num((m.get("edge_media_preview_like") or {}).get("count")),
            "comentários": F._num(m.get("comment_count")), "visualizações": F._num(m.get("video_play_count"))}
    user = owner.get("username", "")
    images = [s["url"] for s in _slides(m)]
    md = F._post_md(f"Post de @{user} no Instagram", url, f"{owner.get('full_name') or user} (@{user})",
                    F._when(m.get("taken_at_timestamp")), nums, text, transcript or "", images=images)
    return md, f"instagram-{user}-{m.get('shortcode', '')}", "transcripts" if transcript else "articles"


def texto_por_scrapecreators(url: str) -> dict | None:
    got = via_scrapecreators(url)
    if not got:
        return None
    md, nome, sub = got
    return {"markdown": md, "nome_arquivo": nome, "transcricao": sub == "transcripts"}


# ---------------------------------------------------------------- caminhos da fala
def fala_por_whisper(url: str) -> str | None:
    return C.fala_por_whisper(url)  # a mesma baixa-e-transcreve do X: yt-dlp e whisper neste computador


SEM_FALA = "[sem fala]"  # os vídeos do carrossel foram ouvidos e ninguém fala


def fala_do_carrossel(url: str, slides: list[int]) -> str | None:
    """A fala dos slides em vídeo, um a um. None se algum não pôde ser ouvido; SEM_FALA se todos são só música."""
    falas = []
    for i in slides:
        fala = C.fala_por_whisper(url, i)
        if fala is None:
            return None
        if fala.strip():
            falas.append(f"Slide {i}:\n\n{fala.strip()}")
    return "\n\n".join(falas) or SEM_FALA


def fala_por_scrapecreators(url: str) -> str | None:
    tr = sc("/v2/instagram/media/transcript", url=url) or {}
    t = "\n\n".join(x.get("text", "") for x in tr.get("transcripts") or [] if x.get("text"))
    return t.strip() or None


# ---------------------------------------------------------------- caminhos das imagens (carrossel e foto)
INCORPORACAO = "https://www.instagram.com/p/{}/embed/captioned/"
_URL_IMAGEM = re.compile(r'\\?"display_url\\?"\s*:\s*\\?"(.*?)\\?"')

_EH_VIDEO = re.compile(r'\\?"is_video\\?"\s*:\s*(true|false)')


def _desescapar(u: str) -> str:
    """O endereço como o navegador usa: a página traz barras e caracteres escapados (às vezes duas vezes)."""
    for _ in range(3):
        u = u.replace("\\/", "/")
        u = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), u)
    return u.replace("\\", "")


def imagens_por_incorporacao(url: str) -> list[dict] | None:
    """As imagens do post ({"url", "video"}), pela página pública de incorporação (a que os sites usam para mostrar um
    post), sem login. Carrossel: um por slide, em ordem; foto: um. Slide em vídeo entra pela
    capa, marcado como vídeo; reel não tem imagem para ler."""
    html_ = N.abrir(INCORPORACAO.format(codigo(url)), {"User-Agent": "Mozilla/5.0 (Macintosh)"}, timeout=40)
    t = html_.decode("utf-8", errors="replace")
    i = t.find("edge_sidecar_to_children")
    trecho = t[i:] if i >= 0 else t
    slides, vistas = [], set()
    for bloco in (re.split(r'\\?"node\\?"\s*:', trecho)[1:] if i >= 0 else [trecho]):
        eh_video = _EH_VIDEO.search(bloco)
        video = bool(eh_video) and eh_video.group(1) == "true"
        if video and i < 0:
            break
        m = _URL_IMAGEM.search(bloco)
        if m:
            u = _desescapar(m.group(1))
            if u.startswith("https://") and u not in vistas:
                vistas.add(u)
                slides.append({"url": u, "video": video})
        if i < 0:
            break
    return slides or None


def imagens_por_scrapecreators(url: str) -> list[dict] | None:
    d = sc("/v1/instagram/post", url=url)
    m = ((d or {}).get("data") or {}).get("xdt_shortcode_media") or {}
    return _slides(m) or None


def baixar_imagem(u: str) -> bytes:
    return N.abrir(u, {"User-Agent": "Mozilla/5.0 (Macintosh)"}, timeout=60)


def ler_texto_da_imagem(dados: bytes, idiomas: str) -> str | None:
    """O texto escrito na imagem, pelo tesseract neste computador (conectores/comum.py)."""
    return C.ler_texto_da_imagem(dados, idiomas)
