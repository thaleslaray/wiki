#!/usr/bin/env python3
"""Temas propostos: o agente propõe, o dono aprova. Nenhuma página de tema nasce sem o sim do dono.

uso:
  wiki_temas.py propor --nome "Edição de vídeo vertical" --fontes a,b,c --porque "o que essas fontes ensinam em comum"
  wiki_temas.py listar
  wiki_temas.py aprovar SLUG [--nome "Outro nome"]
  wiki_temas.py juntar SLUG --em OUTRO     (OUTRO é outra proposta ou um tema que já existe em concepts/)
  wiki_temas.py cortar SLUG

Regras:
- O tema sai do CONTEÚDO que as fontes ensinam em comum (ferramenta, técnica, assunto). Nunca do formato, da
  origem, do preço ou do jeito de divulgar (isca, grátis, pago). `--porque` diz o que elas ensinam.
- Proposta precisa de 2 fontes ou mais, todas com página em sources/.
- Aprovar cria `concepts/<slug>.md` com `sintese: pendente`: o cabeçalho, as fontes e uma linha de cada. Em seguida
  o agente escreve a explicação no formato do Hermes (operação 6a da skill: plano, OK do dono, texto, prova), e a
  página passa a `sintese: conceito`. Página pendente é aviso na verificação. Cada página de estudo do tema
  ganha, na seção "## Temas", o link de volta para ele (também ao juntar num tema que já existe).
- As propostas ficam em `<wiki>/.wiki/temas-propostos.json`; a revisão da manhã mostra as pendentes.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wikilib as W  # noqa: E402

ARQUIVO = "temas-propostos.json"
MIN_FONTES = 2


def slug_de(nome: str) -> str:
    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def arquivo(root: Path) -> Path:
    return root / ".wiki" / ARQUIVO


def carregar(root: Path) -> list[dict]:
    a = arquivo(root)
    return json.loads(a.read_text(encoding="utf-8")) if a.exists() else []


def gravar(root: Path, props: list[dict]) -> None:
    a = arquivo(root)
    a.parent.mkdir(parents=True, exist_ok=True)
    a.write_text(json.dumps(props, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def pendentes(root: Path) -> list[dict]:
    return [p for p in carregar(root) if p.get("estado") == "proposta"]


def log(root: Path, acao: str, titulo: str, hoje: str) -> None:
    from wiki_revisao import log as _log
    _log(root, hoje, acao, titulo)


def propor(root: Path, nome: str, fontes: list[str], porque: str, hoje: str) -> str:
    fontes = [f[:-3] if f.endswith(".md") else f for f in (x.strip() for x in fontes) if f]
    fontes = [f.split("/")[-1] for f in fontes]
    if not porque.strip():
        raise SystemExit("falta --porque: o que essas fontes ensinam em comum (o conteúdo, não o formato)")
    if len(set(fontes)) < MIN_FONTES:
        raise SystemExit(f"um tema precisa de {MIN_FONTES} fontes ou mais")
    sem = [f for f in fontes if not (root / "sources" / f"{f}.md").exists()]
    if sem:
        raise SystemExit("estas fontes não têm página em sources/: " + ", ".join(sem))
    slug = slug_de(nome)
    if not slug:
        raise SystemExit("nome vazio")
    if (root / "concepts" / f"{slug}.md").exists():
        raise SystemExit(f"o tema {slug} já existe: ligue as fontes a ele em vez de propor de novo")
    props = carregar(root)
    if any(p["slug"] == slug and p.get("estado") == "proposta" for p in props):
        raise SystemExit(f"já há uma proposta {slug}")
    props.append({"slug": slug, "nome": nome.strip(), "fontes": sorted(set(fontes)), "porque": porque.strip(),
                  "estado": "proposta", "proposto_em": hoje})
    gravar(root, props)
    return slug


def _achar(props: list[dict], slug: str) -> dict:
    for p in props:
        if p["slug"] == slug and p.get("estado") == "proposta":
            return p
    raise SystemExit(f"não há proposta pendente {slug}")


def _raws(root: Path, fontes: list[str]) -> list[str]:
    out = []
    for f in fontes:
        fm, _, _ = W.parse_frontmatter(W.read(root / "sources" / f"{f}.md"))
        for s in W.as_list((fm or {}).get("sources")):
            if s and s not in out:
                out.append(s)
    return out


def _tags(root: Path, fontes: list[str]) -> list[str]:
    """As tags mais comuns entre as páginas das fontes (até 2): a página do tema nasce com tag da lista."""
    from collections import Counter
    c = Counter()
    for f in fontes:
        fm, _, _ = W.parse_frontmatter(W.read(root / "sources" / f"{f}.md"))
        c.update(t for t in W.as_list((fm or {}).get("tags")) if t)
    return [t for t, _ in c.most_common(2)]


def _indice(root: Path) -> None:
    import subprocess
    subprocess.run([sys.executable, str(Path(__file__).parent / "wiki_index.py"), "--wiki", str(root)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")


def ligar_fontes(root: Path, tema: str, fontes: list[str]) -> int:
    """Cada página de estudo do tema aponta de volta para ele, na seção "## Temas" (criada no fim, se faltar)."""
    feitas = 0
    for f in fontes:
        cam = root / "sources" / f"{f}.md"
        texto = W.read(cam)
        if re.search(r"\[\[" + re.escape(tema) + r"(\|[^\]]*)?\]\]", texto):
            continue
        linha = f"- [[{tema}]]"
        m = re.search(r"^## Temas\s*$", texto, re.M)
        if m:
            fim = texto.find("\n## ", m.end())
            fim = len(texto) if fim == -1 else fim
            nota = re.search(r"^\[\^[^\]]+\]:", texto[m.end():fim], re.M)  # as notas de rodapé não são da seção
            if nota:
                fim = m.end() + nota.start()
            bloco = texto[:fim].rstrip("\n") + "\n" + linha + "\n"
            texto = bloco + ("\n" + texto[fim:].lstrip("\n") if fim < len(texto) else "")
        else:
            texto = texto.rstrip("\n") + "\n\n## Temas\n\n" + linha + "\n"
        cam.write_text(texto, encoding="utf-8")
        feitas += 1
    return feitas


def _resumo(root: Path, f: str) -> str:
    fm, _, _ = W.parse_frontmatter(W.read(root / "sources" / f"{f}.md"))
    return ((fm or {}).get("summary") or "").strip()


def aprovar(root: Path, slug: str, hoje: str, nome: str | None = None) -> Path:
    props = carregar(root)
    p = _achar(props, slug)
    if nome:
        p["nome"], p["slug"] = nome.strip(), slug_de(nome)
    destino = root / "concepts" / f"{p['slug']}.md"
    if destino.exists():
        raise SystemExit(f"já existe concepts/{p['slug']}.md: use juntar --em {p['slug']}")
    linhas = [f"- [[{f}]]: {_resumo(root, f) or 'sem resumo'}" for f in p["fontes"]]
    fm = {"title": p["nome"], "created": hoje, "updated": hoje, "type": "concept", "tags": _tags(root, p["fontes"]),
          "sources": _raws(root, p["fontes"]), "summary": p["porque"], "confidence": "low", "sintese": "pendente"}
    corpo = (f"# {p['nome']}\n\n> Tema aprovado pelo dono em {hoje}. A explicação (definição, o que se sabe hoje, "
             f"questões em aberto) vem a seguir, depois do plano aprovado e da prova.\n\n"
             f"**O que estas fontes ensinam em comum:** {p['porque']}\n\n## Fontes\n\n" + "\n".join(linhas) + "\n")
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(W.set_frontmatter("---\ntitle: x\n---\n" + corpo, fm), encoding="utf-8")
    ligar_fontes(root, p["slug"], p["fontes"])
    p.update(estado="aprovada", decidido_em=hoje)
    gravar(root, props)
    _indice(root)
    log(root, "create", f"tema aprovado pelo dono: {p['nome']} ({len(p['fontes'])} fontes, lista)", hoje)
    return destino


def juntar(root: Path, slug: str, em: str, hoje: str) -> str:
    props = carregar(root)
    p = _achar(props, slug)
    alvo = next((q for q in props if q["slug"] == em and q.get("estado") == "proposta"), None)
    if alvo:
        alvo["fontes"] = sorted(set(alvo["fontes"]) | set(p["fontes"]))
        onde = f"a proposta {em}"
    elif (root / "concepts" / f"{em}.md").exists():
        cam = root / "concepts" / f"{em}.md"
        fm, _, _ = W.parse_frontmatter(W.read(cam))
        atuais = W.as_list((fm or {}).get("sources"))
        W.update_frontmatter(cam, {"sources": atuais + [r for r in _raws(root, p["fontes"]) if r not in atuais],
                                   "updated": hoje})
        cam.write_text(_inserir_em_fontes(W.read(cam), [f"- [[{f}]]: {_resumo(root, f) or 'sem resumo'}"
                                                        for f in p["fontes"]]), encoding="utf-8")
        ligar_fontes(root, em, p["fontes"])
        onde = f"o tema {em}"
    else:
        raise SystemExit(f"não achei a proposta nem o tema {em}")
    p.update(estado="juntada", em=em, decidido_em=hoje)
    gravar(root, props)
    log(root, "merge", f"proposta de tema {slug} juntada em {em}", hoje)
    return onde


def _inserir_em_fontes(texto: str, linhas: list[str]) -> str:
    """Põe as linhas no fim da lista da seção "## Fontes" (antes da próxima seção ou das notas de rodapé)."""
    m = re.search(r"^## Fontes\s*$", texto, re.M)
    if not m:
        return texto.rstrip("\n") + "\n\n## Fontes\n\n" + "\n".join(linhas) + "\n"
    resto = texto[m.end():]
    fim = len(resto)
    for padrao in (r"^## ", r"^\[\^[^\]]+\]:"):
        q = re.search(padrao, resto, re.M)
        if q:
            fim = min(fim, q.start())
    bloco = resto[:fim].rstrip("\n") + "\n" + "\n".join(linhas) + "\n"
    return texto[:m.end()] + bloco + ("\n" + resto[fim:].lstrip("\n") if fim < len(resto) else "")


def encaixar(root: Path, tema: str, fontes: list[str], hoje: str) -> int:
    """Põe páginas de estudo num tema que já existe (decisão do agente, sem perguntar: o tema já foi aprovado).
    O tema ganha as fontes na lista e no cabeçalho e fica marcado `revisar: sim` (a explicação dele pode ter
    ficado para trás); cada página aponta de volta para o tema."""
    cam = root / "concepts" / f"{tema}.md"
    if not cam.exists():
        raise SystemExit(f"não achei o tema concepts/{tema}.md (tema novo é proposta: use propor)")
    texto = W.read(cam)
    sem_codigo = W.strip_code(texto)  # um [[nome]] num exemplo de código não é link
    novas = [f for f in fontes if f and (root / "sources" / f"{f}.md").exists()
             and not re.search(r"\[\[" + re.escape(f) + r"(\|[^\]]*)?\]\]", sem_codigo)]
    faltam = [f for f in fontes if f and not (root / "sources" / f"{f}.md").exists()]
    if faltam:
        raise SystemExit("não achei a página de estudo: " + ", ".join(faltam))
    if not novas:
        return 0
    cam.write_text(_inserir_em_fontes(texto, [f"- [[{f}]]: {_resumo(root, f) or 'sem resumo'}" for f in novas]),
                   encoding="utf-8")
    fm, _, _ = W.parse_frontmatter(W.read(cam))
    atuais = W.as_list((fm or {}).get("sources"))
    W.update_frontmatter(cam, {"sources": atuais + [r for r in _raws(root, novas) if r not in atuais],
                               "updated": hoje, "revisar": "sim"})
    ligar_fontes(root, tema, novas)
    log(root, "update", f"{len(novas)} página(s) de estudo encaixada(s) no tema {tema}: " + ", ".join(novas), hoje)
    return len(novas)


def cortar(root: Path, slug: str, hoje: str) -> None:
    props = carregar(root)
    p = _achar(props, slug)
    p.update(estado="cortada", decidido_em=hoje)
    gravar(root, props)
    log(root, "update", f"proposta de tema cortada pelo dono: {p['nome']}", hoje)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("acao", choices=["propor", "listar", "aprovar", "juntar", "cortar", "encaixar"])
    ap.add_argument("slug", nargs="?")
    ap.add_argument("--nome")
    ap.add_argument("--fontes", default="")
    ap.add_argument("--porque", default="")
    ap.add_argument("--em")
    ap.add_argument("--wiki")
    ap.add_argument("--today")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    hoje = a.today or dt.date.today().isoformat()
    if a.acao == "propor":
        if not a.nome:
            raise SystemExit("falta --nome")
        s = propor(root, a.nome, a.fontes.split(","), a.porque, hoje)
        print(f"Proposta gravada: {s}. Aparece na revisão da manhã para o dono decidir.")
    elif a.acao == "listar":
        ps = pendentes(root)
        if not ps:
            print("Nenhum tema proposto esperando decisão.")
        for p in ps:
            print(f"- {p['slug']}: {p['nome']} ({len(p['fontes'])} fontes): {p['porque']}")
    elif not a.slug:
        raise SystemExit("falta o slug da proposta (ou do tema, em encaixar)")
    elif a.acao == "encaixar":
        n = encaixar(root, a.slug, [f.strip() for f in a.fontes.split(",")], hoje)
        print(f"{n} página(s) encaixada(s) em {a.slug}." + (" O tema ficou marcado para revisar." if n else ""))
    elif a.acao == "aprovar":
        print(f"Tema criado como lista: {aprovar(root, a.slug, hoje, a.nome).relative_to(root)}")
    elif a.acao == "juntar":
        if not a.em:
            raise SystemExit("falta --em")
        print(f"Juntei em {juntar(root, a.slug, a.em, hoje)}.")
    elif a.acao == "cortar":
        cortar(root, a.slug, hoje)
        print("Proposta cortada.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
