#!/usr/bin/env python3
"""A rodada da noite do conector do YouTube, e os avisos que ela deixa para a revisão da manhã.

  rotina.py rodar [--wiki W]        lista os curtidos novos pela API e guarda cada vídeo em raw/
  rotina.py avisos [--wiki W]       o que o dono precisa saber ou fazer (é o que a revisão da manhã mostra)
  rotina.py agendar [--hora 1]      agenda a rodada todo dia neste Mac (LaunchAgent); `desagendar` tira

Só captura: virar página de estudo é trabalho da skill, quando o dono abre o wiki. Nada aqui curte, descurte,
comenta ou se inscreve. O que aconteceu fica em `<wiki>/.wiki/youtube-rotina.json`.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import comum as C  # noqa: E402
from conectores import nucleo as N  # noqa: E402
from conectores.youtube import entrada as E  # noqa: E402

TENTATIVAS = 3           # noites seguidas tentando um post que falhou
PARADA_HORAS = 36        # sem rodar há mais que isso, a revisão avisa
ROTULO = "com.wiki.rotina-youtube"
FAZER = {"autorizar": "O YouTube precisa ser autorizado de novo. Peça: \"autoriza o YouTube\".",
         "desligada": "A YouTube Data API está desligada no projeto do Google do app: ative em "
                      "console.cloud.google.com > APIs e serviços > YouTube Data API v3."}


def _dormir(segundos: float) -> None:
    time.sleep(segundos)


def _arquivo(root: Path) -> Path:
    return Path(root) / ".wiki" / "youtube-rotina.json"


def _estado(root: Path) -> dict:
    try:
        return json.loads(_arquivo(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _gravar(root: Path, estado: dict) -> None:
    arq = _arquivo(root)
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")


def _agora() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def capturar(root: Path, url: str) -> dict:
    """Guarda um vídeo em raw/ pelo caminho normal de captura (yt-dlp e legenda; ScrapeCreators de reserva)."""
    import fetch_source as F
    try:
        code, out = F.fetch_one(url, Path(root))
    except (Exception, SystemExit) as e:
        return {"ok": False, "erro": f"{type(e).__name__}: {e}"[:200]}
    return {"ok": code == 0, "path": out.get("path"), "ja_existia": bool(out.get("ja_existia")), "erro": out.get("error")}


def fazer_telas(root: Path, capturados: list[dict]) -> dict:
    """As telas dos vídeos que entraram nesta rodada (até `telas_por_rodada`), só num Mac com Apple Intelligence:
    baixa na maior resolução, tira os quadros, os modelos da Apple descrevem as telas e o vídeo é apagado.
    Falha aqui não derruba a rodada."""
    from conectores.youtube import telas as T
    limite = int((N.carregar_manifesto("youtube").get("regras") or {}).get("telas_por_rodada", 5))
    feitas, falhas = 0, []
    pronto = T.apple()
    if pronto != "sim":  # Windows ou Mac sem Apple Intelligence: só legenda, nada é baixado
        return {"feitas": 0, "so_legenda": pronto}
    if T.falta():
        return {"feitas": 0, "falta": T.falta()}
    for c in capturados[:limite]:
        try:
            r = T.gerar(c["url"], root)
        except Exception as e:  # noqa: BLE001
            r = {"ok": False, "erro": f"{type(e).__name__}: {e}"[:200]}
        if r.get("ok"):
            feitas += 1
        else:
            falhas.append({"url": c["url"], "erro": r.get("erro")})
    return {"feitas": feitas, "falhas": falhas, "ficaram": max(0, len(capturados) - limite)}


def rodar(root: Path) -> dict:
    """Uma rodada: lista o que é novo, captura e grava o resumo. Nunca levanta erro."""
    root = Path(root)
    estado = _estado(root)
    r = E.listar(root)
    fila = {u: {"url": u, **v} for u, v in (estado.get("falhas") or {}).items() if v.get("tentativas", 0) < TENTATIVAS}
    desistiu = [u for u, v in (estado.get("falhas") or {}).items() if v.get("tentativas", 0) >= TENTATIVAS]
    for p in r["novos"]:
        fila.setdefault(p["url"], {"url": p["url"], "tentativas": 0})
    capturados, falhas = [], {}
    for i, item in enumerate(fila.values()):  # um por vez, com pausa curta: o yt-dlp lê a página pública do vídeo
        if i:
            _dormir(random.uniform(1, 2))
        c = capturar(root, item["url"])
        if c["ok"]:
            if not c["ja_existia"]:
                capturados.append({"url": item["url"], "path": c["path"]})
        else:
            falhas[item["url"]] = {"tentativas": item.get("tentativas", 0) + 1, "erro": (c.get("erro") or "")[:200]}
    telas = fazer_telas(root, capturados)
    sem_pagina = [c for c in (estado.get("sem_pagina") or []) + capturados if Path(c["path"]).exists()]
    resumo = {"quando": _agora(), "novos": r["quantos"], "capturados": len(capturados), "falharam": len(falhas), "telas": telas,
              "desistiu": desistiu, "primeira": bool(r.get("primeira")), **({"parou": r["parou"]} if r.get("parou") else {})}
    estado.update({"ultima": resumo, "falhas": falhas, "sem_pagina": sem_pagina[-300:]})
    estado["historico"] = ((estado.get("historico") or []) + [resumo])[-30:]
    _gravar(root, estado)
    return resumo


# ---------------------------------------------------------------- avisos para a revisão da manhã
def _horas_desde(quando: str, agora: dt.datetime) -> float:
    try:
        return (agora - dt.datetime.fromisoformat(quando)).total_seconds() / 3600
    except ValueError:
        return 0.0


def avisos(root: Path, agora: dt.datetime | None = None) -> dict:
    """O que a revisão da manhã mostra: {'fazer': [...], 'saber': [...], 'esperando': {...}}. Só lê."""
    root = Path(root)
    agora = agora or dt.datetime.now()
    estado = _estado(root)
    fazer, saber = [], []
    ultima = estado.get("ultima") or {}
    if ultima:
        parou = ultima.get("parou") or {}
        if parou.get("tipo") in FAZER:
            fazer.append({"tipo": parou["tipo"], "texto": FAZER[parou["tipo"]]})
        elif parou.get("tipo") == "cota":
            saber.append({"tipo": "cota", "texto": "A cota diária da API do YouTube acabou; a próxima noite tenta de novo."})
        elif parou.get("tipo") == "erro":
            saber.append({"tipo": "erro", "texto": f"A rodada da noite não leu os curtidos: {parou.get('motivo')}"})
        if ultima.get("primeira"):
            saber.append({"tipo": "primeira", "texto": "Primeira rodada: marquei o que você já tinha curtido como visto. Daqui "
                          "em diante entram só os vídeos que você curtir."})
        if _horas_desde(ultima.get("quando", ""), agora) > PARADA_HORAS:
            saber.append({"tipo": "parada", "texto": f"A rodada da noite não roda desde {ultima.get('quando', '?')[:10]}."})
        if ultima.get("desistiu"):
            saber.append({"tipo": "desistiu", "texto": f"Desisti de {len(ultima['desistiu'])} post(s) depois de "
                          f"{TENTATIVAS} noites sem conseguir baixar: " + ", ".join(ultima["desistiu"][:5])})
    esperando = [c for c in estado.get("sem_pagina") or [] if Path(c["path"]).exists() and not C.tem_pagina(root, c["path"])]
    return {"fazer": fazer, "saber": saber,
            "esperando": {"quantos": len(esperando), "caminhos": [c["path"] for c in esperando]},
            "ultima": {k: ultima.get(k) for k in ("quando", "novos", "capturados", "falharam")} if ultima else None}


def texto_dos_avisos(a: dict) -> list[str]:
    """As linhas da seção do YouTube na revisão; [] quando não há nada a dizer."""
    if not a or not (a.get("fazer") or a.get("saber") or (a.get("esperando") or {}).get("quantos")):
        return []
    L = ["## Do YouTube", ""]
    u = a.get("ultima")
    if u and u.get("quando"):
        L += [f"Última rodada: {u['quando'][:16].replace('T', ' ')}, {u.get('capturados') or 0} vídeo(s) curtido(s) "
              "guardado(s)" + (f", {u['falharam']} com falha (tento de novo na próxima)" if u.get("falharam") else "") + ".", ""]
    if a.get("fazer"):
        L += ["Só você pode fazer:"] + [f"- {i['texto']}" for i in a["fazer"]] + [""]
    if a.get("saber"):
        L += ["Para você saber:"] + [f"- {i['texto']}" for i in a["saber"]] + [""]
    n = (a.get("esperando") or {}).get("quantos")
    if n:
        L += [f"{n} vídeo(s) do YouTube esperando virar página. Diga: \"processa o que entrou do YouTube\".", ""]
    return L


# ---------------------------------------------------------------- agendar no Mac
def _plist() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{ROTULO}.plist"


def agendar(root: Path, hora: int = 1, minuto: int = 45) -> dict:
    """Agenda `rodar` todo dia neste Mac. Não precisa de navegador: é pela API."""
    if sys.platform != "darwin":
        return {"ok": False, "motivo": "o agendamento automático só existe para o Mac por enquanto"}
    import plistlib
    registro = Path.home() / ".config" / "wiki" / "rotina-youtube.log"
    registro.parent.mkdir(parents=True, exist_ok=True)
    dados = {"Label": ROTULO,
             "ProgramArguments": [sys.executable, str(Path(__file__).resolve()), "rodar", "--wiki", str(Path(root).resolve())],
             "StartCalendarInterval": {"Hour": int(hora), "Minute": int(minuto)},
             "StandardOutPath": str(registro), "StandardErrorPath": str(registro),
             "EnvironmentVariables": {"PATH": os.environ.get("PATH", "/usr/bin:/bin")},
             "ProcessType": "Background"}
    alvo = _plist()
    alvo.parent.mkdir(parents=True, exist_ok=True)
    dominio = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", dominio, str(alvo)], capture_output=True)
    with open(alvo, "wb") as f:
        plistlib.dump(dados, f)
    r = subprocess.run(["launchctl", "bootstrap", dominio, str(alvo)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {"ok": r.returncode == 0, "hora": f"{int(hora):02d}:{int(minuto):02d}", "wiki": str(Path(root).resolve()),
            "registro": str(registro), **({"motivo": r.stderr.strip()} if r.returncode else {})}


def desagendar() -> dict:
    alvo = _plist()
    if sys.platform == "darwin":
        subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(alvo)], capture_output=True)
    existia = alvo.exists()
    if existia:
        alvo.unlink()
    return {"ok": True, "existia": existia}


def main() -> int:
    import argparse
    import wikilib as W
    ap = argparse.ArgumentParser(description="Rodada da noite do conector do YouTube.")
    ap.add_argument("acao", choices=["rodar", "avisos", "agendar", "desagendar"])
    ap.add_argument("--wiki")
    ap.add_argument("--hora", type=int, default=1)
    ap.add_argument("--minuto", type=int, default=45)
    ap.add_argument("--texto", action="store_true", help="com avisos: como a revisão mostra")
    a = ap.parse_args()
    if a.acao == "desagendar":
        print(json.dumps(desagendar(), ensure_ascii=False))
        return 0
    root = W.wiki_root(a.wiki)
    if a.acao == "rodar":
        print(json.dumps(rodar(root), ensure_ascii=False, indent=1))
        return 0
    if a.acao == "avisos":
        r = avisos(root)
        print("\n".join(texto_dos_avisos(r)) if a.texto else json.dumps(r, ensure_ascii=False, indent=1))
        return 0
    r = agendar(root, a.hora, a.minuto)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
