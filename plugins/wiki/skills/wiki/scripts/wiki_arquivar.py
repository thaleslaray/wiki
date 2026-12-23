#!/usr/bin/env python3
"""Arquiva páginas que o dono não usa mais, e as traz de volta. Nada é apagado.

usage: wiki_arquivar.py ver    PAGINA [PAGINA ...] [--lista ARQ]            só mostra o que mudaria
       wiki_arquivar.py tirar  PAGINA [PAGINA ...] [--lista ARQ] [--trechos] [--motivo "..."]
       wiki_arquivar.py voltar PAGINA [PAGINA ...] [--lista ARQ]
       wiki_arquivar.py listar

PAGINA é o nome do arquivo, com ou sem a pasta e o .md. --lista lê um arquivo com uma página por linha.

tirar: move cada página para _archive/<pasta>/ (com `arquivada_em` e `motivo` no cabeçalho), troca os links que
apontavam para ela pelo título com "(arquivada)", tira a linha dela da lista "## Fontes" dos temas e das propostas
de tema. As fontes em raw/ não mudam. Com --trechos, tira também dos temas os trechos cujas notas citam só fontes de
páginas arquivadas (o que também se apoia numa página que ficou permanece); eles vão para _archive/trechos/.

voltar: devolve a página, refaz os links que viraram "(arquivada)" e a encaixa de novo nos temas em que estava
(o tema fica marcado para revisar). Os trechos tirados não voltam sozinhos: o comando diz onde estão.

Se um nome estiver errado, nada é feito. Não salva no histórico: rode o wiki_commit.py depois.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wiki_temas as T  # noqa: E402
import wikilib as W  # noqa: E402

LINK = re.compile(r"!?\[\[([^\]|#\n]+)(#[^\]|\n]*)?(?:\|([^\]\n]*))?\]\]")
DEF = re.compile(r"^\[\^([^\]\s]+)\]:(.*)$")
REF = re.compile(r"\[\^([^\]\s]+)\](?!:)")
ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s")
CERCA = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def nome_de(alvo: str) -> str:
    n = alvo.strip().replace("\\", "/").split("/")[-1]
    return n[:-3] if n.endswith(".md") else n


def _titulo(p: Path) -> str:
    fm, _, _ = W.parse_frontmatter(W.read(p))
    t = str((fm or {}).get("title") or p.stem)
    return t.replace("[", "(").replace("]", ")")


def _partes(texto: str) -> tuple[str, str]:
    """(cabeçalho com as linhas ---, corpo)"""
    m = W.FM_RE.match(texto)
    return (texto[:m.end()], texto[m.end():]) if m else ("", texto)


def _fora_de_codigo(corpo: str, f) -> str:
    saida, dentro = [], None
    for linha in corpo.split("\n"):
        m = CERCA.match(linha)
        if m and dentro is None:
            dentro = m.group(1)
        elif m and m.group(1)[0] == dentro[0] and len(m.group(1)) >= len(dentro):
            dentro = None
        elif dentro is None:
            linha = f(linha)
        saida.append(linha)
    return "\n".join(saida)


def _sem_links(corpo: str, titulos: dict[str, str]) -> tuple[str, int]:
    n = 0

    def linha_nova(linha: str) -> str:
        def troca(m):
            nonlocal n
            alvo = nome_de(m.group(1))
            if alvo not in titulos:
                return m.group(0)
            n += 1
            return f'"{titulos[alvo]}" (arquivada)'
        return LINK.sub(troca, linha)
    return _fora_de_codigo(corpo, linha_nova), n


def _sem_linhas_de_fonte(corpo: str, nomes: set[str]) -> tuple[str, set[str]]:
    """Tira da seção "## Fontes" de um tema a linha de cada página arquivada."""
    m = re.search(r"^## Fontes\s*$", corpo, re.M)
    if not m:
        return corpo, set()
    fim = re.search(r"^(?:## |\[\^)", corpo[m.end():], re.M)
    b = m.end() + fim.start() if fim else len(corpo)
    tiradas, linhas = set(), []
    for linha in corpo[m.end():b].split("\n"):
        q = re.match(r"\s*[-*+]\s+\[\[([^\]|#]+)", linha)
        if q and nome_de(q.group(1)) in nomes:
            tiradas.add(nome_de(q.group(1)))
        else:
            linhas.append(linha)
    return corpo[:m.end()] + "\n".join(linhas) + corpo[b:], tiradas


def _blocos(corpo: str) -> list[str]:
    """Um item de lista (com as linhas que o continuam), um parágrafo, uma linha de tabela ou um bloco de código."""
    blocos: list[str] = []
    junta, cerca = False, None
    for linha in corpo.split("\n"):
        m = CERCA.match(linha)
        if cerca:
            blocos[-1] += "\n" + linha
            if m and m.group(1)[0] == cerca[0] and len(m.group(1)) >= len(cerca):
                cerca, junta = None, False
            continue
        if m:
            cerca = m.group(1)
            blocos.append(linha)
            continue
        solta = not linha.strip() or linha.lstrip().startswith(("|", "#")) or bool(DEF.match(linha))
        if junta and not solta and not ITEM.match(linha):
            blocos[-1] += "\n" + linha
        else:
            blocos.append(linha)
        junta = not solta
    return blocos


def _recuo(bloco: str) -> int | None:
    m = ITEM.match(bloco)
    return len(m.group(1).expandtabs(4)) if m else None


def cortar_trechos(corpo: str, so_arquivadas: set[str]) -> tuple[str, list[str], list[str]]:
    """(corpo novo, trechos tirados, notas deles). Só sai o trecho em que toda nota cita só fonte arquivada."""
    fontes, linha_da_nota = {}, {}
    for linha in corpo.split("\n"):
        m = DEF.match(linha)
        if m:
            linha_da_nota[m.group(1)] = linha
            fontes[m.group(1)] = W.fontes_citadas(m.group(2))
    blocos = _blocos(corpo)

    def sai(b: str) -> bool:
        if DEF.match(b) or CERCA.match(b):
            return False
        refs = REF.findall(b)
        return bool(refs) and all(fontes.get(r) and fontes[r] <= so_arquivadas for r in refs)
    fora = [sai(b) for b in blocos]
    for i in range(len(blocos) - 1, -1, -1):  # um item não sai se um subitem dele fica
        r = _recuo(blocos[i])
        if not fora[i] or r is None:
            continue
        for j in range(i + 1, len(blocos)):
            s = _recuo(blocos[j])
            if s is None or s <= r:
                break
            if not fora[j]:
                fora[i] = False
                break
    tirados = [b for b, f in zip(blocos, fora) if f]
    if not tirados:
        return corpo, [], []
    ficam = [b for b, f in zip(blocos, fora) if not f]
    usadas = {r for b in ficam if not DEF.match(b) for r in REF.findall(b)}
    das_tiradas = {r for b in tirados for r in REF.findall(b)}
    novo = "\n".join(b for b in ficam
                     if not ((m := DEF.match(b)) and m.group(1) in das_tiradas and m.group(1) not in usadas))
    novo = re.sub(r"\n{3,}", "\n\n", novo)
    return novo, tirados, [linha_da_nota[r] for r in linha_da_nota if r in das_tiradas]


def _achar(root: Path, nomes: list[str], base: Path) -> dict[str, Path]:
    achadas, erros = {}, []
    for alvo in nomes:
        n = nome_de(alvo)
        cand = [p for d in W.WIKI_DIRS if (p := base / d / f"{n}.md").is_file()]
        if not cand:
            onde = "no arquivo" if base != root else "no wiki"
            erros.append(f"não achei a página {n} {onde}")
        elif len(cand) > 1:
            erros.append(f"há mais de uma página com o nome {n}")
        else:
            achadas[n] = cand[0]
    if erros:
        raise SystemExit("Nada foi feito:\n- " + "\n- ".join(erros))
    if not achadas:
        raise SystemExit("falta dizer que página")
    return achadas


def tirar(root: Path, nomes: list[str], hoje: str, trechos: bool = False, motivo: str = "",
          so_ver: bool = False) -> dict:
    """Arquiva as páginas. Com so_ver, só calcula: `trechos` vem contado mesmo sem a opção."""
    paginas = _achar(root, nomes, root)
    ja = [n for n, p in paginas.items() if (root / "_archive" / p.relative_to(root)).exists()]
    if ja:
        raise SystemExit("Nada foi feito: já existe no arquivo uma página com o nome " + ", ".join(ja))
    titulos = {n: _titulo(p) for n, p in paginas.items()}
    saindo = set(paginas.values())
    so_arq = W.fontes_so_de_arquivadas(root, saindo)
    novos: dict[Path, str] = {}
    temas: dict[str, dict] = {}
    temas_de: dict[str, list[str]] = {n: [] for n in paginas}
    no_cabecalho = []
    for p in W.wiki_pages(root):
        if p in saindo:
            continue
        texto = W.read(p)
        cab, corpo = _partes(texto)
        sem_fontes = W.sem_caminhos_raw(cab)  # uma fonte em raw/ pode ter o mesmo nome da página
        if any(re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", sem_fontes) for n in paginas):
            no_cabecalho.append(W.rel(root, p))
        e_tema, novo, tir, notas, linhas = p.parent.name == "concepts", corpo, [], [], set()
        if e_tema:
            novo, linhas = _sem_linhas_de_fonte(novo, set(paginas))
            cortado, tir, notas = cortar_trechos(novo, so_arq)
            if trechos:
                novo = cortado
        novo, n_links = _sem_links(novo, titulos)
        for n in linhas:
            temas_de[n].append(p.stem)
        if linhas or tir:
            temas[p.stem] = {"fontes": len(linhas), "trechos": tir, "notas": notas}
        if novo == corpo:
            continue
        mudancas: dict = {"updated": hoje}
        if e_tema:
            citadas = W.fontes_citadas(novo)
            fm, _, _ = W.parse_frontmatter(texto)
            fontes = W.as_list((fm or {}).get("sources"))
            ficam = [s for s in fontes if str(s).strip() not in so_arq or str(s).strip() in citadas]
            if ficam != fontes:
                mudancas["sources"] = ficam
        novos[p] = W.set_frontmatter(cab + novo, mudancas) if cab else novo
    r = {"paginas": {n: W.rel(root, p) for n, p in paginas.items()}, "alteradas": [W.rel(root, p) for p in novos],
         "temas": temas, "no_cabecalho": no_cabecalho}
    if so_ver:
        return r
    for p, texto in novos.items():
        p.write_text(texto, encoding="utf-8")
    if trechos:
        for tema, x in temas.items():
            if x["trechos"]:
                g = root / "_archive" / "trechos" / f"trechos-{tema}.md"
                g.parent.mkdir(parents=True, exist_ok=True)
                antes = W.read(g).rstrip("\n") + "\n\n" if g.exists() else f"# Trechos tirados do tema {tema}\n\n"
                g.write_text(antes + f"## Tirados em {hoje}\n\n" + "\n".join(x["trechos"]) + "\n\n"
                             + "\n".join(x["notas"]) + "\n", encoding="utf-8")
    for n, p in paginas.items():
        destino = root / "_archive" / p.relative_to(root)
        destino.parent.mkdir(parents=True, exist_ok=True)
        p.rename(destino)
        if _partes(W.read(destino))[0]:
            W.update_frontmatter(destino, {"arquivada_em": hoje, "motivo_arquivo": motivo or None,
                                           "temas_antes": temas_de[n] or None})
    props = T.carregar(root)
    mudou = False
    for x in props:
        if x.get("estado") == "proposta" and set(x["fontes"]) & set(paginas):
            x["fontes"] = [f for f in x["fontes"] if f not in paginas]
            mudou = True
    if mudou:
        T.gravar(root, props)
    n_tr = sum(len(x["trechos"]) for x in temas.values()) if trechos else 0
    T.log(root, "archive", f"{len(paginas)} página(s) para _archive/"
          + (f", {n_tr} trecho(s) tirados dos temas" if trechos else "") + (f" ({motivo})" if motivo else "")
          + ": " + ", ".join(paginas), hoje)
    T._indice(root)
    return r


def voltar(root: Path, nomes: list[str], hoje: str) -> dict:
    arq = root / "_archive"
    paginas = _achar(root, nomes, arq)
    ocupadas = [n for n in paginas if any((root / d / f"{n}.md").exists() for d in W.WIKI_DIRS)]
    if ocupadas:
        raise SystemExit("Nada foi feito: já existe no wiki uma página com o nome " + ", ".join(ocupadas))
    temas: dict[str, list[str]] = {}
    marca, repetidos = {}, set()
    for n, p in paginas.items():
        fm, _, _ = W.parse_frontmatter(W.read(p))
        for t in W.as_list((fm or {}).get("temas_antes")):
            temas.setdefault(str(t), []).append(n)
        t = _titulo(p)
        if t in marca:
            repetidos.add(t)
        marca[t] = n
    for n, p in paginas.items():
        if _partes(W.read(p))[0]:
            W.update_frontmatter(p, {"arquivada_em": None, "motivo_arquivo": None, "temas_antes": None})
        destino = root / p.relative_to(arq)
        destino.parent.mkdir(parents=True, exist_ok=True)
        p.rename(destino)
    sem_tema = []
    for t, fs in temas.items():
        if (root / "concepts" / f"{t}.md").exists():
            T.encaixar(root, t, [f for f in fs if (root / "sources" / f"{f}.md").exists()], hoje)
        else:
            sem_tema.append(t)
    refeitos = 0
    for p in W.wiki_pages(root):
        cab, corpo = _partes(W.read(p))
        novo = corpo
        for t, n in marca.items():
            if t in repetidos or p.stem == n:
                continue
            for forma in (f'"{t}" (arquivada)', f"{t} (arquivada)"):
                refeitos += novo.count(forma)
                novo = novo.replace(forma, f"[[{n}]]")
        if novo != corpo:
            p.write_text(cab + novo, encoding="utf-8")
            if cab:
                W.update_frontmatter(p, {"updated": hoje})
    T.log(root, "update", f"{len(paginas)} página(s) voltaram de _archive/: " + ", ".join(paginas), hoje)
    T._indice(root)
    guardados = [f"_archive/trechos/trechos-{t}.md" for t in temas if (arq / "trechos" / f"trechos-{t}.md").exists()]
    return {"paginas": list(paginas), "temas": sorted(set(temas) - set(sem_tema)), "links": refeitos,
            "temas_que_sairam": sem_tema, "trechos_guardados": guardados,
            "sem_registro_de_tema": [n for n in paginas if not any(n in fs for fs in temas.values())]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("acao", choices=["ver", "tirar", "voltar", "listar"])
    ap.add_argument("paginas", nargs="*")
    ap.add_argument("--lista", help="arquivo com uma página por linha")
    ap.add_argument("--trechos", action="store_true", help="tira também dos temas o que vinha só das páginas arquivadas")
    ap.add_argument("--motivo", default="")
    ap.add_argument("--wiki")
    ap.add_argument("--today")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    if not W.is_wiki(root):
        raise SystemExit(f"não parece um wiki: {root}")
    hoje = a.today or dt.date.today().isoformat()
    print(f"pasta do wiki: {root}")
    if a.acao == "listar":
        ps = [p for d in W.WIKI_DIRS for p in sorted((root / "_archive" / d).glob("*.md"))]
        for p in ps:
            fm, _, _ = W.parse_frontmatter(W.read(p))
            quando = (fm or {}).get("arquivada_em")
            print(f"- {p.stem}: {_titulo(p)}" + (f" (em {quando})" if quando else ""))
        print(f"{len(ps)} página(s) no arquivo.")
        return 0
    nomes = list(a.paginas)
    if a.lista:
        nomes += [x.strip() for x in Path(a.lista).read_text(encoding="utf-8-sig").splitlines() if x.strip()]
    nomes = list(dict.fromkeys(nome_de(n) for n in nomes))
    if a.acao == "voltar":
        r = voltar(root, nomes, hoje)
        print(f"{len(r['paginas'])} página(s) de volta; {r['links']} link(s) refeitos.")
        if r["temas"]:
            print("Temas para revisar (operação 6a): " + ", ".join(r["temas"]))
        if r["trechos_guardados"]:
            print("Trechos que tinham saído dos temas: " + ", ".join(r["trechos_guardados"]))
        if r["temas_que_sairam"]:
            print("Temas que não existem mais: " + ", ".join(r["temas_que_sairam"]))
        if r["sem_registro_de_tema"]:
            print("Sem registro de tema (encaixe com wiki_temas.py encaixar, se couber): "
                  + ", ".join(r["sem_registro_de_tema"]))
        return 0
    so_ver = a.acao == "ver"
    r = tirar(root, nomes, hoje, a.trechos, a.motivo.strip(), so_ver)
    n_tr = sum(len(x["trechos"]) for x in r["temas"].values())
    com = {t: x for t, x in r["temas"].items() if x["trechos"]}
    print(f"{len(r['paginas'])} página(s) {'sairiam' if so_ver else 'no arquivo'}; "
          f"{len(r['alteradas'])} página(s) {'mudariam' if so_ver else 'alteradas'}.")
    if com:
        diz = "Trechos tirados" if a.trechos and not so_ver else "Trechos que vêm só das páginas arquivadas"
        print(f"{diz}: {n_tr}, em {len(com)} tema(s):")
        for t, x in sorted(com.items(), key=lambda i: -len(i[1]["trechos"])):
            print(f"- {t}: {len(x['trechos'])}")
        if so_ver:
            print("Eles só saem com --trechos.")
        elif a.trechos:
            print("Releia cada um desses temas inteiro: resumo, definição e frases como \"citado acima\" podem ter "
                  "perdido o sentido.")
    if r["no_cabecalho"]:
        print("O cabeçalho destas páginas cita alguma que sai; ajuste à mão: " + ", ".join(r["no_cabecalho"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
