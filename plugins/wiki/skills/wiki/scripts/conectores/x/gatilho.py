#!/usr/bin/env python3
"""Salvar + curtir o mesmo post no X = "testa isso". A rodada da noite cruza as duas listas e lança o teste.

  gatilho.py ligar [--wiki W]      liga; o que já está nas duas listas fica marcado como antigo e não dispara
  gatilho.py desligar              volta ao normal: salvar e curtir só guardam
  gatilho.py estado [--wiki W]     o que já passou por aqui
  gatilho.py testar ID [--wiki W]  o dono mandou testar um que ficou esperando o sim dele (post isca)

Nasce desligado. Não custa leitura a mais: usa a mesma página de 100 posts que a rodada já lê de cada lista.
O estado fica em <wiki>/.wiki/x-testar.json, um registro por post; post que já passou não dispara de novo.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402
from conectores.x import entrada as E  # noqa: E402
from conectores.x import isca as IS  # noqa: E402

CHAVE = "testar.salvar_e_curtir"
TENTATIVAS = 3


def _arquivo(root: Path) -> Path:
    return Path(root) / ".wiki" / "x-testar.json"


def ler(root: Path) -> dict | None:
    """O estado, ou None se o gatilho nunca foi ligado neste wiki. Arquivo estragado levanta erro: sem saber o que
    já passou, disparar de novo gastaria à toa."""
    arq = _arquivo(root)
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else None


def gravar(root: Path, estado: dict) -> None:
    arq = _arquivo(root)
    arq.parent.mkdir(parents=True, exist_ok=True)
    tmp = arq.with_suffix(".tmp")
    tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(arq)


def cruzar(lidos: dict[str, list[dict]]) -> list[dict]:
    """Os posts que estão nas duas listas lidas."""
    curtidas = {p["id"] for p in lidos.get("curtidas") or []}
    return [p for p in lidos.get("salvos") or [] if p["id"] in curtidas]


def _config(valor: bool) -> None:
    dados = N.config()
    dados.setdefault("x", {}).setdefault("testar", {})["salvar_e_curtir"] = valor
    N.CONFIG.parent.mkdir(parents=True, exist_ok=True)
    N.CONFIG.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ligar(root: Path) -> dict:
    lidos = {t: E.listar(root, t, marcar=False, maximo=100)["lidos"] for t in ("salvos", "curtidas")}
    estado = ler(root) or {"posts": {}}
    antigos = cruzar(lidos)
    for p in antigos:
        estado["posts"].setdefault(p["id"], {"url": p["url"], "estado": "antigo", "quando": time.strftime("%Y-%m-%dT%H:%M:%S")})
    gravar(root, estado)
    _config(True)
    return {"ok": True, "antigos": len(antigos)}


def _um(root: Path, item: dict, capturar) -> None:
    import wiki_testar as T
    item["quando"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    item["tentativas"] = item.get("tentativas", 0) + 1
    try:
        r = capturar(root, item["url"])
        if not r["ok"]:
            raise T.Falhou(f"não consegui ler o post: {r.get('erro')}")
        r = T.testar(root, raw=Path(r["path"]), quem="salvou e curtiu no X")
        item.update(estado=r["estado"], pagina=r["pagina"], titulo=r["titulo"], motivo=r["motivo"])
    except (Exception, SystemExit) as e:  # um post com problema não derruba os outros nem a rodada
        item.update(estado="falhou", motivo=str(e)[:200])


def rodada(root: Path, lidos: dict[str, list[dict]], capturar) -> dict:
    """Dispara os pares novos. Devolve {id: estado} do que mexeu; {} com o gatilho desligado."""
    if not N.ligado("x", CHAVE):
        return {}
    estado = ler(root)
    if estado is None:
        raise RuntimeError("o gatilho está ligado na configuração, mas este wiki não tem o ponto de partida: rode gatilho.py ligar")
    if "salvos" not in lidos or "curtidas" not in lidos:
        return {}  # uma das listas não veio hoje: amanhã cruza de novo
    fazer = [i for i, v in estado["posts"].items() if v["estado"] == "falhou" and v.get("tentativas", 0) < TENTATIVAS]
    for p in cruzar(lidos):
        if p["id"] in estado["posts"]:
            continue
        item = estado["posts"][p["id"]] = {"url": p["url"], "autor": p["autor"], "estado": "falhou"}
        if IS.classificar(p.get("texto", "")):
            item.update(estado="isca", quando=time.strftime("%Y-%m-%dT%H:%M:%S"))
        fazer.append(p["id"])
    for i in fazer:
        if estado["posts"][i]["estado"] != "isca":
            _um(root, estado["posts"][i], capturar)
        gravar(root, estado)  # a cada post: se a rodada cair, o que já foi lançado não repete
    return {i: estado["posts"][i] for i in fazer}


def testar_id(root: Path, pid: str) -> dict | None:
    from conectores.x import rotina as R
    estado = ler(root) or {"posts": {}}
    item = estado["posts"].get(pid)
    if not item:
        return None
    _um(root, item, R.capturar)
    gravar(root, estado)
    return item


def avisos(root: Path, recente) -> tuple[list[dict], list[dict]]:
    """(fazer, saber) para a revisão da manhã. `recente(quando)` diz se ainda vale mostrar."""
    try:
        posts = (ler(root) or {}).get("posts", {})
    except ValueError:
        return [], [{"tipo": "gatilho", "texto": "O arquivo dos testes do X (.wiki/x-testar.json) está estragado; não lancei nada."}]
    fazer, saber = [], []
    for i, v in posts.items():
        nome = v.get("titulo") or v["url"]
        if v["estado"] == "isca":
            fazer.append({"tipo": "testar", "id": i, "texto": f"Você salvou e curtiu um post que pede comentário para receber o "
                          f"material: {v['url']}. Era para testar? Diga: \"testa o {i}\"."})
        elif not recente(v.get("quando", "")):
            continue
        elif v["estado"] == "lancado":
            saber.append({"tipo": "teste", "id": i, "texto": f"Lancei o teste de {nome}: {v.get('motivo')}"})
        elif v["estado"] == "nao_da":
            saber.append({"tipo": "teste", "id": i, "texto": f"Não lancei o teste de {nome}: {v.get('motivo')}"})
        elif v["estado"] == "falhou":
            saber.append({"tipo": "teste", "id": i, "texto": f"O teste de {nome} não saiu ({v.get('motivo')})." + (
                " Tento de novo na próxima noite." if v.get("tentativas", 0) < TENTATIVAS else " Parei de tentar.")})
    return fazer, saber


def main() -> int:
    import wikilib as W
    ap = argparse.ArgumentParser(description="Salvar + curtir no X lança o teste.")
    ap.add_argument("acao", choices=["ligar", "desligar", "estado", "testar"])
    ap.add_argument("id", nargs="?")
    ap.add_argument("--wiki")
    a = ap.parse_args()
    if a.acao == "desligar":
        _config(False)
        print(json.dumps({"ok": True, "ligado": False}))
        return 0
    root = W.wiki_root(a.wiki)
    r = {"ligar": lambda: ligar(root), "testar": lambda: testar_id(root, a.id or ""),
         "estado": lambda: {"ligado": N.ligado("x", CHAVE), **(ler(root) or {})}}[a.acao]()
    print(json.dumps(r or {"ok": False, "motivo": "não achei esse post"}, ensure_ascii=False, indent=1))
    return 0 if r else 1


if __name__ == "__main__":
    sys.exit(main())
