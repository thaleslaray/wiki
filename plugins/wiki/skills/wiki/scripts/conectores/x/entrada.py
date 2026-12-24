"""Conector do X: a entrada. Lista os salvos e as curtidas do dono pela API oficial do X.

Custo: US$ 0,001 por post lido ("Owned Reads": o app de desenvolvedor é do próprio dono).
Uso:
  entrada.py autorizar                 abre o navegador para o dono autorizar o app (uma vez)
  entrada.py concluir                  depois de autorizar: lê da área de transferência o endereço em que o
                                       navegador parou (quando a volta do app não é 127.0.0.1:8765)
  entrada.py salvos   [--lista ARQ]    salvos novos desde a última rodada
  entrada.py curtidas [--lista ARQ]    curtidas novas desde a última rodada
Precisa de X_CLIENT_ID (ou X_OAUTH2_CLIENT_ID; e X_CLIENT_SECRET, se o app for "confidential") e do endereço de
volta cadastrado no app (X_REDIRECT_URI; padrão http://127.0.0.1:8765/callback). Quem já tem um token autorizado
(ex.: do X Curator) usa `entrada.py importar-token ARQUIVO`. O token fica no cofre do wiki (só o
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
VOLTA = (os.environ.get("X_REDIRECT_URI") or N.config("x").get("redirect_uri") or "http://127.0.0.1:8765/callback")
# Só leitura. Seguir e curtir saíram da API paga por uso em 20/04/2026.
# Sem tweet.write: a API paga por uso recusa resposta em post que não menciona a conta, então o conector não posta.
ESCOPOS = "tweet.read users.read bookmark.read like.read offline.access dm.read"
TOKEN_NOME = "X_OAUTH_TOKEN"  # o token (JSON) fica no cofre do wiki, não em arquivo
TIPOS = {"salvos": "bookmarks", "curtidas": "liked_tweets"}
PRECO_POR_POST = 0.001


# ---------------------------------------------------------------- token
def _auth_basica() -> dict:
    cid, segredo = N.segredo("X_CLIENT_ID") or "", N.segredo("X_CLIENT_SECRET")
    if not segredo:
        return {}
    par = base64.b64encode(f"{cid}:{segredo}".encode()).decode()
    return {"Authorization": f"Basic {par}"}


def _pedir_token(campos: dict) -> dict:
    corpo = urllib.parse.urlencode({**campos, "client_id": N.segredo("X_CLIENT_ID") or ""}).encode()
    dados = json.loads(N.abrir(TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded", **_auth_basica()},
                               dados=corpo, metodo="POST"))
    dados["vence_em"] = time.time() + int(dados.get("expires_in", 7200)) - 60
    return dados


def _guardar_token(dados: dict) -> None:
    so_o_necessario = {k: dados[k] for k in ("access_token", "refresh_token", "vence_em", "scope") if k in dados}
    N.SEG.guardar(TOKEN_NOME, json.dumps(so_o_necessario))


PENDENTE = "X_OAUTH_PENDENTE"  # verificador e estado entre os dois passos da autorização, no cofre


def _volta_local() -> bool:
    return VOLTA.startswith("http://127.0.0.1:8765/")


def autorizar_iniciar() -> dict:
    """Passo 1: abre o navegador para o dono autorizar. Com a volta em 127.0.0.1:8765, espera a resposta
    aqui mesmo e já conclui; com outro endereço (ex.: https://localhost), o navegador para numa página de
    erro: o dono copia o endereço da barra e o passo 2 (`autorizar_concluir`) lê da área de transferência."""
    if not N.segredo("X_CLIENT_ID"):
        raise SystemExit("falta X_CLIENT_ID: copie o Client ID do app (console.x.com) e peça ao Claude para guardar.")
    verificador = secrets.token_urlsafe(64)[:96]
    desafio = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).decode().rstrip("=")
    estado = secrets.token_urlsafe(16)
    url = AUTORIZAR + "?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": N.segredo("X_CLIENT_ID"), "redirect_uri": VOLTA,
        "scope": ESCOPOS, "state": estado, "code_challenge": desafio, "code_challenge_method": "S256"})
    N.SEG.guardar(PENDENTE, json.dumps({"verificador": verificador, "estado": estado, "quando": time.time()}))
    webbrowser.open(url)
    if not _volta_local():
        return {"ok": True, "passo": "copie o endereço da barra do navegador depois de autorizar (a página vai "
                "mostrar erro: é normal) e avise o Claude", "endereco_se_nao_abrir": url}
    recebido: dict = {}

    class Volta(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            recebido.update({k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Pronto, pode fechar esta aba e voltar ao Claude.".encode())

        def log_message(self, *a):
            pass

    servidor = http.server.HTTPServer(("127.0.0.1", 8765), Volta)
    servidor.timeout = 600
    servidor.handle_request()
    servidor.server_close()
    return {"ok": True, "autorizado": _concluir(recebido)}


def _concluir(recebido: dict) -> str:
    try:
        pend = json.loads(N.segredo(PENDENTE) or "")
    except ValueError:
        raise SystemExit("não há autorização em andamento: comece de novo.")
    if recebido.get("state") != pend["estado"] or not recebido.get("code"):
        raise SystemExit(f"autorização não concluída: {recebido.get('error', 'o endereço não tem o código')}")
    _guardar_token(_pedir_token({"grant_type": "authorization_code", "code": recebido["code"],
                                 "redirect_uri": VOLTA, "code_verifier": pend["verificador"]}))
    N.SEG.apagar(PENDENTE)
    return eu()["username"]


def autorizar_concluir(endereco: str | None = None) -> str:
    """Passo 2: lê o endereço em que o navegador parou (da área de transferência, ou dado), troca o código
    pelo token e guarda no cofre. Limpa a área de transferência. Devolve o @ autorizado."""
    endereco = (endereco or N.SEG.ler_area_de_transferencia()).strip()
    if endereco and not endereco.startswith("http"):
        raise SystemExit("a área de transferência não tem o endereço do navegador: copie a barra inteira.")
    N.SEG.limpar_area_de_transferencia()
    return _concluir({k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(endereco).query).items()})


def importar_token(arquivo: str) -> str:
    """Reaproveita um token já autorizado (ex.: o do X Curator): copia o refresh_token, renova e
    devolve o @ autorizado. O arquivo de origem não é alterado."""
    origem = json.loads(Path(os.path.expanduser(arquivo)).read_text(encoding="utf-8"))
    if not origem.get("refresh_token"):
        raise SystemExit("o arquivo não tem refresh_token")
    _guardar_token({"refresh_token": origem["refresh_token"], "scope": origem.get("scope", ""), "vence_em": 0})
    return eu()["username"]


def token() -> str:
    """O token de acesso, renovado quando venceu."""
    try:
        dados = json.loads(N.segredo(TOKEN_NOME) or "")
    except ValueError:
        raise SystemExit("o X ainda não foi autorizado: peça ao Claude para rodar `entrada.py autorizar`.")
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
    novos, lidos, pagina, chegou = [], [], None, False
    while len(novos) < maximo and not chegou:
        params = {"max_results": 100, "tweet.fields": "created_at,author_id,note_tweet",
                  "expansions": "author_id", "user.fields": "username"}
        if pagina:
            params["pagination_token"] = pagina
        d = api(f"/users/{uid}/{TIPOS[tipo]}", params)
        nomes = {u["id"]: u["username"] for u in (d.get("includes") or {}).get("users", [])}
        for t in d.get("data") or []:
            autor = nomes.get(t.get("author_id"), "i")
            texto = ((t.get("note_tweet") or {}).get("text") or t.get("text") or "")
            post = {"id": t["id"], "url": f"https://x.com/{autor}/status/{t['id']}", "autor": autor,
                          "autor_id": t.get("author_id", ""),
                          "data": t.get("created_at", ""), "texto": texto}
            lidos.append(post)  # a página inteira já foi paga: o gatilho salvar + curtir cruza por aqui
            chegou = chegou or t["id"] == ultimo
            if not chegou and len(novos) < maximo:
                novos.append(post)
        pagina = (d.get("meta") or {}).get("next_token")
        if not pagina:
            break
    if marcar and novos:
        estado[tipo] = {"ultimo_id": novos[0]["id"], "quando": time.strftime("%Y-%m-%dT%H:%M:%S")}
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"tipo": tipo, "novos": novos, "quantos": len(novos), "lidos": lidos,
            "custo_estimado_usd": round(len(lidos) * PRECO_POR_POST, 3)}


def main() -> int:
    import argparse
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
    import wikilib as W
    ap = argparse.ArgumentParser(description="Salvos e curtidas do X pela API oficial.")
    ap.add_argument("acao", choices=["autorizar", "concluir", "importar-token", "salvos", "curtidas"])
    ap.add_argument("arquivo", nargs="?", help="com importar-token: o arquivo do token já autorizado")
    ap.add_argument("--wiki")
    ap.add_argument("--maximo", type=int, default=300)
    ap.add_argument("--lista", help="grava os links num arquivo, um por linha (para o fetch_source --lista)")
    ap.add_argument("--nao-marcar", action="store_true", help="não lembra onde parou (para testar)")
    a = ap.parse_args()
    if a.acao == "importar-token":
        print(json.dumps({"ok": True, "autorizado": importar_token(a.arquivo)}, ensure_ascii=False))
        return 0
    if a.acao == "autorizar":
        print(json.dumps(autorizar_iniciar(), ensure_ascii=False))
        return 0
    if a.acao == "concluir":
        print(json.dumps({"ok": True, "autorizado": autorizar_concluir(a.arquivo)}, ensure_ascii=False))
        return 0
    r = listar(W.wiki_root(a.wiki), a.acao, a.maximo, not a.nao_marcar)
    if a.lista:
        Path(a.lista).write_text("".join(p["url"] + "\n" for p in r["novos"]), encoding="utf-8")
    print(json.dumps({k: v for k, v in r.items() if k != "lidos"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
