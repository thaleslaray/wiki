#!/usr/bin/env python3
"""O plano dos destinos: os links que as fontes apontam, quais baixar e quais ficam de fora.

uso:
  wiki_destinos.py FONTE... [--json] [--por-fonte N] [--lote N] [--lista ARQ] [--sem-rede]
  wiki_destinos.py --carimbar RESULTADO.json [--json]

De cada fonte em raw/ que é post (rede social), lê os links da seção "Links no post" e do corpo do
post. Ignora imagens, t.co que não abriu, perfis, hashtags e links do próprio X que não são post, e o
link do próprio post. Fonte que não é post (página, repositório, PDF) não entra: os links de uma página
são navegação. Fonte que já veio de outra (`veio_de` na ficha) também não: um nível só.

Cada destino sai com a fonte de origem e um estado:
  a baixar      entra na lista para o fetch_source.py
  já estava     o mesmo source_url já está em raw/ (não custa nada)
  fora do teto  só quando se pede um teto (--por-fonte N, --lote N); sem ele, todos são lidos
Desde a 1.24.0 não há teto: a página de estudo nasce com todos os destinos lidos, uma vez só (o teto
antigo deixava links para depois e a página nascia rasa). O custo fica na trava de créditos: X, Instagram e
YouTube são lidos primeiro por caminhos grátis (fxtwitter, yt-dlp), e o ScrapeCreators só entra se eles
falharem. O plano separa os créditos previstos (rede sem caminho grátis pronto) do máximo (se o grátis
falhar) e avisa só quando os previstos passam de 100.
Um post que é uma lista (6 ou mais links do mesmo tipo) continua marcado como lista.

--lista ARQ grava os destinos "a baixar", um por linha, prontos para `fetch_source.py --lista ARQ`,
e guarda o plano em .wiki/destinos.json. Depois do download, `--carimbar RESULTADO.json` (o JSON que o
fetch_source.py imprimiu) grava o `veio_de` de cada destino baixado e faz a conta do relatório:
baixados, falhos, já estavam e fora do teto.

O t.co de captura antiga é aberto aqui (até 15 s no total, como no fetch_source.py); --sem-rede não
abre nenhum. Todos aceitam --wiki CAMINHO.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402
import fetch_source as F  # noqa: E402

POR_FONTE = 0          # 0 = sem teto
LOTE = 0
CREDITOS_AVISO = 100
REDES_PAGAS = ("x.com", "twitter.com", "instagram.com", "tiktok.com", "youtube.com", "youtu.be")
LISTA_MIN = 6          # itens do mesmo tipo: a partir daqui o post é uma lista
PLANO = ".wiki/destinos.json"
A_BAIXAR, JA_ESTAVA, FORA = "a baixar", "já estava", "fora do teto"
IMAGEM_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif", ".bmp", ".ico")
IMAGEM_HOSTS = ("pbs.twimg.com", "video.twimg.com", "camo.githubusercontent.com", "i.imgur.com",
                "img.shields.io", "user-images.githubusercontent.com")
X_HOSTS = ("x.com", "twitter.com")
SECAO_RE = re.compile(r"^## (.+?)\s*$")


# ---------------------------------------------------------------- one link
def _host(u) -> str:
    return re.sub(r"^(www|mobile|m)\.", "", u.netloc.lower())


def limpar(url: str) -> str:
    """The link as it is compared and downloaded: no trailing punctuation, no #fragment."""
    url = url.strip().rstrip(".,;:!?*_)>]'\"`")
    return urllib.parse.urldefrag(url)[0].rstrip("/") if "#" in url else url.rstrip("/")


def ignorado(url: str) -> str | None:
    """Why this link is not a destino (imagem, t.co, perfil, hashtag, X que não é post), or None."""
    u = urllib.parse.urlsplit(url)
    host, path = _host(u), u.path.rstrip("/")
    partes = [p for p in path.split("/") if p]
    if host in IMAGEM_HOSTS or path.lower().endswith(IMAGEM_EXT):
        return "imagem"
    if host == "t.co":
        return "t.co que não abriu"
    if "/hashtag/" in path + "/" or "/explore/tags/" in path + "/" or host.endswith("instagram.com") and partes[:1] == ["explore"]:
        return "hashtag"
    if host in X_HOSTS:
        if re.match(r"^/[^/]+/status/\d+", path) or re.match(r"^/i/(article|web/status)/\d+", path):
            return None
        return "perfil" if len(partes) == 1 else "X que não é post"
    if host.endswith("instagram.com"):
        return None if partes[:1] and partes[0] in ("p", "reel", "reels", "tv") else "perfil"
    if host.endswith("tiktok.com"):
        return None if "video" in partes or "photo" in partes else "perfil"
    if host in ("youtube.com",):
        return "perfil" if partes and (partes[0].startswith("@") or partes[0] in ("c", "channel", "user")) else None
    if host.endswith("linkedin.com"):
        return "perfil" if partes[:1] in (["in"], ["company"]) else None
    if host in ("threads.net", "threads.com", "bsky.app"):
        return None if "post" in partes else "perfil"
    if host == "github.com" and len(partes) == 1:
        return "perfil"
    if not partes and host in X_HOSTS + ("github.com", "instagram.com", "tiktok.com", "linkedin.com"):
        return "perfil"
    return None


def tipo(url: str) -> str:
    """The kind of item, to tell a list post (6+ of the same kind)."""
    u = urllib.parse.urlsplit(url)
    host, partes = _host(u), [p for p in u.path.split("/") if p]
    if host == "github.com":
        return "repositorio"
    if host in ("youtube.com", "youtu.be", "vimeo.com"):
        return "video"
    if host in X_HOSTS or host.endswith(("instagram.com", "tiktok.com", "threads.net", "linkedin.com")):
        return "post"
    if u.path.lower().endswith(".pdf"):
        return "pdf"
    return "pagina"


# ---------------------------------------------------------------- one source
def _fonte(root: Path, arg: str) -> Path | None:
    p = Path(arg)
    for cand in (p, root / arg):
        if cand.is_file():
            return cand.resolve()
    return None


def e_post(data: dict, body: str) -> bool:
    return (str(data.get("tipo", "")).strip() == "post" or "\n## Links no post" in "\n" + body
            or bool(re.search(r"^# Post de ", body, re.M)))


def links_do_post(body: str, rede: bool) -> list[str]:
    """Every link of the post's body and of its "Links no post", in order; the "Imagens" section is out."""
    linhas, secao = [], ""
    for line in body.splitlines():
        m = SECAO_RE.match(line)
        if m:
            secao = m.group(1).strip().lower()
            continue
        if secao != "imagens" and not line.startswith("- Link:"):
            linhas.append(re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", line))  # embedded images are out
    texto = "\n".join(linhas)
    if rede:
        texto = F.expand_tco_in_text(texto)
    links = [limpar(u) for u in F.URL_RE.findall(texto)]
    return list(dict.fromkeys(_post_do_artigo(body, u) for u in links))


ARTIGO_RE = re.compile(r"^https?://(?:www\.)?(?:x|twitter)\.com/i/article/(\d+)")
STATUS_RE = re.compile(r"^- Link: (https?://(?:www\.)?(?:x|twitter)\.com/[^/\s]+/status/\d+)")


def _post_do_artigo(body: str, url: str) -> str:
    """Artigo do X (x.com/i/article/ID) não abre sozinho; o post que o publica abre, com o artigo inteiro.
    Na captura, o post citado vem como "- Link: .../status/N" logo antes do link do artigo: troca por ele."""
    m = ARTIGO_RE.match(url)
    if not m:
        return url
    ultimo = None
    for line in body.splitlines():
        st = STATUS_RE.match(line)
        if st:
            ultimo = st.group(1)
        elif m.group(1) in line and "/i/article/" in line:
            return limpar(ultimo) if ultimo else url
    return url


def plano(root: Path, fontes: list[str], por_fonte: int = POR_FONTE, lote: int = LOTE,
          rede: bool = True) -> dict:
    root = root.resolve()
    vistos: set[str] = set()
    saida, total = [], {A_BAIXAR: 0, JA_ESTAVA: 0, FORA: 0}
    for arg in fontes:
        p = _fonte(root, arg)
        if not p:
            saida.append({"fonte": arg, "erro": "fonte não encontrada", "destinos": []})
            continue
        data, body, _ = W.parse_frontmatter(W.read(p))
        data = data or {}
        item = {"fonte": W.rel(root, p), "destinos": [], "ignorados": {}}
        saida.append(item)
        proprio = limpar(str(data.get("source_url", "")))
        if data.get("veio_de"):
            item["nota"] = f"veio de {data['veio_de']}: um nível só, os links dela não entram"
            continue
        if not e_post(data, body):
            item["nota"] = "não é post: os links de página e repositório não entram"
            continue
        validos = []
        for u in links_do_post(body, rede):
            motivo = ignorado(u)
            if motivo:
                item["ignorados"][motivo] = item["ignorados"].get(motivo, 0) + 1
            elif u != proprio and u not in validos:
                validos.append(u)
        tipos = [tipo(u) for u in validos]
        item["lista"] = any(tipos.count(t) >= LISTA_MIN for t in set(tipos))
        nesta = 0
        for u in validos:
            if u in vistos:
                continue
            vistos.add(u)
            d = {"url": u, "origem": proprio or item["fonte"]}
            velho = F.already_in(root, u)
            if velho:
                d.update(estado=JA_ESTAVA, caminho=W.rel(root, velho))
            elif por_fonte and not item["lista"] and nesta >= por_fonte:
                d.update(estado=FORA, motivo=f"{por_fonte} por fonte")
            elif lote and total[A_BAIXAR] >= lote:
                d.update(estado=FORA, motivo=f"{lote} por lote")
            else:
                d["estado"] = A_BAIXAR
                nesta += 1
            total[d["estado"]] += 1
            item["destinos"].append(d)
    previstos = reserva = 0
    for f in saida:
        for d in f["destinos"]:
            if d["estado"] != A_BAIXAR:
                continue
            host = (urllib.parse.urlparse(d["url"]).hostname or "").removeprefix("www.").removeprefix("m.")
            if host not in REDES_PAGAS:
                continue
            if _gratis_primeiro(d["url"]):
                reserva += 1      # só paga se o caminho grátis falhar
            else:
                previstos += 1
    return {"por_fonte": por_fonte, "lote": lote, "total": total, "fontes": saida,
            "creditos_estimados": [2 * previstos, 2 * (previstos + reserva)],
            "perguntar_ao_dono": 2 * previstos > CREDITOS_AVISO}


def _gratis_primeiro(url: str) -> bool:
    """O conector desta rede tem um caminho grátis pronto para o texto, tentado antes do pago."""
    try:
        from conectores import nucleo as N
        nome = N.escolher(url)
        if not nome:
            return False
        for c in N.caminhos(N.carregar_manifesto(nome), "texto"):
            if N.requisitos(c) is None:
                return str(c.get("custo", "")).strip().lower() in ("grátis", "gratis", "0")
    except Exception:  # noqa: BLE001 - sem conector, conta como pago
        return False
    return False


# ---------------------------------------------------------------- output
def texto_plano(p: dict) -> str:
    t = p["total"]
    out = [f"Destinos (um nível só): {t[A_BAIXAR]} a baixar, {t[JA_ESTAVA]} já estavam, "
           + (f"{t[FORA]} fora do teto (teto pedido: {p['por_fonte'] or 'sem'} por fonte, {p['lote'] or 'sem'} por lote)"
              if (p['por_fonte'] or p['lote']) else "sem teto")
           + f"; créditos do ScrapeCreators: até {p['creditos_estimados'][0]} previstos (redes sem caminho grátis)"
           + f", no máximo {p['creditos_estimados'][1]} se os caminhos grátis falharem"
           + (f" (mais de {CREDITOS_AVISO} previstos: pergunte ao dono antes de baixar)" if p["perguntar_ao_dono"] else "")]
    for f in p["fontes"]:
        cab = f["fonte"] + (" (lista)" if f.get("lista") else "")
        out.append("")
        out.append(f"{cab}: {f.get('erro') or f.get('nota')}" if f.get("erro") or f.get("nota") else cab)
        for d in f["destinos"]:
            fim = f" -> {d['caminho']}" if d.get("caminho") else (f" ({d['motivo']})" if d.get("motivo") else "")
            out.append(f"  {d['estado']:<12} {d['url']}{fim}")
        if not f["destinos"] and not f.get("nota") and not f.get("erro"):
            out.append("  nenhum destino")
        if f.get("ignorados"):
            out.append("  ignorados: " + ", ".join(f"{n} {m}" for m, n in sorted(f["ignorados"].items())))
    if p.get("lista"):
        out += ["", f"Lista para o fetch_source.py --lista: {p['lista']['arquivo']} ({p['lista']['links']} links)"]
    return "\n".join(out)


def gravar_lista(root: Path, p: dict, arq: str) -> list[str]:
    urls = [d["url"] for f in p["fontes"] for d in f["destinos"] if d["estado"] == A_BAIXAR]
    Path(arq).write_text("".join(u + "\n" for u in urls), encoding="utf-8")
    alvo = root / PLANO
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
    return urls


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def carimbar(root: Path, resultado: dict) -> dict:
    """Stamp veio_de on each downloaded destino and count them against the saved plan."""
    p = json.loads((root / PLANO).read_text(encoding="utf-8"))
    planejados = [d for f in p["fontes"] for d in f["destinos"] if d["estado"] == A_BAIXAR]
    res = resultado.get("resultados") or [resultado]
    por_ordem = len(res) == len(planejados)
    por_url = {limpar(r.get("url") or ""): r for r in res}
    conta = {"baixados": 0, "ja_estavam": p["total"][JA_ESTAVA], "falhos": [], "fora_do_teto": p["total"][FORA],
             "sem_resultado": [], "sem_carimbo": []}
    for i, d in enumerate(planejados):
        r = res[i] if por_ordem else por_url.get(d["url"])
        if not r:
            conta["sem_resultado"].append(d["url"])
        elif not r.get("ok"):
            conta["falhos"].append({"url": d["url"], "erro": r.get("error") or "falhou"})
        elif r.get("ja_existia"):
            conta["ja_estavam"] += 1
        else:
            conta["baixados"] += 1
            path = Path(r.get("path") or "")
            if path.suffix in (".md", ".txt") and path.is_file() and not r.get("veio_de"):
                s = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve().parent / "raw_hash.py"),
                                    "stamp", str(path), "--veio-de", d["origem"]],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8")
                if s.returncode == 3:  # a page already cites its lines: the origin is not worth moving them
                    conta["sem_carimbo"].append(s.stderr.strip())
                elif s.returncode:
                    raise SystemExit(f"o carimbo de {path} falhou: {s.stderr.strip()}")
    return conta


def texto_conta(c: dict) -> str:
    out = [f"Destinos: {_plural(c['baixados'], 'baixado', 'baixados')}, "
           f"{_plural(c['ja_estavam'], 'já estava', 'já estavam')}, "
           f"{_plural(len(c['falhos']), 'falhou', 'falharam')}, {c['fora_do_teto']} fora do teto"]
    out += [f"  falhou: {f['url']}: {f['erro']}" for f in c["falhos"]]
    out += [f"  sem resultado no JSON: {u}" for u in c["sem_resultado"]]
    out += [f"  origem não gravada: {m}" for m in c["sem_carimbo"]]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("fontes", nargs="*")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--por-fonte", type=int, default=POR_FONTE)
    ap.add_argument("--lote", type=int, default=LOTE)
    ap.add_argument("--lista")
    ap.add_argument("--carimbar")
    ap.add_argument("--sem-rede", action="store_true", help="não abre os t.co de captura antiga")
    ap.add_argument("--wiki")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki).resolve()
    if a.carimbar:
        if not (root / PLANO).exists():
            print(f"não há plano em {PLANO}: rode antes com as fontes e --lista", file=sys.stderr)
            return 2
        c = carimbar(root, json.loads(Path(a.carimbar).read_text(encoding="utf-8")))
        print(json.dumps(c, ensure_ascii=False, indent=2) if a.json else texto_conta(c))
        return 0
    if not a.fontes:
        print("diga as fontes do pedido (caminhos em raw/)", file=sys.stderr)
        return 2
    p = plano(root, a.fontes, a.por_fonte, a.lote, rede=not a.sem_rede)
    if a.lista:
        urls = gravar_lista(root, p, a.lista)
        p["lista"] = {"arquivo": a.lista, "links": len(urls)}
    print(json.dumps(p, ensure_ascii=False, indent=2) if a.json else texto_plano(p))
    return 2 if any(f.get("erro") for f in p["fontes"]) else 0


if __name__ == "__main__":
    sys.exit(main())
