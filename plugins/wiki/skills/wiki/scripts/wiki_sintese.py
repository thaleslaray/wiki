#!/usr/bin/env python3
"""A prova da síntese: só chega ao dono a síntese que passou nos testes.

uso:
  wiki_sintese.py origens TEMA                   quantas origens independentes o tema tem (antes do plano)
  wiki_sintese.py gabarito TEMA --perguntas ARQ  guarda as perguntas que o tema precisa responder (antes de escrever)
  wiki_sintese.py registrar TEMA --teste gabarito|citacoes|revisor|verificador --passou sim|nao [--detalhe "..."]
  wiki_sintese.py prova TEMA [--conceito]        confere a estrutura e as origens e junta os testes dos agentes
                                                 (--conceito: a página de conceito do Hermes, a do tema recém-aprovado)
  wiki_sintese.py avaliacao TEMA --dono sim|nao [--motivo "..."]
  wiki_sintese.py aplicar TEMA --texto ARQ       põe a explicação aprovada na página (no lugar do esqueleto ou da
                                                 anterior), renumera as notas e roda a prova --conceito; se não
                                                 passar, a página volta como estava. Passou: sintese: conceito
  wiki_sintese.py renumerar TEMA                 renumera as notas de rodapé na ordem em que aparecem no texto

O gabarito tem fonte: cada pergunta traz em "fonte" as linhas que sustentam a resposta (raw/...:A-B, várias
separadas por vírgula). O script recusa fonte que não existe; o agente de citações confere cada resposta do
gabarito contra essas linhas, porque um gabarito errado reprova uma página certa.

Os seis testes:
  origens    (script)  2 origens independentes ou mais: várias fontes do mesmo autor, ou o destino anunciado num
                       post, contam como uma
  estrutura  (script)  as seis seções, o quadro atual com itens, toda afirmação com nota de rodapé, toda nota
                       definida, o "Entendimento atual" curto o bastante para ler batendo o olho
  gabarito   (agente)  outro agente responde as perguntas-gabarito lendo só a síntese
  citacoes   (agente)  um agente separado confere cada afirmação contra as linhas citadas, todas
  revisor    (agente)  um agente que não escreveu lê como o dono: entende batendo o olho, tem os exemplos
                       concretos das fontes, as contradições estão à vista
  verificador (agente) confere FORA das fontes, numa busca, os fatos que mais pesam (quem é o dono, o que é,
                       preço, versão, licença, os números de destaque): confirmado vira fonte nova em raw/;
                       contradito aparece na página com as duas versões; sem achar, fica dito na página
`prova` sai com 0 só quando os seis passaram; a síntese só vai ao dono depois disso. Tudo fica em
`<wiki>/.wiki/provas-sintese/<tema>.json`. `avaliacao` grava a resposta do dono ao lado do resultado da prova,
no log, para comparar as duas.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).parent))
import wikilib as W  # noqa: E402
import wiki_revisao as R  # noqa: E402

TESTES_DE_AGENTE = ("gabarito", "citacoes", "revisor", "verificador")
MIN_ORIGENS = 2
MIN_PERGUNTAS = 3
MAX_LINHAS_ENTENDIMENTO = 45
MIN_PALAVRAS_AFIRMACAO = 8
SECOES_COM_NOTA = ("Entendimento atual", "Convergências e divergências", "Contradições e alertas")
SECOES_CONCEITO = ("Definição", "O que se sabe hoje", "Questões em aberto", "Temas ligados")
MAX_LINHAS_DEFINICAO = 5
REDES = ("x.com", "twitter.com", "instagram.com", "youtube.com", "tiktok.com", "t.me", "github.com", "linkedin.com")


def pagina(root: Path, tema: str) -> Path:
    p = root / "concepts" / f"{tema}.md"
    if not p.exists():
        raise SystemExit(f"não achei concepts/{tema}.md")
    return p


def arquivo(root: Path, tema: str) -> Path:
    return root / ".wiki" / "provas-sintese" / f"{tema}.json"


def carregar(root: Path, tema: str) -> dict:
    a = arquivo(root, tema)
    return json.loads(a.read_text(encoding="utf-8")) if a.exists() else {"tema": tema, "testes": {}}


def gravar(root: Path, tema: str, d: dict) -> None:
    a = arquivo(root, tema)
    a.parent.mkdir(parents=True, exist_ok=True)
    a.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- origens
def _origem_da_url(url: str) -> str:
    u = urlparse(url.strip())
    host = (u.netloc or "").lower().removeprefix("www.").removeprefix("mobile.").removeprefix("m.")
    partes = [p for p in u.path.split("/") if p]
    if host in ("x.com", "twitter.com") and partes:
        return f"x.com/{partes[0].lower()}"
    if host == "github.com" and partes:
        return f"github.com/{partes[0].lower()}"
    if host in REDES and partes:
        return f"{host}/{partes[0].lower().lstrip('@')}"
    return host or url


def origem(raw: Path) -> str:
    """De quem é a fonte: o post que anunciou (veio_de), o @ do corpo, o autor da ficha ou o site."""
    if raw.exists():
        fm, body, _ = W.parse_frontmatter(W.read(raw))
    else:
        fm, body = {}, ""
    fm = fm or {}
    if fm.get("veio_de"):
        return _origem_da_url(str(fm["veio_de"]))
    url = str(fm.get("source_url") or "")
    host = urlparse(url).netloc.lower().removeprefix("www.")
    m = re.search(r"\(@([A-Za-z0-9_\.]+)\)", (body or "")[:800])
    if m and host in ("x.com", "twitter.com", "instagram.com"):
        return f"{'x.com' if host == 'twitter.com' else host}/{m.group(1).lower()}"
    if fm.get("autor"):
        return "autor/" + re.sub(r"\s+", " ", str(fm["autor"]).strip().lower())
    return _origem_da_url(url) if url else raw.name


def fontes_do_tema(root: Path, tema: str) -> list[str]:
    """Os raw/ do tema: os do cabeçalho e os das páginas de estudo ligadas nos dois sentidos."""
    fm, body, _ = W.parse_frontmatter(W.read(pagina(root, tema)))
    raws = [s for s in W.as_list((fm or {}).get("sources")) if s]
    estudo = {s.stem for s in (root / "sources").glob("*.md")}
    ligadas = {x.strip() for x in re.findall(r"\[\[([^\]|#]+)", W.strip_code(body))} & estudo
    ligadas |= R.apontam(root).get(tema, set())
    for s in sorted(ligadas):
        sfm, _, _ = W.parse_frontmatter(W.read(root / "sources" / f"{s}.md"))
        for r in W.as_list((sfm or {}).get("sources")):
            if r and r not in raws:
                raws.append(r)
    return raws


def origens(root: Path, tema: str) -> dict:
    grupos: dict[str, list[str]] = {}
    for r in fontes_do_tema(root, tema):
        grupos.setdefault(origem(root / r), []).append(r)
    so_redes = all(k.split("/")[0] in REDES for k in grupos) if grupos else True
    return {"fontes": sum(len(v) for v in grupos.values()), "origens": len(grupos), "grupos": grupos,
            "so_redes_sociais": so_redes, "passou": len(grupos) >= MIN_ORIGENS}


# ---------------------------------------------------------------- estrutura
def _secoes(body: str) -> dict[str, list[str]]:
    out, atual = {}, None
    for linha in W.strip_code(body).splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", linha)
        if m:
            atual = m.group(1)
            out[atual] = []
        elif atual:
            out[atual].append(linha)
    return out


def estrutura_conceito(root: Path, tema: str) -> dict:
    """A página de conceito no formato do Hermes: definição curta, o que se sabe hoje (com exemplos e nota em cada
    afirmação), questões em aberto e temas ligados."""
    _, body, _ = W.parse_frontmatter(W.read(pagina(root, tema)))
    secoes = _secoes(body)
    falhas = [f"falta a seção {s}" for s in SECOES_CONCEITO if s not in secoes]
    defi = [l for l in secoes.get("Definição", []) if l.strip()]
    if "Definição" in secoes and not defi:
        falhas.append("a Definição está vazia")
    if len(defi) > MAX_LINHAS_DEFINICAO:
        falhas.append(f"a Definição tem {len(defi)} linhas (até {MAX_LINHAS_DEFINICAO})")
    sabe = [l.strip() for l in secoes.get("O que se sabe hoje", []) if l.strip()]
    itens = [l for l in sabe if re.match(r"^(\||[-*]\s|\d+\.\s)", l) and not re.match(r"^\|[-:\s|]+\|$", l)]
    if "O que se sabe hoje" in secoes and len(itens) < 2:
        falhas.append("O que se sabe hoje precisa de pelo menos 2 ideias em lista ou tabela, com os exemplos das fontes")
    sem_nota = [l for l in sabe if len(re.findall(r"\w+", l)) >= MIN_PALAVRAS_AFIRMACAO and "[^" not in l
                and not l.startswith(("#", ">")) and not re.match(r"^\|[-:\s|]+\|$", l)]
    if sem_nota:
        falhas.append(f"{len(sem_nota)} afirmação(ões) sem nota de rodapé, por exemplo: {sem_nota[0][:70]}")
    usadas = set(re.findall(r"\[\^([^\]]+)\](?!:)", body))
    definidas = set(re.findall(r"^\[\^([^\]]+)\]:", body, re.M))
    if usadas - definidas:
        falhas.append("notas usadas e não definidas: " + ", ".join(sorted(usadas - definidas)[:5]))
    if "Questões em aberto" in secoes and not [l for l in secoes["Questões em aberto"] if l.strip()]:
        falhas.append("Questões em aberto está vazia (se não há, diga por quê)")
    return {"passou": not falhas, "falhas": falhas}


def estrutura(root: Path, tema: str) -> dict:
    _, body, _ = W.parse_frontmatter(W.read(pagina(root, tema)))
    falhas = [f"falta a seção {s}" for s in R.secoes_faltando(body)]
    secoes = _secoes(body)
    ent = [l for l in secoes.get("Entendimento atual", []) if l.strip()]
    if len(ent) > MAX_LINHAS_ENTENDIMENTO:
        falhas.append(f"o Entendimento atual tem {len(ent)} linhas (até {MAX_LINHAS_ENTENDIMENTO}): "
                      "não se lê batendo o olho")
    itens = [l for l in ent if re.match(r"^\s*(\||[-*]\s|\d+\.\s)", l) and not re.match(r"^\s*\|[-:\s|]+\|\s*$", l)]
    if len(itens) < 2:
        falhas.append("o Entendimento atual não tem o quadro atual (tabela ou lista do que existe hoje no tema)")
    sem_nota = []
    for s in SECOES_COM_NOTA:
        for l in secoes.get(s, []):
            t = l.strip()
            if not t or t.startswith(("#", ">", "[^")) or re.match(r"^\|[-:\s|]+\|$", t):
                continue
            if len(re.findall(r"\w+", t)) >= MIN_PALAVRAS_AFIRMACAO and "[^" not in t and "[[" not in t:
                sem_nota.append(f"{s}: {t[:70]}")
    if sem_nota:
        falhas.append(f"{len(sem_nota)} afirmação(ões) sem nota de rodapé, por exemplo: {sem_nota[0]}")
    usadas = set(re.findall(r"\[\^([^\]]+)\](?!:)", body))
    definidas = set(re.findall(r"^\[\^([^\]]+)\]:", body, re.M))
    if usadas - definidas:
        falhas.append("notas usadas e não definidas: " + ", ".join(sorted(usadas - definidas)[:5]))
    if not [l for l in secoes.get("Contradições e alertas", []) if l.strip()]:
        falhas.append("a seção Contradições e alertas está vazia (se não há, escreva que não há e por quê)")
    return {"passou": not falhas, "falhas": falhas}


# ---------------------------------------------------------------- gabarito com fonte
def conferir_fonte(root: Path, fonte: str) -> str | None:
    """None se todas as citações de `fonte` existem; senão, o motivo."""
    partes = [x.strip() for x in str(fonte or "").split(",") if x.strip()]
    if not partes:
        return "sem fonte"
    for x in partes:
        c = W.parse_citation_entry(x)
        if not c or not c[0].startswith("raw/") or c[1] is None:
            return f"fonte '{x}' não está no formato raw/...:A-B"
        f = root / c[0]
        if not f.is_file():
            return f"fonte '{x}': o arquivo não existe"
        n = len(W.read(f).splitlines())
        if c[1] < 1 or c[2] < c[1] or c[2] > n:
            return f"fonte '{x}': o arquivo tem {n} linhas"
    return None


# ---------------------------------------------------------------- notas
NOTA_DEF = re.compile(r"^\[\^([^\]]+)\]:(.*)$", re.M)


def renumerar_notas(texto: str) -> str:
    """Numera as notas de rodapé na ordem em que aparecem no corpo; as definições vão para o fim, nessa ordem.
    Notas definidas e não usadas saem."""
    defs = {k: v for k, v in NOTA_DEF.findall(texto)}
    if not defs:
        return texto
    corpo = NOTA_DEF.sub("", texto)
    corpo = re.sub(r"\n{3,}", "\n\n", corpo).rstrip("\n")
    ordem: list[str] = []
    for k in re.findall(r"\[\^([^\]]+)\](?!:)", corpo):
        if k in defs and k not in ordem:
            ordem.append(k)
    m = {k: str(i + 1) for i, k in enumerate(ordem)}
    corpo = re.sub(r"\[\^([^\]]+)\](?!:)", lambda x: f"[^{m.get(x.group(1), x.group(1))}]", corpo)
    return corpo + "\n\n" + "\n".join(f"[^{m[k]}]:{defs[k]}" for k in ordem) + "\n"


def aplicar(root: Path, tema: str, texto: str) -> dict:
    """Põe a explicação na página, renumera e prova; se a prova falhar, devolve a página como estava."""
    p = pagina(root, tema)
    antes = p.read_text(encoding="utf-8")
    fm, corpo_pag = W.split_frontmatter(antes)
    cab = antes[: len(antes) - len(corpo_pag)]
    novo, _, notas_novas = texto.strip().partition("\n[^1]:")
    notas_novas = ("[^1]:" + notas_novas) if notas_novas else ""
    corpo_pag = NOTA_DEF.sub("", corpo_pag)
    corpo_pag = re.sub(r"\n> Tema aprovado pelo dono em [^\n]*\n(?:[^\n]+\n)*?\n", "\n", corpo_pag, count=1)
    corpo_pag = re.sub(r"\n\*\*O que estas fontes ensinam em comum:\*\*[^\n]*\n", "\n", corpo_pag, count=1)
    if "\n## Fontes" not in corpo_pag:
        raise SystemExit("a página não tem a seção ## Fontes; não sei onde pôr a explicação")
    ini = re.search(r"^## (?:" + "|".join(map(re.escape, SECOES_CONCEITO)) + r")\s*$", corpo_pag, re.M)
    fim = corpo_pag.index("\n## Fontes")
    if ini and ini.start() < fim:
        corpo_pag = corpo_pag[: ini.start()].rstrip("\n") + "\n\n" + corpo_pag[fim + 1:]
        fim = corpo_pag.index("\n## Fontes")
    corpo_pag = corpo_pag[:fim].rstrip("\n") + "\n\n" + novo.strip() + "\n" + corpo_pag[fim:]
    corpo_pag = corpo_pag.rstrip("\n") + ("\n\n" + notas_novas.strip() if notas_novas else "") + "\n"
    p.write_text(cab + renumerar_notas(corpo_pag), encoding="utf-8")
    r = prova(root, tema, conceito=True)
    if not r["passou"]:
        p.write_text(antes, encoding="utf-8")
        return r
    W.update_frontmatter(p, {"sintese": "conceito", "updated": dt.date.today().isoformat(), "revisar": None})
    R.log(root, dt.date.today().isoformat(), "update", f"conceito explicado: {tema} (prova com os seis testes)")
    return r


# ---------------------------------------------------------------- prova
def prova(root: Path, tema: str, conceito: bool = False) -> dict:
    d = carregar(root, tema)
    o, e = origens(root, tema), (estrutura_conceito(root, tema) if conceito else estrutura(root, tema))
    testes = {"origens": {"passou": o["passou"], "detalhe": f"{o['origens']} origem(ns) independente(s) em "
                          f"{o['fontes']} fonte(s)" + (", só redes sociais" if o["so_redes_sociais"] else "")},
              "estrutura": {"passou": e["passou"], "detalhe": "; ".join(e["falhas"]) or "ok"}}
    sem_perguntas = len(d.get("perguntas") or []) < MIN_PERGUNTAS
    for t in TESTES_DE_AGENTE:
        if t == "gabarito" and sem_perguntas:
            testes[t] = {"passou": False, "detalhe": f"faltam as perguntas-gabarito (pelo menos {MIN_PERGUNTAS}), "
                         "guardadas antes de escrever"}
        else:
            testes[t] = d["testes"].get(t) or {"passou": False, "detalhe": "ainda não rodou"}
    passou = all(v["passou"] for v in testes.values())
    d["ultima_prova"] = {"quando": dt.date.today().isoformat(), "passou": passou,
                         "testes": {k: v["passou"] for k, v in testes.items()}}
    gravar(root, tema, d)
    return {"tema": tema, "passou": passou, "testes": testes, "origens": o, "tipo": "conceito" if conceito else "síntese"}


def texto_da_prova(r: dict) -> str:
    linhas = [f"Prova d{'o conceito' if r.get('tipo') == 'conceito' else 'a síntese'} de {r['tema']}: " + ("PASSOU, pode mostrar ao dono." if r["passou"] else
                                                     "NÃO PASSOU, não mostre ainda.")]
    for k in ("origens", "estrutura") + TESTES_DE_AGENTE:
        v = r["testes"][k]
        linhas.append(f"- {k}: {'ok' if v['passou'] else 'falhou'}: {v.get('detalhe', '')}")
    return "\n".join(linhas) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("acao", choices=["origens", "gabarito", "registrar", "prova", "avaliacao", "aplicar", "renumerar"])
    ap.add_argument("tema")
    ap.add_argument("--perguntas")
    ap.add_argument("--texto", help="com aplicar: o arquivo da explicação (corpo e notas de rodapé)")
    ap.add_argument("--teste", choices=TESTES_DE_AGENTE)
    ap.add_argument("--passou", choices=["sim", "nao"])
    ap.add_argument("--detalhe", default="")
    ap.add_argument("--dono", choices=["sim", "nao"])
    ap.add_argument("--motivo", default="")
    ap.add_argument("--wiki")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--conceito", action="store_true", help="com prova: a página de conceito (formato do Hermes)")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    tema = a.tema.split("/")[-1]
    tema = tema[:-3] if tema.endswith(".md") else tema
    pagina(root, tema)
    if a.acao == "origens":
        o = origens(root, tema)
        if a.json:
            print(json.dumps(o, ensure_ascii=False, indent=1))
        else:
            print(f"{o['origens']} origem(ns) independente(s) em {o['fontes']} fonte(s)"
                  + (" (só redes sociais)" if o["so_redes_sociais"] else "") + ":")
            for k, v in sorted(o["grupos"].items(), key=lambda x: -len(x[1])):
                print(f"- {k}: {len(v)}")
            if not o["passou"]:
                print(f"Menos de {MIN_ORIGENS} origens: o plano deve concluir \"ainda não dá\".")
        return 0 if o["passou"] else 1
    if a.acao == "gabarito":
        if not a.perguntas:
            raise SystemExit("falta --perguntas (arquivo JSON: lista de {pergunta, resposta, fonte})")
        ps = json.loads(Path(a.perguntas).read_text(encoding="utf-8"))
        if len(ps) < MIN_PERGUNTAS or not all(isinstance(p, dict) and p.get("pergunta") and p.get("resposta") for p in ps):
            raise SystemExit(f"preciso de {MIN_PERGUNTAS} perguntas ou mais, cada uma com pergunta e resposta")
        ruins = [f"pergunta {i}: {m}" for i, q in enumerate(ps, 1) if (m := conferir_fonte(root, q.get("fonte")))]
        if ruins:
            raise SystemExit("cada resposta precisa da fonte com as linhas que a sustentam (raw/...:A-B); "
                             "nada foi guardado:\n- " + "\n- ".join(ruins))
        d = carregar(root, tema)
        d["perguntas"] = ps
        d["testes"].pop("gabarito", None)
        gravar(root, tema, d)
        print(f"{len(ps)} perguntas-gabarito guardadas para {tema}.")
        return 0
    if a.acao == "registrar":
        if not (a.teste and a.passou):
            raise SystemExit("falta --teste e --passou")
        d = carregar(root, tema)
        if a.teste == "gabarito" and len(d.get("perguntas") or []) < MIN_PERGUNTAS:
            raise SystemExit("o gabarito só vale com as perguntas guardadas antes (wiki_sintese.py gabarito)")
        d["testes"][a.teste] = {"passou": a.passou == "sim", "detalhe": a.detalhe,
                                "quando": dt.date.today().isoformat()}
        gravar(root, tema, d)
        print(f"{a.teste}: {'passou' if a.passou == 'sim' else 'falhou'}.")
        return 0
    if a.acao == "prova":
        r = prova(root, tema, a.conceito)
        print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else texto_da_prova(r), end="")
        return 0 if r["passou"] else 1
    if a.acao == "renumerar":
        p = pagina(root, tema)
        t = p.read_text(encoding="utf-8")
        n = renumerar_notas(t)
        if n != t:
            p.write_text(n, encoding="utf-8")
        print("notas renumeradas." if n != t else "as notas já estavam em ordem.")
        return 0
    if a.acao == "aplicar":
        if not a.texto:
            raise SystemExit("falta --texto ARQ")
        r = aplicar(root, tema, Path(a.texto).read_text(encoding="utf-8"))
        print(texto_da_prova(r), end="")
        print("Página atualizada e marcada sintese: conceito." if r["passou"]
              else "A página voltou como estava: corrija o que falhou e aplique de novo.")
        return 0 if r["passou"] else 1
    if a.acao == "avaliacao":
        if not a.dono:
            raise SystemExit("falta --dono sim|nao")
        d = carregar(root, tema)
        p = (d.get("ultima_prova") or {}).get("passou")
        d["avaliacao_do_dono"] = {"ensina": a.dono == "sim", "motivo": a.motivo, "prova_passou": p,
                                  "quando": dt.date.today().isoformat()}
        gravar(root, tema, d)
        concorda = p is not None and (p == (a.dono == "sim"))
        R.log(root, dt.date.today().isoformat(), "update",
              f"avaliação do dono: {tema}: {'ensina' if a.dono == 'sim' else 'não ensina'}"
              + (f" ({a.motivo})" if a.motivo else "") + f"; a prova {'passou' if p else 'não passou'}"
              + ("" if concorda else "; DISCORDAM: ajustar os testes da prova"))
        print("Gravei a avaliação." + ("" if concorda else " A prova e o dono discordam: vale ajustar os testes."))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
