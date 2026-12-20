#!/usr/bin/env python3
"""Diz como estão os executores: quais existem, qual está ligado, o que falta e o que cada um faz fora do wiki.

usage: doctor.py [--executor x] [--ligados] [--json]
  --ligados  só os que o dono ligou, com a decisão que cada um atende e o que preparar antes de lançar
             (é o que a skill lê na revisão da manhã; sem nenhum ligado, sai vazio)
Nunca mostra o valor de uma chave: só se ela existe.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from executores import nucleo as E  # noqa: E402


def situacao(nome: str) -> dict:
    fora = E.validar_manifesto(nome)
    if fora:
        return {"executor": nome, "ligado": E.ligado(nome), "pronto": False, "manifesto_fora_do_padrao": fora}
    m = E.carregar_manifesto(nome)
    falta = E.requisitos(m)
    return {"executor": nome, "decisao": m["decisao"], "descricao": m["descricao"], "ligado": E.ligado(nome),
            "pronto": falta is None and not m.get("quebrado"), **({"falta": falta} if falta else {}),
            **({"quebrado": m["quebrado"]} if m.get("quebrado") else {}),
            "custo": m["custo"], "age_fora": m["age_fora"], "campo": m["campo"], "secao": m["secao"],
            "preparo": m["preparo"], **({"quando_nao": m["quando_nao"]} if m.get("quando_nao") else {}),
            "comandos": sorted(m["comandos"]), "opcoes": E.config(nome), "pasta": str(E.pasta(nome))}


def em_frases(s: dict) -> list[str]:
    if s.get("manifesto_fora_do_padrao"):
        return [f"- {s['executor']}: fora do padrão ({'; '.join(s['manifesto_fora_do_padrao'])})."]
    estado = "ligado" if s["ligado"] else "desligado"
    if s.get("quebrado"):
        estado += f", quebrado ({s['quebrado']})"
    elif s.get("falta"):
        estado += f", mas {s['falta']}"
    L = [f"- {s['executor']} (decisão {s['decisao']}): {estado}. {s['descricao']}",
         f"  Custo: {s['custo']}",
         "  Fora do wiki: " + ("; ".join(s["age_fora"]) if s["age_fora"] else "nada, só escreve no wiki") + ".",
         f"  Antes de lançar: {s['preparo']}"]
    if s.get("quando_nao"):
        L.append(f"  Não lançar quando: {s['quando_nao']}")
    extras = {k: v for k, v in s.get("opcoes", {}).items() if k not in ("ligado", "pasta")}
    if extras:
        L.append("  Opções do dono: " + "; ".join(f"{k} = {v}" for k, v in sorted(extras.items())) + ".")
    return L


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--executor")
    ap.add_argument("--ligados", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    nomes = [a.executor] if a.executor else (E.ligados() if a.ligados else E.executores())
    if a.executor and E.pasta(a.executor) is None:
        print(f"Não conheço o executor {a.executor}.", file=sys.stderr)
        return 1
    sits = [situacao(n) for n in nomes]
    brigas = E.conflitos()
    if a.json:
        print(json.dumps({"executores": sits, "conflitos": brigas, "config": str(E.arquivo_de_config())},
                         ensure_ascii=False, indent=2))
        return 0
    if not sits:
        if not a.ligados:
            print("Nenhum executor instalado.")
        return 0
    for s in sits:
        print("\n".join(em_frases(s)))
    if brigas:
        print(f"ATENÇÃO: mais de um executor ligado para a mesma decisão ({'; '.join(brigas)}). Desligue um.")
    if not a.ligados:
        print(f"Quem liga e desliga é o dono, em {E.arquivo_de_config()}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
