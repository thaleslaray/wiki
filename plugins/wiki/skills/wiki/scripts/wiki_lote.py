#!/usr/bin/env python3
"""Ingestão em lote: a fila, a marcação de cada fonte e a conta de fechamento.

uso:
  wiki_lote.py fila --de RESULTADO.json | FONTE...   monta (ou estende) a fila em raw/_fila.md
  wiki_lote.py proxima [--json]                       a rodada a fazer agora (o ponto de retomada)
  wiki_lote.py marcar FONTE --feita PAG | --juntada PAG | --adiada "motivo"
  wiki_lote.py mapa FONTE --cria PAG... --ganha "PAG=o que ganhou"... --contradiz "PAG=o quê"...
                                                      grava em .wiki/estado.json o que a fonte criou e o que
                                                      cada página ganhou, e imprime as linhas para o log
  wiki_lote.py estado FONTE [--json]                  na reingestão: igual, mudou ou sem estado, e o que refazer
  wiki_lote.py fechar [--rodada N] [--revisao ARQ.json] [--json]
                                                      a conta de fechamento: fontes da rodada = feitas +
                                                      juntadas + adiadas com motivo, cada página revisada
  wiki_lote.py inventario ARQ.json                    confere o inventário de blocos que o subagente devolveu

A fila é escrita só por este script. Cada rodada tem no máximo 10 fontes profundas; as fontes
leves (post ou texto curto, menos de 40 linhas) seguem direto, na primeira rodada aberta, sem contar
nas 10. RESULTADO.json é o que o fetch_source.py imprime num lote (ou - para ler da entrada).
Fonte que já tem página de estudo (está em `sources:` de uma página de sources/) não entra.
Todos aceitam --wiki CAMINHO e --today AAAA-MM-DD.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402

FILA = "raw/_fila.md"
ESTADO = ".wiki/estado.json"
POR_RODADA = 10
LEVE_MAX = 40                       # linhas: abaixo disso, post ou texto colado é fonte leve
TIPOS_LEVES = ("post", "texto-colado")
ESTADOS = ("feita", "juntada", "adiada")
OLHO_MAX = 5                        # itens que merecem o olho do dono no resumo
ITEM_RE = re.compile(r"^- \[([ x])\] (\S+) \((leve|profunda), (\d+) linhas\)(?: (feita|juntada|adiada): (.+))?\s*$")
FUNCOES = ("afirmacao", "definicao", "mecanismo", "exemplo", "evidencia", "ressalva", "comercial",
           "instalacao", "sem-uso")
LINHAS_RE = re.compile(r"^\s*(\d+)\s*(?:-\s*(\d+))?\s*$")
RODADA_RE = re.compile(r"^## Rodada (\d+)\s*$")


# ---------------------------------------------------------------- the queue file
def ler_fila(root: Path) -> list[dict]:
    p = root / FILA
    if not p.exists():
        return []
    itens, rodada = [], 0
    for line in W.read(p).splitlines():
        m = RODADA_RE.match(line)
        if m:
            rodada = int(m.group(1))
            continue
        m = ITEM_RE.match(line)
        if m and rodada:
            itens.append({"rodada": rodada, "fonte": m.group(2), "peso": m.group(3), "linhas": int(m.group(4)),
                          "estado": m.group(5) or "pendente", "nota": (m.group(6) or "").strip()})
    return itens


def gravar_fila(root: Path, itens: list[dict], hoje: str) -> None:
    out = ["# Fila do lote", "",
           f"Escrita pelo `wiki_lote.py`; não edite à mão. Até {POR_RODADA} fontes profundas por rodada; "
           "as leves seguem direto. Atualizada em " + hoje + ".", ""]
    for n in sorted({i["rodada"] for i in itens}):
        out += [f"## Rodada {n}", ""]
        for i in (x for x in itens if x["rodada"] == n):
            marca = "x" if i["estado"] != "pendente" else " "
            fim = f" {i['estado']}: {i['nota']}" if i["estado"] != "pendente" else ""
            out.append(f"- [{marca}] {i['fonte']} ({i['peso']}, {i['linhas']} linhas){fim}")
        out.append("")
    (root / FILA).write_text("\n".join(out), encoding="utf-8")


def rodadas(itens: list[dict]) -> list[int]:
    return sorted({i["rodada"] for i in itens})


def rodada_aberta(itens: list[dict]) -> int | None:
    abertas = [i["rodada"] for i in itens if i["estado"] == "pendente"]
    return min(abertas) if abertas else None


# ---------------------------------------------------------------- sources
def relativo(root: Path, p: str) -> str | None:
    path = Path(p)
    if path.is_absolute():
        try:
            return path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return None
    return path.as_posix()


def com_pagina(root: Path) -> set[str]:
    """Sources that already have a study page."""
    out: set[str] = set()
    for p in sorted((root / "sources").glob("*.md")):
        fm, _, _ = W.parse_frontmatter(W.read(p))
        out.update(str(x).strip() for x in W.as_list((fm or {}).get("sources")))
    return out


def peso(root: Path, rel: str) -> tuple[str, int]:
    text = W.read(root / rel)
    fm, body, _ = W.parse_frontmatter(text)
    fm = fm or {}
    linhas = fm.get("tamanho") if isinstance(fm.get("tamanho"), int) else len(body.splitlines())
    leve = str(fm.get("tipo") or "") in TIPOS_LEVES and linhas < LEVE_MAX
    return ("leve" if leve else "profunda"), linhas


def fontes_do_resultado(root: Path, arq: str) -> list[str]:
    txt = sys.stdin.read() if arq == "-" else Path(arq).read_text(encoding="utf-8")
    d = json.loads(txt)
    res = d.get("resultados", [d]) if isinstance(d, dict) else d
    out = []
    for r in res:
        if r.get("ok") and r.get("path"):
            out.append(r["path"])
        # a Drive folder has no path of its own: its files come in `arquivos`, each ok or not on its own
        out += [x["path"] for x in r.get("arquivos") or [] if isinstance(x, dict) and x.get("ok") and x.get("path")]
    return out


# ---------------------------------------------------------------- commands
def veio_de(root: Path, rel: str) -> str | None:
    fm, _, _ = W.parse_frontmatter(W.read(root / rel))
    v = (fm or {}).get("veio_de")
    return str(v) if v else None


def cmd_fila(root: Path, a) -> int:
    pedidas = list(a.fontes)
    if a.de:
        pedidas += fontes_do_resultado(root, a.de)
    itens = ler_fila(root)
    ja = {i["fonte"] for i in itens} | com_pagina(root)
    novas, fora, com_post = [], [], []
    proprios = {relativo(root, x) for x in (a.proprio or [])}
    for p in [*pedidas, *(a.proprio or [])]:
        rel = relativo(root, p)
        if not rel or not rel.startswith("raw/") or not (root / rel).is_file():
            fora.append(f"{p}: não é uma fonte em raw/")
            continue
        if Path(rel).suffix.lower() not in (".md", ".txt") or rel == FILA:
            continue  # images and PDFs travel with their text
        if rel in ja:
            continue
        if rel not in proprios and veio_de(root, rel):
            com_post.append(rel)  # a destination is studied inside the study page of the post that points to it
            continue
        ja.add(rel)
        novas.append((rel, *peso(root, rel)))
    # new deep sources start after the last round; light ones join the first open round
    base = max(rodadas(itens), default=0)
    aberta = rodada_aberta(itens) or base + 1
    profundas = [n for n in novas if n[1] == "profunda"]
    for k, (rel, pe, ln) in enumerate(profundas):
        itens.append({"rodada": base + 1 + k // POR_RODADA, "fonte": rel, "peso": pe, "linhas": ln,
                      "estado": "pendente", "nota": ""})
    for rel, pe, ln in (n for n in novas if n[1] == "leve"):
        itens.append({"rodada": aberta, "fonte": rel, "peso": pe, "linhas": ln, "estado": "pendente", "nota": ""})
    itens.sort(key=lambda i: i["rodada"])
    gravar_fila(root, itens, a.today)
    leves = sum(1 for n in novas if n[1] == "leve")
    print(f"fila: {len(novas)} fonte(s) nova(s) ({len(profundas)} profunda(s), {leves} leve(s)); "
          f"{len(rodadas(itens))} rodada(s) em {FILA}")
    if com_post:
        print(f"{len(com_post)} destino(s) vão na página do post que apontou para eles, sem rodada própria "
              "(o destino que é o assunto do post entra com --proprio)")
    for f in fora:
        print(f"fora da fila: {f}")
    return 0 if not fora else 1


def cmd_proxima(root: Path, a) -> int:
    itens = ler_fila(root)
    n = rodada_aberta(itens)
    fontes = [i for i in itens if i["rodada"] == n and i["estado"] == "pendente"] if n else []
    d = {"rodada": n, "rodadas": len(rodadas(itens)), "fontes": fontes,
         "restam": sum(1 for i in itens if i["estado"] == "pendente")}
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
    elif n is None:
        print("fila vazia: nada a fazer" if not itens else "fila concluída: todas as fontes têm destino")
    else:
        print(f"rodada {n} de {d['rodadas']}: {len(fontes)} fonte(s) a fazer; restam {d['restam']} na fila")
        for i in fontes:
            print(f"- {i['fonte']} ({i['peso']}, {i['linhas']} linhas)")
    return 0


def cmd_marcar(root: Path, a) -> int:
    itens = ler_fila(root)
    rel = relativo(root, a.fonte)
    alvo = [i for i in itens if i["fonte"] == rel]
    if not alvo:
        print(f"{a.fonte} não está na fila ({FILA})", file=sys.stderr)
        return 1
    estado, nota = next((e, getattr(a, e)) for e in ESTADOS if getattr(a, e) is not None)
    nota = (nota or "").strip()
    if not nota:
        print("diga o destino (--feita/--juntada PAGINA) ou o motivo (--adiada \"...\")", file=sys.stderr)
        return 1
    if estado != "adiada":
        nota = relativo(root, nota) or nota
        if not (root / nota).is_file() or not nota.endswith(".md"):
            print(f"a página {nota} não existe", file=sys.stderr)
            return 1
    alvo[0].update(estado=estado, nota=nota)
    gravar_fila(root, itens, a.today)
    print(f"{rel}: {estado} ({nota}); restam {sum(1 for i in itens if i['estado'] == 'pendente')} na fila")
    return 0


def faixas(nums: list[int]) -> str:
    out, ini = [], None
    for k, n in enumerate(nums):
        if ini is None:
            ini = n
        if k + 1 == len(nums) or nums[k + 1] != n + 1:
            out.append(f"{ini}-{n}" if n != ini else str(n))
            ini = None
    return ", ".join(out)


def conferir_inventario(root: Path, inv: dict) -> tuple[list[str], int]:
    """Problems of one source's inventory: blocks in order, a known job, lines inside the body,
    and every non-blank body line in some block."""
    rel = str(inv.get("fonte") or "")
    if not rel or not (root / rel).is_file():
        return [f"{rel or '(sem fonte)'}: a fonte não existe"], 0
    text = W.read(root / rel)
    linhas = text.splitlines()
    fm, body = W.split_frontmatter(text)
    ini = len(linhas) - len(body.splitlines()) + 1
    probs, cobertas, fim_ant = [], set(), 0
    blocos = inv.get("blocos") or []
    if not blocos:
        return [f"{rel}: inventário sem blocos"], 0
    for k, b in enumerate(blocos, 1):
        m = LINHAS_RE.match(str(b.get("linhas", "")))
        if not m:
            probs.append(f"{rel}: bloco {k} sem linhas no formato N-M")
            continue
        a, z = int(m.group(1)), int(m.group(2) or m.group(1))
        funcao = W.slugify(str(b.get("funcao", "")))
        if funcao not in FUNCOES:
            probs.append(f"{rel}: bloco {k} ({a}-{z}) com função '{b.get('funcao')}'; use uma de: {', '.join(FUNCOES)}")
        if z < a or a < ini:
            probs.append(f"{rel}: bloco {k} com linhas {a}-{z} fora do corpo (o corpo começa na linha {ini})")
        if z > len(linhas):
            probs.append(f"{rel}: bloco {k} ({a}-{z}) passa do fim da fonte (linha {len(linhas)})")
        if a <= fim_ant:
            probs.append(f"{rel}: bloco {k} ({a}-{z}) fora de ordem ou por cima do anterior (que vai até {fim_ant})")
        fim_ant = max(fim_ant, z)
        cobertas.update(range(a, z + 1))
    sem = [n for n in range(ini, len(linhas) + 1) if linhas[n - 1].strip() and n not in cobertas]
    if sem:
        probs.append(f"{rel}: linhas {faixas(sem)} sem bloco")
    return probs, len(blocos)


def cmd_inventario(root: Path, a) -> int:
    d = json.loads(Path(a.arquivo).read_text(encoding="utf-8"))
    invs = d if isinstance(d, list) else [d]
    falhou = False
    for inv in invs:
        probs, n = conferir_inventario(root, inv)
        if probs:
            falhou = True
            for p in probs:
                print(f"REPROVA {p}")
        else:
            print(f"ok {inv['fonte']}: {n} blocos cobrem a fonte inteira")
    return 1 if falhou else 0


def ler_estado(root: Path) -> dict:
    p = root / ESTADO
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"fontes": {}}


def gravar_estado(root: Path, est: dict) -> None:
    (root / ".wiki").mkdir(exist_ok=True)
    gi = root / ".gitignore"
    atual = gi.read_text(encoding="utf-8") if gi.exists() else ""
    if ".wiki/" not in atual.split():
        gi.write_text(atual + ("" if atual.endswith("\n") or not atual else "\n") + ".wiki/\n", encoding="utf-8")
    (root / ESTADO).write_text(json.dumps(est, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def pares(valores: list[str], opcao: str) -> tuple[dict, list[str]]:
    out, probs = {}, []
    for v in valores:
        pag, _, txt = v.partition("=")
        if not txt.strip():
            probs.append(f"{opcao} '{v}': use PAGINA=o que mudou")
        out[pag.strip()] = txt.strip()
    return out, probs


def cmd_mapa(root: Path, a) -> int:
    rel = relativo(root, a.fonte)
    probs = [] if rel and (root / rel).is_file() else [f"a fonte {a.fonte} não existe"]
    ganha, p1 = pares(a.ganha, "--ganha")
    contradiz, p2 = pares(a.contradiz, "--contradiz")
    probs += p1 + p2
    cria = [relativo(root, c) or c for c in a.cria]
    for pag in [*cria, *ganha, *contradiz]:
        if not pag.endswith(".md") or not (root / pag).is_file():
            probs.append(f"a página {pag} não existe")
    if not (cria or ganha):
        probs.append("o mapa precisa de pelo menos uma página criada (--cria) ou que ganhou algo (--ganha)")
    if probs:
        for p in probs:
            print(f"recusado: {p}", file=sys.stderr)
        return 1
    text = W.read(root / rel)
    fm, _, _ = W.parse_frontmatter(text)
    est = ler_estado(root)
    est["fontes"][rel] = {"sha256": W.body_sha256(text), "source_url": (fm or {}).get("source_url"),
                          "data": a.today, "cria": cria, "ganha": ganha, "contradiz": contradiz}
    gravar_estado(root, est)
    nome = lambda pag: f"[[{Path(pag).stem}]]"  # noqa: E731
    print(f"mapa de {rel} gravado em {ESTADO}. Para a entrada do log.md:")
    print(f"- fonte: {rel}")
    for pag in cria:
        print(f"- cria: {nome(pag)}")
    for pag, txt in ganha.items():
        print(f"- ganha: {nome(pag)}: {txt}")
    for pag, txt in contradiz.items():
        print(f"- contradiz: {nome(pag)}: {txt}")
    return 0


def cmd_estado(root: Path, a) -> int:
    rel = relativo(root, a.fonte)
    if not rel or not (root / rel).is_file():
        print(f"a fonte {a.fonte} não existe", file=sys.stderr)
        return 1
    text = W.read(root / rel)
    fm, _, _ = W.parse_frontmatter(text)
    url = (fm or {}).get("source_url")
    fontes = ler_estado(root)["fontes"]
    anterior = rel if rel in fontes else next(
        (k for k, v in sorted(fontes.items(), key=lambda kv: kv[1].get("data") or "", reverse=True)
         if url and v.get("source_url") == url), None)
    if anterior is None:
        d = {"fonte": rel, "situacao": "sem estado", "anterior": None, "refazer": []}
    else:
        e = fontes[anterior]
        igual = e["sha256"] == W.body_sha256(text)
        refazer = list(dict.fromkeys([*e["cria"], *e["ganha"], *e["contradiz"]]))
        d = {"fonte": rel, "situacao": "igual" if igual else "mudou", "anterior": anterior,
             "refazer": [] if igual else refazer, "mapa": e}
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
    elif d["situacao"] == "sem estado":
        print(f"{rel}: sem estado (nenhuma ingestão anterior gravada): ingira como fonte nova")
    elif d["situacao"] == "igual":
        print(f"{rel}: igual a {anterior}, ingerida em {d['mapa']['data']}: nada a refazer")
    else:
        print(f"{rel}: mudou desde {anterior} ({d['mapa']['data']}). Páginas que vieram dela, a revisar:")
        for pag in d["refazer"]:
            print(f"- {pag}")
    return 0


def cmd_fechar(root: Path, a) -> int:
    itens = ler_fila(root)
    n = a.rodada or rodada_aberta(itens) or max(rodadas(itens), default=None)
    da_rodada = [i for i in itens if i["rodada"] == n]
    if not da_rodada:
        print(f"a rodada {n} não está na fila ({FILA})", file=sys.stderr)
        return 1
    revisao: dict = {}
    if a.revisao:
        d = json.loads(Path(a.revisao).read_text(encoding="utf-8"))
        for r in (d if isinstance(d, list) else [d]):
            revisao[relativo(root, str(r.get("pagina", ""))) or ""] = r
    probs, olho = [], []
    conta = {e: sum(1 for i in da_rodada if i["estado"] == e) for e in ESTADOS}
    paginas = []
    for i in da_rodada:
        if i["estado"] == "pendente":
            probs.append(f"{i['fonte']}: sem destino (marque feita, juntada ou adiada com motivo)")
        elif i["estado"] == "adiada":
            olho.append(f"{i['fonte']} ficou para depois: {i['nota']}")
        else:
            fm, _, _ = W.parse_frontmatter(W.read(root / i["nota"])) if (root / i["nota"]).is_file() else (None, "", None)
            if i["fonte"] not in {str(x).strip() for x in W.as_list((fm or {}).get("sources"))}:
                probs.append(f"{i['nota']} não lista {i['fonte']} em sources:")
            if i["nota"] not in paginas:
                paginas.append(i["nota"])
    corrigir = []
    for pag in paginas:
        r = revisao.get(pag)
        if r is None:
            probs.append(f"{pag}: sem revisão (o revisor confere a página contra o raw/)")
        elif str(r.get("veredito", "")).strip().lower() != "ok":
            corrigir += [f"{pag}: {p}" for p in W.as_list(r.get("problemas"))] or [f"{pag}: o revisor pediu correção"]
    olho = (corrigir + olho)[:OLHO_MAX]
    restam = sum(1 for i in itens if i["estado"] == "pendente")
    d = {"rodada": n, "fecha": not probs, "fontes": len(da_rodada),
         "conta": {"feitas": conta["feita"], "juntadas": conta["juntada"], "adiadas": conta["adiada"],
                   "pendentes": sum(1 for i in da_rodada if i["estado"] == "pendente")},
         "problemas": probs, "olho": olho, "restam": restam,
         "rodadas_restantes": len({i["rodada"] for i in itens if i["estado"] == "pendente"})}
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
        return 0 if d["fecha"] else 1
    plural = lambda k, s, p: f"{k} {s if k == 1 else p}"  # noqa: E731
    print(f"rodada {n}: {plural(len(da_rodada), 'fonte', 'fontes')} = {plural(conta['feita'], 'feita', 'feitas')} + "
          f"{plural(conta['juntada'], 'juntada', 'juntadas')} + {plural(conta['adiada'], 'adiada', 'adiadas')}"
          + ("" if not d["conta"]["pendentes"] else f" (e {d['conta']['pendentes']} sem destino)"))
    print("a conta fecha" if d["fecha"] else "a conta NÃO fecha:")
    for p in probs:
        print(f"- {p}")
    if olho:
        print("o que merece o seu olho:")
        for o in olho:
            print(f"- {o}")
    print(f"restam {restam} fonte(s) na fila, em {d['rodadas_restantes']} rodada(s)")
    return 0 if d["fecha"] else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fila")
    f.add_argument("fontes", nargs="*")
    f.add_argument("--de")
    f.add_argument("--proprio", nargs="+", default=[], help="destinos que são o assunto do post: ganham página própria")
    p = sub.add_parser("proxima")
    p.add_argument("--json", action="store_true")
    m = sub.add_parser("marcar")
    m.add_argument("fonte")
    g = m.add_mutually_exclusive_group(required=True)
    for e in ESTADOS:
        g.add_argument(f"--{e}")
    i = sub.add_parser("inventario")
    i.add_argument("arquivo")
    mp = sub.add_parser("mapa")
    mp.add_argument("fonte")
    mp.add_argument("--cria", nargs="+", default=[])
    mp.add_argument("--ganha", nargs="+", default=[])
    mp.add_argument("--contradiz", nargs="+", default=[])
    es = sub.add_parser("estado")
    es.add_argument("fonte")
    es.add_argument("--json", action="store_true")
    fe = sub.add_parser("fechar")
    fe.add_argument("--rodada", type=int)
    fe.add_argument("--revisao")
    fe.add_argument("--json", action="store_true")
    for s in (f, p, m, i, mp, es, fe):
        s.add_argument("--wiki", default=argparse.SUPPRESS)
        s.add_argument("--today", default=argparse.SUPPRESS)
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    if not W.is_wiki(root):
        print(f"não há wiki em {root}", file=sys.stderr)
        return 1
    return {"fila": cmd_fila, "proxima": cmd_proxima, "marcar": cmd_marcar, "inventario": cmd_inventario,
            "mapa": cmd_mapa, "estado": cmd_estado,
            "fechar": cmd_fechar}[a.cmd](root, a)


if __name__ == "__main__":
    sys.exit(main())
