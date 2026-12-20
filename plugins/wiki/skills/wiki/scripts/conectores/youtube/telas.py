#!/usr/bin/env python3
"""As telas de um vídeo do YouTube: o que aparece escrito na tela, alinhado com a fala pelo tempo.

Baixa o vídeo na maior resolução (só a imagem, sem o som), tira um quadro a cada mudança de tela (ffmpeg),
lê o texto de cada quadro (tesseract), descarta os quadros de texto repetido, guarda os que ficam pequenos em
raw/assets/ e grava uma fonte "<vídeo> · telas" em raw/transcripts/. O vídeo é apagado no fim, sempre.

  python3 telas.py URL --wiki CAMINHO
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import comum as C  # noqa: E402
from conectores import nucleo as N  # noqa: E402
from conectores.youtube import leitores as L  # noqa: E402

PROGRAMAS = ("yt-dlp", "ffmpeg", "tesseract")


def _regras() -> dict:
    return N.carregar_manifesto("youtube").get("regras") or {}


def falta() -> list[str]:
    return [p for p in PROGRAMAS if not shutil.which(p)]


def baixar(url: str, pasta: Path) -> Path | None:
    """O vídeo na maior resolução, só a imagem. Os testes trocam esta função."""
    try:
        subprocess.run([shutil.which("yt-dlp") or "yt-dlp", "-q", "--no-warnings", "--no-playlist", "-f", "bv*/b",
                        "-o", str(pasta / "v.%(ext)s"), url], capture_output=True, timeout=1800)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return next((p for p in pasta.glob("v.*") if p.suffix != ".part"), None)


def quadros(video: Path, pasta: Path, limiar: float = 0.3, largura: int = 960) -> list[tuple[float, Path]]:
    """(segundo, arquivo) de cada quadro onde a tela muda, mais o primeiro. Os testes trocam esta função."""
    saida = pasta / "q"
    saida.mkdir(exist_ok=True)
    filtro = f"select='eq(n,0)+gt(scene,{limiar})',showinfo,scale={largura}:-2"
    try:
        r = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-i", str(video), "-vf", filtro,
                            "-fps_mode", "vfr", "-q:v", "5", str(saida / "%05d.jpg")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
    except (OSError, subprocess.TimeoutExpired):
        return []
    tempos = [float(t) for t in re.findall(r"pts_time:([0-9.]+)", r.stderr or "")]
    arqs = sorted(saida.glob("*.jpg"))
    return list(zip(tempos, arqs))


def ler(arq: Path) -> str:
    return C.ler_texto_da_imagem(arq.read_bytes(), "por+eng") or ""


def escolher(lidos: list[tuple[float, Path, str]], parecido: float = 0.85) -> list[tuple[float, Path, str]]:
    """Tira o quadro cujo texto repete o do último guardado (a mesma tela, um cursor que mexeu)."""
    ficam: list[tuple[float, Path, str]] = []
    for t, arq, txt in lidos:
        if ficam and difflib.SequenceMatcher(None, ficam[-1][2], txt).ratio() >= parecido:
            continue
        ficam.append((t, arq, txt))
    return ficam


def _mmss(s: float) -> str:
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def falas(info: dict) -> list[tuple[float, str]]:
    """(segundo, texto) da legenda do vídeo, para alinhar com as telas; [] sem legenda."""
    esc = L.escolher_legenda(info)
    if not esc:
        return []
    try:
        dados = json.loads(N.abrir(esc[0], {"User-Agent": "Mozilla/5.0"}, timeout=60).decode("utf-8", errors="replace"))
    except Exception:
        return []
    out = []
    for ev in dados.get("events") or []:
        txt = "".join(s.get("utf8", "") for s in ev.get("segs") or []).replace("\n", " ").strip()
        if txt:
            out.append((int(ev.get("tStartMs", 0)) / 1000, txt))
    return out


def montar(info: dict, url: str, telas: list[tuple[float, str, str]], fala: list[tuple[float, str]]) -> str:
    """O markdown: para cada tela, a imagem, o texto lido e a fala até a próxima tela."""
    linhas = [f"# {info.get('title', '')} · telas", "",
              f"- Vídeo: {url}", f"- Canal: {info.get('channel') or info.get('uploader') or ''}",
              f"- Telas guardadas: {len(telas)}",
              "- De onde veio: quadros do vídeo onde a tela muda (ffmpeg); texto lido pelo tesseract neste computador,"
              " pode ter erro de leitura; fala da legenda do YouTube.", ""]
    for i, (t, nome, txt) in enumerate(telas):
        fim = telas[i + 1][0] if i + 1 < len(telas) else float("inf")
        dito = " ".join(f for s, f in fala if t <= s < fim)
        linhas += [f"## [{_mmss(t)}] tela {i + 1}", "", f"![[{nome}]]", ""]
        linhas += ["**Na tela:**", "", txt or "(sem texto legível)", ""]
        if dito:
            linhas += ["**Fala:**", "", dito, ""]
    return "\n".join(linhas).rstrip() + "\n"


def gerar(url: str, root: Path, info: dict | None = None) -> dict:
    """Faz as telas de um vídeo e grava em raw/. Nunca levanta erro; o vídeo é apagado em qualquer caso."""
    root = Path(root)
    if falta():
        return {"ok": False, "erro": "falta instalar: " + ", ".join(falta())}
    info = info or L._ytdlp_info(url)
    if not info:
        return {"ok": False, "erro": "o yt-dlp não leu o vídeo"}
    vid = info.get("id") or L.video_id(url) or "video"
    dur_max = int(_regras().get("telas_duracao_maxima_segundos", 7200))
    if (info.get("duration") or 0) > dur_max:
        return {"ok": False, "erro": f"vídeo maior que {dur_max // 60} min"}
    with tempfile.TemporaryDirectory() as td:  # o vídeo vive só aqui e some ao sair
        pasta = Path(td)
        video = baixar(url, pasta)
        if not video:
            return {"ok": False, "erro": "o download do vídeo falhou"}
        qs = quadros(video, pasta)
        video.unlink(missing_ok=True)
        if not qs:
            return {"ok": False, "erro": "o ffmpeg não tirou quadros"}
        ficam = escolher([(t, a, ler(a)) for t, a in qs])
        assets = root / "raw" / "assets"
        assets.mkdir(parents=True, exist_ok=True)
        telas = []
        for t, a, txt in ficam:
            nome = f"youtube-{vid}-tela-{len(telas) + 1:03d}.jpg"
            shutil.copyfile(a, assets / nome)
            telas.append((t, nome, txt))
    md = montar(info, url, telas, falas(info))
    import fetch_source as F
    code, out = F._save(root, url + "#telas", md, f"youtube-{vid}-telas", "transcripts", ".md",
                        "conector-youtube-telas", None, False)
    return {"ok": code == 0, "path": out.get("path"), "telas": len(telas), "quadros": len(qs)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("url")
    ap.add_argument("--wiki", required=True)
    a = ap.parse_args()
    print(json.dumps(gerar(a.url, Path(a.wiki).expanduser()), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
