#!/usr/bin/env python3
"""A rodada da noite do conector do X, e os avisos que ela deixa para a revisão da manhã.

  rotina.py rodar [--wiki W]     pega os salvos e as curtidas novos, guarda cada post em raw/ e roda o post isca
  rotina.py avisos [--wiki W]    o que o dono precisa saber ou fazer (é o que a revisão da manhã mostra)
  rotina.py feito ID [--wiki W]  o dono já comentou (seguiu, curtiu) naquele post: para de pedir
  rotina.py agendar [--hora 5]   agenda a rodada todo dia neste Mac (LaunchAgent); `desagendar` tira

A rodada só captura: baixar e guardar é trabalho de script. Virar página de estudo é trabalho da skill, quando
o dono abre o wiki; os posts capturados que ainda não têm página aparecem nos avisos.
Nada aqui posta, comenta, segue ou curte. O que aconteceu fica em `<wiki>/.wiki/x-rotina.json`.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import comum as C  # noqa: E402
from conectores import nucleo as N  # noqa: E402
from conectores.x import entrada as E  # noqa: E402
from conectores.x import gatilho as G  # noqa: E402
from conectores.x import isca as IS  # noqa: E402

TIPOS_PADRAO = ["salvos", "curtidas"]
MAXIMO_PADRAO = 30       # por tipo e por noite: a primeira rodada não traz o histórico inteiro
TENTATIVAS = 3           # noites seguidas tentando um post que falhou
AVISO_DIAS = 3           # por quantos dias um resultado do post isca aparece na revisão
PARADA_HORAS = 36        # sem rodar há mais que isso, a revisão avisa
ROTULO = "com.wiki.rotina-x"


def _arquivo(root: Path) -> Path:
    return Path(root) / ".wiki" / "x-rotina.json"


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


def _motivo(e: BaseException) -> str:
    return f"{type(e).__name__}: {e}"[:200]


def capturar(root: Path, url: str) -> dict:
    """Guarda um post em raw/ pelo caminho normal de captura (o conector lê texto, artigo, conversa e vídeo)."""
    import fetch_source as F  # tarde: o fetch_source importa os conectores
    try:
        code, out = F.fetch_one(url, Path(root))
    except (Exception, SystemExit) as e:
        return {"ok": False, "erro": _motivo(e)}
    return {"ok": code == 0, "path": out.get("path"), "ja_existia": bool(out.get("ja_existia")),
            "erro": out.get("error")}


def rodar(root: Path, espera_email: int = 180) -> dict:
    """Uma rodada: lista o que é novo, captura, roda o post isca e grava o resumo. Nunca levanta erro."""
    root = Path(root)
    cfg = N.config("x").get("rotina") or {}
    tipos = cfg.get("tipos") or TIPOS_PADRAO
    maximo = int(cfg.get("maximo") or MAXIMO_PADRAO)
    estado = _estado(root)
    erros, posts, lidos, custo = [], {}, {}, 0.0
    for tipo in tipos:
        try:
            r = E.listar(root, tipo, maximo)
        except (Exception, SystemExit) as e:  # token recusado sai por SystemExit
            erros.append({"onde": tipo, "motivo": _motivo(e)})
            continue
        custo += r.get("custo_estimado_usd") or 0
        lidos[tipo] = r.get("lidos") or []
        for p in r["novos"]:
            posts.setdefault(p["id"], {**p, "veio_de": tipo})
    # os que falharam nas noites anteriores entram de novo, até o limite
    fila = {u: {"url": u, **v} for u, v in (estado.get("falhas") or {}).items() if v.get("tentativas", 0) < TENTATIVAS}
    desistiu = [u for u, v in (estado.get("falhas") or {}).items() if v.get("tentativas", 0) >= TENTATIVAS]
    for p in posts.values():
        fila.setdefault(p["url"], {"url": p["url"], "tentativas": 0})
    capturados, falhas = [], {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for item, r in zip(fila.values(), pool.map(lambda i: capturar(root, i["url"]), list(fila.values()))):
            if r["ok"]:
                if not r["ja_existia"]:
                    capturados.append({"url": item["url"], "path": r["path"]})
            else:
                falhas[item["url"]] = {"tentativas": item.get("tentativas", 0) + 1, "erro": (r.get("erro") or "")[:200]}
    isca = {}
    try:
        isca = IS.rodada(root, list(posts.values()), espera_email)
    except (Exception, SystemExit) as e:
        erros.append({"onde": "post isca", "motivo": _motivo(e)})
    testes = {}
    try:  # salvar + curtir o mesmo post = testar (só com o gatilho ligado pelo dono)
        testes = G.rodada(root, lidos, capturar)
    except (Exception, SystemExit) as e:
        erros.append({"onde": "testes de salvar + curtir", "motivo": _motivo(e)})
    sem_pagina = [c for c in (estado.get("sem_pagina") or []) + capturados if Path(c["path"]).exists()]
    resumo = {"quando": _agora(), "novos": len(posts), "capturados": len(capturados), "falharam": len(falhas),
              "desistiu": desistiu, "custo_estimado_usd": round(custo, 3), "erros": erros,
              "isca": isca.get("estados") or {}, "testes": {i: v["estado"] for i, v in testes.items()}}
    estado.update({"ultima": resumo, "falhas": falhas, "sem_pagina": sem_pagina[-300:]})
    estado["historico"] = ((estado.get("historico") or []) + [resumo])[-30:]
    _gravar(root, estado)
    if testes:
        import wiki_testar as T
        T.salvar(root, f"update: {len(testes)} post(s) salvo(s) e curtido(s) no X para testar")
    return resumo


# ---------------------------------------------------------------- avisos para a revisão da manhã
_tem_pagina = C.tem_pagina  # a regra mora no comum: vale para todo conector com rodada da noite


def _dias_desde(quando: str, agora: dt.datetime) -> float:
    try:
        return (agora - dt.datetime.fromisoformat(quando)).total_seconds() / 86400
    except (TypeError, ValueError):
        return 999.0


def avisos(root: Path, agora: dt.datetime | None = None) -> dict:
    """O que a revisão da manhã mostra: {'fazer': [...], 'saber': [...], 'esperando': {...}}. Só lê."""
    root = Path(root)
    agora = agora or dt.datetime.now()
    estado = _estado(root)
    fazer, saber = [], []
    ultima = estado.get("ultima") or {}
    if ultima:
        for e in ultima.get("erros") or []:
            motivo = e.get("motivo", "")
            if "401" in motivo or "token" in motivo.lower() or "autoriz" in motivo.lower() or "SystemExit" in motivo:
                fazer.append({"tipo": "autorizar", "texto": f"O X recusou o acesso ao ler {e.get('onde')}. "
                              "Peça: \"autoriza o X\"."})
            else:
                saber.append({"tipo": "erro", "texto": f"A rodada da noite falhou em {e.get('onde')}: {motivo}"})
        if _dias_desde(ultima.get("quando", ""), agora) * 24 > PARADA_HORAS:
            saber.append({"tipo": "parada", "texto": f"A rodada da noite não roda desde {ultima.get('quando', '?')[:10]}."})
        if ultima.get("desistiu"):
            saber.append({"tipo": "desistiu", "texto": f"Desisti de {len(ultima['desistiu'])} post(s) depois de "
                          f"{TENTATIVAS} noites sem conseguir baixar: " + ", ".join(ultima["desistiu"][:5])})
    try:
        isca = json.loads((root / ".wiki" / "x-isca.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        isca = {}
    sem_chat = False
    for pid, it in isca.items():
        acoes = it.get("acoes") or []
        ultima_acao = acoes[-1] if acoes else {}
        recente = _dias_desde(ultima_acao.get("quando", ""), agora) <= AVISO_DIAS
        if it.get("estado") == "esperando_dm":
            if it.get("pede_ao_dono") and not it.get("dono_fez"):
                fazer.append({"tipo": "comentar", "id": pid, "url": it.get("url"),
                              "texto": f"@{it.get('autor')} promete um material: {', '.join(it['pede_ao_dono'])}. "
                                       f"{it.get('url')}"})
            if ultima_acao.get("acao") == "não leu a DM":
                sem_chat = True
        elif it.get("estado") == "material_guardado" and recente:
            saber.append({"tipo": "chegou", "id": pid,
                          "texto": f"Chegou o material de @{it.get('autor')}: {Path(it.get('material') or '').name}"})
        elif it.get("estado") == "so_a_previa" and recente:
            saber.append({"tipo": "so_a_previa", "id": pid,
                          "texto": f"De @{it.get('autor')} só consegui o começo: a página pede e-mail e o resto não "
                                   f"veio. {(it.get('dm') or {}).get('links', [''])[0]}"})
        elif it.get("estado") == "link_sem_material" and recente:
            saber.append({"tipo": "sem_material", "id": pid,
                          "texto": f"@{it.get('autor')} mandou a DM, mas não consegui baixar o material: "
                                   f"{(it.get('dm') or {}).get('links', [''])[0]}"})
        elif it.get("estado") == "sem_dm" and recente:
            saber.append({"tipo": "sem_dm", "id": pid,
                          "texto": f"@{it.get('autor')} não mandou a DM prometida; parei de esperar. {it.get('url')}"})
    if sem_chat:
        fazer.append({"tipo": "chat", "texto": "Não consegui ler as DMs do X (chat travado). Peça: \"destrava o chat do X\"."})
    f, s = G.avisos(root, lambda quando: _dias_desde(quando, agora) <= AVISO_DIAS)
    fazer, saber = fazer + f, saber + s
    esperando = [c for c in estado.get("sem_pagina") or [] if Path(c["path"]).exists() and not _tem_pagina(root, c["path"])]
    return {"fazer": fazer, "saber": saber,
            "esperando": {"quantos": len(esperando), "caminhos": [c["path"] for c in esperando]},
            "ultima": {k: ultima.get(k) for k in ("quando", "novos", "capturados", "falharam", "custo_estimado_usd")}
            if ultima else None}


def texto_dos_avisos(a: dict) -> list[str]:
    """As linhas da seção do X na revisão; [] quando não há nada a dizer."""
    if not a or not (a.get("fazer") or a.get("saber") or (a.get("esperando") or {}).get("quantos")):
        return []
    L = ["## Do X", ""]
    u = a.get("ultima")
    if u and u.get("quando"):
        L += [f"Última rodada: {u['quando'][:16].replace('T', ' ')}, {u.get('capturados') or 0} post(s) novo(s) "
              f"guardado(s)" + (f", {u['falharam']} com falha (tento de novo na próxima)" if u.get("falharam") else "")
              + ".", ""]
    if a.get("fazer"):
        L.append("Só você pode fazer:")
        L += [f"- {i['texto']}" + (f"\n  Já fez? Diga: \"já comentei no {i['id']}\"." if i.get("tipo") == "comentar" else "")
              for i in a["fazer"]]
        L.append("")
    if a.get("saber"):
        L.append("Para você saber:")
        L += [f"- {i['texto']}" for i in a["saber"]]
        L.append("")
    n = (a.get("esperando") or {}).get("quantos")
    if n:
        L += [f"{n} post(s) do X guardado(s) esperando virar página. Diga: \"processa o que entrou\".", ""]
    return L


def feito(root: Path, post_id: str) -> bool:
    """O dono já fez a parte dele naquele post isca: a revisão para de pedir. A espera pela DM continua."""
    arq, estado = IS._estado(Path(root))
    it = estado.get(post_id)
    if not it:
        return False
    it["dono_fez"] = True
    it.setdefault("acoes", []).append({"quando": _agora(), "acao": "o dono disse que fez"})
    IS._gravar(arq, estado)
    return True


# ---------------------------------------------------------------- agendar no Mac
def _plist() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{ROTULO}.plist"


def agendar(root: Path, hora: int = 5, minuto: int = 0) -> dict:
    """Agenda `rodar` todo dia neste Mac. Se o Mac estiver dormindo na hora, roda quando acordar."""
    if sys.platform != "darwin":
        return {"ok": False, "motivo": "o agendamento automático só existe para o Mac por enquanto"}
    import plistlib
    registro = Path.home() / ".config" / "wiki" / "rotina-x.log"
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
            "arquivo": str(alvo), "registro": str(registro), **({"motivo": r.stderr.strip()} if r.returncode else {})}


def desagendar() -> dict:
    alvo = _plist()
    if sys.platform == "darwin":
        subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(alvo)], capture_output=True)
    existia = alvo.exists()
    if existia:
        alvo.unlink()
    return {"ok": True, "existia": existia}


def agendada() -> dict | None:
    """O agendamento em vigor neste Mac, ou None."""
    try:
        import plistlib
        with open(_plist(), "rb") as f:
            d = plistlib.load(f)
    except (OSError, ValueError):
        return None
    h = d.get("StartCalendarInterval") or {}
    args = d.get("ProgramArguments") or []
    return {"hora": f"{h.get('Hour', 0):02d}:{h.get('Minute', 0):02d}",
            "wiki": args[args.index("--wiki") + 1] if "--wiki" in args else None}


def main() -> int:
    import argparse
    import wikilib as W
    ap = argparse.ArgumentParser(description="Rodada da noite do conector do X.")
    ap.add_argument("acao", choices=["rodar", "avisos", "feito", "agendar", "desagendar", "agendada"])
    ap.add_argument("valor", nargs="?", help="com feito: o id do post")
    ap.add_argument("--wiki")
    ap.add_argument("--hora", type=int, default=5)
    ap.add_argument("--minuto", type=int, default=0)
    ap.add_argument("--texto", action="store_true", help="com avisos: como a revisão mostra")
    a = ap.parse_args()
    if a.acao == "desagendar":
        print(json.dumps(desagendar(), ensure_ascii=False))
        return 0
    if a.acao == "agendada":
        print(json.dumps(agendada(), ensure_ascii=False))
        return 0
    root = W.wiki_root(a.wiki)
    if a.acao == "rodar":
        r = rodar(root)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0
    if a.acao == "avisos":
        r = avisos(root)
        print("\n".join(texto_dos_avisos(r)) if a.texto else json.dumps(r, ensure_ascii=False, indent=1))
        return 0
    if a.acao == "feito":
        ok = feito(root, a.valor or "")
        print(json.dumps({"ok": ok, **({} if ok else {"motivo": "não achei esse post"})}, ensure_ascii=False))
        return 0 if ok else 1
    r = agendar(root, a.hora, a.minuto)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
