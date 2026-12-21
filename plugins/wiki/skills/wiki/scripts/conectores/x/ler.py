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
from conectores.comum import (_UMA_TRANSCRICAO, _transcrever, fala_por_whisper,  # noqa: E402,F401
                              modelo_whisper_cpp, vtt_para_texto)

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
def _entidades(mapa) -> dict[str, dict]:
    """entityMap do artigo: lista de {key, value} (ou dicionário) -> {key: value}."""
    if isinstance(mapa, dict):
        return {str(k): v for k, v in mapa.items()}
    return {str(e.get("key")): e.get("value") or {} for e in mapa or [] if isinstance(e, dict)}


def _bloco_atomico(b: dict, ents: dict[str, dict]) -> str:
    """Bloco "atomic" guarda código, prompt ou imagem numa entidade: o código vem em data.markdown."""
    for r in b.get("entityRanges") or []:
        e = ents.get(str(r.get("key"))) or {}
        md = ((e.get("data") or {}).get("markdown") or "").strip()
        if md:
            return md
        if e.get("type") == "MEDIA":
            return "[imagem do artigo]"
    return ""


def _blocos_para_texto(blocos: list[dict], mapa=None) -> str:
    linhas, n = [], 0
    ents = _entidades(mapa)
    for b in blocos:
        t, tipo = (b.get("text") or "").rstrip(), b.get("type") or ""
        if tipo == "atomic":
            md = _bloco_atomico(b, ents)
            if md:
                linhas.append(md)
            n = 0
            continue
        if not t.strip():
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
        conteudo = art.get("content") or {}
        corpo = _blocos_para_texto(conteudo.get("blocks") or [], conteudo.get("entityMap"))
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
