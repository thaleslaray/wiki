#!/usr/bin/env python3
"""As telas de um vídeo do YouTube, só num Mac com Apple Intelligence: o que a tela mostra, junto da fala.

Sem os modelos da Apple (Windows, Mac antigo), o vídeo fica só com a legenda e nada é baixado.
Com eles: baixa o vídeo na maior resolução (só a imagem), tira um quadro a cada mudança de tela e onde a fala
aponta para a tela ("clica aqui", "digita"), lê o texto de cada quadro (Vision da Apple) para tirar os
repetidos, e o modelo do Apple Intelligence descreve cada tela que fica. Tudo neste Mac, de graça. Os quadros
pequenos vão para raw/assets/, a fonte "<vídeo> · telas" para raw/transcripts/, e o vídeo é apagado, sempre.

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
from conectores import nucleo as N  # noqa: E402
from conectores.youtube import leitores as L  # noqa: E402

PROGRAMAS = ("yt-dlp", "ffmpeg", "swift")
APPLE = Path(__file__).resolve().parent.parent / "apple.swift"
_PRONTO: list[str] = []


def _regras() -> dict:
    return N.carregar_manifesto("youtube").get("regras") or {}


def falta() -> list[str]:
    return [p for p in PROGRAMAS if not shutil.which(p)]


def apple() -> str:
    """"sim" quando este Mac tem os modelos da Apple prontos; senão, o motivo. Pergunta uma vez por execução."""
    if not _PRONTO:
        if sys.platform != "darwin" or not shutil.which("swift"):
            _PRONTO.append("não: só no Mac com Apple Intelligence")
        else:
            try:
                r = subprocess.run([shutil.which("swift"), str(APPLE), "pronto"], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=180)
                _PRONTO.append((r.stdout or "").strip().splitlines()[-1] if r.stdout.strip() else "não: o Swift falhou")
            except (OSError, subprocess.TimeoutExpired):
                _PRONTO.append("não: o Swift não respondeu")
    return _PRONTO[0]


def _apple(modo: str, arqs: list[Path], tempo: int) -> dict[str, str]:
    if not arqs:
        return {}
    try:
        r = subprocess.run([shutil.which("swift") or "swift", str(APPLE), modo, *map(str, arqs)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=tempo)
        saida = r.stdout or ""
        return json.loads(saida[saida.index("{"):]) if "{" in saida else {}
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {}


def baixar(url: str, pasta: Path) -> Path | None:
    """O vídeo na maior resolução, só a imagem. O YouTube às vezes recusa (403) e aceita logo depois: até 3
    tentativas. Os testes trocam esta função."""
    import time
    for tentativa in range(3):
        if tentativa:
            time.sleep(10 * tentativa)
        try:
            subprocess.run([shutil.which("yt-dlp") or "yt-dlp", "-q", "--no-warnings", "--no-playlist", "-f", "bv*/b",
                            "-o", str(pasta / "v.%(ext)s"), url], capture_output=True, timeout=1800)
        except (OSError, subprocess.TimeoutExpired):
            continue
        v = next((p for p in pasta.glob("v.*") if p.suffix != ".part"), None)
        if v:
            return v
    return None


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


# Na fala, as frases que apontam para a tela: é ali que o quadro mostra o que a fala não diz.
APONTA = re.compile(
    r"\b(clica\w*|clique\w*|digit\w*|escrev\w*|cola\w*|copi\w*|abr[ea]\w*|aqui|olha\w*|vej[ao]\w*|"
    r"aparec\w*|tela|comando|c[oó]digo|link|bot[aã]o|campo|menu|aba|pasta|arquivo|configura\w*|instal\w*|"
    r"click\w*|type|typ(ed|ing)|paste|copy|open|here|this|see|look|screen|command|code|button|field|tab|"
    r"folder|file|settings?|install\w*|select\w*|drag\w*|scroll\w*)\b", re.I)


def momentos(fala: list[tuple[float, str]], intervalo: float = 8.0, maximo: int = 40) -> list[float]:
    """Os segundos em que a fala aponta para a tela, com `intervalo` entre eles e no máximo `maximo`.
    O quadro sai 1,5 s depois do começo da frase: a tela costuma mostrar logo depois de a pessoa dizer."""
    out: list[float] = []
    for t, txt in fala:
        if APONTA.search(txt) and (not out or t - out[-1] >= intervalo):
            out.append(t)
    if len(out) > maximo:  # espalha pelo vídeo inteiro em vez de pegar só o começo
        passo = len(out) / maximo
        out = [out[int(i * passo)] for i in range(maximo)]
    return [t + 1.5 for t in out]


def quadros_em(video: Path, tempos: list[float], pasta: Path, largura: int = 960) -> list[tuple[float, Path]]:
    """Um quadro em cada segundo pedido. Os testes trocam esta função."""
    saida = pasta / "m"
    saida.mkdir(exist_ok=True)
    out = []
    for i, t in enumerate(tempos):
        arq = saida / f"{i:04d}.jpg"
        try:
            subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video),
                            "-frames:v", "1", "-vf", f"scale={largura}:-2", "-q:v", "5", str(arq)],
                           capture_output=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if arq.exists():
            out.append((t, arq))
    return out


def ler_lote(arqs: list[Path]) -> dict[str, str]:
    """O texto de cada quadro, pelo Vision da Apple. Os testes trocam esta função."""
    return _apple("ocr", arqs, 60 + 5 * len(arqs))


def descrever_lote(arqs: list[Path]) -> dict[str, str]:
    """O que cada tela mostra, pelo modelo do Apple Intelligence. Os testes trocam esta função."""
    return _apple("descrever", arqs, 120 + 30 * len(arqs))


def _lidos(qs: list[tuple[float, Path]]) -> list[tuple[float, Path, str]]:
    textos = ler_lote([a for _, a in qs])
    return [(t, a, textos.get(str(a), "")) for t, a in qs]


def escolher(lidos: list[tuple[float, Path, str]], parecido: float = 0.85,
             intervalo: float = 2.0) -> list[tuple[float, Path, str]]:
    """Tira as telas que sobram: a que vem a menos de `intervalo` segundos da anterior é transição, e fica a
    mais nova (a tela já assentada); a de texto quase igual ao de uma das 3 últimas guardadas é a mesma tela."""
    ficam: list[tuple[float, Path, str]] = []
    for t, arq, txt in lidos:
        if ficam and t - ficam[-1][0] < intervalo:
            ficam[-1] = (ficam[-1][0], arq, txt)
            continue
        if any(difflib.SequenceMatcher(None, k[2], txt).ratio() >= parecido for k in ficam[-3:]):
            continue  # a mesma tela de pouco antes (voltou depois de um quadro da fala ou de uma transição)
        ficam.append((t, arq, txt))
    return ficam


def com_texto(txt: str, minimo: int = 20) -> bool:
    """Triagem: a tela tem texto de verdade (slide, código, página), não só ruído do OCR."""
    return len(re.findall(r"[A-Za-zÀ-ÿ0-9]{3,}", txt or "")) >= minimo // 4 and len(txt or "") >= minimo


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
    """O markdown: por tela, a imagem, o que ela mostra (modelo da Apple) e a fala do trecho."""
    linhas = [f"# {info.get('title', '')} · telas", "",
              f"- Vídeo: {url}", f"- Canal: {info.get('channel') or info.get('uploader') or ''}",
              f"- Telas guardadas: {len(telas)}",
              "- De onde veio: quadros do vídeo onde a tela muda ou onde a fala aponta para a tela (ffmpeg); o que"
              " cada tela mostra foi escrito pelo modelo do Apple Intelligence neste Mac e pode errar; a fala é a"
              " legenda do YouTube. Se a tela e a fala divergem, vale a fala; na dúvida, abra a imagem.", ""]
    for i, (t, nome, desc) in enumerate(telas):
        fim = telas[i + 1][0] if i + 1 < len(telas) else float("inf")
        dito = " ".join(f for s, f in fala if t <= s < fim)
        linhas += [f"## [{_mmss(t)}] tela {i + 1}", "", f"![[{nome}]]", "",
                   "**Na tela (modelo da Apple):**", "", desc.strip() or "(sem descrição)", ""]
        if dito:
            linhas += ["**Fala:**", "", dito, ""]
    return "\n".join(linhas).rstrip() + "\n"


def gerar(url: str, root: Path, info: dict | None = None) -> dict:
    """Faz as telas de um vídeo e grava em raw/. Nunca levanta erro; o vídeo é apagado em qualquer caso.
    Sem os modelos da Apple, não baixa nada: o vídeo fica só com a legenda (`pulou`)."""
    root = Path(root)
    pronto = apple()
    if pronto != "sim":
        return {"ok": False, "pulou": True, "erro": f"só legenda ({pronto})"}
    if falta():
        return {"ok": False, "erro": "falta instalar: " + ", ".join(falta())}
    info = info or L._ytdlp_info(url)
    if not info:
        return {"ok": False, "erro": "o yt-dlp não leu o vídeo"}
    vid = info.get("id") or L.video_id(url) or "video"
    dur_max = int(_regras().get("telas_duracao_maxima_segundos", 7200))
    if (info.get("duration") or 0) > dur_max:
        return {"ok": False, "erro": f"vídeo maior que {dur_max // 60} min"}
    fala = falas(info)
    with tempfile.TemporaryDirectory() as td:  # o vídeo vive só aqui e some ao sair
        pasta = Path(td)
        video = baixar(url, pasta)
        if not video:
            return {"ok": False, "erro": "o download do vídeo falhou"}
        qs = quadros(video, pasta)
        if not qs:
            video.unlink(missing_ok=True)
            return {"ok": False, "erro": "o ffmpeg não tirou quadros"}
        lidos = _lidos(qs)
        minimo = int(_regras().get("telas_com_texto_minimo", 2))
        tutorial = sum(com_texto(x) for _, _, x in lidos) >= minimo
        extras = []
        if tutorial and fala:  # é tela: a fala diz onde olhar
            vistos = {round(t) for t, _ in qs}
            tempos = [t for t in momentos(fala, maximo=int(_regras().get("telas_momentos_maximo", 40)))
                      if round(t) not in vistos]
            extras = _lidos(quadros_em(video, tempos, pasta))
        video.unlink(missing_ok=True)
        ficam = escolher(sorted(lidos + extras, key=lambda x: x[0]))
        if not tutorial:
            ficam = []  # pessoa falando: a legenda já tem tudo
        descr = descrever_lote([a for _, a, _ in ficam])
        assets = root / "raw" / "assets"
        telas = []
        for t, a, _ in ficam:
            d = descr.get(str(a), "")
            if d.strip().lower().startswith("pessoa falando"):
                continue
            nome = f"youtube-{vid}-tela-{len(telas) + 1:03d}.jpg"
            assets.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(a, assets / nome)
            telas.append((t, nome, d))
    if not telas:
        return {"ok": True, "telas": 0, "quadros": len(qs), "pela_fala": len(extras), "path": None,
                "nota": "sem conteúdo de tela: o vídeo fica só com a legenda"}
    md = montar(info, url, telas, fala)
    caminho = gravar(root, url + "#telas", md, f"youtube-{vid}-telas")
    return {"ok": caminho is not None, "path": str(caminho) if caminho else None, "telas": len(telas), "quadros": len(qs),
            "pela_fala": len(extras)}


def gravar(root: Path, url: str, md: str, nome: str) -> Path | None:
    """Grava a fonte em raw/transcripts/ e carimba com o raw_hash.py (o mesmo carimbo de toda fonte)."""
    import datetime as dt
    pasta = Path(root) / "raw" / "transcripts"
    pasta.mkdir(parents=True, exist_ok=True)
    alvo, n = pasta / f"{nome}.md", 2
    while alvo.exists():
        alvo, n = pasta / f"{nome}-{n}.md", n + 1
    alvo.write_text(md, encoding="utf-8")
    script = Path(__file__).resolve().parent.parent.parent / "raw_hash.py"
    r = subprocess.run([sys.executable, str(script), "stamp", str(alvo), "--url", url,
                        "--date", dt.date.today().isoformat()], capture_output=True, timeout=60)
    return alvo if r.returncode == 0 else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("url")
    ap.add_argument("--wiki", required=True)
    a = ap.parse_args()
    print(json.dumps(gerar(a.url, Path(a.wiki).expanduser()), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
