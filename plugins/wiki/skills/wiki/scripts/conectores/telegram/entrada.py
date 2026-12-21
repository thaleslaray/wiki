#!/usr/bin/env python3
"""Os links que o dono guarda nas "Mensagens salvas" do Telegram, pela conta dele (Telethon), só leitura.

A Telethon entra no Telegram como o app do dono e lê a conversa "me" (Mensagens salvas), da mais nova para a
mais antiga, a partir do maior id já visto. Ela não é da biblioteca padrão: roda à parte, pelo
`uv run --with telethon telethon_ponte.py` (o `uv` baixa a Telethon uma vez, num lugar só dele).

Credenciais no cofre, nunca na conversa nem impressas: TELEGRAM_API_ID e TELEGRAM_API_HASH (o app do dono em
my.telegram.org) e TELEGRAM_SESSAO (a sessão em texto; vale como login: quem tiver entra na conta).

  entrada.py importar-do-grid     guarda no cofre a sessão e o app que o Grid já usa (~/Projetos/notion)
  entrada.py autorizar            login novo pelo número e pelo código (rode num terminal)
  entrada.py salvos [--lista ARQ] [--nao-marcar]   os links novos desde a última rodada
  entrada.py estado               o que ele lembra

Na primeira rodada não traz nada: marca onde está. Depois, só o que for salvo a partir daí.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402

NOME = "telegram"
TIPOS = ("salvos",)
PONTE = Path(__file__).with_name("telethon_ponte.py")
CHAVES = ("TELEGRAM_API_ID", "TELEGRAM_API_HASH", "TELEGRAM_SESSAO")
GRID = Path("~/Projetos/notion").expanduser()


class Recusa(Exception):
    """O Telegram recusou. `tipo`: autorizar (sessão ausente ou que caiu) | erro."""

    def __init__(self, tipo: str, motivo: str):
        super().__init__(motivo)
        self.tipo, self.motivo = tipo, motivo


# ---------------------------------------------------------------- a ponte com a Telethon
def ponte(*args: str, sessao: bool = True, timeout: int = 300, terminal: bool = False) -> dict:
    """Roda a ponte e devolve o JSON da última linha. As credenciais vão pelo ambiente. Os testes trocam esta função."""
    uv = shutil.which("uv")
    if not uv:
        raise Recusa("erro", "falta o uv (instale: https://docs.astral.sh/uv/)")
    env = dict(os.environ)
    for k in CHAVES if sessao else CHAVES[:2]:
        v = N.segredo(k)
        if not v:
            raise Recusa("autorizar", f"falta {k} no cofre")
        env[k] = v
    cmd = [uv, "run", "-q", "--with", "telethon", str(PONTE), *args]
    try:
        r = subprocess.run(cmd, env=env, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           stdout=subprocess.PIPE, stderr=None if terminal else subprocess.PIPE,
                           stdin=None if terminal else subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise Recusa("erro", "o Telegram não respondeu a tempo")
    linhas = (r.stdout or "").strip().splitlines()
    try:
        return json.loads(linhas[-1])
    except (IndexError, ValueError):
        raise Recusa("erro", "a ponte com o Telegram falhou: " + ((r.stderr or "")[-200:].strip() or "sem resposta"))


def _guardar(nome: str, valor: str) -> None:
    import wiki_segredos as S
    S.guardar(nome, valor)


def importar_do_grid(pasta: Path = GRID) -> dict:
    """Guarda no cofre o app e a sessão que o Grid já usa. Nada é impresso."""
    src = (pasta / "captura_telegram.py").read_text(encoding="utf-8")
    api_id = re.search(r"API_ID\s*=\s*(\d+)", src)
    api_hash = re.search(r"API_HASH\s*=\s*[\"'](\w+)[\"']", src)
    if not (api_id and api_hash):
        return {"ok": False, "motivo": "não achei o app do Telegram no script do Grid"}
    _guardar("TELEGRAM_API_ID", api_id.group(1))
    _guardar("TELEGRAM_API_HASH", api_hash.group(1))
    d = ponte("importar", str(pasta / "telegram_session.session"), sessao=False)
    if not d.get("ok") or not d.get("sessao"):
        return {"ok": False, "motivo": "a sessão do Grid não vale mais: rode `entrada.py autorizar`"}
    _guardar("TELEGRAM_SESSAO", d["sessao"])
    return {"ok": True}


def autorizar() -> dict:
    """Login novo: a Telethon pede o número e o código no terminal. A sessão vai direto para o cofre."""
    d = ponte("autorizar", sessao=False, timeout=600, terminal=True)
    if not d.get("ok") or not d.get("sessao"):
        return {"ok": False, "motivo": "o login não terminou"}
    _guardar("TELEGRAM_SESSAO", d["sessao"])
    return {"ok": True}


# ---------------------------------------------------------------- o que ele lembra
def _arquivo(root: Path) -> Path:
    return Path(root) / ".wiki" / "telegram-entrada.json"


def estado(root: Path) -> dict:
    try:
        return json.loads(_arquivo(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _gravar(root: Path, e: dict) -> None:
    arq = _arquivo(root)
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(e, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- listar
def _fora(url: str) -> bool:
    """Link que não é fonte: convite de grupo, canal privado, pacote de figurinhas."""
    return bool(re.match(r"https?://(t\.me|telegram\.me)/(\+|joinchat/|c/|addstickers|share)", url, re.I))


def listar(root: Path, tipo: str = "salvos", maximo: int | None = None, marcar: bool = True) -> dict:
    """Os links salvos desde a última rodada, do mais recente ao mais antigo. Nunca levanta erro: uma recusa vira
    `parou`, com o tipo e o motivo."""
    if tipo not in TIPOS:
        raise ValueError(f"tipo deve ser {', '.join(TIPOS)}")
    root = Path(root)
    man = N.carregar_manifesto(NOME)
    regras = man.get("regras", {})
    falta = N.requisitos(man["entrada"][tipo])
    if falta:
        return {"novos": [], "quantos": 0, "parou": {"tipo": "autorizar", "motivo": falta}}
    maximo = int(maximo or regras.get("salvos_por_rodada", 200))
    e = estado(root)
    ultimo = int(e.get("ultimo_id") or 0)
    primeira = not ultimo
    parou, msgs = None, []
    try:
        d = ponte("ler", "--min-id", str(ultimo), "--limite", str(1 if primeira else maximo))
        if not d.get("ok"):
            raise Recusa(d.get("tipo", "erro"), d.get("motivo", "o Telegram recusou"))
        msgs = d.get("mensagens") or []
    except Recusa as r:
        parou = {"tipo": r.tipo, "motivo": r.motivo}
    novos, vistos = [], set()
    if not primeira:
        for m in msgs:
            for u in m.get("urls") or []:
                if u in vistos or _fora(u):
                    continue
                vistos.add(u)
                novos.append({"id": m["id"], "url": u, "salvo_em": (m.get("data") or "")[:10],
                              "nota": " ".join((m.get("texto") or "").split())[:200], "encaminhada": m.get("encaminhada")})
    maior = max([int(m["id"]) for m in msgs] + [ultimo])
    e["ultima"] = {"quando": dt.datetime.now().replace(microsecond=0).isoformat(), "mensagens": len(msgs),
                   "novos": len(novos), "primeira": primeira, **({"parou": parou} if parou else {})}
    if marcar and maior > ultimo:
        e["ultimo_id"] = maior
    _gravar(root, e)
    return {"novos": novos, "quantos": len(novos), "mensagens": len(msgs), "primeira": primeira,
            **({"parou": parou} if parou else {})}


def main() -> int:
    import argparse
    import wikilib as W
    ap = argparse.ArgumentParser(description="Os links das Mensagens salvas do Telegram, pela conta do dono.")
    ap.add_argument("acao", choices=["importar-do-grid", "autorizar", "salvos", "estado"])
    ap.add_argument("--wiki")
    ap.add_argument("--maximo", type=int)
    ap.add_argument("--lista", help="grava os links num arquivo, um por linha (para o fetch_source --lista)")
    ap.add_argument("--nao-marcar", action="store_true")
    a = ap.parse_args()
    try:
        if a.acao == "importar-do-grid":
            print(json.dumps(importar_do_grid(), ensure_ascii=False))
            return 0
        if a.acao == "autorizar":
            print(json.dumps(autorizar(), ensure_ascii=False))
            return 0
    except Recusa as r:
        print(json.dumps({"ok": False, "tipo": r.tipo, "motivo": r.motivo}, ensure_ascii=False))
        return 1
    root = W.wiki_root(a.wiki)
    if a.acao == "estado":
        print(json.dumps(estado(root), ensure_ascii=False, indent=1))
        return 0
    r = listar(root, "salvos", a.maximo, not a.nao_marcar)
    if a.lista:
        Path(a.lista).write_text("".join(n["url"] + "\n" for n in r["novos"]), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
