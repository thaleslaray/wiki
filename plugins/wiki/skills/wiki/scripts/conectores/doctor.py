#!/usr/bin/env python3
"""Diz como estão os conectores: o que está ligado, o que falta e quanto cada caminho acertou.

usage: doctor.py [--wiki PATH] [--ao-vivo] [--conector x]
  --ao-vivo  lê de verdade os links de testes/casos.json e confere o texto esperado. Erro de rede é
             "não deu para testar", nunca "passou".
Nunca mostra o valor de uma chave: só se ela existe.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from conectores import nucleo as N  # noqa: E402


def situacao(nome: str, root: Path | None) -> dict:
    man = N.carregar_manifesto(nome)
    etapas = {}
    for etapa, caminhos in man.get("etapas", {}).items():
        etapas[etapa] = [{"caminho": c["caminho"], "custo": c.get("custo", ""),
                          "pronto": N.requisitos(c) is None, **({"falta": N.requisitos(c)} if N.requisitos(c) else {}),
                          **({"opcionais": {p: "instalado" if tem else "não instalado (o caminho roda sem ele)"
                                            for p, tem in N.opcionais(c).items()}} if N.opcionais(c) else {})}
                         for c in caminhos]
    entrada = {t: {"pronto": N.requisitos(c) is None, **({"falta": N.requisitos(c)} if N.requisitos(c) else {})}
               for t, c in man.get("entrada", {}).items()}
    acoes = {a: ("ligada" if N.ligado(nome, a) else "desligada") for a in man.get("acoes_em_nome_do_dono", {})}
    saida = {"conector": nome, "quebrado": man.get("quebrado"), "etapas": etapas, "entrada": entrada,
             "acoes_em_nome_do_dono": acoes}
    fora_do_padrao = N.validar_manifesto(nome)
    if fora_do_padrao:
        saida["manifesto_fora_do_padrao"] = fora_do_padrao
    if root:
        saida["acertos"] = {k: v for k, v in N.acertos(root).items() if k.startswith(nome + "/")}
    return saida


MARCA = "conectores-apresentados.json"  # em <wiki>/.wiki/: a apresentação já foi mostrada neste wiki


def _em_falta(c: dict) -> tuple[str, list[str]] | None:
    """("programa" | "chave", [nomes]) do que falta para o caminho rodar; None quando não falta ou é opção do dono."""
    progs = [p for p in c.get("exige_programas", []) if not shutil.which(p)]
    if progs:
        return "programa", progs
    chaves = [k for k in c.get("exige_chaves", []) if not N.segredo(k)]
    return ("chave", chaves) if chaves else None


def apresentacao() -> dict:
    """O que os conectores têm pronto neste computador e o que dá para ligar, em frases para o dono.

    Sai dos manifestos: pronto é a etapa com algum caminho sem requisito em falta (diz qual caminho
    vai rodar); "dá para ligar" é todo caminho ou programa opcional em falta que tem `ganho` escrito.
    Grátis vem antes de pago."""
    prontos, ligar = [], {}
    for nome in N.conectores():
        man = N.carregar_manifesto(nome)
        rotulo = re.split(r"[(:]", man["descricao"])[0].strip()
        if man.get("quebrado"):
            prontos.append(f"{rotulo}: quebrado ({man['quebrado']})")
            continue
        por_caminho, sem = {}, []
        for etapa, lista in man.get("etapas", {}).items():
            pronto = next((c["caminho"] for c in lista if N.requisitos(c) is None), None)
            por_caminho.setdefault(pronto, []).append(etapa) if pronto else sem.append(etapa)
        partes = [f"{', '.join(etapas)} por {caminho}" for caminho, etapas in por_caminho.items()]
        prontos.append(f"{rotulo}: " + ("; ".join(partes) if partes else "nada pronto")
                       + (f"; ainda sem {', '.join(sem)}" if sem else ""))
        for c in [c for lista in man.get("etapas", {}).values() for c in lista] + list(man.get("entrada", {}).values()):
            falta = _em_falta(c)
            if falta and c.get("ganho"):
                tipo, nomes = falta
                ligar.setdefault((tipo, *nomes), {"conector": nome, "tipo": tipo, "nomes": nomes, "ganho": c["ganho"],
                                                  "custo": c.get("custo", "")})
            for prog, tem in N.opcionais(c).items():
                ganho = (c.get("ganho_com") or {}).get(prog)
                if not tem and ganho:
                    ligar.setdefault(("programa", prog), {"conector": nome, "tipo": "programa", "nomes": [prog],
                                                          "ganho": ganho, "custo": "grátis"})
    itens = sorted(ligar.values(), key=lambda i: i["custo"] != "grátis")  # ordenação estável: grátis primeiro
    linhas = ["Pronto neste computador, sem configurar nada:"] + [f"- {p}" for p in prontos]
    if itens:
        linhas.append("Dá para ligar depois (opcional):")
        linhas += [f"- {' e '.join(i['nomes'])} ({i['tipo']}, {i['custo']}): {i['ganho']}" for i in itens]
        linhas.append("Para ligar, peça ao Claude (\"instala o crw\", \"autoriza o X\"); chave, você copia e pede para "
                      "guardar. O passo a passo está no LEIAME.md de cada conector.")
    return {"prontos": prontos, "da_para_ligar": itens, "dizer_ao_dono": "\n".join(linhas)}


def primeira_vez(root: Path) -> dict | None:
    """A apresentação, uma vez por wiki: devolve o texto e marca em .wiki/ que já mostrou; depois, None.
    Desliga com LLM_WIKI_SEM_APRESENTACAO=1. Nunca quebra a captura."""
    try:
        marca = Path(root) / ".wiki" / MARCA
        if os.environ.get("LLM_WIKI_SEM_APRESENTACAO") == "1" or marca.exists():
            return None
        a = apresentacao()
        marca.parent.mkdir(parents=True, exist_ok=True)
        marca.write_text(json.dumps({"quando": time.strftime("%Y-%m-%d"), "prontos": a["prontos"],
                                     "da_para_ligar": [" e ".join(i["nomes"]) for i in a["da_para_ligar"]]},
                                    ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return a
    except Exception:
        return None


def ao_vivo(nome: str) -> list[dict]:
    man = N.carregar_manifesto(nome)
    casos = json.loads((N.AQUI / nome / man["testes"]).read_text(encoding="utf-8"))["casos"]
    ler = importlib.import_module(f"conectores.{nome}.ler")
    saida = []
    for c in casos:
        if c.get("pular"):
            saida.append({"caso": c["nome"], "resultado": "pulou", "motivo": c["pular"]})
            continue
        try:
            res = ler.ler(c["url"])
        except Exception as e:
            saida.append({"caso": c["nome"], "resultado": "sem teste", "motivo": f"erro: {e}"})
            continue
        if not res.get("ok"):
            saida.append({"caso": c["nome"], "resultado": "falhou", "etapas": res["etapas"]})
            continue
        md = ler.para_markdown(res)
        faltou = [t for t in c.get("contem", []) if t not in md]
        errado = {e: res["etapas"].get(e, {}).get("estado") for e, esperado in c.get("etapas", {}).items()
                  if res["etapas"].get(e, {}).get("estado") != esperado}
        saida.append({"caso": c["nome"], "resultado": "passou" if not faltou and not errado else "falhou",
                      **({"texto_que_faltou": faltou} if faltou else {}), **({"etapas_diferentes": errado} if errado else {})})
    return saida


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki")
    ap.add_argument("--conector")
    ap.add_argument("--ao-vivo", action="store_true")
    ap.add_argument("--resumo", action="store_true", help="só o que está pronto e o que dá para ligar, em frases")
    a = ap.parse_args()
    if a.resumo:
        print(apresentacao()["dizer_ao_dono"])
        return 0
    root = None
    try:
        import wikilib as W
        root = W.wiki_root(a.wiki)
    except Exception:
        pass
    nomes = [a.conector] if a.conector else N.conectores()
    cofre = N.SEG.cofre_do_sistema()
    rel = {"config_do_dono": str(N.CONFIG), "cofre": cofre.nome if cofre else "arquivo protegido (sem cofre do sistema)",
           "conectores": [situacao(n, root) for n in nomes]}
    if a.ao_vivo:
        rel["ao_vivo"] = {n: ao_vivo(n) for n in nomes}
    print(json.dumps(rel, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
