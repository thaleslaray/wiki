#!/usr/bin/env python3
"""Os repositórios em que o dono deu estrela no GitHub, pela API oficial, só leitura.

`GET /user/starred` com a data de cada estrela, da mais nova para a mais antiga. Usa o login do `gh` (gh auth login);
o token vai só no cabeçalho do pedido e nunca é impresso. De graça: 1 pedido por 100 estrelas.

  entrada.py estrelas [--lista ARQ] [--nao-marcar]   as estrelas novas desde a última rodada
  entrada.py estrelas --todas [--lista ARQ]          todas, as antigas também; não mexe na marca
  entrada.py estado                                  o que ele lembra

Na primeira rodada não traz nada: marca a estrela mais nova. Depois, só as que vierem. Nada aqui dá nem tira estrela.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402
from conectores.github import ler as L  # noqa: E402

NOME = "github"
TIPOS = ("estrelas",)
POR_PAGINA = 100


class Recusa(Exception):
    """O GitHub recusou. `tipo`: autorizar (gh sem login ou login vencido) | cota | erro."""

    def __init__(self, tipo: str, motivo: str):
        super().__init__(motivo)
        self.tipo, self.motivo = tipo, motivo


def pagina(numero: int) -> list[dict]:
    """Uma página de estrelas: [{"starred_at", "repo"}]. Os testes trocam o N.abrir."""
    token = L._token()
    if not token:
        raise Recusa("autorizar", "o gh não está conectado (gh auth login)")
    try:
        corpo = N.abrir(f"{L.API}/user/starred?sort=created&direction=desc&per_page={POR_PAGINA}&page={numero}",
                        {"Accept": "application/vnd.github.star+json", "X-GitHub-Api-Version": "2022-11-28",
                         "Authorization": f"Bearer {token}"}, timeout=40)
        d = json.loads(corpo.decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        e.close()
        if e.code == 401:
            raise Recusa("autorizar", "o login do gh não vale mais (gh auth login)")
        if e.code in (403, 429):
            raise Recusa("cota", f"o GitHub pediu para esperar ({e.code})")
        raise Recusa("erro", f"a API do GitHub respondeu {e.code}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise Recusa("erro", f"sem resposta da API do GitHub ({getattr(e, 'reason', e)})")
    except ValueError:
        raise Recusa("erro", "a API do GitHub devolveu uma resposta que não é JSON")
    if not isinstance(d, list) or any(not isinstance(i, dict) or not i.get("starred_at") for i in d):
        raise Recusa("erro", "a API do GitHub não devolveu a data das estrelas")
    return d


def desde(marca: str) -> list[dict]:
    """As estrelas dadas depois da `marca` ("" = todas), da mais nova para a mais antiga."""
    out, n = [], 1
    while True:
        itens = pagina(n)
        novas = [i for i in itens if i["starred_at"] > marca]  # datas em ISO com Z: comparar texto é comparar data
        out += novas
        if len(novas) < len(itens) or len(itens) < POR_PAGINA:
            return out
        n += 1


# ---------------------------------------------------------------- o que ele lembra
def _arquivo(root: Path) -> Path:
    return Path(root) / ".wiki" / "github-entrada.json"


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
def _item(i: dict) -> dict:
    r = i.get("repo") or {}
    return {"id": r.get("id"), "url": r.get("html_url"), "titulo": r.get("full_name", ""),
            "descricao": (r.get("description") or "")[:200], "estrela_em": i["starred_at"][:10]}


def listar(root: Path, tipo: str = "estrelas", maximo: int | None = None, marcar: bool = True, todas: bool = False) -> dict:
    """As estrelas novas desde a última rodada, da mais nova para a mais antiga. Nunca levanta erro: uma recusa vira
    `parou`, com o tipo e o motivo, e a marca não anda. Passou do limite: vêm as mais antigas, e o resto na próxima."""
    if tipo not in TIPOS:
        raise ValueError(f"tipo deve ser {', '.join(TIPOS)}")
    root = Path(root)
    man = N.carregar_manifesto(NOME)
    falta = N.requisitos(man["entrada"][tipo])
    if falta:
        return {"novos": [], "quantos": 0, "parou": {"tipo": "autorizar", "motivo": falta}}
    maximo = int(maximo or man.get("regras", {}).get("estrelas_por_rodada", 100))
    e = estado(root)
    marca = e.get("ultima_estrela") or ""
    primeira = not marca and not todas
    try:
        if todas:
            itens = desde("")
            return {"novos": [_item(i) for i in itens], "quantos": len(itens), "primeira": False}
        # sem estrela nenhuma, a marca é agora: a primeira que o dono der depois já entra
        agora = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        itens = pagina(1)[:1] if primeira else desde(marca)
    except Recusa as r:
        parou = {"tipo": r.tipo, "motivo": r.motivo}
        e["ultima"] = {"quando": _agora(), "novos": 0, "primeira": False, "parou": parou}
        _gravar(root, e)
        return {"novos": [], "quantos": 0, "primeira": False, "parou": parou}
    if not primeira and len(itens) > maximo:
        corte = itens[-maximo]["starred_at"]
        itens = [i for i in itens if i["starred_at"] <= corte]
    novos = [] if primeira else [_item(i) for i in itens]
    e["ultima"] = {"quando": _agora(), "novos": len(novos), "primeira": primeira}
    if marcar and (itens or primeira):
        e["ultima_estrela"] = itens[0]["starred_at"] if itens else agora
    _gravar(root, e)
    return {"novos": novos, "quantos": len(novos), "primeira": primeira}


def _agora() -> str:
    return dt.datetime.now().replace(microsecond=0).isoformat()


def main() -> int:
    import argparse
    import wikilib as W
    ap = argparse.ArgumentParser(description="Os repositórios em que o dono deu estrela no GitHub.")
    ap.add_argument("acao", choices=["estrelas", "estado"])
    ap.add_argument("--wiki")
    ap.add_argument("--maximo", type=int)
    ap.add_argument("--lista", help="grava os links num arquivo, um por linha (para o fetch_source --lista)")
    ap.add_argument("--nao-marcar", action="store_true")
    ap.add_argument("--todas", action="store_true", help="todas as estrelas, também as antigas; não mexe na marca")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    if a.acao == "estado":
        print(json.dumps(estado(root), ensure_ascii=False, indent=1))
        return 0
    r = listar(root, "estrelas", a.maximo, not a.nao_marcar, a.todas)
    if a.lista:
        Path(a.lista).write_text("".join(n["url"] + "\n" for n in r["novos"]), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
