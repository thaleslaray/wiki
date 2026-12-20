"""Caixa de e-mail do agente: um endereço por post isca, sem usar o e-mail pessoal do dono.

Como funciona (Cloudflare, grátis):
  1. criar(post_id)   cria a regra isca-<id>@<domínio> → Worker "wiki-caixa" no Email Routing (pelo `cf`)
  2. o formulário do material recebe esse endereço
  3. o Worker guarda cada e-mail que chega (bruto, no KV) por 30 dias
  4. mensagens(endereço)   o conector pede ao Worker (com a chave CAIXA_EMAIL_TOKEN do cofre) e lê aqui
  5. limpar(endereço)      apaga os e-mails depois que o material (link ou anexo) entrou no wiki
  6. apagar(regra)         apaga o endereço depois de N dias: o que chegar depois volta como inexistente

Configuração em ~/.config/wiki/conectores.json:
  {"x": {"caixa": {"url": "https://wiki-caixa.<conta>.workers.dev", "dominio": "exemplo.com",
                   "worker": "wiki-caixa", "dias_do_endereco": 7}}}
O código do Worker está em caixa-cloudflare/ (publicar com `npx cf deploy`).
"""
from __future__ import annotations

import base64
import email
import email.policy
import html
import json
import re
import shutil
import subprocess
import urllib.parse
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402

URL_RE = re.compile(r"https?://[^\s<>()\"']+")


def config() -> dict:
    return N.config("x").get("caixa", {})


def pronta() -> str | None:
    """Por que a caixa não pode ser usada aqui, ou None."""
    c = config()
    if not c.get("url") or not c.get("dominio"):
        return "caixa não configurada (x.caixa em conectores.json)"
    if not N.segredo("CAIXA_EMAIL_TOKEN"):
        return "falta a chave CAIXA_EMAIL_TOKEN no cofre"
    return None


def _cf(*args: str) -> dict:
    r = subprocess.run([shutil.which("cf") or "cf", *args], capture_output=True, text=True, timeout=90, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"cf falhou: {N.SEG.mascarar(r.stderr or r.stdout)[-300:]}")
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {}


def endereco(post_id: str) -> str:
    return f"isca-{post_id}@{config()['dominio']}"


def criar(post_id: str) -> dict:
    """Cria o endereço isca-<id>@domínio apontando para o Worker. Devolve {'endereco', 'regra'}."""
    end = endereco(post_id)
    d = _cf("email-routing", "rules", "create", "--zone", config()["dominio"], "--name", f"wiki isca {post_id}",
            "--matchers", json.dumps([{"type": "literal", "field": "to", "value": end}]),
            "--actions", json.dumps([{"type": "worker", "value": [config().get("worker", "wiki-caixa")]}]))
    regra = d.get("id") or (d.get("result") or {}).get("id") or d.get("tag") or (d.get("result") or {}).get("tag")
    return {"endereco": end, "regra": regra}


def apagar(regra: str) -> None:
    _cf("email-routing", "rules", "delete", regra, "--zone", config()["dominio"], "--force")


def _pedir(caminho: str, metodo: str = "GET") -> dict:
    req = urllib.request.Request(config()["url"].rstrip("/") + caminho, method=metodo,
                                 headers={"Authorization": f"Bearer {N.segredo('CAIXA_EMAIL_TOKEN')}",
                                          "User-Agent": "wiki-caixa"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def _local(end: str) -> str:
    return end.split("@")[0].lower()


_EMBRULHOS = {"www.google.com": "q", "google.com": "q", "l.facebook.com": "u", "lm.facebook.com": "u",
              "l.instagram.com": "u", "out.reddit.com": "url"}


def desembrulhar(url: str) -> str:
    """Tira o redirecionamento que alguns remetentes põem em volta do link (google.com/url?q=...)."""
    url = html.unescape(url)
    partes = urllib.parse.urlsplit(url)
    chave = _EMBRULHOS.get(partes.hostname or "")
    if chave and partes.path in ("/url", "/l.php", "/"):
        alvo = urllib.parse.parse_qs(partes.query).get(chave, [""])[0]
        if alvo.startswith("http"):
            return alvo
    return url


def ler_bruto(bruto: bytes) -> dict:
    """De, assunto, data, texto e links de um e-mail bruto (biblioteca padrão)."""
    msg = email.message_from_bytes(bruto, policy=email.policy.default)
    texto, links = "", []
    for parte in msg.walk():
        tipo = parte.get_content_type()
        if tipo not in ("text/plain", "text/html") or parte.is_attachment():
            continue
        try:
            conteudo = parte.get_content()
        except (LookupError, ValueError):
            continue
        if tipo == "text/html":
            links += [html.unescape(u) for u in re.findall(r'href=["\']([^"\']+)', conteudo, re.I)]
            conteudo = re.sub(r"<[^>]+>", " ", conteudo)
        texto += html.unescape(conteudo) + "\n"
        links += URL_RE.findall(conteudo)
    links = [desembrulhar(u.rstrip(".,;:!?)\"'")) for u in links if u.startswith("http")]
    anexos = [p.get_filename() for p in msg.iter_attachments() if p.get_filename()]
    return {"de": str(msg.get("From", "")), "assunto": str(msg.get("Subject", "")), "quando": str(msg.get("Date", "")),
            "texto": re.sub(r"\s+\n", "\n", texto).strip(), "links": list(dict.fromkeys(links)), "anexos": anexos}


def anexos_do_bruto(bruto: bytes) -> list[dict]:
    """Os anexos de um e-mail bruto: [{'nome', 'tipo', 'dados'}] (bytes), sem imagens de assinatura minúsculas."""
    msg = email.message_from_bytes(bruto, policy=email.policy.default)
    saida = []
    for parte in msg.iter_attachments():
        dados = parte.get_payload(decode=True) or b""
        tipo = parte.get_content_type()
        if not dados or (tipo.startswith("image/") and len(dados) < 5000):  # logos e ícones de assinatura
            continue
        saida.append({"nome": parte.get_filename() or f"anexo.{tipo.split('/')[-1]}", "tipo": tipo, "dados": dados})
    return saida


def mensagens(end: str, com_anexos: bool = False) -> list[dict]:
    """Os e-mails que chegaram ao endereço, já lidos (sem os brutos). Com com_anexos, cada um traz
    'anexos_dados' com os bytes dos anexos."""
    d = _pedir(f"/caixa/{_local(end)}")
    saida = []
    for m in d.get("mensagens", []):
        bruto = base64.b64decode(m["bruto_base64"])
        lido = ler_bruto(bruto)
        if com_anexos:
            lido["anexos_dados"] = anexos_do_bruto(bruto)
        saida.append(lido)
    return saida


def limpar(end: str) -> int:
    return int(_pedir(f"/caixa/{_local(end)}", "DELETE").get("apagadas", 0))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Caixa de e-mail do agente (Cloudflare).")
    ap.add_argument("acao", choices=["pronta", "criar", "ler", "limpar", "apagar"])
    ap.add_argument("valor", nargs="?", help="post_id (criar), endereço (ler, limpar) ou regra (apagar)")
    a = ap.parse_args()
    if a.acao == "pronta":
        print(json.dumps({"pronta": pronta() is None, "motivo": pronta()}, ensure_ascii=False))
    elif a.acao == "criar":
        print(json.dumps(criar(a.valor), ensure_ascii=False))
    elif a.acao == "ler":
        print(json.dumps(mensagens(a.valor), ensure_ascii=False, indent=2))
    elif a.acao == "limpar":
        print(json.dumps({"apagadas": limpar(a.valor)}))
    else:
        apagar(a.valor)
        print(json.dumps({"ok": True}))
