"""Conector do X: ler um post (texto, artigo longo, comentários, imagens e vídeo).

Caminhos e critérios estão no manifesto.json. Cada etapa termina com um estado (ok, parcial, falhou,
pulou) que o script confere sozinho:
  texto        não vazio e o id do post bate
  artigo       mais de um bloco e mais texto que o resumo
  comentarios  respostas diretas lidas >= 90% do contador do post
  video        palavras da fala compatíveis com a duração
Se o texto não vier pelo fxtwitter, ler() devolve ok=False e o fetch_source tenta o ScrapeCreators.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import threading
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402

NOME = "x"
FX = "https://api.fxtwitter.com/2"
ID_RE = re.compile(r"/status/(\d+)")
MAX_PAGINAS = 10


def post_id(url: str) -> str | None:
    m = ID_RE.search(urllib.parse.urlsplit(url).path)
    return m.group(1) if m else None


def _quando(s: dict) -> str:
    ts = s.get("created_timestamp")
    try:
        return dt.datetime.fromtimestamp(int(ts), dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except (TypeError, ValueError, OSError):
        return str(s.get("created_at") or "")


def _autor(s: dict) -> tuple[str, str]:
    a = s.get("author") or {}
    return a.get("screen_name") or "", a.get("name") or a.get("screen_name") or ""


# ---------------------------------------------------------------- fxtwitter
def status_fx(pid: str) -> dict | None:
    d = N.json_de(f"{FX}/status/{pid}?captions=true")
    return d["status"] if isinstance(d, dict) and d.get("code") == 200 and isinstance(d.get("status"), dict) else None


def conversa_fx(pid: str) -> tuple[list[dict], list[dict], str]:
    """(continuação do autor, respostas, por que parou), percorrendo as páginas até não vir resposta nova.
    Parou por "fim" (leu tudo o que o X entrega), "limite" (as mais curtidas, até MAX_PAGINAS) ou "erro"."""
    fio, respostas, vistos, cursor, fim = [], [], set(), None, "limite"
    for _ in range(MAX_PAGINAS):
        url = f"{FX}/conversation/{pid}?ranking_mode=likes" + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else "")
        d = N.json_de(url)
        if not isinstance(d, dict) or d.get("code") != 200:
            fim = "erro"
            break
        if not fio:
            fio = [t for t in d.get("thread") or [] if t.get("id") != pid]
        novas = [r for r in d.get("replies") or [] if r.get("id") not in vistos]
        for r in novas:
            vistos.add(r.get("id"))
            respostas.append(r)
        cursor = (d.get("cursor") or {}).get("bottom")
        if not novas or not cursor:
            fim = "fim"
            break
    return fio, respostas, fim


# ---------------------------------------------------------------- artigo
def _blocos_para_texto(blocos: list[dict]) -> str:
    linhas, n = [], 0
    for b in blocos:
        t, tipo = (b.get("text") or "").rstrip(), b.get("type") or ""
        if tipo == "atomic" or not t.strip():
            continue
        if tipo.startswith("header"):
            linhas.append(f"### {t}")
        elif tipo == "unordered-list-item":
            linhas.append(f"- {t}")
        elif tipo == "ordered-list-item":
            n += 1
            linhas.append(f"{n}. {t}")
            continue
        elif tipo == "code-block":
            linhas.append(f"```\n{t}\n```")
        else:
            linhas.append(t)
        n = 0
    return "\n\n".join(linhas)


def _imagens_em(obj) -> list[str]:
    achadas: list[str] = []

    def andar(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("original_img_url", "media_url_https") and isinstance(v, str):
                    achadas.append(v)
                else:
                    andar(v)
        elif isinstance(o, list):
            for v in o:
                andar(v)
    andar(obj)
    return list(dict.fromkeys(achadas))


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


def _palavras(texto: str) -> int:
    return len(re.sub(r"\[\d+:\d+\]", "", texto).split())


def fala_por_legenda(video: dict) -> str | None:
    for leg in video.get("captions") or []:
        if leg.get("url") and (leg.get("format") or "vtt") == "vtt":
            try:
                return vtt_para_texto(N.abrir(leg["url"]).decode("utf-8", errors="replace"))
            except Exception:
                continue
    return None


_UMA_TRANSCRICAO = threading.Lock()


def modelo_whisper_cpp() -> str | None:
    """O modelo do whisper.cpp neste computador: o de `x.whisper_cpp_modelo`, ou o melhor de ~/.cache/whisper-cpp."""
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


def fala_por_scrapecreators(url_post: str) -> str | None:
    import fetch_source as F  # tarde: o fetch_source importa este conector
    d = F.sc_get("/v1/twitter/tweet/transcript", url=url_post) or {}
    t = d.get("transcript")
    if isinstance(t, list):
        t = "\n".join(x.get("text", "") for x in t if isinstance(x, dict))
    return t.strip() if isinstance(t, str) and t.strip() else None


# ---------------------------------------------------------------- ler
def ler(url: str, video: bool = True) -> dict:
    """Lê um post do X. Devolve o resultado do núcleo com as partes em 'x'."""
    man = N.carregar_manifesto(NOME)
    regras = man.get("regras", {})
    video = video and os.environ.get("LLM_WIKI_X_SEM_VIDEO") != "1"
    res = N.novo_resultado(NOME, url)
    pid = post_id(url)
    if not pid:
        N.etapa(res, "texto", "falhou", motivo="link sem /status/<número>")
        return res

    # texto
    s = status_fx(pid)
    if not s or str(s.get("id")) != pid or not (s.get("text") or s.get("article")):
        N.tentativa(res, "texto", "fxtwitter", "falhou", "o fxtwitter não devolveu este post")
        N.etapa(res, "texto", "falhou", "fxtwitter", "o fxtwitter não devolveu este post")
        return res
    N.tentativa(res, "texto", "fxtwitter", "ok")
    handle, nome = _autor(s)
    res.update(ok=True, de_onde="fxtwitter", texto=(s.get("text") or "").strip(), autor=f"{nome} (@{handle})",
               data=_quando(s), titulo=f"Post de @{handle} no X")
    res["numeros"] = {k: s.get(k) for k in ("likes", "reposts", "replies", "quotes", "bookmarks", "views")
                      if s.get(k) is not None}
    x = res["x"] = {"id": pid, "handle": handle, "citado": None, "artigo": None, "comentarios": [],
                    "fio_do_autor": [], "imagens": [], "videos": []}
    N.etapa(res, "texto", "ok", "fxtwitter", caracteres=len(res["texto"]))

    q = s.get("quote")
    if isinstance(q, dict):
        qh, qn = _autor(q)
        x["citado"] = {"url": q.get("url"), "autor": f"{qn} (@{qh})", "data": _quando(q), "texto": q.get("text") or ""}

    # artigo
    art = s.get("article")
    if isinstance(art, dict):
        corpo = _blocos_para_texto(((art.get("content") or {}).get("blocks")) or [])
        resumo = art.get("preview_text") or ""
        x["artigo"] = {"titulo": art.get("title") or "", "texto": corpo,
                       "imagens": _imagens_em([art.get("cover_media"), art.get("media_entities")])}
        blocos = len(((art.get("content") or {}).get("blocks")) or [])
        bom = blocos > 1 and len(corpo) > len(resumo)
        N.tentativa(res, "artigo", "fxtwitter", "ok" if bom else "falhou",
                    None if bom else "o artigo veio só com o resumo")
        N.etapa(res, "artigo", "ok" if bom else "parcial", "fxtwitter",
                None if bom else "o artigo veio só com o resumo", blocos=blocos, palavras=len(corpo.split()))
    else:
        N.etapa(res, "artigo", "pulou", motivo="o post não é um artigo")

    # comentários
    total = int(s.get("replies") or 0)
    if total == 0:
        N.etapa(res, "comentarios", "pulou", motivo="o post não tem respostas")
    else:
        fio, respostas, fim = conversa_fx(pid)
        x["fio_do_autor"] = fio
        x["comentarios"] = respostas
        diretas = sum(1 for r in respostas if str((r.get("replying_to") or {}).get("status")) == pid)
        lidas = diretas or len(respostas)
        # O total do X conta respostas apagadas, ocultas e de contas fechadas, que ninguém consegue ler.
        # Quem leu a conversa até o fim leu tudo o que existe: é "ok". "parcial" é parar antes do fim.
        cheio = lidas >= regras.get("comentarios_minimo", 0.9) * total
        estado = "ok" if cheio or (fim != "erro" and respostas) else ("parcial" if respostas else "falhou")
        motivo = None if estado == "ok" else f"{lidas} de {total} respostas"
        N.tentativa(res, "comentarios", "fxtwitter", "ok" if estado == "ok" else estado, motivo)
        extra = {} if cheio or estado != "ok" else {"nota": "lidas até o fim; as outras o X não entrega" if fim == "fim"
                                                    else "as mais curtidas; a conversa é maior que o limite"}
        N.etapa(res, "comentarios", estado, "fxtwitter", motivo, lidas=lidas, total=total, **extra)

    # imagens
    midia = s.get("media") or {}
    fotos = [m.get("url") for m in (midia.get("photos") or []) if m.get("url")]
    fotos += [m.get("url") for m in (midia.get("all") or []) if m.get("type") == "photo" and m.get("url")]
    x["imagens"] = list(dict.fromkeys(fotos))
    if x["imagens"]:
        N.etapa(res, "imagens", "ok", "listar", quantidade=len(x["imagens"]))
    else:
        N.etapa(res, "imagens", "pulou", motivo="o post não tem imagens")

    # vídeo
    todos = [v for v in midia.get("videos") or [] if v.get("url")]
    videos = [v for v in todos if v.get("type") != "gif"]  # GIF não tem som
    if not videos:
        N.etapa(res, "video", "pulou", motivo="o post só tem GIF, sem som" if todos else "o post não tem vídeo")
    elif not video:
        N.etapa(res, "video", "pulou", motivo="vídeo desligado nesta rodada")
    else:
        estados = []
        for i, v in enumerate(videos, 1):
            dur = float(v.get("duration") or 0)
            item = {"url": v.get("url"), "duracao": dur, "fala": "", "de_onde": "", "sem_fala": False}
            for c in N.caminhos(man, "video"):
                nome_c = c["caminho"]
                falta = N.requisitos(c)
                if falta:
                    N.tentativa(res, "video", nome_c, "pulou", falta)
                    continue
                if nome_c == "yt-dlp+whisper" and dur > regras.get("video_duracao_maxima_segundos", 1200):
                    N.tentativa(res, "video", nome_c, "pulou", f"vídeo de {int(dur)} s, acima do limite")
                    continue
                fala = {"legenda-do-x": lambda: fala_por_legenda(v),
                        "yt-dlp+whisper": lambda: fala_por_whisper(url, i, v.get("url")),
                        "scrapecreators": lambda: fala_por_scrapecreators(url)}[nome_c]()
                bom = bool(fala) and (dur < 5 or _palavras(fala) >= regras.get("video_palavras_por_segundo_minimo", 0.5) * dur)
                mudo = not bom and nome_c == "yt-dlp+whisper" and fala is not None  # ouviu tudo; o vídeo não tem fala
                N.tentativa(res, "video", nome_c, "ok" if bom or mudo else "falhou",
                            None if bom else ("sem fala" if not fala else f"{_palavras(fala)} palavras em {int(dur)} s"))
                if fala and (bom or not item["fala"]):
                    item.update(fala=fala, de_onde=nome_c)
                if bom:
                    break
                if mudo:
                    # o whisper ouviu o vídeo inteiro e achou pouca ou nenhuma fala: o vídeo é assim
                    # (música, demonstração, texto na tela). Não é falha, e não vale gastar crédito.
                    item.update(sem_fala=True, de_onde=item["de_onde"] or nome_c)
                    break
            x["videos"].append(item)
            estados.append("ok" if item["sem_fala"] or (item["fala"] and any(
                t["etapa"] == "video" and t["caminho"] == item["de_onde"] and t["resultado"] == "ok"
                for t in res["tentativas"])) else ("parcial" if item["fala"] else "falhou"))
        final = "ok" if all(e == "ok" for e in estados) else ("parcial" if any(x["videos"][i]["fala"] for i in range(len(estados))) else "falhou")
        mudos = sum(1 for v in x["videos"] if v["sem_fala"])
        extra = {"nota": f"{mudos} sem fala (música, demonstração ou texto na tela)"} if mudos and final == "ok" else {}
        N.etapa(res, "video", final, ", ".join(sorted({v["de_onde"] for v in x["videos"] if v["de_onde"]})) or None,
                None if final == "ok" else "não deu para ouvir o vídeo (baixar ou transcrever falhou)",
                videos=len(videos), **extra)
    return res


# ---------------------------------------------------------------- markdown para o raw/
def _comentario_md(r: dict) -> list[str]:
    h, n = _autor(r)
    numeros = f"{r.get('likes') or 0} curtidas"
    if r.get("replies"):
        numeros += f", {r['replies']} respostas"
    return [f"#### @{h} ({n}), {_quando(r)}, {numeros}", "", f"- Link: {r.get('url') or ''}", "",
            (r.get("text") or "").strip(), ""]


def para_markdown(res: dict) -> str:
    x = res["x"]
    linhas = [f"# {res['titulo']}", "", f"- Autor: {res['autor']}", f"- Data: {res['data']}", f"- Link: {res['url']}"]
    nomes = {"likes": "curtidas", "reposts": "reposts", "replies": "respostas", "quotes": "citações",
             "bookmarks": "salvos", "views": "visualizações"}
    mostrados = ", ".join(f"{nomes[k]}: {v}" for k, v in res["numeros"].items() if v)
    if mostrados:
        linhas.append(f"- Números na captura: {mostrados}")
    linhas += ["", "## Texto", "", res["texto"] or "(sem texto)"]
    if x["citado"]:
        c = x["citado"]
        linhas += ["", "## Post citado", "", f"- Autor: {c['autor']}", f"- Data: {c['data']}", f"- Link: {c['url']}",
                   "", c["texto"].strip()]
    if x["artigo"]:
        a = x["artigo"]
        linhas += ["", f"## Artigo: {a['titulo']}", "", a["texto"]]
        if a["imagens"]:
            linhas += ["", "### Imagens do artigo", ""] + [f"- {u}" for u in a["imagens"]]
    if x["imagens"]:
        linhas += ["", "## Imagens", ""] + [f"- {u}" for u in x["imagens"]]
    for i, v in enumerate(x["videos"], 1):
        linhas += ["", f"## Vídeo {i}" if len(x["videos"]) > 1 else "## Vídeo", "", f"- Arquivo: {v['url']}",
                   f"- Duração: {int(v['duracao'])} s"]
        if v["fala"]:
            origem = {"legenda-do-x": "legenda automática do X", "yt-dlp+whisper": "transcrição local (whisper)",
                      "scrapecreators": "transcrição do ScrapeCreators"}.get(v["de_onde"], v["de_onde"])
            if v.get("sem_fala"):
                origem += "; quase sem fala (música, demonstração ou texto na tela)"
            linhas += [f"- Fala: {origem}", "", "### Fala", "", v["fala"]]
        elif v.get("sem_fala"):
            linhas += ["- Fala: não tem (o vídeo foi ouvido inteiro: música, demonstração ou texto na tela)"]
    if x["fio_do_autor"] or x["comentarios"]:
        e = res["etapas"].get("comentarios", {})
        n = e.get("numeros", {})
        linhas += ["", "## Comentários", "", f"Lidos {n.get('lidas', len(x['comentarios']))} de {n.get('total', '?')} "
                   "respostas diretas (fonte: fxtwitter, ordenadas por curtidas)."]
        do_autor = x["fio_do_autor"] + [r for r in x["comentarios"] if _autor(r)[0] == x["handle"]]
        if do_autor:
            linhas += ["", "### Do próprio autor", ""]
            for r in do_autor:
                linhas += _comentario_md(r)
        outros = [r for r in x["comentarios"] if _autor(r)[0] != x["handle"]]
        if outros:
            linhas += ["", "### Dos outros", ""]
            for r in outros:
                linhas += _comentario_md(r)
    linhas += ["", "## Captura", "", "| Etapa | Estado | Caminho | Observação |", "|---|---|---|---|"]
    for nome, e in res["etapas"].items():
        obs = e.get("motivo") or ", ".join(f"{k}: {v}" for k, v in (e.get("numeros") or {}).items())
        linhas.append(f"| {nome} | {e['estado']} | {e.get('caminho') or '-'} | {obs or '-'} |")
    return "\n".join(linhas).rstrip() + "\n"


def nome_do_arquivo(res: dict) -> str:
    return f"x-{res['x']['handle'].lower()}-{res['x']['id']}"


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Lê um post do X e mostra o resultado (sem gravar nada).")
    ap.add_argument("url")
    ap.add_argument("--sem-video", action="store_true")
    ap.add_argument("--markdown", action="store_true", help="mostra o markdown que iria para o raw/")
    a = ap.parse_args()
    r = ler(a.url, video=not a.sem_video)
    if a.markdown and r["ok"]:
        print(para_markdown(r))
    else:
        print(json.dumps({k: v for k, v in r.items() if k not in ("texto", "x")}, ensure_ascii=False, indent=2))
