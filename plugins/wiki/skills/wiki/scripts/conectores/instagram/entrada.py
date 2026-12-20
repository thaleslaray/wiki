#!/usr/bin/env python3
"""Os posts que o dono salva no Instagram, lidos pelo Chrome dele.

Não existe API oficial para os salvos. O jeito é o mesmo da página "Salvos": um pedido ao endereço interno
`/api/v1/feed/saved/posts/` (ou `/api/v1/feed/collection/<id>/posts/`, para uma coleção), feito de dentro da
aba do Instagram no Chrome em que o dono já está logado (pelo opencli). Ideia e números tirados do
instagram-mcp (YoppaV), que é o mais cuidadoso dos projetos lidos (pesquisa de 20/12/2026).

Cuidados, porque isso vai contra os termos do Instagram:
- nasce desligado: só roda com `instagram.salvos.ler_pelo_chrome: true` em ~/.config/wiki/conectores.json;
- pede só o que é novo: os salvos vêm do mais recente para o mais antigo, e ele para no primeiro já visto;
- até 3 páginas por rodada (21 posts cada), com 3 a 6,5 s entre elas;
- no primeiro aviso (429, "espere alguns minutos", pedido de login ou de confirmar que é você) ele para,
  não tenta de novo por 12 horas (dobra a cada aviso seguido, até 72) e deixa o aviso para a revisão;
- na primeira rodada não traz nada: marca o que já está salvo como visto. Os antigos entram pela
  exportação oficial (`exportacao.py`), sem pedido nenhum ao Instagram.

  listar(root, tipo="salvos", maximo=None, marcar=True) -> {"novos": [...], "quantos", "parou", ...}
  entrada.py salvos [--lista ARQ] [--nao-marcar]    lista os novos
  entrada.py colecao URL                            passa a ler só essa coleção (o link dela no navegador)
  entrada.py colecao --todos                        volta a ler todos os salvos
  entrada.py estado                                 o que ele lembra (vistos, bloqueio, última rodada)
"""
from __future__ import annotations

import datetime as dt
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402

NOME = "instagram"
OPCAO = "salvos.ler_pelo_chrome"
TIPOS = ("salvos",)  # o Instagram não lista as curtidas do dono; a exportação tem outra entrada (exportacao.py)
SESSAO = "wiki-instagram"
INICIO = "https://www.instagram.com/"
APP_ID = "936619743392459"  # o mesmo que a página do Instagram manda (reserva quando a página não diz)
BLOQUEIO_RE = re.compile(r"checkpoint_required|challenge_required|login_required|feedback_required|"
                         r"wait a few minutes|try again later|rate limit", re.I)


class Bloqueio(Exception):
    """O Instagram avisou (limite, login ou confirmação). `tipo`: limite | login | confirmar."""

    def __init__(self, tipo: str, motivo: str):
        super().__init__(motivo)
        self.tipo, self.motivo = tipo, motivo


# ---------------------------------------------------------------- o que ele lembra
def _arquivo(root: Path) -> Path:
    return Path(root) / ".wiki" / "instagram-entrada.json"


def estado(root: Path) -> dict:
    try:
        return json.loads(_arquivo(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _gravar(root: Path, e: dict) -> None:
    arq = _arquivo(root)
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(e, ensure_ascii=False, indent=1), encoding="utf-8")


def _agora() -> dt.datetime:
    return dt.datetime.now().replace(microsecond=0)


def marcar_vistos(root: Path, codigos: list[str]) -> int:
    """Lembra estes códigos como já vistos (os mais novos primeiro). Devolve quantos eram novos."""
    regras = N.carregar_manifesto(NOME).get("regras", {})
    e = estado(root)
    vistos = list(e.get("vistos") or [])
    ja = set(vistos)
    novos = [c for c in dict.fromkeys(codigos) if c and c not in ja]
    e["vistos"] = (novos + vistos)[: int(regras.get("vistos_guardados", 2000))]
    _gravar(root, e)
    return len(novos)


# ---------------------------------------------------------------- o Chrome do dono (pelo opencli)
def _opencli(*args: str, timeout: int = 90) -> dict:
    prog = shutil.which("opencli")
    if not prog:
        raise Bloqueio("programa", "falta o programa opencli (é ele que usa o Chrome)")
    try:
        r = subprocess.run([prog, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Bloqueio("chrome", "o Chrome não respondeu a tempo")
    saida = (r.stdout or "").strip()
    try:
        d = json.loads(saida[saida.index("{"):]) if "{" in saida else {}
    except ValueError:
        d = {}
    if r.returncode != 0 or not d.get("ok"):
        erro = (d.get("error") or {}).get("message") if isinstance(d.get("error"), dict) else None
        raise Bloqueio("chrome", f"o opencli não conseguiu usar o Chrome: {(erro or r.stderr or saida)[:200]}")
    return d


EXTENSAO = "https://chromewebstore.google.com/detail/opencli/ildkmabpimmkaediidaifkhjpohdnifk"


def ponte() -> dict:
    """Se o Chrome está pronto para o opencli: o programa dele rodando e a extensão OpenCLI ligada no Chrome.
    {"ok": bool, "motivo": str}. Os testes trocam esta função."""
    try:
        d = _opencli("doctor", timeout=60).get("data") or {}
    except Bloqueio as b:
        return {"ok": False, "motivo": b.motivo}
    if not d.get("daemonRunning"):
        return {"ok": False, "motivo": "o programa do opencli não está rodando"}
    if not d.get("extensionConnected"):
        return {"ok": False, "motivo": "a extensão OpenCLI não está ligada no Chrome (o Chrome está fechado, ou a extensão "
                                      f"está desligada ou não instalada: {EXTENSAO})"}
    return {"ok": True, "motivo": ""}


def abrir() -> None:
    _opencli("browser", "open", INICIO, "--session", SESSAO, "--window", "background")


def fechar() -> None:
    try:
        _opencli("browser", "close", "--session", SESSAO, timeout=30)
    except Bloqueio:
        pass


def _js_pagina(colecao: str | None, max_id: str | None) -> str:
    """Um pedido de uma página, feito de dentro da aba. Devolve só o que interessa de cada post."""
    caminho = f"/api/v1/feed/collection/{colecao}/posts/" if colecao else "/api/v1/feed/saved/posts/"
    return """(async () => {
  const appId = (document.documentElement.innerHTML.match(/"X-IG-App-ID":"(\\d+)"/) || [])[1] || %s;
  const csrf = (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || '';
  const url = %s + (%s ? '?max_id=' + encodeURIComponent(%s) : '');
  const r = await fetch(url, {credentials: 'include', headers: {'X-IG-App-ID': appId, 'X-CSRFToken': csrf,
    'X-Requested-With': 'XMLHttpRequest'}});
  const texto = await r.text();
  let d = null; try { d = JSON.parse(texto); } catch (e) {}
  if (!r.ok || !d || d.status === 'fail') return {status: r.status, erro: (d && (d.message || d.status)) || texto.slice(0, 300), final: r.url};
  return {status: r.status, mais: !!d.more_available, proximo: d.next_max_id || null,
    itens: (d.items || []).map(it => { const m = it.media || {}; return {codigo: m.code, autor: (m.user || {}).username || '',
      tipo: m.media_type, publicado: m.taken_at || null, legenda: ((m.caption || {}).text || '').slice(0, 500)}; })};
})()""" % (json.dumps(APP_ID), json.dumps(caminho), json.dumps(max_id or ""), json.dumps(max_id or ""))


def pedir_pagina(colecao: str | None, max_id: str | None) -> dict:
    """Uma página dos salvos, pelo Chrome do dono. Os testes trocam esta função."""
    return _opencli("browser", "eval", "--session", SESSAO, _js_pagina(colecao, max_id))["data"]


def _dormir(segundos: float) -> None:
    time.sleep(segundos)


def _bloqueio_da_resposta(p: dict) -> Bloqueio | None:
    status, erro = int(p.get("status") or 0), str(p.get("erro") or "")
    if "/accounts/login" in str(p.get("final") or "") or "login_required" in erro or status == 401:
        return Bloqueio("login", "o Instagram pediu login: o Chrome saiu da conta")
    if "checkpoint" in erro or "challenge" in erro:
        return Bloqueio("confirmar", "o Instagram pediu para confirmar que é você")
    if status == 429 or status == 403 or BLOQUEIO_RE.search(erro):
        return Bloqueio("limite", f"o Instagram pediu para esperar ({status} {erro[:80]})".strip())
    if status >= 400 or "itens" not in p:
        return Bloqueio("erro", f"o Instagram respondeu {status}: {erro[:120]}")
    return None


# ---------------------------------------------------------------- listar
def listar(root: Path, tipo: str = "salvos", maximo: int | None = None, marcar: bool = True) -> dict:
    """Os salvos novos desde a última rodada, do mais novo ao mais velho. Nunca levanta erro:
    um aviso do Instagram vira `parou` e a pausa fica gravada."""
    if tipo not in TIPOS:
        raise ValueError(f"tipo deve ser {', '.join(TIPOS)}")
    root = Path(root)
    man = N.carregar_manifesto(NOME)
    regras = man.get("regras", {})
    falta = N.requisitos(man["entrada"][tipo])
    if falta:
        return {"novos": [], "quantos": 0, "parou": {"tipo": "desligado", "motivo": falta}}
    e = estado(root)
    agora = _agora()
    ate = e.get("pausado_ate")
    if ate and dt.datetime.fromisoformat(ate) > agora:
        return {"novos": [], "quantos": 0, "parou": {"tipo": "pausa", "motivo": f"em pausa até {ate} depois do aviso "
                                                       f"do Instagram: {e.get('ultimo_aviso', {}).get('motivo', '')}"}}
    maximo = int(maximo or regras.get("posts_por_rodada", 60))
    vistos = set(e.get("vistos") or [])
    primeira = not vistos
    colecao = (N.config(NOME).get("salvos") or {}).get("colecao_id") or None
    novos, todos, max_id, parou, paginas = [], [], None, None, 0
    try:
        p0 = ponte()
        if not p0["ok"]:
            raise Bloqueio("extensao", p0["motivo"])
        abrir()
        _dormir(random.uniform(1.5, 3))
        chegou = False
        while paginas < int(regras.get("paginas_por_rodada", 3)) and len(novos) < maximo and not chegou:
            if paginas:
                _dormir(random.uniform(float(regras.get("pausa_min_segundos", 3)), float(regras.get("pausa_max_segundos", 6.5))))
            p = pedir_pagina(colecao, max_id)
            paginas += 1
            b = _bloqueio_da_resposta(p)
            if b:
                raise b
            for it in p["itens"]:
                cod = it.get("codigo")
                if not cod:
                    continue
                todos.append(cod)
                if cod in vistos:
                    chegou = True
                    break
                if not primeira:
                    novos.append({"codigo": cod, "url": f"https://www.instagram.com/p/{cod}/", **{k: it.get(k) for k in
                                  ("autor", "tipo", "publicado", "legenda")}})
                    if len(novos) >= maximo:
                        break
            if primeira or not p.get("mais") or not p.get("proximo"):
                break
            max_id = p["proximo"]
    except Bloqueio as b:
        parou = {"tipo": b.tipo, "motivo": b.motivo}
    finally:
        fechar()
    e = estado(root)
    if parou and parou["tipo"] in ("limite", "login", "confirmar"):
        seguidos = int(e.get("avisos_seguidos") or 0) + 1
        horas = min(float(regras.get("pausa_depois_de_bloqueio_horas", 12)) * 2 ** (seguidos - 1),
                    float(regras.get("pausa_maxima_horas", 72)))
        e.update(pausado_ate=(agora + dt.timedelta(hours=horas)).isoformat(), avisos_seguidos=seguidos,
                 ultimo_aviso={"quando": agora.isoformat(), **parou})
        parou["pausa_horas"] = horas
    elif not parou:
        e.update(avisos_seguidos=0, pausado_ate=None)
    e["ultima"] = {"quando": agora.isoformat(), "paginas": paginas, "novos": len(novos), "primeira": primeira,
                   "colecao": colecao, **({"parou": parou} if parou else {})}
    _gravar(root, e)
    if marcar and (novos or primeira) and not (parou and not todos):
        marcar_vistos(root, [n["codigo"] for n in novos] if not primeira else todos)
    return {"novos": novos, "quantos": len(novos), "paginas": paginas, "primeira": primeira,
            **({"parou": parou} if parou else {})}


def colecao_da_url(url: str) -> str | None:
    """O id da coleção no link dela (instagram.com/<voce>/saved/<nome>/<id>/)."""
    m = re.search(r"instagram\.com/[^/]+/saved/[^/]+/(\d+)", url)
    return m.group(1) if m else None


def main() -> int:
    import argparse
    import wikilib as W
    ap = argparse.ArgumentParser(description="Os salvos do Instagram, pelo Chrome do dono.")
    ap.add_argument("acao", choices=["salvos", "colecao", "estado"])
    ap.add_argument("valor", nargs="?", help="com colecao: o link da coleção no navegador")
    ap.add_argument("--todos", action="store_true", help="com colecao: volta a ler todos os salvos")
    ap.add_argument("--wiki")
    ap.add_argument("--maximo", type=int)
    ap.add_argument("--lista", help="grava os links num arquivo, um por linha (para o fetch_source --lista)")
    ap.add_argument("--nao-marcar", action="store_true")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    if a.acao == "estado":
        e = estado(root)
        print(json.dumps({**{k: v for k, v in e.items() if k != "vistos"}, "vistos": len(e.get("vistos") or [])},
                         ensure_ascii=False, indent=1))
        return 0
    if a.acao == "colecao":
        cfg_arq = N.CONFIG
        cfg = json.loads(cfg_arq.read_text(encoding="utf-8")) if cfg_arq.exists() else {}
        salvos = cfg.setdefault(NOME, {}).setdefault("salvos", {})
        if a.todos:
            salvos.pop("colecao_id", None)
        else:
            cid = colecao_da_url(a.valor or "")
            if not cid:
                print(json.dumps({"ok": False, "erro": "mande o link da coleção como aparece no navegador: "
                                  "instagram.com/<voce>/saved/<nome>/<numero>/"}, ensure_ascii=False))
                return 1
            salvos["colecao_id"] = cid
        cfg_arq.parent.mkdir(parents=True, exist_ok=True)
        cfg_arq.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        e = estado(root)
        e.pop("vistos", None)  # outra lista: a próxima rodada recomeça marcando o que já está nela
        _gravar(root, e)
        print(json.dumps({"ok": True, "colecao_id": salvos.get("colecao_id"), "todos": a.todos}, ensure_ascii=False))
        return 0
    r = listar(root, "salvos", a.maximo, not a.nao_marcar)
    if a.lista:
        Path(a.lista).write_text("".join(n["url"] + "\n" for n in r["novos"]), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
