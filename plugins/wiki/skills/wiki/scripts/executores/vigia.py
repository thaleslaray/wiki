#!/usr/bin/env python3
"""Busca sozinho o resultado do que os executores lançaram, e avisa na tela quando fica pronto.

  vigia.py rodar [--wiki W]                       uma conferida: sem nada rodando, sai na hora, sem usar a internet
  vigia.py agendar [--wiki W] [--minutos 20]      confere de tempos em tempos neste Mac (LaunchAgent)
  vigia.py desagendar | agendado
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import wikilib as W  # noqa: E402
from executores import nucleo as E  # noqa: E402

ROTULO = "com.wiki.vigia"


def retrato(root: Path) -> dict[str, dict]:
    """{pagina: campo do executor} de tudo o que já foi lançado."""
    campos = [E.carregar_manifesto(n)["campo"] for n in E.ligados()]
    out = {}
    for p in sorted((Path(root) / "sources").glob("*.md")):
        texto = W.read(p)
        if not any(f"\n{c}:" in texto for c in campos):
            continue
        fm = E.cabecalho(p)
        for c in campos:
            if isinstance(fm.get(c), dict):
                out[p.stem] = {**fm[c], "titulo": fm.get("title") or p.stem}
    return out


def tem_o_que_ver(v: dict, hoje: dt.date) -> bool:
    """Rodando, ou terminou de ontem para cá (a demo sai um pouco depois do relatório)."""
    if v.get("estado") == "rodando":
        return True
    ontem = (hoje - dt.timedelta(days=1)).isoformat()
    return v.get("estado") == "pronta" and str(v.get("terminou_em", "")) >= ontem and not v.get("demo")


def notificar(titulo: str, texto: str) -> None:
    if sys.platform == "darwin":  # o texto vai como argumento: nunca é lido como código
        subprocess.run(["osascript", "-e", "on run a", "-e", "display notification (item 2 of a) with title (item 1 of a)",
                        "-e", "end run", titulo, texto[:200]], capture_output=True)


def rodar(root: Path) -> list[str]:
    antes = retrato(root)
    if not any(tem_o_que_ver(v, dt.date.today()) for v in antes.values()):
        return []
    subprocess.run([sys.executable, str(Path(__file__).with_name("rodar.py")), "todos", "acompanhar", "--wiki", str(root)])
    depois, novas = retrato(root), []
    for nome, v in depois.items():
        if antes.get(nome, {}).get("estado") == "rodando" and v.get("estado") in ("pronta", "falhou"):
            novas.append(nome)
            if v["estado"] == "pronta":
                notificar(f"Teste pronto: {v['titulo']}"[:80], f"{v.get('veredito', '')} Serviu ou não serviu?")
            else:
                notificar(f"O teste não terminou: {v['titulo']}"[:80], str(v.get("veredito", "")))
    if depois != antes:
        import wiki_testar as T
        T.salvar(root, "update: resultado de teste" + (f" ({', '.join(novas)})" if novas else ""))
    return novas


def _plist() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{ROTULO}.plist"


def agendar(root: Path, minutos: int = 20) -> dict:
    if sys.platform != "darwin":
        return {"ok": False, "motivo": "o agendamento automático só existe para o Mac por enquanto"}
    import plistlib
    registro = Path.home() / ".config" / "wiki" / "vigia.log"
    registro.parent.mkdir(parents=True, exist_ok=True)
    dados = {"Label": ROTULO, "StartInterval": int(minutos) * 60, "ProcessType": "Background",
             "ProgramArguments": [sys.executable, str(Path(__file__).resolve()), "rodar", "--wiki", str(Path(root).resolve())],
             "StandardOutPath": str(registro), "StandardErrorPath": str(registro),
             "EnvironmentVariables": {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}}
    alvo, dominio = _plist(), f"gui/{os.getuid()}"
    alvo.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["launchctl", "bootout", dominio, str(alvo)], capture_output=True)
    with open(alvo, "wb") as f:
        plistlib.dump(dados, f)
    r = subprocess.run(["launchctl", "bootstrap", dominio, str(alvo)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {"ok": r.returncode == 0, "minutos": int(minutos), "arquivo": str(alvo), **({"motivo": r.stderr.strip()} if r.returncode else {})}


def desagendar() -> dict:
    alvo = _plist()
    if sys.platform == "darwin":
        subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(alvo)], capture_output=True)
    existia = alvo.exists()
    alvo.unlink(missing_ok=True)
    return {"ok": True, "existia": existia}


def main() -> int:
    ap = argparse.ArgumentParser(description="Busca sozinho o resultado dos executores.")
    ap.add_argument("acao", choices=["rodar", "agendar", "desagendar", "agendado"])
    ap.add_argument("--wiki")
    ap.add_argument("--minutos", type=int, default=20)
    a = ap.parse_args()
    if a.acao == "rodar":
        rodar(W.wiki_root(a.wiki))
        return 0
    r = desagendar() if a.acao == "desagendar" else {"agendado": _plist().exists()} if a.acao == "agendado" else \
        agendar(W.wiki_root(a.wiki), a.minutos)
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
