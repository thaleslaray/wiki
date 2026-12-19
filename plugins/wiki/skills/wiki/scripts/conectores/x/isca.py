"""Conector do X: o post isca ("comenta EU QUERO que eu mando o link").

Reescrito a partir das peças do X Curator do dono, só com o que alimenta o wiki:
  1. classificar   reconhece o pedido no texto do post (comment X, comenta X, responde X...)
  2. responder     responde no X com a palavra pedida              (opção x:isca.responder)
  3. ler a DM      procura nas DMs o link que o autor mandou       (opção x:isca.ler_dm)
  4. material      abre o link (t.co incluso) e guarda no raw/ como fonte ligada ao post
  5. cadastro      se a página pede e-mail: preenche com o e-mail do dono, lê o Gmail, confirma a
                   inscrição e guarda o material                   (opção x:isca.cadastrar_email)
As três opções agem em nome do dono e começam desligadas em ~/.config/wiki/conectores.json:
  {"x": {"isca": {"responder": true, "ler_dm": true, "cadastrar_email": true}}}
O andamento de cada post fica em <wiki>/.wiki/x-isca.json; cada ação é registrada lá.
O Gmail é lido pela API, só leitura: GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET e GMAIL_ADDRESS no ambiente e o token no
cofre do wiki (GMAIL_OAUTH_TOKEN) (quem já autorizou em outro projeto usa `isca.py --importar-gmail ARQUIVO`).
"""
from __future__ import annotations

import datetime as dt
import base64
import html
import json
import os
import re
import sys
import time
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402
from conectores.x import caixa as CX  # noqa: E402
from conectores.x import entrada as E  # noqa: E402

ASPA = "[\"'“”‘’«»`*]"
PALAVRA = r"([A-Za-z0-9À-ÿ_-]{2,30})"
PEDIDOS = [rf"(?i)\b(?:comment|reply(?:\s+with)?|drop|type|say|dm\s+me)\s+({ASPA})?{PALAVRA}",
           rf"(?i)\b(?:comenta|comente|comentem|responde|responda|respondam|escreve|escreva|digita|digite)"
           rf"\s+(?:aqui\s+)?({ASPA})?{PALAVRA}"]
NAO_E_PALAVRA = {"below", "here", "it", "this", "the", "a", "an", "and", "your", "with", "if", "aqui", "abaixo",
                 "embaixo", "que", "e", "o", "a", "com", "se", "sua", "seu", "in", "into", "on", "to", "for", "me",
                 "de", "down", "up", "of", "or", "you", "us", "my", "no", "na", "em", "um", "uma"}
# Responder publica no perfil do dono: só vale com sinal forte. A palavra vem entre aspas ou em MAIÚSCULAS,
# ou o post promete mandar algo ("and I'll DM you", "que eu te mando").
PROMESSA = re.compile(r"(?i)\b(?:i['’]?ll|i\s+will|we['’]?ll|we\s+will)\s+(?:send|dm|share|drop)\b|"
                      r"\b(?:send|dm)\s+(?:it|you|them)\b|\bto\s+get\s+(?:it|the|my|access)\b|"
                      r"\b(?:te|lhe|vos)\s+(?:mando|envio|enviarei|passo)\b|\beu\s+(?:mando|envio)\b|\bmando\s+(?:no|na|o|a|por)\b")
SEGUIR = re.compile(r"(?i)must\s+(?:be\s+)?follow|follow(?:ing)?\s+(?:required|me\b|so\s+i)|connect\s+with\s+me|"
                    r"precisa\s+(?:me\s+)?seguir|me\s+siga|siga-me|tem\s+que\s+(?:estar\s+)?segu")
CURTIR = re.compile(r"(?i)\blike\s*(?:\+|&|and|this|the\s+post)|\bcurt[ae]\s+(?:e\b|\+|este|esse|o\s+post)")
URL_RE = re.compile(r"https?://[^\s<>()\"']+")


# ---------------------------------------------------------------- 1. classificar
def classificar(texto: str) -> dict | None:
    """{'palavra': 'AGENT', 'trecho': '...'} quando o post pede um comentário para mandar algo; senão None."""
    for padrao in PEDIDOS:
        for m in re.finditer(padrao, texto or ""):
            palavra = m.group(2).strip("-_")
            forte = bool(m.group(1)) or (palavra.isupper() and len(palavra) >= 2)
            if palavra.lower() in NAO_E_PALAVRA or not (forte or PROMESSA.search(texto)):
                continue
            ini = max(0, m.start() - 60)
            return {"palavra": palavra, "trecho": (texto[ini:m.end() + 60]).strip(),
                    "exige_seguir": bool(SEGUIR.search(texto)), "exige_curtir": bool(CURTIR.search(texto))}
    return None


def _idade_em_dias(data: str) -> float | None:
    try:
        quando = dt.datetime.fromisoformat((data or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    if quando.tzinfo is None:
        quando = quando.replace(tzinfo=dt.timezone.utc)
    return (dt.datetime.now(dt.timezone.utc) - quando).total_seconds() / 86400


# ---------------------------------------------------------------- estado
def _estado(root: Path) -> tuple[Path, dict]:
    arq = Path(root) / ".wiki" / "x-isca.json"
    try:
        return arq, json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return arq, {}


def _gravar(arq: Path, estado: dict) -> None:
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")


def _agora() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


# ---------------------------------------------------------------- 2. responder e 3. DM
def responder(post_id: str, palavra: str) -> str:
    """Responde no X com a palavra. Devolve o id da resposta. Custo da API: US$ 0,015."""
    d = E.api("/tweets", corpo={"text": palavra, "reply": {"in_reply_to_tweet_id": post_id}})
    return d["data"]["id"]


def seguir(autor_id: str, autor: str = "") -> None:
    """Segue o autor do post (muitos só mandam a DM para quem segue). Sem o id, procura pelo @."""
    if not autor_id:
        autor_id = E.api(f"/users/by/username/{urllib.parse.quote(autor)}")["data"]["id"]
    E.api(f"/users/{E.eu()['id']}/following", corpo={"target_user_id": autor_id})


def curtir(post_id: str) -> None:
    """Curte o post, quando o post pede curtida para mandar o material."""
    E.api(f"/users/{E.eu()['id']}/likes", corpo={"tweet_id": post_id})


def _antes_de_responder(item: dict, p: dict) -> None:
    """Segue e curte quando o post exige e o dono ligou. Uma falha aqui é registrada e não impede a resposta."""
    passos = [("exige_seguir", "isca.seguir", "seguiu", lambda: seguir(p.get("autor_id", ""), p.get("autor", ""))),
              ("exige_curtir", "isca.curtir", "curtiu", lambda: curtir(p["id"]))]
    for exige, opcao, feito, agir in passos:
        if not item.get(exige) or any(a.get("acao") == feito for a in item["acoes"]):
            continue
        if not N.ligado("x", opcao):
            item["acoes"].append({"quando": _agora(), "acao": "pulou", "motivo": f"o post pede, mas a opção x:{opcao} está desligada"})
            continue
        try:
            agir()
            item["acoes"].append({"quando": _agora(), "acao": feito})
        except Exception as e:  # 403 = o X ainda não foi autorizado com esta permissão
            sem = getattr(e, "code", None) in (401, 403)
            item["acoes"].append({"quando": _agora(), "acao": f"não {feito}", "motivo":
                                  "falta autorizar o X de novo (entrada.py autorizar)" if sem else f"{type(e).__name__}: {e}"[:160]})


def dms_com_links(desde: str | None = None) -> list[dict]:
    """As DMs recebidas com link: [{'de': '@', 'quando': iso, 'links': [...]}]. Custo: US$ 0,010 por DM."""
    d = E.api("/dm_events", {"dm_event.fields": "created_at,sender_id,text", "event_types": "MessageCreate",
                             "expansions": "sender_id", "user.fields": "username", "max_results": 100})
    nomes = {u["id"]: u["username"].lower() for u in (d.get("includes") or {}).get("users", [])}
    saida = []
    for ev in d.get("data") or []:
        if desde and ev.get("created_at", "") < desde:
            continue
        links = [u.rstrip(".,;:!?)") for u in URL_RE.findall(ev.get("text") or "")]
        if links:
            saida.append({"de": nomes.get(ev.get("sender_id"), ""), "quando": ev.get("created_at", ""), "links": links})
    return saida


# ---------------------------------------------------------------- 5. formulário de e-mail
class _Formularios(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms, self.atual = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.atual = {"action": a.get("action") or "", "method": (a.get("method") or "get").lower(), "campos": {},
                          "email": None}
            self.forms.append(self.atual)
        elif tag in ("input", "textarea") and self.atual is not None:
            nome, tipo = a.get("name"), (a.get("type") or "text").lower()
            if not nome:
                return
            if tipo == "email" or "email" in nome.lower() or "e-mail" in nome.lower():
                self.atual["email"] = nome
            elif tipo in ("hidden", "text") or (tipo == "checkbox" and "checked" in a):
                self.atual["campos"][nome] = a.get("value") or ("on" if tipo == "checkbox" else "")

    def handle_endtag(self, tag):
        if tag == "form":
            self.atual = None


def formulario_de_email(html: str, url_pagina: str) -> dict | None:
    """O primeiro formulário da página com campo de e-mail: {'url', 'method', 'campos', 'email'}."""
    p = _Formularios()
    p.feed(html or "")
    for f in p.forms:
        if f["email"]:
            return {"url": urllib.parse.urljoin(url_pagina, f["action"] or url_pagina), "method": f["method"],
                    "campos": f["campos"], "email": f["email"]}
    return None


def enviar_formulario(form: dict, endereco: str) -> bool:
    campos = {**form["campos"], form["email"]: endereco}
    corpo = urllib.parse.urlencode(campos).encode()
    try:
        if form["method"] == "post":
            N.abrir(form["url"], {"Content-Type": "application/x-www-form-urlencoded"}, dados=corpo, metodo="POST")
        else:
            N.abrir(form["url"] + ("&" if "?" in form["url"] else "?") + corpo.decode())
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- Gmail (API, só leitura)
GMAIL_TOKEN_NOME = "GMAIL_OAUTH_TOKEN"  # no cofre do wiki
GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"


def importar_token_gmail(arquivo: str) -> int:
    """Reaproveita um token do Gmail já autorizado (escopo gmail.readonly). Devolve quantas mensagens
    a caixa tem, só para provar que o acesso funciona. O arquivo de origem não é alterado."""
    origem = json.loads(Path(os.path.expanduser(arquivo)).read_text(encoding="utf-8"))
    N.SEG.guardar(GMAIL_TOKEN_NOME, json.dumps({"refresh_token": origem["refresh_token"], "vence_em": 0}))
    return int(_gmail("/profile").get("messagesTotal", 0))


def autorizar_gmail() -> int:
    """Abre o navegador para o dono autorizar a leitura do Gmail (só leitura) e guarda o token.
    Usa o endereço de volta do app (GMAIL_REDIRECT_URI; padrão http://localhost:8089/callback)."""
    import http.server
    import secrets
    import webbrowser
    volta = os.environ.get("GMAIL_REDIRECT_URI", "http://localhost:8089/callback")
    estado = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": N.segredo("GMAIL_CLIENT_ID"), "redirect_uri": volta, "response_type": "code",
        "scope": "https://www.googleapis.com/auth/gmail.readonly", "access_type": "offline", "prompt": "consent",
        "state": estado})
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
    servidor.timeout = 600  # o Claude roda em segundo plano; desiste em 10 min se ninguém autorizar
    print(f"Abrindo o navegador para autorizar o Gmail. Se não abrir, cole este endereço:\n{url}", file=sys.stderr)
    webbrowser.open(url)
    servidor.handle_request()
    servidor.server_close()
    if recebido.get("state") != estado or not recebido.get("code"):
        raise SystemExit(f"autorização não concluída: {recebido.get('error', 'sem código')}")
    corpo = urllib.parse.urlencode({"grant_type": "authorization_code", "code": recebido["code"], "redirect_uri": volta,
                                    "client_id": N.segredo("GMAIL_CLIENT_ID"),
                                    "client_secret": N.segredo("GMAIL_CLIENT_SECRET") or ""}).encode()
    novo = json.loads(N.abrir("https://oauth2.googleapis.com/token",
                              {"Content-Type": "application/x-www-form-urlencoded"}, dados=corpo, metodo="POST"))
    N.SEG.guardar(GMAIL_TOKEN_NOME, json.dumps({"refresh_token": novo["refresh_token"],
                                               "access_token": novo["access_token"],
                                               "vence_em": time.time() + int(novo.get("expires_in", 3600)) - 60}))
    return int(_gmail("/profile").get("messagesTotal", 0))


def _gmail_token() -> str:
    try:
        dados = json.loads(N.segredo(GMAIL_TOKEN_NOME) or "")
    except ValueError:
        raise SystemExit("o Gmail ainda não foi autorizado: peça ao Claude para rodar `isca.py --autorizar-gmail`.")
    if time.time() >= dados.get("vence_em", 0):
        corpo = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": dados["refresh_token"],
                                        "client_id": N.segredo("GMAIL_CLIENT_ID") or "",
                                        "client_secret": N.segredo("GMAIL_CLIENT_SECRET") or ""}).encode()
        novo = json.loads(N.abrir("https://oauth2.googleapis.com/token",
                                  {"Content-Type": "application/x-www-form-urlencoded"}, dados=corpo, metodo="POST"))
        dados.update(access_token=novo["access_token"], vence_em=time.time() + int(novo.get("expires_in", 3600)) - 60)
        N.SEG.guardar(GMAIL_TOKEN_NOME, json.dumps(dados))
    return dados["access_token"]


def _gmail(caminho: str, params: dict | None = None) -> dict:
    url = GMAIL_API + caminho + ("?" + urllib.parse.urlencode(params) if params else "")
    return json.loads(N.abrir(url, {"Authorization": f"Bearer {_gmail_token()}"}))


def _partes(payload: dict) -> str:
    texto = ""
    if payload.get("mimeType") in ("text/plain", "text/html") and (payload.get("body") or {}).get("data"):
        dados = payload["body"]["data"]
        texto += base64.urlsafe_b64decode(dados + "=" * (-len(dados) % 4)).decode("utf-8", errors="replace")
    for p in payload.get("parts") or []:
        texto += _partes(p)
    return texto


def emails_desde(desde: dt.datetime, remetente_dominio: str | None = None) -> list[dict]:
    """[{'de', 'assunto', 'quando', 'links'}] dos e-mails chegados depois de `desde` (até 30)."""
    busca = f"after:{int(desde.timestamp())}" + (f" from:{remetente_dominio}" if remetente_dominio else "")
    lista = _gmail("/messages", {"q": busca, "maxResults": 30}).get("messages") or []
    saida = []
    for m in lista:
        msg = _gmail(f"/messages/{m['id']}", {"format": "full"})
        cab = {h["name"].lower(): h["value"] for h in (msg.get("payload") or {}).get("headers", [])}
        corpo = _partes(msg.get("payload") or {})
        links = [u.rstrip(".,;:!?)\"'") for u in URL_RE.findall(html.unescape(corpo))]
        saida.append({"de": cab.get("from", ""), "assunto": cab.get("subject", ""),
                      "quando": dt.datetime.fromtimestamp(int(msg.get("internalDate", 0)) / 1000,
                                                          dt.timezone.utc).isoformat(),
                      "links": list(dict.fromkeys(links))})
    return saida


CONFIRMAR = re.compile(r"(?i)confirm|verif|subscribe|opt-?in|ativar|confirmar")
DESCARTAR = re.compile(r"(?i)unsubscribe|descadastr|preferences|privacy|facebook\.com|twitter\.com|x\.com|"
                       r"instagram\.com|linkedin\.com|\.(png|jpe?g|gif)(\?|$)")


def links_do_material(mensagens: list[dict]) -> tuple[list[str], list[str]]:
    """(links de confirmação, links de material) tirados dos e-mails."""
    confirmar, material = [], []
    for m in mensagens:
        for u in m["links"]:
            if DESCARTAR.search(u):
                continue
            (confirmar if CONFIRMAR.search(u) else material).append(u)
    return list(dict.fromkeys(confirmar)), list(dict.fromkeys(material))


# ---------------------------------------------------------------- 4. material e a rodada inteira
def guardar_material(root: Path, url: str, post_url: str) -> dict:
    """Baixa o material pelo caminho normal de captura, ligado ao post (veio_de)."""
    import fetch_source as F  # tarde: o fetch_source importa os conectores
    code, out = F.fetch_one(url, Path(root), veio_de=post_url)
    return {"ok": code == 0, **{k: out.get(k) for k in ("path", "method", "error")}}


def rodada(root: Path, posts: list[dict], espera_email: int = 180) -> dict:
    """Uma rodada do post isca para os posts salvos (de entrada.listar). Devolve o que aconteceu."""
    arq, estado = _estado(root)
    feito = []
    cfg = N.config("x").get("isca") or {}
    idade_max = cfg.get("idade_maxima_dias", 7)       # promessa velha não é mais cumprida
    por_rodada = cfg.get("respostas_por_rodada", 3)   # várias respostas iguais de uma vez parecem spam
    respondidas = 0
    for p in posts:
        pedido = classificar(p.get("texto", ""))
        if not pedido:
            continue
        item = estado.setdefault(p["id"], {"url": p["url"], "autor": p.get("autor", ""), "palavra": pedido["palavra"],
                                           "trecho": pedido["trecho"], "acoes": [], "estado": "promessa"})
        item["exige_seguir"], item["exige_curtir"] = pedido["exige_seguir"], pedido["exige_curtir"]
        idade = _idade_em_dias(p.get("data", ""))
        if "respondido_em" not in item and item["estado"] == "promessa":
            if idade is not None and idade > idade_max:
                item["estado"] = "antigo"
                item["acoes"].append({"quando": _agora(), "acao": "pulou",
                                      "motivo": f"post de {int(idade)} dias; o limite é {idade_max}"})
            elif N.ligado("x", "isca.responder") and respondidas >= por_rodada:
                pass  # fica como promessa; a próxima rodada responde
            elif N.ligado("x", "isca.responder"):
                respondidas += 1
                _antes_de_responder(item, p)
                item["resposta_id"] = responder(p["id"], pedido["palavra"])
                item["respondido_em"] = _agora()
                item["acoes"].append({"quando": _agora(), "acao": "respondeu", "palavra": pedido["palavra"]})
                item["estado"] = "esperando_dm"
            elif not item["acoes"] or item["acoes"][-1].get("acao") != "pulou":
                item["acoes"].append({"quando": _agora(), "acao": "pulou", "motivo": "opção x:isca.responder desligada"})
        feito.append(p["id"])
    pendentes = {i: it for i, it in estado.items() if it.get("estado") == "esperando_dm"}
    if pendentes and N.ligado("x", "isca.ler_dm"):
        desde = min(it["respondido_em"] for it in pendentes.values())
        for dm in dms_com_links(desde):
            for i, it in pendentes.items():
                if dm["de"] and dm["de"] == it.get("autor", "").lower() and it["estado"] == "esperando_dm":
                    it["dm"] = dm
                    it["acoes"].append({"quando": _agora(), "acao": "leu a DM", "links": dm["links"]})
                    it["estado"] = "com_link"
    for i, it in estado.items():
        if it.get("estado") != "com_link":
            continue
        for link in it["dm"]["links"]:
            r = guardar_material(root, link, it["url"])
            it["acoes"].append({"quando": _agora(), "acao": "baixou", "link": link, **r})
            if r["ok"]:
                it["material"] = r["path"]
                it["estado"] = "material_guardado"
                break
            if N.ligado("x", "isca.cadastrar_email") and (CX.pronta() is None or N.segredo("GMAIL_ADDRESS")):
                cadastro = cadastrar_e_buscar(root, link, it["url"], espera_email, it, i)
                it["acoes"].append({"quando": _agora(), "acao": "cadastro", **cadastro})
                if cadastro.get("material"):
                    it["material"], it["estado"] = cadastro["material"], "material_guardado"
                    break
        else:
            it["estado"] = "link_sem_material"
    vencidos = apagar_enderecos_vencidos(estado) if CX.pronta() is None else []
    _gravar(arq, estado)
    return {"classificados": feito, "enderecos_apagados": vencidos, "estados": {i: it["estado"] for i, it in estado.items()}}


def cadastrar_e_buscar(root: Path, link: str, post_url: str, espera: int = 180, item: dict | None = None,
                       post_id: str = "") -> dict:
    """Preenche o formulário de e-mail da página, espera o e-mail, confirma e guarda o material.

    Usa a caixa do agente (um endereço só para este post, ver caixa.py) quando ela está pronta; senão, o
    Gmail do dono (só leitura). O endereço usado fica anotado em `item['caixa']`."""
    try:
        html = N.abrir(link).decode("utf-8", errors="replace")
    except Exception as e:
        return {"ok": False, "motivo": f"não abriu a página: {e}"}
    form = formulario_de_email(html, link)
    if not form:
        return {"ok": False, "motivo": "a página não tem formulário de e-mail"}
    usar_caixa = CX.pronta() is None and post_id
    if usar_caixa:
        criado = CX.criar(post_id)
        if item is not None:
            item["caixa"] = {**criado, "criado": time.time()}
        endereco = criado["endereco"]
        time.sleep(5)  # a regra nova leva alguns segundos para valer
    else:
        endereco = N.segredo("GMAIL_ADDRESS")
        if not endereco:
            return {"ok": False, "motivo": "sem caixa do agente e sem Gmail configurado"}
    inicio = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)
    if not enviar_formulario(form, endereco):
        return {"ok": False, "motivo": "o formulário recusou o envio", "endereco": endereco}
    dominio = urllib.parse.urlsplit(link).hostname or ""
    dominio = ".".join(dominio.split(".")[-2:])
    limite = time.time() + espera
    clicados: set = set()
    while time.time() < limite:
        recebidos = (CX.mensagens(endereco, com_anexos=True) if usar_caixa
                     else (emails_desde(inicio, dominio) or emails_desde(inicio)))
        guardados = guardar_anexos(root, recebidos, endereco, post_url)
        if guardados:
            if usar_caixa:
                CX.limpar(endereco)
            return {"ok": True, "material": guardados[0], "anexos": guardados, "endereco": endereco}
        confirmar, material = links_do_material(recebidos)
        for u in confirmar:
            if u not in clicados:
                clicados.add(u)
                try:
                    N.abrir(u)
                except Exception:
                    pass
        for u in material:
            r = guardar_material(root, u, post_url)
            if r["ok"]:
                if usar_caixa:
                    CX.limpar(endereco)
                return {"ok": True, "material": r["path"], "link": u, "endereco": endereco}
        time.sleep(15)
    return {"ok": False, "motivo": f"nenhum e-mail com o material em {espera} s", "endereco": endereco}


def guardar_anexos(root: Path, mensagens: list[dict], endereco: str, post_url: str) -> list[str]:
    """Guarda no raw/ os anexos dos e-mails (PDF, Word, texto, imagem), ligados ao post. Devolve os caminhos."""
    import fetch_source as F  # tarde: o fetch_source importa os conectores
    caminhos = []
    for m in mensagens:
        for a in m.get("anexos_dados") or []:
            origem = f"email:{endereco}/{a['nome']}"
            code, out = F.guardar_arquivo(Path(root), a["nome"], a["dados"], a["tipo"], origem, veio_de=post_url)
            if code == 0 and out.get("path"):
                caminhos.append(out["path"])
    return caminhos


def apagar_enderecos_vencidos(estado: dict) -> list[str]:
    """Apaga os endereços da caixa com mais de N dias (padrão 7). Devolve os apagados."""
    dias = CX.config().get("dias_do_endereco", 7)
    apagados = []
    for it in estado.values():
        c = it.get("caixa")
        if c and c.get("regra") and not c.get("apagado") and time.time() - c.get("criado", 0) > dias * 86400:
            try:
                CX.apagar(c["regra"])
                c["apagado"] = time.time()
                apagados.append(c["endereco"])
            except RuntimeError:
                pass
    return apagados


def main() -> int:
    import argparse
    import wikilib as W
    ap = argparse.ArgumentParser(description="Post isca do X: classifica, responde, lê a DM e guarda o material.")
    ap.add_argument("--wiki")
    ap.add_argument("--posts", help="JSON de entrada.py salvos (o campo 'novos'); sem ele, lista os salvos novos")
    ap.add_argument("--autorizar-gmail", action="store_true", help="autoriza a leitura do Gmail no navegador")
    ap.add_argument("--importar-gmail", help="arquivo de um token do Gmail já autorizado")
    ap.add_argument("--so-classificar", action="store_true", help="só mostra quais posts são isca, sem agir")
    a = ap.parse_args()
    if a.autorizar_gmail:
        print(json.dumps({"ok": True, "mensagens_na_caixa": autorizar_gmail()}))
        return 0
    if a.importar_gmail:
        print(json.dumps({"ok": True, "mensagens_na_caixa": importar_token_gmail(a.importar_gmail)}))
        return 0
    root = W.wiki_root(a.wiki)
    if a.posts:
        dados = json.loads(Path(a.posts).read_text(encoding="utf-8"))
        posts = dados.get("novos", dados) if isinstance(dados, dict) else dados
    else:
        posts = E.listar(root, "salvos")["novos"]
    if a.so_classificar:
        print(json.dumps([{**p, "isca": classificar(p.get("texto", ""))} for p in posts if classificar(p.get("texto", ""))],
                         ensure_ascii=False, indent=2))
        return 0
    print(json.dumps(rodada(root, posts), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
