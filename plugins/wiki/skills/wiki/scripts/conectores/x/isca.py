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
O Gmail é lido por IMAP com senha de app: GMAIL_ADDRESS e GMAIL_APP_PASSWORD no ambiente.
"""
from __future__ import annotations

import datetime as dt
import email
import imaplib
import json
import os
import re
import sys
import time
import urllib.parse
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402
from conectores.x import entrada as E  # noqa: E402

ASPAS = "[\"'“”‘’«»`*]?"
PEDIDOS = [rf"(?i)\b(?:comment|reply(?:\s+with)?|drop|type|say|dm\s+me)\s+{ASPAS}([A-Za-z0-9À-ÿ_-]{{2,30}}){ASPAS}",
           rf"(?i)\b(?:comenta|comente|comentem|responde|responda|respondam|escreve|escreva|digita|digite)"
           rf"\s+(?:aqui\s+)?{ASPAS}([A-Za-z0-9À-ÿ_-]{{2,30}}){ASPAS}"]
NAO_E_PALAVRA = {"below", "here", "it", "this", "the", "a", "an", "and", "your", "with", "if", "aqui", "abaixo",
                 "embaixo", "que", "e", "o", "a", "com", "se", "sua", "seu"}
URL_RE = re.compile(r"https?://[^\s<>()\"']+")


# ---------------------------------------------------------------- 1. classificar
def classificar(texto: str) -> dict | None:
    """{'palavra': 'AGENT', 'trecho': '...'} quando o post pede um comentário para mandar algo; senão None."""
    for padrao in PEDIDOS:
        for m in re.finditer(padrao, texto or ""):
            palavra = m.group(1).strip("-_")
            if palavra.lower() not in NAO_E_PALAVRA:
                ini = max(0, m.start() - 60)
                return {"palavra": palavra, "trecho": (texto[ini:m.end() + 60]).strip()}
    return None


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


# ---------------------------------------------------------------- Gmail (IMAP, senha de app)
def emails_desde(desde: dt.datetime, remetente_dominio: str | None = None) -> list[dict]:
    """[{'de', 'assunto', 'quando', 'links'}] dos e-mails chegados depois de `desde`."""
    caixa = imaplib.IMAP4_SSL("imap.gmail.com")
    try:
        caixa.login(os.environ["GMAIL_ADDRESS"], os.environ["GMAIL_APP_PASSWORD"])
        caixa.select("INBOX", readonly=True)
        criterio = f'(SINCE "{desde.strftime("%d-%b-%Y")}")'
        if remetente_dominio:
            criterio = f'(SINCE "{desde.strftime("%d-%b-%Y")}" FROM "{remetente_dominio}")'
        _, ids = caixa.search(None, criterio)
        saida = []
        for i in (ids[0].split() if ids and ids[0] else [])[-30:]:
            _, dados = caixa.fetch(i, "(RFC822)")
            msg = email.message_from_bytes(dados[0][1])
            try:
                quando = parsedate_to_datetime(msg.get("Date"))
            except (TypeError, ValueError):
                continue
            if quando.timestamp() < desde.timestamp():
                continue
            corpo = ""
            for parte in msg.walk():
                if parte.get_content_type() in ("text/plain", "text/html"):
                    corpo += (parte.get_payload(decode=True) or b"").decode(parte.get_content_charset() or "utf-8",
                                                                            errors="replace")
            links = [u.rstrip(".,;:!?)\"'") for u in URL_RE.findall(corpo)]
            saida.append({"de": msg.get("From", ""), "assunto": msg.get("Subject", ""), "quando": quando.isoformat(),
                          "links": list(dict.fromkeys(links))})
        return saida
    finally:
        try:
            caixa.logout()
        except Exception:
            pass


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
    for p in posts:
        pedido = classificar(p.get("texto", ""))
        if not pedido:
            continue
        item = estado.setdefault(p["id"], {"url": p["url"], "autor": p.get("autor", ""), "palavra": pedido["palavra"],
                                           "trecho": pedido["trecho"], "acoes": [], "estado": "promessa"})
        if "respondido_em" not in item:
            if N.ligado("x", "isca.responder"):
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
            if N.ligado("x", "isca.cadastrar_email") and os.environ.get("GMAIL_ADDRESS"):
                cadastro = cadastrar_e_buscar(root, link, it["url"], espera_email)
                it["acoes"].append({"quando": _agora(), "acao": "cadastro", **cadastro})
                if cadastro.get("material"):
                    it["material"], it["estado"] = cadastro["material"], "material_guardado"
                    break
        else:
            it["estado"] = "link_sem_material"
    _gravar(arq, estado)
    return {"classificados": feito, "estados": {i: it["estado"] for i, it in estado.items()}}


def cadastrar_e_buscar(root: Path, link: str, post_url: str, espera: int = 180) -> dict:
    """Preenche o formulário de e-mail da página, espera o e-mail, confirma e guarda o material."""
    try:
        html = N.abrir(link).decode("utf-8", errors="replace")
    except Exception as e:
        return {"ok": False, "motivo": f"não abriu a página: {e}"}
    form = formulario_de_email(html, link)
    if not form:
        return {"ok": False, "motivo": "a página não tem formulário de e-mail"}
    inicio = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)
    if not enviar_formulario(form, os.environ["GMAIL_ADDRESS"]):
        return {"ok": False, "motivo": "o formulário recusou o envio"}
    dominio = urllib.parse.urlsplit(link).hostname or ""
    dominio = ".".join(dominio.split(".")[-2:])
    limite = time.time() + espera
    while time.time() < limite:
        confirmar, material = links_do_material(emails_desde(inicio, dominio) or emails_desde(inicio))
        for u in confirmar:
            try:
                N.abrir(u)
            except Exception:
                pass
        for u in material:
            r = guardar_material(root, u, post_url)
            if r["ok"]:
                return {"ok": True, "material": r["path"], "link": u}
        time.sleep(15)
    return {"ok": False, "motivo": f"nenhum e-mail com o material em {espera} s"}


def main() -> int:
    import argparse
    import wikilib as W
    ap = argparse.ArgumentParser(description="Post isca do X: classifica, responde, lê a DM e guarda o material.")
    ap.add_argument("--wiki")
    ap.add_argument("--posts", help="JSON de entrada.py salvos (o campo 'novos'); sem ele, lista os salvos novos")
    ap.add_argument("--so-classificar", action="store_true", help="só mostra quais posts são isca, sem agir")
    a = ap.parse_args()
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
