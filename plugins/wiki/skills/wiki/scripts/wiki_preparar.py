#!/usr/bin/env python3
"""O preparo: confere, antes de usar o wiki, tudo o que os conectores e os executores precisam.

uso: wiki_preparar.py [--sem-rede] [--conector NOME] [--json]

Para cada conector: os programas e as chaves do manifesto e, quando ele tem um `preparo.py`, as autorizações
testadas de verdade (o X responde quem é você, o YouTube lista o seu canal, o Chrome responde ao opencli).
Também a rodada da noite agendada e os executores ligados. No fim, o que precisa de você, um item por vez.

--sem-rede  não testa nada ao vivo: só o que dá para ver neste computador.
Nunca mostra o valor de uma chave. Sai com 0 quando nada precisa de você, 1 quando algo precisa.
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402
from conectores import nucleo as N  # noqa: E402
from conectores import preparo as P  # noqa: E402
from executores import nucleo as EX  # noqa: E402

MARCA = {"ok": "ok", "falta": "FALTA", "vencida": "VENCIDA", "opcional": "opcional", "sem_teste": "sem teste"}


def agendamento(nome: str, wiki: Path | None) -> list[dict]:
    """A rodada da noite do conector, se ele tem uma e sabe dizer se está agendada (hoje, só no Mac)."""
    if not (N.AQUI / nome / "rotina.py").exists() or sys.platform != "darwin":
        return []
    try:
        rot = importlib.import_module(f"conectores.{nome}.rotina")
    except Exception:  # noqa: BLE001
        return []
    if not hasattr(rot, "agendada"):
        return []
    ag = rot.agendada()
    if not ag:
        return [P.item("rodada da noite", "opcional", "não está agendada",
                       f"peça ao Claude para rodar `conectores/{nome}/rotina.py agendar --wiki <wiki>`")]
    if wiki and ag.get("wiki") and Path(ag["wiki"]).expanduser().resolve() != wiki.resolve():
        return [P.item("rodada da noite", "falta", f"agendada às {ag['hora']}, mas para outro wiki ({ag['wiki']})",
                       f"peça ao Claude para agendar de novo com `conectores/{nome}/rotina.py agendar --wiki {wiki}`")]
    return [P.item("rodada da noite", "ok", f"agendada às {ag['hora']}")]


def executores() -> list[dict]:
    itens = []
    for nome in EX.executores():
        fora = EX.validar_manifesto(nome)
        if not EX.ligado(nome):
            itens.append(P.item(f"executor {nome}", "opcional", "desligado",
                                "liga só com o seu sim, em ~/.config/wiki/executores.json"))
        elif fora:
            itens.append(P.item(f"executor {nome}", "falta", "ligado, mas o manifesto está fora do padrão: " + fora[0]))
        else:
            falta = EX.requisitos(EX.carregar_manifesto(nome))
            itens.append(P.item(f"executor {nome}", "falta" if falta else "ok", falta or "ligado e pronto",
                                "instale ou guarde o que falta (veja o LEIAME do executor)" if falta else ""))
    return itens


def preparar(ao_vivo: bool = True, so: str | None = None, wiki: Path | None = None) -> dict:
    grupos = {}
    for nome in N.conectores():
        if so and nome != so:
            continue
        grupos[f"conector {nome}"] = P.conferir(nome, ao_vivo) + agendamento(nome, wiki)
    if not so:
        grupos["executores"] = executores()
    pendentes = [{"grupo": g, **i} for g, itens in grupos.items() for i in itens if i["estado"] in P.PRECISA_DO_DONO]
    return {"ao_vivo": ao_vivo, "grupos": grupos, "precisa_de_voce": pendentes}


def em_texto(r: dict) -> str:
    linhas = ["Preparo do wiki" + ("" if r["ao_vivo"] else " (sem testar ao vivo)"), ""]
    for grupo, itens in r["grupos"].items():
        ok = sum(1 for i in itens if i["estado"] == "ok")
        linhas.append(f"{grupo}: {ok} de {len(itens)} prontos")
        for i in itens:
            if i["estado"] != "ok":
                linhas.append(f"  - [{MARCA.get(i['estado'], i['estado'])}] {i['item']}: {i['detalhe']}")
        linhas.append("")
    pend = r["precisa_de_voce"]
    if not pend:
        linhas.append("Nada precisa de você. Está tudo pronto para usar.")
    else:
        linhas.append(f"Precisa de você ({len(pend)}). Comece pelo primeiro:")
        for n, i in enumerate(pend, 1):
            linhas.append(f"{n}. {i['grupo']}, {i['item']}: {i['detalhe']}" + (f"\n   Como: {i['como']}" if i["como"] else ""))
    return "\n".join(linhas).rstrip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sem-rede", action="store_true")
    ap.add_argument("--conector")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--wiki")
    a = ap.parse_args()
    try:
        wiki = W.wiki_root(a.wiki)
    except SystemExit:
        wiki = None
    r = preparar(not a.sem_rede, a.conector, wiki)
    print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else em_texto(r), end="" if not a.json else "\n")
    return 1 if r["precisa_de_voce"] else 0


if __name__ == "__main__":
    sys.exit(main())
