#!/usr/bin/env python3
"""As skills instaladas do dono mais ligadas a uma fonte: lê o frontmatter de todas (pessoais e dos plugins
instalados, a versão instalada de cada), e devolve as N mais parecidas com o texto da fonte, uma linha cada.
Só lê; não altera nada. uso: wiki_ferramentas.py ARQUIVO-DA-FONTE [--n 10] [--todas]"""
import argparse, json, math, re
from collections import Counter
from pathlib import Path

H = Path.home() / ".claude"
PARADA = set("""para como mais uma isso esta este essa esse com sem por que quando onde quem qual sobre entre também
pelo pela seus suas dele dela pode deve fazer faz usa use usar the and for with from that this when what your you
into use uses using skill skills file files make user users será todo toda tudo cada muito""".split())

def palavras(t):
    return [w for w in re.findall(r"[a-zà-ú0-9][a-zà-ú0-9\-]{3,}", t.lower()) if w not in PARADA]

def frontmatter(p):
    t = p.read_text(errors="ignore")[:6000]
    m = re.match(r"---\s*\n(.*?)\n---", t, re.S)
    fm = m.group(1) if m else ""
    nome = re.search(r"^name:\s*(.+)$", fm, re.M)
    d = re.search(r"^description:\s*(.*?)(?=^\w[\w-]*:|\Z)", fm, re.S | re.M)
    desc = re.sub(r"\s+", " ", d.group(1)).strip().strip(">|-").strip().strip("'\"") if d else ""
    return (nome.group(1).strip().strip("'\"") if nome else p.parent.name), desc

def instaladas():
    itens = {}
    for p in sorted((H / "skills").glob("*/SKILL.md")):
        n, d = frontmatter(p); itens[n] = (d, "pessoal")
    try:
        reg = json.loads((H / "plugins/installed_plugins.json").read_text()).get("plugins", {})
    except Exception:
        reg = {}
    for chave, lst in reg.items():
        for e in lst if isinstance(lst, list) else [lst]:
            raiz = Path(e.get("installPath", ""))
            for p in sorted(raiz.glob("skills/*/SKILL.md")):
                n, d = frontmatter(p); plug = chave.split("@")[0]
                itens.setdefault(f"{plug}:{n}" if n != plug else n, (d, f"plugin {plug}"))
    return itens

a = argparse.ArgumentParser(); a.add_argument("fonte"); a.add_argument("--n", type=int, default=10)
a.add_argument("--todas", action="store_true"); a = a.parse_args()
itens = instaladas()
docs = {k: Counter(palavras(k.replace(":", " ").replace("-", " ") + " " + d)) for k, (d, _) in itens.items()}
df = Counter(w for c in docs.values() for w in c)
N = len(docs)
fonte = Counter(palavras(Path(a.fonte).read_text(errors="ignore")))
def nota(c):
    return sum(min(c[w], 3) * min(fonte[w], 5) * math.log(N / df[w]) for w in c if w in fonte) / math.sqrt(1 + sum(c.values()))
ranking = sorted(((nota(c), k) for k, c in docs.items()), reverse=True)
print(f"## Skills instaladas mais ligadas a esta fonte ({N} instaladas; as {a.n} mais próximas)\n")
for s, k in ranking[: (N if a.todas else a.n)]:
    if s <= 0: break
    d, onde = itens[k]
    print(f"- /{k} ({onde}): {d[:200]}")
