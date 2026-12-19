"""Conector do X: a entrada. Lista os salvos e as curtidas do dono pela API oficial do X.

Custo: US$ 0,001 por post lido ("Owned Reads": o app de desenvolvedor é do próprio dono).
Uso:
  entrada.py autorizar                 abre o navegador para o dono autorizar o app (uma vez)
  entrada.py salvos   [--lista ARQ]    salvos novos desde a última rodada
  entrada.py curtidas [--lista ARQ]    curtidas novas desde a última rodada
Precisa de X_CLIENT_ID (e X_CLIENT_SECRET, se o app for "confidential") no ambiente, e do endereço
http://127.0.0.1:8765/callback cadastrado no app. O token fica em ~/.config/wiki/x-token.json (só o
dono lê). Onde cada lista parou fica em <wiki>/.wiki/x-entrada.json.
"""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import secrets
import sys
import time
import urllib.parse
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402

API = "https://api.x.com/2"
AUTORIZAR = "https://x.com/i/oauth2/authorize"
TOKEN_URL = f"{API}/oauth2/token"
VOLTA = "http://127.0.0.1:8765/callback"
ESCOPOS = "tweet.read users.read bookmark.read like.read offline.access tweet.write dm.read"
TOKEN = Path(os.environ.get("WIKI_X_TOKEN", Path.home() / ".config" / "wiki" / "x-token.json"))
TIPOS = {"salvos": "bookmarks", "curtidas": "liked_tweets"}
PRECO_POR_POST = 0.001


# ---------------------------------------------------------------- token
def _auth_basica() -> dict:
    cid, segredo = os.environ.get("X_CLIENT_ID", ""), os.environ.get("X_CLIENT_SECRET")
    if not segredo:
        return {}
    par = base64.b64encode(f"{cid}:{segredo}".encode()).decode()
    return {"Authorization": f"Basic {par}"}


def _pedir_token(campos: dict) -> dict:
    corpo = urllib.parse.urlencode({**campos, "client_id": os.environ.get("X_CLIENT_ID", "")}).encode()
    dados = json.loads(N.abrir(TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded", **_auth_basica()},
                               dados=corpo, metodo="POST"))
    dados["vence_em"] = time.time() + int(dados.get("expires_in", 7200)) - 60
    return dados


def _guardar_token(dados: dict) -> None:
    TOKEN.parent.mkdir(parents=True, exist_ok=True)
    TOKEN.write_text(json.dumps(dados), encoding="utf-8")
    os.chmod(TOKEN, 0o600)


def autorizar() -> str:
    """Abre o navegador, espera a volta em 127.0.0.1:8765 e guarda o token. Devolve o @ autorizado."""
    if not os.environ.get("X_CLIENT_ID"):
        raise SystemExit("falta X_CLIENT_ID: crie o app em console.x.com e ponha o Client ID no ambiente.")
    verificador = secrets.token_urlsafe(64)[:96]
    desafio = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).decode().rstrip("=")
    estado = secrets.token_urlsafe(16)
    url = AUTORIZAR + "?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": os.environ["X_CLIENT_ID"], "redirect_uri": VOLTA,
        "scope": ESCOPOS, "state": estado, "code_challenge": desafio, "code_challenge_method": "S256"})
    recebido: dict = {}

    class Volta(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            recebido.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Pronto, pode fechar esta aba e voltar ao Claude.".encode())

        def log_message(self, *a):
            pass

    servidor = http.server.HTTPServer(("127.0.0.1", 8765), Volta)
    print(f"Abrindo o navegador para autorizar. Se não abrir, cole este endereço:\n{url}", file=sys.stderr)
    webbrowser.open(url)
    servidor.handle_request()
    servidor.server_close()
    if recebido.get("state") != estado or not recebido.get("code"):
        raise SystemExit(f"autorização não concluída: {recebido.get('error', 'sem código')}")
    _guardar_token(_pedir_token({"grant_type": "authorization_code", "code": recebido["code"],
                                 "redirect_uri": VOLTA, "code_verifier": verificador}))
    return eu()["username"]


def token() -> str:
    """O token de acesso, renovado quando venceu."""
    try:
        dados = json.loads(TOKEN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise SystemExit("o X ainda não foi autorizado: rode `entrada.py autorizar`.")
    if time.time() >= dados.get("vence_em", 0):
        novo = _pedir_token({"grant_type": "refresh_token", "refresh_token": dados["refresh_token"]})
        novo.setdefault("refresh_token", dados["refresh_token"])
        _guardar_token(novo)
        dados = novo
    return dados["access_token"]


def api(caminho: str, params: dict | None = None, corpo: dict | None = None) -> dict:
    """Chamada à API do X com o token do dono (GET, ou POST com corpo JSON)."""
    url = f"{API}{caminho}" + ("?" + urllib.parse.urlencode(params) if params else "")
    cab = {"Authorization": f"Bearer {token()}"}
    if corpo is None:
        return json.loads(N.abrir(url, cab))
    return json.loads(N.abrir(url, {**cab, "Content-Type": "application/json"},
                              dados=json.dumps(corpo).encode(), metodo="POST"))


def eu() -> dict:
    return api("/users/me")["data"]


# ---------------------------------------------------------------- listar salvos e curtidas
def _estado(root: Path) -> tuple[Path, dict]:
    arq = Path(root) / ".wiki" / "x-entrada.json"
    try:
        return arq, json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return arq, {}


def listar(root: Path, tipo: str, maximo: int = 300, marcar: bool = True) -> dict:
    """Os posts novos de 'salvos' ou 'curtidas' desde a última rodada, do mais novo ao mais velho.

    A API devolve do mais novo para o mais velho: para ao chegar no último já visto. Na primeira
    rodada, traz até `maximo`. Com marcar=True, lembra o mais novo para a próxima rodada."""
    if tipo not in TIPOS:
        raise ValueError(f"tipo deve ser {', '.join(TIPOS)}")
    arq, estado = _estado(root)
    ultimo = estado.get(tipo, {}).get("ultimo_id")
    uid = eu()["id"]
    novos, pagina, chegou = [], None, False
    while len(novos) < maximo and not chegou:
        params = {"max_results": 100, "tweet.fields": "created_at,author_id,note_tweet",
                  "expansions": "author_id", "user.fields": "username"}
        if pagina:
            params["pagination_token"] = pagina
        d = api(f"/users/{uid}/{TIPOS[tipo]}", params)
        nomes = {u["id"]: u["username"] for u in (d.get("includes") or {}).get("users", [])}
        for t in d.get("data") or []:
            if t["id"] == ultimo:
                chegou = True
                break
            autor = nomes.get(t.get("author_id"), "i")
            texto = ((t.get("note_tweet") or {}).get("text") or t.get("text") or "")
            novos.append({"id": t["id"], "url": f"https://x.com/{autor}/status/{t['id']}", "autor": autor,
                          "data": t.get("created_at", ""), "texto": texto})
            if len(novos) >= maximo:
                break
        pagina = (d.get("meta") or {}).get("next_token")
        if not pagina:
            break
    if marcar and novos:
        estado[tipo] = {"ultimo_id": novos[0]["id"], "quando": time.strftime("%Y-%m-%dT%H:%M:%S")}
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"tipo": tipo, "novos": novos, "quantos": len(novos),
            "custo_estimado_usd": round(len(novos) * PRECO_POR_POST, 3)}


def main() -> int:
    import argparse
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
    import wikilib as W
    ap = argparse.ArgumentParser(description="Salvos e curtidas do X pela API oficial.")
    ap.add_argument("acao", choices=["autorizar", "salvos", "curtidas"])
    ap.add_argument("--wiki")
    ap.add_argument("--maximo", type=int, default=300)
    ap.add_argument("--lista", help="grava os links num arquivo, um por linha (para o fetch_source --lista)")
    ap.add_argument("--nao-marcar", action="store_true", help="não lembra onde parou (para testar)")
    a = ap.parse_args()
    if a.acao == "autorizar":
        print(json.dumps({"ok": True, "autorizado": autorizar()}, ensure_ascii=False))
        return 0
    r = listar(W.wiki_root(a.wiki), a.acao, a.maximo, not a.nao_marcar)
    if a.lista:
        Path(a.lista).write_text("".join(p["url"] + "\n" for p in r["novos"]), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
