#!/usr/bin/env python3
"""Link the wiki to Claude's global instructions (~/.claude/CLAUDE.md) with a fixed text.

usage: wiki_ligar.py [--apply] [--claude-md PATH]

Without --apply it only reports, and writes nothing:
  "já ligado"                    the file already mentions workspace/wiki
  "falta ligar (versão: ...)"    followed by the exact section that --apply would add
With --apply it appends that section at the end, touching nothing else, then reads
the file again to confirm. Run --apply only after the person said yes in the chat.

Two fixed versions, chosen by the file itself:
  com brain  the file mentions workspace/brain (the business brain): the wiki section
             says that a plain "guarda isso" still goes to the brain, so the two never
             fight over where to save. The brain section is never edited.
  simples    no brain.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _saida_em_utf8() -> None:
    """No Windows, com Python anterior ao 3.15, a saída usa a página de código antiga: acento e seta saem
    trocados ou derrubam o script. Passa a entrada e a saída para UTF-8, que é o que o Claude lê."""
    for nome in ("stdout", "stderr", "stdin"):
        s = getattr(sys, nome, None)
        try:
            if s is not None and (s.encoding or "").lower().replace("-", "") != "utf8":
                s.reconfigure(encoding="utf-8", **({} if nome == "stdin" else {"errors": "replace"}))
        except (AttributeError, ValueError, OSError):
            pass


_saida_em_utf8()

SIMPLES = (
    "## Wiki\n"
    "O que eu estudo e pesquiso (artigos, cursos, vídeos, ferramentas) fica no meu wiki em "
    "`~/workspace/wiki/`, mantido pela skill `wiki`. Quando eu perguntar o que salvei sobre um assunto, "
    "falar do wiki ou pedir para guardar uma fonte (link, PDF, transcrição) para estudo, use a skill "
    "`wiki` e vá ao wiki primeiro.\n"
)
COM_BRAIN = (
    "## Wiki\n"
    "O que eu estudo e pesquiso (artigos, cursos, vídeos, ferramentas) fica no meu wiki em "
    "`~/workspace/wiki/`, mantido pela skill `wiki`. Use a skill `wiki` quando eu disser \"guarda no wiki\" "
    "(ou falar do wiki ao pedir para guardar) ou perguntar o que estudei ou pesquisei sobre um assunto; "
    "nesse caso, consulte o wiki primeiro. Um \"guarda isso\" ou \"anota\" sem falar do wiki continua indo "
    "para o cérebro (`~/workspace/brain/`). Se um assunto estiver nos dois, cite os dois.\n"
)


def plan(text: str) -> tuple[str, str]:
    """('ligado', '') or ('com brain' | 'simples', section)."""
    if "workspace/wiki" in text:
        return "ligado", ""
    return ("com brain", COM_BRAIN) if "workspace/brain" in text else ("simples", SIMPLES)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--claude-md", default=str(Path.home() / ".claude" / "CLAUDE.md"))
    a = ap.parse_args()
    path = Path(a.claude_md).expanduser()
    before = path.read_text(encoding="utf-8") if path.exists() else ""
    kind, section = plan(before)
    if kind == "ligado":
        print(f"já ligado: {path} já fala do wiki; nada foi alterado")
        return 0
    if not a.apply:
        print(f"falta ligar (versão: {kind}). Com --apply, entra no fim de {path}:\n\n{section}")
        return 0
    sep = "" if not before else ("\n" if before.endswith("\n\n") else ("\n\n" if before.endswith("\n") else "\n\n\n"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(before + sep + section, encoding="utf-8")
    after = path.read_text(encoding="utf-8")
    if not (after.startswith(before) and after.endswith(section)):
        print(f"a edição de {path} não conferiu; confira o arquivo", file=sys.stderr)
        return 1
    print(f"ligado (versão: {kind}): seção Wiki acrescentada no fim de {path}; o resto do arquivo ficou igual")
    return 0


if __name__ == "__main__":
    sys.exit(main())
