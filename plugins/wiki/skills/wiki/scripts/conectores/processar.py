#!/usr/bin/env python3
"""O "processa" do dono: puxa agora o que há de novo em TODOS os serviços conectados, de uma vez.

  processar.py [--wiki W]             roda a rodada de cada serviço conectado e lista o que espera virar página
  processar.py --so-ver [--wiki W]    não puxa nada: só lista o que já está guardado esperando

Entra todo conector com `rotina.py` cuja entrada está pronta neste computador. Conector novo entra sozinho, sem
mexer aqui. Um serviço que falha não segura os outros. Virar página é da skill (Ingestão em lote), com os
`caminhos` da saída, que já estão em `raw/`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from conectores import nucleo as N  # noqa: E402


def prontos() -> tuple[list[str], dict[str, str]]:
    """(conectores que dá para puxar agora, {conector: o que falta}). Só conta entrada que lê uma conta (exige algo)."""
    sim, nao = [], {}
    for nome in N.conectores():
        entradas = [c for c in (N.carregar_manifesto(nome).get("entrada") or {}).values()
                    if any(k.startswith("exige_") for k in c)]
        if not entradas or not (N.AQUI / nome / "rotina.py").exists():
            continue
        faltas = [N.requisitos(c) for c in entradas]
        if None in faltas:
            sim.append(nome)
        else:
            nao[nome] = faltas[0]
    return sim, nao


def processar(root: Path, puxar: bool = True) -> dict:
    """Nunca levanta erro: o que falhou num serviço vira `erro` dele."""
    root = Path(root)
    sim, nao = prontos()
    servicos, caminhos = {}, {}
    for nome in sim:
        try:
            rotina = N.modulo(nome, "rotina")
            r = rotina.rodar(root) if puxar else {}
            a = rotina.avisos(root)
            espera = (a.get("esperando") or {}).get("caminhos") or []
            caminhos.update({str(Path(c).resolve()): None for c in espera})  # o mesmo link salvo em dois lugares conta uma vez
            servicos[nome] = {**{k: r[k] for k in ("novos", "capturados", "falharam", "primeira", "parou", "erros") if r.get(k)},
                              "esperando": len(espera), "fazer": [i["texto"] for i in a.get("fazer") or []]}
        except (Exception, SystemExit) as e:
            servicos[nome] = {"erro": f"{type(e).__name__}: {e}"[:300]}
    return {"servicos": servicos, "nao_conectados": nao, "quantos": len(caminhos), "caminhos": list(caminhos)}


def main() -> int:
    import argparse
    import wikilib as W
    ap = argparse.ArgumentParser(description="Puxa o que há de novo em todos os serviços conectados.")
    ap.add_argument("--wiki")
    ap.add_argument("--so-ver", action="store_true")
    a = ap.parse_args()
    r = processar(W.wiki_root(a.wiki), not a.so_ver)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 1 if any("erro" in s for s in r["servicos"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
