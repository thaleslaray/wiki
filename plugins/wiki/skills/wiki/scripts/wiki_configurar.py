#!/usr/bin/env python3
"""O cardápio: o que o wiki faz sem configurar nada e o que dá para ligar, numerado, para o dono escolher.

uso: wiki_configurar.py [--json] [--todos]

Sai dos manifestos dos conectores e dos executores, sem rede e sem gravar nada:
  - o que cada conector lê sem configurar nada;
  - o que dá para ligar: trazer sozinho o que é seu (salvos, curtidas), ações em seu nome (nascem desligadas),
    programas que melhoram a leitura, reservas pagas, a rodada da noite e os executores (o que age depois de
    uma decisão sua). Cada item com o que você ganha, quanto custa e o que você precisa fazer.
--todos  mostra também o que já está ligado.
Ligar é sempre com o sim do dono; depois de ligar, `wiki_preparar.py` testa de verdade.
"""
from __future__ import annotations

import argparse
import importlib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conectores import nucleo as N  # noqa: E402
from executores import nucleo as EX  # noqa: E402

COMO = {
    "entrada": "autorizar uma vez (no navegador, ou com o código que chega no celular): o Claude conduz e guarda no cofre (chave nunca pelo chat)",
    "uma_vez": "fazer uma vez só, quando quiser: o Claude explica o passo a passo do LEIAME do conector",
    "acao": "só com o seu sim: o Claude grava a opção e explica o risco antes",
    "programa": "instalar o programa: o Claude mostra o comando antes de rodar",
    "chave": "criar a conta no serviço, copiar a chave e pedir ao Claude para guardar (nunca cole no chat)",
    "rodada": "o Claude agenda neste Mac (no Windows ainda não há agendamento)",
    "executor": "só com o seu sim: o Claude liga em ~/.config/wiki/executores.json e mostra o que ele faz fora do wiki",
}


def rotulo(man: dict) -> str:
    return re.split(r"[(:]", man["descricao"])[0].strip()


def _agendada(nome: str) -> bool | None:
    """Se a rodada da noite do conector está agendada neste Mac; None se não dá para saber."""
    if sys.platform != "darwin":
        return None
    try:
        rot = importlib.import_module(f"conectores.{nome}.rotina")
        if hasattr(rot, "agendada"):
            return bool(rot.agendada())
    except Exception:  # noqa: BLE001
        pass
    return (Path.home() / "Library" / "LaunchAgents" / f"com.wiki.rotina-{nome}.plist").exists()


def partes_do_conector(nome: str) -> list[dict]:
    man = N.carregar_manifesto(nome)
    r = rotulo(man)
    partes = []
    grupos: dict = {}
    for tipo, c in (man.get("entrada") or {}).items():
        if c.get("exige_opcao"):
            continue  # a parte é a ação em nome do dono, logo abaixo, que explica o risco
        if not c.get("exige_chaves"):
            partes.append({"conector": nome, "fonte": r, "tipo": "uma_vez", "custo": c.get("custo", ""), "ligado": False,
                           "o_que": c.get("ganho") or (c.get("nota") or tipo).split(":")[0]})
            continue
        chave = tuple(c["exige_chaves"])
        if chave in grupos:
            grupos[chave]["tipos"].append(tipo)
            grupos[chave]["o_que"] = grupos[chave]["o_que"] or c.get("ganho")
            continue
        grupos[chave] = {"conector": nome, "fonte": r, "tipo": "entrada", "tipos": [tipo], "o_que": c.get("ganho"),
                         "custo": c.get("custo", ""), "ligado": N.requisitos(c) is None}
    for g in grupos.values():
        g["o_que"] = g["o_que"] or "trazer sozinho os seus " + " e ".join(g["tipos"])
        partes.append(g)
    for acao, texto in (man.get("acoes_em_nome_do_dono") or {}).items():
        partes.append({"conector": nome, "fonte": r, "tipo": "acao", "o_que": texto, "custo": "grátis",
                       "ligado": N.ligado(nome, acao), "acao": acao})
    vistos = set()
    for lista in man.get("etapas", {}).values():
        for c in lista:
            for prog, ganho in (c.get("ganho_com") or {}).items():
                if prog not in vistos:
                    vistos.add(prog)
                    partes.append({"conector": nome, "fonte": r, "tipo": "programa", "o_que": ganho, "custo": "grátis",
                                   "ligado": bool(shutil.which(prog)), "programa": prog})
            if c.get("ganho") and c.get("exige_chaves") and c.get("custo", "grátis") != "grátis":
                chave = c["exige_chaves"][0]
                if chave not in vistos:
                    vistos.add(chave)
                    partes.append({"conector": nome, "fonte": r, "tipo": "chave", "o_que": c["ganho"],
                                   "custo": c.get("custo", ""), "ligado": bool(N.segredo(chave)), "chave": chave})
            elif c.get("ganho") and c.get("exige_programas"):
                progs = [p for p in c["exige_programas"] if p not in vistos]
                if progs:
                    vistos.update(progs)
                    partes.append({"conector": nome, "fonte": r, "tipo": "programa", "o_que": c["ganho"],
                                   "custo": c.get("custo", "grátis"), "ligado": all(shutil.which(p) for p in progs),
                                   "programa": ", ".join(progs)})
    if (N.AQUI / nome / "rotina.py").exists() and man.get("entrada"):
        ag = _agendada(nome)
        if ag is not None:
            partes.append({"conector": nome, "fonte": r, "tipo": "rodada",
                           "o_que": "rodada da noite: traz sozinho, toda noite, o que você salvou de novo e avisa na revisão da manhã",
                           "custo": "o mesmo da entrada", "ligado": ag})
    return partes


def partes_dos_executores() -> list[dict]:
    partes = []
    for nome in EX.executores():
        if EX.validar_manifesto(nome):
            continue
        m = EX.carregar_manifesto(nome)
        partes.append({"conector": f"executor {nome}", "fonte": f"quando você decide \"{m['decisao']}\"",
                       "tipo": "executor", "o_que": m["descricao"], "custo": m["custo"], "ligado": EX.ligado(nome),
                       "age_fora": m.get("age_fora", [])})
    return partes


def cardapio() -> dict:
    prontos = []
    partes = []
    for nome in N.conectores():
        man = N.carregar_manifesto(nome)
        if man.get("quebrado"):
            prontos.append(f"{rotulo(man)}: quebrado ({man['quebrado']})")
        else:
            etapas = [e for e, lista in man.get("etapas", {}).items() if any(N.requisitos(c) is None for c in lista)]
            prontos.append(f"{rotulo(man)}: " + ", ".join(etapas))
        partes += partes_do_conector(nome)
    partes += partes_dos_executores()
    for p in partes:
        p["como"] = COMO[p["tipo"]]
    desligadas = sorted([p for p in partes if not p["ligado"] and p["tipo"] != "uma_vez"], key=lambda p: (p["tipo"] == "executor", p["custo"] != "grátis"))
    for n, p in enumerate(desligadas, 1):
        p["numero"] = n
    return {"pronto_sem_configurar": prontos, "da_para_ligar": desligadas,
            "uma_vez": [p for p in partes if p["tipo"] == "uma_vez"],
            "ja_ligado": [p for p in partes if p["ligado"]]}


def curto(p: dict) -> str:
    """O nome curto de uma parte, para a lista do que já está ligado."""
    if p["tipo"] == "entrada":
        return "trazer sozinho os " + " e ".join(p.get("tipos") or ["seus itens"])
    if p["tipo"] == "programa":
        return f"programa {p.get('programa', '')}".strip()
    if p["tipo"] == "chave":
        return "reserva paga"
    if p["tipo"] == "rodada":
        return "rodada da noite"
    if p["tipo"] == "executor":
        return f"ligado, {p['fonte']}"
    grupo, _, acao = p.get("acao", "").partition(".")
    antes = p["o_que"].split(":")[0] if ":" in p["o_que"][:25] else grupo
    return f"{antes} ({acao.replace('_', ' ')})" if acao else p["o_que"][:48]


def ligado_por_fonte(c: dict) -> list[str]:
    """Uma linha por conector (e uma por executor) com o que já está ligado."""
    grupos: dict = {}
    progs: dict = {}
    for p in c["ja_ligado"]:
        nome = f"Executor {p['conector'].split()[-1]}" if p["tipo"] == "executor" else p["fonte"]
        grupos.setdefault(nome, [])
        if p["tipo"] == "programa":
            for prog in str(p.get("programa", "")).split(", "):
                if prog and prog not in progs.setdefault(nome, []):
                    progs[nome].append(prog)
        else:
            grupos[nome].append(curto(p))
    linhas = []
    for nome, partes in grupos.items():
        if progs.get(nome):
            partes = partes + ["programas " + ", ".join(progs[nome])]
        linhas.append(f"- {nome}: " + "; ".join(partes))
    return linhas


def em_texto(c: dict, todos: bool = False) -> str:
    linhas = ["O que o seu wiki já lê, sem configurar nada:"] + [f"- {p}" for p in c["pronto_sem_configurar"]]
    linhas += ["", "Já ligado neste computador:"] + (ligado_por_fonte(c) or ["- nada ainda"])
    if c["da_para_ligar"]:
        linhas += ["", "Dá para ligar (opcional; diga os números):"]
        for p in c["da_para_ligar"]:
            linhas.append(f"{p['numero']}. {p['fonte']}: {p['o_que']}")
            linhas.append(f"   Custo: {p['custo']}. O que você faz: {p['como']}.")
            if p.get("age_fora"):
                linhas.append("   Fora do wiki: " + "; ".join(p["age_fora"]) + ".")
    else:
        linhas += ["", "Não há nada desligado: está tudo ligado."]
    if c.get("uma_vez"):
        linhas += ["", "Dá para fazer uma vez, quando quiser:"] + [f"- {p['fonte']}: {p['o_que']}" for p in c["uma_vez"]]
    if todos and c["ja_ligado"]:
        linhas += ["", "Já ligado, em detalhe:"] + [f"- {p['fonte']}: {p['o_que']}" for p in c["ja_ligado"]]
    linhas += ["", "Depois de ligar, o preparo testa de verdade: peça \"está tudo pronto para usar?\"."]
    return "\n".join(linhas) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--todos", action="store_true")
    a = ap.parse_args()
    c = cardapio()
    print(json.dumps(c, ensure_ascii=False, indent=2) if a.json else em_texto(c, a.todos), end="" if not a.json else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
