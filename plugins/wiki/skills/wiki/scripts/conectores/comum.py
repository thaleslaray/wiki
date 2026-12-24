#!/usr/bin/env python3
"""O que mais de um conector usa e não é do núcleo: transcrever vídeo neste computador e saber se uma fonte
capturada já virou página. Começou no conector do X; o do Instagram usa igual.

  fala_por_whisper(url_post, indice=1, arquivo=None)  baixa o vídeo (endereço direto ou yt-dlp) e transcreve
  vtt_para_texto(vtt)                                  legenda .vtt em linhas "[m:ss] texto"
  modelo_whisper_cpp()                                 o modelo do whisper.cpp deste computador, se houver
  tem_pagina(root, caminho)                            a fonte já foi estudada (há página de estudo, ou alguma cita)
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from conectores import nucleo as N  # noqa: E402


# ---------------------------------------------------------------- vídeo
def vtt_para_texto(vtt: str) -> str:
    """Uma linha por fala, com o tempo: '[0:05] My big brother, Joe'."""
    linhas, tempo = [], None
    for linha in vtt.splitlines():
        m = re.match(r"(\d+):(\d+):(\d+)[.,]\d+\s+-->", linha) or re.match(r"(\d+):(\d+)[.,]\d+\s+-->", linha)
        if m:
            g = [int(x) for x in m.groups()]
            s = g[0] * 3600 + g[1] * 60 + g[2] if len(g) == 3 else g[0] * 60 + g[1]
            tempo = f"{s // 60}:{s % 60:02d}"
            continue
        texto = re.sub(r"<[^>]+>", "", linha).strip()
        if texto and tempo is not None and texto != "WEBVTT":
            linhas.append(f"[{tempo}] {texto}")
            tempo = None
        elif texto and linhas and tempo is None and not texto.startswith(("WEBVTT", "NOTE")):
            linhas[-1] += " " + texto
    return "\n".join(linhas)



_UMA_TRANSCRICAO = threading.Lock()


def modelo_whisper_cpp() -> str | None:
    """O modelo do whisper.cpp neste computador: o de `x.whisper_cpp_modelo` (a opção nasceu no X), ou o melhor de ~/.cache/whisper-cpp."""
    dito = N.config("x").get("whisper_cpp_modelo")
    if dito:
        return dito if Path(dito).expanduser().exists() else None
    achados = [m for m in (Path.home() / ".cache" / "whisper-cpp").glob("ggml-*.bin") if "silero" not in m.name]
    for preferido in ("large-v3-turbo", "medium", "small", "base"):
        for m in sorted(achados):
            if preferido in m.name:
                return str(m)
    return str(sorted(achados)[0]) if achados else None


def _transcrever(arq: Path, td: Path) -> Path | None:
    """Transcreve o arquivo e devolve o .vtt (None: o vídeo não tem som). Com o whisper.cpp (`whisper-cli`) e um
    modelo dele, usa esse: no Mac roda na placa de vídeo. Medido em 19/12/2026 num M4 Pro: vídeo de 14 s em 8 s e
    de 8 min em 27 s, contra 50 s para o de 14 s no `whisper` comum, que só usa o processador."""
    modelo = modelo_whisper_cpp() if shutil.which("whisper-cli") and shutil.which("ffmpeg") else None
    if modelo:
        try:
            wav = td / "a.wav"
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(arq), "-ar", "16000", "-ac", "1", str(wav)],
                               timeout=300, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode != 0 or not wav.exists():
                if "does not contain any stream" in (r.stderr or ""):
                    return None  # vídeo sem trilha de som
                raise RuntimeError("ffmpeg")
            subprocess.run(["whisper-cli", "-m", str(Path(modelo).expanduser()), "-l", "auto", "-ovtt", "-np",
                            "-of", str(td / "fala"), str(wav)], check=True, timeout=1800, capture_output=True)
            return next(td.glob("fala*.vtt"), None)
        except Exception:
            pass  # cai no whisper comum
    subprocess.run(["whisper", str(arq), "--model", "small", "--output_format", "vtt",
                    "--output_dir", str(td), "--fp16", "False"], check=True, timeout=1800, capture_output=True)
    return next(td.glob("*.vtt"), None)


def fala_por_whisper(url_post: str, indice: int = 1, arquivo: str | None = None) -> str | None:
    """Baixa o vídeo e transcreve com o whisper neste computador. Primeiro pelo endereço direto do arquivo
    (`arquivo`, que a leitura do post já traz); se não der, pelo yt-dlp, que o X às vezes recusa com 403.
    None: não conseguiu rodar. Texto (mesmo vazio): ouviu o vídeo inteiro; vazio ou curto é vídeo sem fala."""
    with tempfile.TemporaryDirectory() as td:
        try:
            arq = None
            if arquivo and ".m3u8" not in arquivo:
                try:
                    dados = N.abrir(arquivo, {"User-Agent": "Mozilla/5.0"}, timeout=300)
                    if len(dados) > 10_000:
                        arq = Path(td) / "v.mp4"
                        arq.write_bytes(dados)
                except Exception:
                    arq = None
            if arq is None:
                subprocess.run(["yt-dlp", "-q", "--no-warnings", "--playlist-items", str(indice),
                                "-f", "best[ext=mp4]/best", "-o", f"{td}/v.%(ext)s", url_post],
                               check=True, timeout=300, capture_output=True)
                arq = next(Path(td).glob("v.*"))
            with _UMA_TRANSCRICAO:  # uma por vez: várias juntas disputam o processador e todas demoram mais
                vtt = _transcrever(arq, Path(td))
            return vtt_para_texto(vtt.read_text(encoding="utf-8", errors="replace")) if vtt else ""
        except Exception:
            return None



# ---------------------------------------------------------------- rodada da noite
def tem_pagina(root: Path, caminho: str) -> bool:
    """A fonte capturada já foi estudada: existe a página de estudo dela, ou alguma página a cita.
    Página arquivada conta: o dono já viu e tirou, e não volta para a fila."""
    p = Path(caminho)
    if (Path(root) / "sources" / f"{p.stem}.md").exists():
        return True
    try:
        rel = p.resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return False
    for pasta in ("sources", "concepts", "entities", "comparisons", "queries", "_archive/sources"):
        for pagina in (Path(root) / pasta).glob("*.md"):
            try:
                if rel in pagina.read_text(encoding="utf-8", errors="replace"):
                    return True
            except OSError:
                pass
    return False


def _vision(arq: Path) -> str | None:
    """O texto da imagem pelo Vision da Apple (conectores/apple.swift); None fora do Mac ou se falhar.
    No benchmark de 20/12/2026 acertou 83% dos trechos contra 19% do tesseract."""
    swift = shutil.which("swift")
    if sys.platform != "darwin" or not swift:
        return None
    try:
        r = subprocess.run([swift, str(Path(__file__).with_name("apple.swift")), "ocr", str(arq)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=180)
        import json
        saida = r.stdout or ""
        d = json.loads(saida[saida.index("{"):]) if "{" in saida else None
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    return " ".join(str(d.get(str(arq), "")).split()) if isinstance(d, dict) and str(arq) in d else None


def ler_texto_da_imagem(dados: bytes, idiomas: str = "por+eng") -> str | None:
    """O texto escrito na imagem, neste computador: no Mac pelo Vision da Apple; no Windows (ou se o Vision falhar)
    pelo tesseract. None sem nenhum dos dois."""
    with tempfile.TemporaryDirectory() as td:
        arq = Path(td) / "i.jpg"
        arq.write_bytes(dados)
        texto = _vision(arq)
        if texto is not None:
            return texto
        prog = shutil.which("tesseract")
        if not prog:
            return None
        try:
            r = subprocess.run([prog, str(arq), "-", "-l", idiomas], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=120)
        except (OSError, subprocess.TimeoutExpired):
            return None
    return " ".join((r.stdout or "").split()) if r.returncode == 0 else None


def ocr_de_pdf(dados: bytes, max_paginas: int = 40, idiomas: str = "por+eng") -> str | None:
    """O texto de um PDF escaneado (sem camada de texto), lendo cada página como imagem neste computador:
    pdftoppm (vem com o pdftotext) e Vision da Apple no Mac, tesseract no Windows. None se faltar programa."""
    if not shutil.which("pdftoppm"):
        return None
    with tempfile.TemporaryDirectory() as td:
        pf = Path(td) / "a.pdf"
        pf.write_bytes(dados)
        try:
            subprocess.run(["pdftoppm", "-r", "150", "-l", str(max_paginas), "-jpeg", str(pf), str(Path(td) / "p")],
                           capture_output=True, timeout=600)
        except (OSError, subprocess.TimeoutExpired):
            return None
        paginas = sorted(Path(td).glob("p-*.jpg"))
        textos = [ler_texto_da_imagem(a.read_bytes(), idiomas) for a in paginas]
    if not paginas or all(t is None for t in textos):
        return None
    return "\n\n".join(f"## Página {i + 1}\n\n{t or '(sem texto)'}" for i, t in enumerate(textos))
