#!/usr/bin/env python3
"""Chama um executor pelo nome, ou todos os ligados.

usage: rodar.py NOME COMANDO [argumentos do executor]     ex.: rodar.py prova lancar --fonte x --pedido p.md
       rodar.py todos acompanhar [--wiki PATH]            traz de volta o que terminou, de todos os ligados
Confere antes: manifesto no padrão, executor ligado pelo dono, chaves e programas presentes.
Executor desligado não roda: quem liga é o dono, em ~/.config/wiki/executores.json.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from executores import nucleo as E  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    nome, comando, resto = argv[0], argv[1], argv[2:]
    try:
        if nome != "todos":
            return E.chamar(nome, comando, resto)
        if comando not in ("acompanhar", "estado"):
            raise E.Erro("com 'todos' só vale acompanhar ou estado; lancar e fechar pedem o nome do executor")
        brigas = E.conflitos()
        if brigas:
            raise E.Erro(f"há mais de um executor ligado para a mesma decisão ({'; '.join(brigas)}). Desligue um")
        pior = 0
        for n in E.ligados():
            sys.stdout.flush()
            try:
                pior = max(pior, E.chamar(n, comando, resto))
            except E.Erro as e:  # um executor que não pode rodar não para os outros
                print(f"Não fiz ({n}): {e}", file=sys.stderr)
                pior = max(pior, 1)
        return pior
    except E.Erro as e:
        print(f"Não fiz: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
