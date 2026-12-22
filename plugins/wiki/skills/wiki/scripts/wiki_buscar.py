#!/usr/bin/env python3
"""Busca por palavra no wiki todo. Só lê; não altera nada.

uso: wiki_buscar.py "palavras" [-n 10] [--wiki CAMINHO]   as páginas mais parecidas, com o resumo
     wiki_buscar.py --vizinhas PAGINA                     as páginas ligadas a uma página, nos dois sentidos
     wiki_buscar.py --tema PAGINA                         os temas onde uma página de estudo mais se encaixa

O index.md lista só temas e entidades: página de estudo se acha por aqui. Conta o título, o resumo, as
tags, o texto e, com mais peso, os `apelidos:` do cabeçalho (como o dono lembraria da página sem saber o
nome). Sem acento, sem palavras vazias e juntando palavras da mesma família. O texto de cada página é
relido a cada busca: não há arquivo de índice para ficar velho. A primeira linha da saída é a pasta do wiki."""
from __future__ import annotations

import argparse
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W  # noqa: E402

PESOS = {"titulo": 2, "resumo": 1, "tags": 1, "corpo": 1, "apelidos": 3}
VAZIAS = set("""a o as os um uma uns umas de do da dos das em no na nos nas por pelo pela para pra pro com sem que se
e ou mas como qual quais quando onde quem quanto quanta quantos quantas ele ela eles elas eu meu minha meus minhas voce
isso isto esse essa este esta aquele aquela aquilo foi era ser sao estao tem tinha ter ha ao aos mais menos muito ja nao
sim so tambem la ali aqui sobre entre ate dele dela tudo todo toda cada algum alguma coisa coisas jeito fazer faz feito
the of to and in is for on it that this with an be are""".split())
FINAIS = ("mente", "coes", "cao", "oes", "ando", "endo", "indo", "ados", "adas", "ado", "ada", "idos", "idas", "ido",
          "ida", "ar", "er", "ir", "es", "as", "os", "s", "a", "o", "e")


def raiz(p: str) -> str:
    if len(p) >= 5:
        for f in FINAIS:
            if p.endswith(f) and len(p) - len(f) >= 4:
                return p[:-len(f)]
    return p


def palavras(texto: str) -> list[str]:
    s = unicodedata.normalize("NFD", texto.lower()).encode("ascii", "ignore").decode()
    return [raiz(p) for p in re.findall(r"[a-z0-9]+", s) if len(p) > 1 and p not in VAZIAS]


class Busca:
    def __init__(self, root: Path):
        self.paginas: dict[str, dict] = {}
        for p in W.wiki_pages(root):
            fm, corpo, _ = W.parse_frontmatter(W.read(p))
            fm = fm or {}
            junta = lambda k: " ; ".join(str(x) for x in W.as_list(fm.get(k)) if x)
            titulo = str(fm.get("title") or p.stem)
            self.paginas[p.stem.lower()] = {
                "caminho": W.rel(root, p), "titulo_visto": titulo, "tipo": fm.get("type"), "corpo": corpo,
                "titulo": f"{titulo} {p.stem.replace('-', ' ')} {junta('aliases')}",
                "resumo": str(fm.get("summary") or ""), "tags": junta("tags"), "apelidos": junta("apelidos")}
        self.vizinhas: dict[str, set[str]] = defaultdict(set)
        for k, d in self.paginas.items():
            for lk in W.extract_links(d["corpo"]):
                alvo = W.link_key(lk["target"])
                if alvo in self.paginas and alvo != k:
                    self.vizinhas[k].add(alvo)
                    self.vizinhas[alvo].add(k)
        self.conta: dict[str, Counter] = {}
        self.onde: dict[str, list[str]] = defaultdict(list)
        for k, d in self.paginas.items():
            c: Counter = Counter()
            for campo, peso in PESOS.items():
                for t in palavras(d[campo]):
                    c[t] += peso
            self.conta[k] = c
            for t in c:
                self.onde[t].append(k)
        self.tam = {k: sum(c.values()) for k, c in self.conta.items()}
        self.media = (sum(self.tam.values()) / len(self.tam)) if self.tam else 1

    def procurar(self, consulta: str) -> list[tuple[str, float]]:
        """BM25 com peso por campo; empate sai em ordem de nome, para a mesma busca dar sempre a mesma lista."""
        nota: Counter = Counter()
        for t in sorted(set(palavras(consulta))):
            tem = self.onde.get(t, [])
            if not tem:
                continue
            peso = math.log(1 + (len(self.paginas) - len(tem) + .5) / (len(tem) + .5))
            for k in tem:
                n = self.conta[k][t]
                nota[k] += peso * n * 2.2 / (n + 1.2 * (.25 + .75 * self.tam[k] / self.media))
        return sorted(nota.items(), key=lambda x: (-x[1], x[0]))

    def temas(self, pagina: str, n: int = 5) -> list[str]:
        """Os temas mais prováveis: os que o texto parece e os das 10 páginas de estudo mais parecidas."""
        d = self.paginas[pagina]
        achadas = [(k, v) for k, v in self.procurar(f"{d['titulo']} {d['resumo']} {d['apelidos']}") if k != pagina]
        tema = lambda k: self.paginas[k]["tipo"] == "concept"
        direto = [k for k, _ in achadas if tema(k)][:5]
        voto: Counter = Counter()
        for k, v in [x for x in achadas if self.paginas[x[0]]["tipo"] == "summary"][:10]:
            for t in self.vizinhas[k]:
                if tema(t):
                    voto[t] += v
        soma: Counter = Counter()
        for lista in (direto, [k for k, _ in sorted(voto.items(), key=lambda x: (-x[1], x[0]))[:5]]):
            for i, k in enumerate(lista):
                soma[k] += 1 / (i + 2)
        return [k for k, _ in sorted(soma.items(), key=lambda x: (-x[1], x[0]))[:n]]

    def linha(self, k: str) -> str:
        d = self.paginas[k]
        r = d["resumo"]
        return f"{d['caminho']} — {d['titulo_visto']} — {r[:180] + ('…' if len(r) > 180 else '')}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("palavras", nargs="*")
    ap.add_argument("-n", type=int, default=10)
    ap.add_argument("--vizinhas", metavar="PAGINA")
    ap.add_argument("--tema", metavar="PAGINA")
    ap.add_argument("--wiki")
    a = ap.parse_args()
    pedido = " ".join(a.palavras)
    if not (pedido or a.vizinhas or a.tema):
        ap.error("diga as palavras da busca, --vizinhas PAGINA ou --tema PAGINA")
    root = W.wiki_root(a.wiki)
    b = Busca(root)
    # sem a pasta, quem lê supõe a padrão (~/workspace/wiki) e pode abrir ou gravar no wiki errado
    pasta = f"pasta do wiki: {root}"
    if a.vizinhas or a.tema:
        k = W.link_key(a.vizinhas or a.tema)
        if k not in b.paginas:
            print(f"não existe a página '{k}'", file=sys.stderr)
            return 1
        achadas = sorted(b.vizinhas[k]) if a.vizinhas else b.temas(k)
        print(pasta)
        for x in achadas:
            print(b.linha(x))
        if not achadas:
            print("nenhuma página ligada" if a.vizinhas else "nenhum tema parecido")
        return 0
    achadas = b.procurar(pedido)
    print(pasta)
    for k, v in achadas[:max(1, a.n)]:
        print(f"{v:.1f} {b.linha(k)}")
    if not achadas:
        print("nada encontrado: tente outras palavras (sinônimos, português e inglês)")
    elif len(achadas) > a.n:
        print(f"(mais {len(achadas) - a.n} com alguma dessas palavras; use -n para ver mais)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
