#!/usr/bin/env python3
"""Apelidos das páginas de estudo: de 6 a 14 expressões curtas, do jeito que o dono lembraria da página
meses depois, sem saber o nome ("AirTag barato feito em casa"). O wiki_buscar.py dá peso a eles.

uso: wiki_apelidos.py faltam [--wiki CAMINHO]             as páginas de estudo sem apelidos
     wiki_apelidos.py gravar ARQUIVO.json [--wiki ...]    grava {"pagina": ["apelido", ...]} no cabeçalho

`gravar` confere tudo antes e recusa o arquivo inteiro se um item estiver errado. Não muda o texto da
página nem o `updated:`, e não troca apelidos que já existem (use --trocar)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402

MIN, MAX, LETRAS = 6, 14, 60


def estudo(root: Path) -> dict[str, Path]:
    return {p.stem: p for p in W.wiki_pages(root) if W.rel(root, p).startswith("sources/")}


def tem(p: Path) -> bool:
    fm, _, _ = W.parse_frontmatter(W.read(p))
    return bool([x for x in W.as_list((fm or {}).get("apelidos")) if x])


def erros(dados, paginas: dict[str, Path]) -> list[str]:
    if not isinstance(dados, dict):
        return ['o arquivo precisa ser {"pagina": ["apelido", ...]}']
    out = []
    for nome, lista in dados.items():
        if nome not in paginas:
            out.append(f"{nome}: não existe em sources/")
        elif not isinstance(lista, list) or not all(isinstance(x, str) and x.strip() for x in lista):
            out.append(f"{nome}: os apelidos precisam ser uma lista de textos")
        elif W.split_frontmatter(W.read(paginas[nome]))[0] is None:
            out.append(f"{nome}: a página não tem cabeçalho")
        else:
            unicos = {x.strip().lower() for x in lista}
            if not MIN <= len(unicos) <= MAX:
                out.append(f"{nome}: são {len(unicos)} apelidos diferentes; o certo é de {MIN} a {MAX}")
            ruins = [x for x in lista if len(x.strip()) > LETRAS or "\n" in x or "[[" in x]
            if ruins:
                out.append(f"{nome}: apelido longo demais ou com link: {ruins[0][:80]!r}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["faltam", "gravar"])
    ap.add_argument("arquivo", nargs="?")
    ap.add_argument("--trocar", action="store_true")
    ap.add_argument("--wiki")
    a = ap.parse_args()
    paginas = estudo(W.wiki_root(a.wiki))
    if a.cmd == "faltam":
        sem = [n for n, p in paginas.items() if not tem(p)]
        for n in sem:
            print(n)
        print(f"{len(sem)} de {len(paginas)} páginas de estudo sem apelidos", file=sys.stderr)
        return 0
    if not a.arquivo:
        ap.error("diga o arquivo JSON com os apelidos")
    try:
        dados = json.loads(Path(a.arquivo).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"não consegui ler {a.arquivo}: {e}", file=sys.stderr)
        return 1
    ruins = erros(dados, paginas)
    if ruins:
        print("nada foi gravado:\n- " + "\n- ".join(ruins), file=sys.stderr)
        return 1
    novos = {n: list({x.strip().lower(): x.strip() for x in v}.values()) for n, v in dados.items()
             if a.trocar or not tem(paginas[n])}
    for n, v in novos.items():
        W.update_frontmatter(paginas[n], {"apelidos": v})
    print(f"apelidos gravados em {len(novos)} página(s); {len(dados) - len(novos)} já tinham")
    return 0


if __name__ == "__main__":
    sys.exit(main())
