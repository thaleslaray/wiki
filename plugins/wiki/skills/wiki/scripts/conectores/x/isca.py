"""Conector do X: o post isca ("comenta EU QUERO que eu mando o link").

Reescrito a partir das peças do X Curator do dono, só com o que alimenta o wiki:
  1. classificar   reconhece o pedido no texto do post (comment X, comenta X, responde X...)
  2. o comentário  quem comenta é o dono, à mão. A API paga por uso do X recusa resposta em post de quem não
                   mencionou a conta (403 desde 2026), e também não segue nem curte. O conector anota em
                   `pede_ao_dono` o que falta: comentar a palavra, seguir o autor, curtir.
  3. ler a DM      procura nas DMs o link que o autor mandou       (opção x:isca.ler_dm)
  4. material      abre o link (t.co incluso) e guarda no raw/ como fonte ligada ao post
  5. cadastro      se a página pede e-mail: preenche com o e-mail do dono, lê o Gmail, confirma a
                   inscrição e guarda o material                   (opção x:isca.cadastrar_email)
As duas opções agem em nome do dono e começam desligadas em ~/.config/wiki/conectores.json:
  {"x": {"isca": {"ler_dm": true, "cadastrar_email": true}}}
O andamento de cada post fica em <wiki>/.wiki/x-isca.json; cada ação é registrada lá.
O Gmail é lido pela API, só leitura: GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET e GMAIL_ADDRESS no ambiente e o token no
cofre do wiki (GMAIL_OAUTH_TOKEN) (quem já autorizou em outro projeto usa `isca.py --importar-gmail ARQUIVO`).
"""
from __future__ import annotations

import datetime as dt
import base64
import email.utils
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402
from conectores.x import caixa as CX  # noqa: E402
from conectores.x import chat as CH  # noqa: E402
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


# ---------------------------------------------------------------- 2. o que só o dono faz, e 3. DM
def _pedir_ao_dono(item: dict) -> None:
    """Anota o que só o dono pode fazer no X: comentar a palavra e, se o post exige, seguir o autor e curtir.
    A API paga por uso não deixa: resposta só em post que menciona a conta ("You can only reply to or quote
    posts where you are mentioned or are the author"), e seguir e curtir saíram dela em 20/04/2026."""
    falta = [f'comentar "{item["palavra"]}"'] + ([f"seguir @{item['autor']}"] if item.get("exige_seguir") else []) + \
            (["curtir o post"] if item.get("exige_curtir") else [])
    if item.get("pede_ao_dono") != falta:
        item["pede_ao_dono"] = falta
        item["acoes"].append({"quando": _agora(), "acao": "pediu ao dono", "o_que": falta})


def dms_com_links(desde: str | None = None, autores: dict | None = None) -> list[dict]:
    """As DMs recebidas com link, dos autores dados ({id: '@'}): [{'de': '@', 'quando': iso, 'links': [...]}].
    Lê pelo chat novo do X (cifrado), uma conversa por autor; `/2/dm_events` não mostra mais essas conversas."""
    saida = []
    for autor_id, nome in (autores or {}).items():
        for m in CH.mensagens(autor_id):
            if m["minha"] or not m["links"] or (desde and m["quando"] < desde):
                continue
            saida.append({"de": nome.lower(), "quando": m["quando"], "links": m["links"]})
    return saida


def _autores(pendentes: dict) -> dict:
    """{id do autor: '@'} dos posts que esperam DM; busca o id de quem ainda não tem (US$ 0,010 por pessoa)."""
    saida = {}
    for it in pendentes.values():
        nome = it.get("autor", "")
        if not it.get("autor_id") and nome:
            try:
                it["autor_id"] = E.api(f"/users/by/username/{nome}")["data"]["id"]
            except Exception:
                continue
        if it.get("autor_id"):
            saida[it["autor_id"]] = nome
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


ENCURTADORES = {"t.co", "bit.ly", "lnkd.in", "tinyurl.com", "buff.ly", "ow.ly", "rebrand.ly"}
PEDE_EMAIL = re.compile(r"subscribe to (keep|continue) reading|leave your e-?mail|enter your e-?mail (address )?to|"
                        r"(get|unlock|access|download)[^.<]{0,40}(with|by entering) your e-?mail|"
                        r"deixe (o )?seu e-?mail|digite (o )?seu e-?mail|informe (o )?seu e-?mail|"
                        r"cadastre(-se)? para (ler|receber|baixar|continuar)", re.I)


def endereco_final(link: str) -> str:
    """O destino de um link encurtado (t.co, bit.ly...); os outros voltam como vieram."""
    if (urllib.parse.urlsplit(link).hostname or "").lower() not in ENCURTADORES:
        return link
    try:
        req = urllib.request.Request(link, headers={"User-Agent": N.UA})
        with N.pedir(req, 25) as r:
            return r.geturl()
    except Exception:
        return link


def pede_email(html: str, url_pagina: str) -> bool:
    """A página esconde o material atrás de um e-mail: tem formulário de e-mail E diz que é preciso deixá-lo.
    Caixa de boletim no rodapé, sem esse aviso, não conta."""
    return bool(formulario_de_email(html, url_pagina)) and bool(PEDE_EMAIL.search(re.sub(r"<[^>]+>", " ", html or "")))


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


# ---------------------------------------------------------------- texto que a página já traz, escondido atrás do pedido
_BLOCOS = {"paragraph", "heading", "bulletList", "orderedList", "codeBlock", "blockquote"}


def _pm_linha(no: dict) -> str:
    """O texto corrido de um nó (ProseMirror/Tiptap), com negrito, código e links em markdown."""
    if no.get("type") == "text":
        t = no.get("text", "")
        for m in no.get("marks") or []:
            if m.get("type") == "code":
                t = f"`{t}`"
            elif m.get("type") == "bold" and t.strip():
                t = f"**{t.strip()}**" + (" " if t.endswith(" ") else "")
            elif m.get("type") == "link" and (m.get("attrs") or {}).get("href"):
                t = f"[{t}]({m['attrs']['href']})"
        return t
    if no.get("type") == "hardBreak":
        return "\n"
    return "".join(_pm_linha(f) for f in no.get("content") or [])


def _pm_md(no: dict, saida: list) -> None:
    tipo, attrs, filhos = no.get("type"), no.get("attrs") or {}, no.get("content") or []
    if tipo == "paragraph":
        saida.append(_pm_linha(no).strip())
    elif tipo == "heading":
        saida.append("#" * int(attrs.get("level") or 2) + " " + _pm_linha(no).strip())
    elif tipo in ("bulletList", "orderedList"):
        saida.append("\n".join(f"{'-' if tipo == 'bulletList' else f'{n}.'} {_pm_linha(li).strip()}"
                               for n, li in enumerate(filhos, 1)))
    elif tipo == "codeBlock":
        codigo = _pm_linha(no) or re.sub(r"<[^>]+>", "", str((attrs.get("data") or {}).get("highlighted_code") or ""))
        saida.append("```\n" + codigo.strip("\n") + "\n```")
    elif tipo == "blockquote":
        saida.append("\n".join("> " + linha for linha in _pm_linha(no).strip().splitlines()))
    elif tipo == "horizontalRule":
        saida.append("---")
    elif tipo == "button" and attrs.get("href"):
        saida.append(f"[{_pm_linha(no).strip() or attrs['href']}]({attrs['href']})")
    elif tipo in ("imageBlock", "image") and attrs.get("src") and "sponsor_text" not in attrs:
        saida.append(f"![{attrs.get('alt') or ''}]({attrs['src']})")
    elif tipo == "subscriberBreak":
        saida.append("<!-- daqui para baixo a página pede o e-mail -->")
    else:
        for f in filhos:
            _pm_md(f, saida)


def texto_embutido(html: str) -> str:
    """O artigo inteiro, quando a página já o manda dentro do próprio HTML (em JSON, formato ProseMirror/Tiptap)
    e só o esconde na tela atrás do pedido de e-mail; é o caso do beehiiv. Sem isso, ''."""
    melhor: tuple[int, dict | None] = (0, None)

    def anda(o):
        nonlocal melhor
        if isinstance(o, dict):
            filhos = o.get("content")
            if o.get("type") == "doc" and isinstance(filhos, list):
                n = sum(1 for f in filhos if isinstance(f, dict) and f.get("type") in _BLOCOS)
                if n > melhor[0]:
                    melhor = (n, o)
            for v in o.values():
                anda(v)
        elif isinstance(o, list):
            for v in o:
                anda(v)

    for m in re.finditer(r"<script[^>]*>", html or ""):
        resto = html[m.end():m.end() + 200]
        inicio = re.match(r"\s*(?:window\.[\w$.]+\s*=\s*)?(?=[{\[])", resto)
        if not inicio:
            continue
        try:
            dados, _ = json.JSONDecoder().raw_decode(html, m.end() + inicio.end())
        except ValueError:
            continue
        anda(dados)
    if melhor[0] < 5:  # menos que isso é rodapé, menu ou janela de cadastro
        return ""
    saida: list = []
    _pm_md(melhor[1], saida)
    return "\n\n".join(b for b in saida if b.strip()) + "\n"


def guardar_texto_embutido(root: Path, link: str, post_url: str, minimo: int = 0) -> dict:
    """Guarda como fonte o texto inteiro que a página traz embutido. `minimo`: só vale se for maior que a prévia."""
    import fetch_source as F
    try:
        html = N.abrir(link).decode("utf-8", errors="replace")
    except Exception as e:
        return {"ok": False, "error": f"não abriu a página: {e}"}
    texto = texto_embutido(html)
    if len(texto) <= minimo:
        return {"ok": False, "error": "a página não traz o texto inteiro"}
    titulo = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    titulo = re.sub(r"\s+", " ", titulo.group(1)).strip() if titulo else ""
    corpo = (f"# {titulo}\n\n" if titulo else "") + F.wrap_long_lines(texto)
    code, out = F._save(Path(root), link, corpo, F.default_name(link, titulo) + "-inteiro", "articles", ".md",
                        "texto embutido na página", None, False, {"completa": True}, post_url)
    return {"ok": code == 0, **{k: out.get(k) for k in ("path", "method", "chars")}}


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
    """[{'de', 'assunto', 'quando', 'links'}] dos e-mails chegados depois de `desde` (até 30).
    Com `remetente_dominio`, só os de quem escreve por ele (ou um subdomínio): o from: do Gmail também
    casa com o nome que o remetente escolhe, então o endereço é conferido aqui."""
    busca = f"after:{int(desde.timestamp())}" + (f" from:{remetente_dominio}" if remetente_dominio else "")
    lista = _gmail("/messages", {"q": busca, "maxResults": 30}).get("messages") or []
    saida = []
    for m in lista:
        msg = _gmail(f"/messages/{m['id']}", {"format": "full"})
        cab = {h["name"].lower(): h["value"] for h in (msg.get("payload") or {}).get("headers", [])}
        if remetente_dominio:
            dono = email.utils.parseaddr(cab.get("from", ""))[1].rpartition("@")[2].lower()
            if dono != remetente_dominio and not dono.endswith("." + remetente_dominio):
                continue
        corpo = _partes(msg.get("payload") or {})
        links = [u.rstrip(".,;:!?)\"'") for u in URL_RE.findall(html.unescape(corpo))]
        saida.append({"de": cab.get("from", ""), "assunto": cab.get("subject", ""),
                      "quando": dt.datetime.fromtimestamp(int(msg.get("internalDate", 0)) / 1000,
                                                          dt.timezone.utc).isoformat(),
                      "links": list(dict.fromkeys(links))})
    return saida


def dominio_base(host: str) -> str:
    """O domínio de quem é a página: news.exemplo.com -> exemplo.com; www.loja.com.br -> loja.com.br."""
    partes = host.lower().rstrip(".").split(".")
    duplo = len(partes) > 2 and len(partes[-1]) == 2 and partes[-2] in ("com", "co", "net", "org", "gov", "edu")
    return ".".join(partes[-3 if duplo else -2:])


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


def _pede_email(link: str) -> bool:
    try:
        final = endereco_final(link)
        return pede_email(N.abrir(final).decode("utf-8", errors="replace"), final)
    except Exception:
        return False


def rodada(root: Path, posts: list[dict], espera_email: int = 180) -> dict:
    """Uma rodada do post isca para os posts salvos (de entrada.listar). Devolve o que aconteceu.
    O conector não comenta: reconhece o post, anota o que o dono precisa fazer e espera a DM do autor."""
    arq, estado = _estado(root)
    feito = []
    idade_max = (N.config("x").get("isca") or {}).get("idade_maxima_dias", 7)  # promessa velha não é mais cumprida
    for p in posts:
        pedido = classificar(p.get("texto", ""))
        if not pedido:
            continue
        novo = p["id"] not in estado
        item = estado.setdefault(p["id"], {"url": p["url"], "autor": p.get("autor", ""), "palavra": pedido["palavra"],
                                           "trecho": pedido["trecho"], "acoes": [], "estado": "esperando_dm"})
        item.setdefault("data", p.get("data", ""))
        if p.get("autor_id"):
            item.setdefault("autor_id", p["autor_id"])
        item["exige_seguir"], item["exige_curtir"] = pedido["exige_seguir"], pedido["exige_curtir"]
        idade = _idade_em_dias(item["data"])
        if novo and idade is not None and idade > idade_max:
            item["estado"] = "antigo"
            item["acoes"].append({"quando": _agora(), "acao": "pulou",
                                  "motivo": f"post de {int(idade)} dias; o limite é {idade_max}"})
        elif item["estado"] == "esperando_dm":
            _pedir_ao_dono(item)
        feito.append(p["id"])
    for it in estado.values():  # quem esperou demais para de gastar leitura de DM
        idade = _idade_em_dias(it.get("data", ""))
        if it.get("estado") == "esperando_dm" and idade is not None and idade > idade_max:
            it["estado"] = "sem_dm"
            it["acoes"].append({"quando": _agora(), "acao": "desistiu", "motivo": f"sem DM do autor em {idade_max} dias"})
    pendentes = {i: it for i, it in estado.items() if it.get("estado") == "esperando_dm"}
    if pendentes and N.ligado("x", "isca.ler_dm"):
        desde = min(it.get("data") or "" for it in pendentes.values()) or None
        try:
            dms = dms_com_links(desde, _autores(pendentes))
        except Exception as e:  # a rodada continua e o estado é gravado mesmo se o X recusar
            dms = []
            for it in pendentes.values():
                it["acoes"].append({"quando": _agora(), "acao": "não leu a DM", "motivo": f"{type(e).__name__}: {e}"[:160]})
        for dm in dms:
            for i, it in pendentes.items():
                if dm["de"] and dm["de"] == it.get("autor", "").lower() and it["estado"] == "esperando_dm" \
                        and dm["quando"] >= (it.get("data") or ""):
                    it["dm"] = dm
                    it["acoes"].append({"quando": _agora(), "acao": "leu a DM", "links": dm["links"]})
                    it["estado"] = "com_link"
    for i, it in estado.items():
        if it.get("estado") != "com_link":
            continue
        for link in it["dm"]["links"]:
            r = guardar_material(root, link, it["url"])
            previa = r["ok"] and _pede_email(link)  # baixou, mas a página corta o material e pede e-mail
            it["acoes"].append({"quando": _agora(), "acao": "baixou", "link": link, **r,
                                **({"so_a_previa": True} if previa else {})})
            if r["ok"] and not previa:
                it["material"] = r["path"]
                it["estado"] = "material_guardado"
                break
            if previa:
                it["previa"] = r["path"]
            if N.ligado("x", "isca.cadastrar_email") and (CX.pronta() is None or N.segredo("GMAIL_ADDRESS")):
                tam = len(Path(r["path"]).read_text(encoding="utf-8", errors="replace")) if previa else None
                cadastro = cadastrar_e_buscar(root, link, it["url"], espera_email, it, i, previa=tam)
                it["acoes"].append({"quando": _agora(), "acao": "cadastro", **cadastro})
                if cadastro.get("material"):
                    it["material"], it["estado"] = cadastro["material"], "material_guardado"
                    break
        else:
            # ficou só com a prévia: o dono vê que falta o resto, em vez de achar que está completo
            it["estado"] = "so_a_previa" if it.get("previa") else "link_sem_material"
            if it.get("previa"):
                it["material"] = it["previa"]
    vencidos = apagar_enderecos_vencidos(estado) if CX.pronta() is None else []
    _gravar(arq, estado)
    return {"classificados": feito, "enderecos_apagados": vencidos, "estados": {i: it["estado"] for i, it in estado.items()}}


def cadastrar_e_buscar(root: Path, link: str, post_url: str, espera: int = 180, item: dict | None = None,
                       post_id: str = "", previa: int | None = None) -> dict:
    """Preenche o formulário de e-mail da página, espera o e-mail, confirma e guarda o material.

    Usa a caixa do agente (um endereço só para este post, ver caixa.py) quando ela está pronta; senão, o
    Gmail do dono (só leitura). O endereço usado fica anotado em `item['caixa']`."""
    link = endereco_final(link)
    try:
        html = N.abrir(link).decode("utf-8", errors="replace")
    except Exception as e:
        return {"ok": False, "motivo": f"não abriu a página: {e}"}
    form = formulario_de_email(html, link)
    if not form:
        return {"ok": False, "motivo": "a página não tem formulário de e-mail"}
    usar_caixa = CX.pronta() is None and post_id
    if usar_caixa:
        if item is not None and (item.get("caixa") or {}).get("endereco"):
            endereco = item["caixa"]["endereco"]  # segunda tentativa do mesmo post: o endereço já existe
        else:
            try:
                criado = CX.criar(post_id)
            except Exception as e:
                return {"ok": False, "motivo": f"não criou o endereço: {e}"[:200]}
            if item is not None:
                item["caixa"] = {**criado, "criado": time.time()}
            endereco = criado["endereco"]
            # a regra nova demora a valer: e-mail que chega antes cai na regra geral do domínio (medido em
            # 19/12/2026: com 10 s não valia, com 60 s valia)
            time.sleep(CX.config().get("espera_da_regra", 60))
    else:
        endereco = N.segredo("GMAIL_ADDRESS")
        if not endereco:
            return {"ok": False, "motivo": "sem caixa do agente e sem Gmail configurado"}
    inicio = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)
    if not enviar_formulario(form, endereco):
        return {"ok": False, "motivo": "o formulário recusou o envio", "endereco": endereco}
    if previa is not None:  # página de "cadastre-se para continuar lendo": o resto do texto vem nela mesma
        inteiro = guardar_texto_embutido(root, link, post_url, minimo=previa)
        if inteiro["ok"]:
            if usar_caixa:
                CX.limpar(endereco)
            return {"ok": True, "material": inteiro["path"], "link": link, "endereco": endereco,
                    "como": "texto da própria página, depois do cadastro"}
    dominio = dominio_base(urllib.parse.urlsplit(link).hostname or "")
    limite = time.time() + espera
    clicados: set = set()
    while time.time() < limite:
        recebidos = (CX.mensagens(endereco, com_anexos=True) if usar_caixa
                     else emails_desde(inicio, dominio))  # nunca o resto da caixa do dono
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
