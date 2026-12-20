#!/usr/bin/env python3
"""Os vídeos que o dono curte no YouTube, pela API oficial (YouTube Data API v3), só leitura.

A lista "Vídeos curtidos" tem o id `LL` para todo dono (`playlistItems.list?playlistId=LL`), vem do curtido mais
recente para o mais antigo e diz quando cada vídeo foi curtido (`snippet.publishedAt`). Cada página de 50 gasta
1 unidade dos 10.000 diários da cota grátis. O "Assistir mais tarde" a API não lê desde 2016 (volta vazio).

Autorização: o mesmo app do Google do Gmail (GMAIL_CLIENT_ID e GMAIL_CLIENT_SECRET no cofre), com a permissão
`youtube.readonly`. O token fica no cofre (YOUTUBE_OAUTH_TOKEN), nunca na conversa nem impresso.

  entrada.py autorizar            abre o navegador para o dono autorizar (rode em segundo plano)
  entrada.py curtidos [--lista ARQ] [--nao-marcar]   os curtidos novos desde a última rodada
  entrada.py estado                o que ele lembra

Na primeira rodada não traz nada: marca o que já está curtido como visto. Depois, só os novos.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402

NOME = "youtube"
TIPOS = ("curtidos",)
API = "https://www.googleapis.com/youtube/v3"
ESCOPO = "https://www.googleapis.com/auth/youtube.readonly"
TOKEN_NOME = "YOUTUBE_OAUTH_TOKEN"
TOKEN_URL = "https://oauth2.googleapis.com/token"


class Recusa(Exception):
    """A API recusou. `tipo`: autorizar (token ausente ou revogado) | cota | desligada | erro."""

    def __init__(self, tipo: str, motivo: str):
        super().__init__(motivo)
        self.tipo, self.motivo = tipo, motivo


# ---------------------------------------------------------------- autorização (o mesmo app do Google do Gmail)
def autorizar() -> str:
    """Abre o navegador para o dono autorizar a leitura do YouTube e guarda o token. Devolve o nome do canal."""
    import http.server
    import secrets
    import webbrowser
    volta = os.environ.get("GMAIL_REDIRECT_URI", "http://localhost:8089/callback")
    estado = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": N.segredo("GMAIL_CLIENT_ID"), "redirect_uri": volta, "response_type": "code",
        "scope": ESCOPO, "access_type": "offline", "prompt": "consent", "state": estado})
    recebido: dict = {}

    class Volta(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            recebido.update({k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Pronto, pode fechar esta aba.".encode())

        def log_message(self, *a):
            pass

    partes = urllib.parse.urlsplit(volta)
    servidor = http.server.HTTPServer((partes.hostname or "localhost", partes.port or 80), Volta)
    servidor.timeout = 600  # roda em segundo plano; desiste em 10 min se ninguém autorizar
    print(f"Abrindo o navegador para autorizar o YouTube (só leitura). Se não abrir, cole este endereço:\n{url}",
          file=sys.stderr)
    webbrowser.open(url)
    servidor.handle_request()
    servidor.server_close()
    if recebido.get("state") != estado or not recebido.get("code"):
        raise SystemExit(f"autorização não concluída: {recebido.get('error', 'sem código')}")
    corpo = urllib.parse.urlencode({"grant_type": "authorization_code", "code": recebido["code"], "redirect_uri": volta,
                                    "client_id": N.segredo("GMAIL_CLIENT_ID"),
                                    "client_secret": N.segredo("GMAIL_CLIENT_SECRET") or ""}).encode()
    novo = json.loads(N.abrir(TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, dados=corpo, metodo="POST"))
    N.SEG.guardar(TOKEN_NOME, json.dumps({"refresh_token": novo["refresh_token"], "access_token": novo["access_token"],
                                          "vence_em": time.time() + int(novo.get("expires_in", 3600)) - 60}))
    itens = api("/channels", {"part": "snippet", "mine": "true"}).get("items") or [{}]
    return (itens[0].get("snippet") or {}).get("title", "")


def _token() -> str:
    try:
        dados = json.loads(N.segredo(TOKEN_NOME) or "")
    except ValueError:
        raise Recusa("autorizar", "o YouTube ainda não foi autorizado")
    if time.time() >= dados.get("vence_em", 0):
        corpo = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": dados["refresh_token"],
                                        "client_id": N.segredo("GMAIL_CLIENT_ID") or "",
                                        "client_secret": N.segredo("GMAIL_CLIENT_SECRET") or ""}).encode()
        try:
            novo = json.loads(N.abrir(TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, dados=corpo,
                                      metodo="POST"))
        except urllib.error.HTTPError as e:
            e.close()
            raise Recusa("autorizar", "o Google recusou renovar o acesso (autorização revogada ou vencida)")
        dados.update(access_token=novo["access_token"], vence_em=time.time() + int(novo.get("expires_in", 3600)) - 60)
        N.SEG.guardar(TOKEN_NOME, json.dumps(dados))
    return dados["access_token"]


def api(caminho: str, params: dict) -> dict:
    """Um pedido à YouTube Data API com o token do dono. Os testes trocam esta função."""
    url = f"{API}{caminho}?{urllib.parse.urlencode(params)}"
    try:
        return json.loads(N.abrir(url, {"Authorization": f"Bearer {_token()}"}, timeout=40).decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        corpo = e.read().decode("utf-8", errors="replace") if e.fp else ""
        e.close()
        razao = ""
        try:
            razao = ((json.loads(corpo).get("error") or {}).get("errors") or [{}])[0].get("reason", "")
        except ValueError:
            pass
        if e.code == 401:
            raise Recusa("autorizar", "o Google recusou o acesso ao YouTube (autorização revogada)")
        if razao in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"):
            raise Recusa("cota", "a cota diária da API do YouTube acabou; amanhã volta")
        if razao in ("accessNotConfigured", "SERVICE_DISABLED") or "has not been used" in corpo:
            raise Recusa("desligada", "a YouTube Data API não está ativada no projeto do Google do app")
        raise Recusa("erro", f"a API do YouTube respondeu {e.code} {razao}".strip())
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise Recusa("erro", f"sem resposta da API do YouTube ({getattr(e, 'reason', e)})")


# ---------------------------------------------------------------- o que ele lembra
def _arquivo(root: Path) -> Path:
    return Path(root) / ".wiki" / "youtube-entrada.json"


def estado(root: Path) -> dict:
    try:
        return json.loads(_arquivo(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _gravar(root: Path, e: dict) -> None:
    arq = _arquivo(root)
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(e, ensure_ascii=False, indent=1), encoding="utf-8")


def marcar_vistos(root: Path, ids: list[str]) -> int:
    regras = N.carregar_manifesto(NOME).get("regras", {})
    e = estado(root)
    vistos = list(e.get("vistos") or [])
    ja = set(vistos)
    novos = [i for i in dict.fromkeys(ids) if i and i not in ja]
    e["vistos"] = (novos + vistos)[: int(regras.get("vistos_guardados", 3000))]
    _gravar(root, e)
    return len(novos)


# ---------------------------------------------------------------- listar
def listar(root: Path, tipo: str = "curtidos", maximo: int | None = None, marcar: bool = True) -> dict:
    """Os curtidos novos desde a última rodada, do mais recente ao mais antigo. Nunca levanta erro: uma recusa
    da API vira `parou`, com o tipo e o motivo."""
    if tipo not in TIPOS:
        raise ValueError(f"tipo deve ser {', '.join(TIPOS)}")
    root = Path(root)
    man = N.carregar_manifesto(NOME)
    regras = man.get("regras", {})
    falta = N.requisitos(man["entrada"][tipo])
    if falta:
        return {"novos": [], "quantos": 0, "parou": {"tipo": "autorizar" if TOKEN_NOME in falta else "desligado",
                                                     "motivo": falta}}
    maximo = int(maximo or regras.get("curtidos_por_rodada", 100))
    vistos = set(estado(root).get("vistos") or [])
    primeira = not vistos
    novos, todos, pagina, paginas, parou = [], [], None, 0, None
    try:
        chegou = False
        while paginas < int(regras.get("curtidos_paginas_por_rodada", 4)) and len(novos) < maximo and not chegou:
            params = {"part": "snippet,contentDetails", "playlistId": "LL", "maxResults": 50}
            if pagina:
                params["pageToken"] = pagina
            d = api("/playlistItems", params)
            paginas += 1
            for it in d.get("items") or []:
                sn, cd = it.get("snippet") or {}, it.get("contentDetails") or {}
                vid = cd.get("videoId") or (sn.get("resourceId") or {}).get("videoId")
                if not vid:
                    continue
                todos.append(vid)
                if vid in vistos:
                    chegou = True
                    break
                if not primeira:
                    novos.append({"id": vid, "url": f"https://www.youtube.com/watch?v={vid}", "titulo": sn.get("title", ""),
                                  "canal": sn.get("videoOwnerChannelTitle", ""), "curtido_em": (sn.get("publishedAt") or "")[:10]})
                    if len(novos) >= maximo:
                        break
            pagina = d.get("nextPageToken")
            if primeira or not pagina:
                break
    except Recusa as r:
        parou = {"tipo": r.tipo, "motivo": r.motivo}
    e = estado(root)
    e["ultima"] = {"quando": dt.datetime.now().replace(microsecond=0).isoformat(), "paginas": paginas,
                   "novos": len(novos), "primeira": primeira, **({"parou": parou} if parou else {})}
    _gravar(root, e)
    if marcar and todos and (novos or primeira):
        marcar_vistos(root, [n["id"] for n in novos] if not primeira else todos)
    return {"novos": novos, "quantos": len(novos), "paginas": paginas, "primeira": primeira, **({"parou": parou} if parou else {})}


def main() -> int:
    import argparse
    import wikilib as W
    ap = argparse.ArgumentParser(description="Os vídeos que o dono curte no YouTube, pela API oficial.")
    ap.add_argument("acao", choices=["autorizar", "curtidos", "estado"])
    ap.add_argument("--wiki")
    ap.add_argument("--maximo", type=int)
    ap.add_argument("--lista", help="grava os links num arquivo, um por linha (para o fetch_source --lista)")
    ap.add_argument("--nao-marcar", action="store_true")
    a = ap.parse_args()
    if a.acao == "autorizar":
        print(json.dumps({"ok": True, "canal": autorizar()}, ensure_ascii=False))
        return 0
    root = W.wiki_root(a.wiki)
    if a.acao == "estado":
        e = estado(root)
        print(json.dumps({**{k: v for k, v in e.items() if k != "vistos"}, "vistos": len(e.get("vistos") or [])},
                         ensure_ascii=False, indent=1))
        return 0
    r = listar(root, "curtidos", a.maximo, not a.nao_marcar)
    if a.lista:
        Path(a.lista).write_text("".join(n["url"] + "\n" for n in r["novos"]), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
