#!/usr/bin/env python3
"""The wiki in Obsidian: check its settings, fill in what is missing, open the vault.

usage: wiki_obsidian.py conferir [--wiki PATH]
       wiki_obsidian.py aplicar [--grafo-padrao] [--wiki PATH]
       wiki_obsidian.py abrir [--wiki PATH]

conferir  says, for .obsidian/app.json and .obsidian/graph.json, whether each one is
          missing, has every setting of the template, or lacks some. Writes nothing.
aplicar   creates the missing files from references/templates/obsidian/ and adds the
          settings that are missing. Never changes a value the file already has.
          --grafo-padrao also replaces graph.json with the template (the coloured graph),
          keeping the old one as graph.json.antes.
abrir     macOS only. Opens the vault in Obsidian when Obsidian already knows it; otherwise
          opens Obsidian and says which button to press. Says so when Obsidian is missing.
Obsidian rewrites its settings while it is open: after aplicar, close and reopen it.
Exit codes: 0 done, 1 no wiki or not possible here.
"""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402

TPL = Path(__file__).resolve().parent.parent / "references" / "templates" / "obsidian"
REGISTRY = Path.home() / "Library" / "Application Support" / "obsidian" / "obsidian.json"
APP = Path("/Applications/Obsidian.app")


def template(name: str) -> dict:
    return json.loads((TPL / name).read_text(encoding="utf-8"))


def current(root: Path, name: str) -> dict | None:
    p = root / ".obsidian" / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8") or "{}")
    except json.JSONDecodeError:
        return None


def obsidian_running() -> bool:
    return platform.system() == "Darwin" and subprocess.run(
        ["pgrep", "-x", "Obsidian"], capture_output=True).returncode == 0


def missing_groups(have: dict, want: dict) -> list[str]:
    """Colour groups of the template that the graph lacks, only when the graph still uses the template's
    colours (an emptied or wholly replaced list was the owner's choice and stays as it is)."""
    mine = [c.get("query") for c in have.get("colorGroups") or []]
    theirs = [c["query"] for c in want.get("colorGroups") or []]
    if not set(mine) & set(theirs):
        return []
    return [q for q in theirs if q not in mine]


def cmd_conferir(root: Path) -> int:
    for name in W.OBSIDIAN_FILES:
        have, want = current(root, name), template(name)
        if have is None:
            print(f"{name}: falta")
            continue
        missing = [k for k in want if k not in have] + [f"a cor {q}" for q in missing_groups(have, want)]
        print(f"{name}: " + ("completo" if not missing else "faltam " + ", ".join(missing)))
    return 0


def cmd_aplicar(root: Path, grafo_padrao: bool) -> int:
    folder = root / ".obsidian"
    folder.mkdir(exist_ok=True)
    for name in W.OBSIDIAN_FILES:
        path, want = folder / name, template(name)
        have = current(root, name)
        if name == "graph.json" and grafo_padrao and path.exists():
            shutil.copy2(path, folder / "graph.json.antes")
            have = None
        if have is None:
            path.write_text((TPL / name).read_text(encoding="utf-8"), encoding="utf-8")
            print(f"{name}: criado do modelo")
            continue
        added = [k for k in want if k not in have]
        if added:
            have.update({k: want[k] for k in added})
        groups = missing_groups(have, want)
        if groups:  # a colour the template gained later (the synthesis): in front, so it wins over the folder colour
            new = [c for c in want["colorGroups"] if c["query"] in groups]
            have["colorGroups"] = new + have["colorGroups"]
            added += [f"a cor {q}" for q in groups]
        if added:
            path.write_text(json.dumps(have, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"{name}: acrescentei {', '.join(added)}; o resto ficou como estava")
        else:
            print(f"{name}: já tinha tudo; nada mudou")
    if obsidian_running():
        print("o Obsidian está aberto: feche (Cmd+Q) e abra de novo para ele ler as configurações")
    return 0


def known_vault(root: Path) -> bool:
    try:
        vaults = json.loads(REGISTRY.read_text(encoding="utf-8")).get("vaults", {})
    except (OSError, json.JSONDecodeError):
        return False
    return any(Path(v.get("path", "")).resolve() == root.resolve() for v in vaults.values())


def cmd_abrir(root: Path) -> int:
    if platform.system() != "Darwin":
        print("abrir o Obsidian por aqui só funciona no Mac; abra o Obsidian e escolha a pasta do wiki")
        return 1
    if not APP.exists():
        print("o Obsidian não está instalado. Ele é gratuito: baixe em https://obsidian.md e rode de novo")
        return 1
    if known_vault(root):
        subprocess.run(["open", "obsidian://open?path=" + urllib.parse.quote(str(root.resolve()), safe="")])
        print(f"aberto: o Obsidian já conhecia o cofre {root}")
        return 0
    subprocess.run(["open", "-a", "Obsidian"])
    print("o Obsidian abriu na tela inicial porque ainda não conhece este wiki. Clique em "
          "\"Abrir pasta como cofre\" (\"Open folder as vault\", em inglês) e escolha a pasta "
          f"{root}. Das próximas vezes ele abre direto nela.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["conferir", "aplicar", "abrir"])
    ap.add_argument("--grafo-padrao", action="store_true")
    ap.add_argument("--wiki")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    if not W.is_wiki(root):
        print(f"não há wiki em {root}", file=sys.stderr)
        return 1
    if a.cmd == "conferir":
        return cmd_conferir(root)
    if a.cmd == "aplicar":
        return cmd_aplicar(root, a.grafo_padrao)
    return cmd_abrir(root)


if __name__ == "__main__":
    sys.exit(main())
