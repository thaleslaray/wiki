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


def ler(arq: Path) -> str:
    return C.ler_texto_da_imagem(arq.read_bytes(), "por+eng") or ""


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


def grades(arqs: list[Path], pasta: Path, lado: int = 3) -> list[Path]:
    """Folhas de lado×lado telas, na ordem, para o Claude ler poucas imagens. Os testes trocam esta função."""
    seq = pasta / "seq"
    seq.mkdir(exist_ok=True)
    for i, a in enumerate(arqs):
        shutil.copyfile(a, seq / f"{i:04d}.jpg")
    try:
        subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-i", str(seq / "%04d.jpg"),
                        "-vf", f"scale=640:-2,tile={lado}x{lado}:padding=6:color=white", "-q:v", "4",
                        str(pasta / "grade-%02d.jpg")], capture_output=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return sorted(pasta.glob("grade-*.jpg"))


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


def montar(info: dict, url: str, telas: list[tuple[float, str, str]], fala: list[tuple[float, str]],
           folhas: list[str], lado: int = 3) -> str:
    """O markdown: as grades para o Claude ler e, por tela, onde ela está na grade, a fala do trecho e a
    triagem do OCR (nunca fonte de verdade)."""
    n_texto = sum(com_texto(t) for _, _, t in telas)
    tem = bool(folhas)
    linhas = [f"# {info.get('title', '')} · telas", "",
              f"- Vídeo: {url}", f"- Canal: {info.get('channel') or info.get('uploader') or ''}",
              f"- Telas guardadas: {len(telas)} ({n_texto} com texto)",
              f"- Conteúdo de tela: {'sim' if tem else 'não (pessoa falando, sem slide nem código: não precisa ler)'}",
              "- De onde veio: quadros do vídeo onde a tela muda (ffmpeg); fala da legenda do YouTube. O texto"
              " do OCR (tesseract) é só triagem e erra: o que a tela mostra se lê nas grades.", ""]
    if tem:
        linhas += ["## Grades", "", f"Cada grade tem até {lado * lado} telas, da esquerda para a direita e de cima"
                   " para baixo, na ordem da lista abaixo.", ""]
        for g, nome in enumerate(folhas):
            linhas += [f"### Grade {g + 1}", "", f"![[{nome}]]", ""]
    for i, (t, nome, txt) in enumerate(telas):
        fim = telas[i + 1][0] if i + 1 < len(telas) else float("inf")
        dito = " ".join(f for s, f in fala if t <= s < fim)
        onde = f" · grade {i // (lado * lado) + 1}, posição {i % (lado * lado) + 1}" if tem else ""
        linhas += [f"## [{_mmss(t)}] tela {i + 1}{onde}", "", f"![[{nome}]]", ""]
        if dito:
            linhas += ["**Fala:**", "", dito, ""]
        linhas += [f"**OCR (triagem):** {txt or '(sem texto)'}", ""]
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
        if not qs:
            video.unlink(missing_ok=True)
            return {"ok": False, "erro": "o ffmpeg não tirou quadros"}
        lidos = [(t, a, ler(a)) for t, a in qs]
        minimo = int(_regras().get("telas_com_texto_minimo", 2))
        tutorial = sum(com_texto(x) for _, _, x in lidos) >= minimo
        fala = falas(info)
        extras = []
        if tutorial and fala:  # é tela: a fala diz onde olhar
            vistos = {round(t) for t, _ in qs}
            tempos = [t for t in momentos(fala, maximo=int(_regras().get("telas_momentos_maximo", 40)))
                      if round(t) not in vistos]
            extras = [(t, a, ler(a)) for t, a in quadros_em(video, tempos, pasta)]
        video.unlink(missing_ok=True)
        ficam = escolher(sorted(lidos + extras, key=lambda x: x[0]))
        assets = root / "raw" / "assets"
        assets.mkdir(parents=True, exist_ok=True)
        telas = []
        for t, a, txt in ficam:
            nome = f"youtube-{vid}-tela-{len(telas) + 1:03d}.jpg"
            shutil.copyfile(a, assets / nome)
            telas.append((t, nome, txt))
        folhas = []
        if tutorial:
            for g, arq in enumerate(grades([a for _, a, _ in ficam], pasta)):
                nome = f"youtube-{vid}-grade-{g + 1:02d}.jpg"
                shutil.copyfile(arq, assets / nome)
                folhas.append(nome)
    md = montar(info, url, telas, fala, folhas)
    import fetch_source as F
    code, out = F._save(root, url + "#telas", md, f"youtube-{vid}-telas", "transcripts", ".md",
                        "conector-youtube-telas", None, False)
    return {"ok": code == 0, "path": out.get("path"), "telas": len(telas), "quadros": len(qs), "pela_fala": len(extras),
            "grades": len(folhas)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("url")
    ap.add_argument("--wiki", required=True)
    a = ap.parse_args()
    print(json.dumps(gerar(a.url, Path(a.wiki).expanduser()), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
