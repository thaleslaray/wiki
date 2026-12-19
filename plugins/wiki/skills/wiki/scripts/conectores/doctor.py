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
import sys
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
    a = ap.parse_args()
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
