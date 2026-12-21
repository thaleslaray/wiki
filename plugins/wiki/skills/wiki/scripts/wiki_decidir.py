#!/usr/bin/env python3
"""Grava no cabeçalho das fontes as decisões que o dono tomou na revisão da manhã.

uso: wiki_decidir.py --lote "1 guardar; 2 testar o_que='...' como_saber='...'; 3 aplicar destino='Turma X'; ok"
     [--wiki CAMINHO] [--today AAAA-MM-DD] [--revisao .wiki/revisao-AAAA-MM-DD.json]

Cada parte, separada por ";", é: NÚMERO-OU-NOME AÇÃO [chave=valor ...].
  O número é o da última revisão (.wiki/revisao-*.json); o nome é o arquivo em sources/, sem .md.
  Ações de decisão: guardar, testar, aplicar, ensinar, descartar, aprofundar, depois.
  Ações de teste em aberto: serviu, nao-serviu, desistiu (aceitam nota='...').
  Ações do que ficou de aplicar: aplicado, nao-vou-aplicar (aceitam nota='...').
  Ação de fonte que voltou: visto (ela volta de novo mais tarde, em 7, 30 e 90 dias).
  "ok" sozinho aceita todas as sugestões de guardar da revisão que não foram decididas no lote.
  Chaves: o_que, como_saber, data (do teste), destino, nota, frase (a sua frase), posicao (apoia|contesta|complica).
testar exige o_que e como_saber; aplicar exige destino. Se alguma parte tiver erro, nada é gravado.
Depois de gravar, mostra o que o agente sugeria, para comparar com a sua decisão."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wikilib as W  # noqa: E402
from wiki_revisao import DECISOES, data, proxima_volta, log  # noqa: E402

RESULTADOS = {"serviu": "serviu", "nao-serviu": "não serviu", "não-serviu": "não serviu", "desistiu": "desistiu"}
ACOES_TEMA = ("sintetizar", "dividir", "depois")
ACOES_PROPOSTA = ("aprovar", "juntar", "cortar")
APLICACAO = {"aplicado": "sim", "nao-vou-aplicar": "não", "não-vou-aplicar": "não"}
CHAVES = {"o_que", "como_saber", "data", "destino", "nota", "frase", "posicao", "nome", "em"}
POSICOES = ("apoia", "contesta", "complica")
TESTE_PRAZO_DIAS = 14


def ultima_revisao(root: Path, caminho: str | None) -> dict | None:
    if caminho:
        p = Path(caminho)
        p = p if p.is_absolute() else root / p
    else:
        todas = sorted((root / ".wiki").glob("revisao-*.json"))
        if not todas:
            return None
        p = todas[-1]
    return json.loads(p.read_text(encoding="utf-8"))


def partes(lote: str) -> list[list[str]]:
    out = []
    for pedaco in lote.split(";"):
        if pedaco.strip():
            out.append(shlex.split(pedaco.strip()))
    return out


def resolver(root: Path, rev: dict | None, alvo: str) -> tuple[str | None, str | None, str | None]:
    """Devolve (pasta, slug, erro): pasta é "sources" para uma fonte e "concepts" para um tema."""
    if alvo.isdigit():
        if not rev:
            return None, None, f"'{alvo}': não há revisão gravada; use o nome da fonte"
        for it in rev["itens"]:
            if it["id"] == int(alvo):
                return "sources", it["slug"], None
        for t in rev.get("temas", []):
            if t.get("id") == int(alvo):
                return "concepts", t["slug"], None
        for t in rev.get("temas_propostos", []):
            if t.get("id") == int(alvo):
                return "propostas", t["slug"], None
        return None, None, f"'{alvo}': esse número não está na revisão de {rev['data']}"
    slug = alvo[:-3] if alvo.endswith(".md") else alvo
    import wiki_temas
    if any(p["slug"] == slug for p in wiki_temas.pendentes(root)):
        return "propostas", slug, None
    pasta, _, slug = slug.rpartition("/")
    for d in ([pasta] if pasta in ("sources", "concepts") else ["sources", "concepts"]):
        if (root / d / f"{slug}.md").exists():
            return d, slug, None
    return None, None, f"'{alvo}': não achei sources/{slug}.md nem concepts/{slug}.md"


def planejar(root: Path, rev: dict | None, lote: str, hoje: dt.date) -> tuple[list[dict], list[str]]:
    plano, erros, decididos = [], [], set()
    pedidos = partes(lote)
    for tokens in pedidos:
        if [t.lower() for t in tokens] == ["ok"]:
            continue
        if len(tokens) < 2:
            erros.append(f"'{' '.join(tokens)}': falta a ação (ex.: 3 guardar)")
            continue
        pasta, slug, err = resolver(root, rev, tokens[0])
        acao = tokens[1].lower()
        extra, ruins = {}, []
        for t in tokens[2:]:
            k, sep, v = t.partition("=")
            if not sep or k not in CHAVES:
                ruins.append(t)
            else:
                extra[k] = v
        if err:
            erros.append(err)
            continue
        if ruins:
            erros.append(f"'{tokens[0]}': não entendi {', '.join(ruins)} (chaves: {', '.join(sorted(CHAVES))})")
            continue
        if pasta == "propostas":
            if acao not in ACOES_PROPOSTA:
                erros.append(f"'{tokens[0]}' é um tema proposto: responda {', '.join(ACOES_PROPOSTA)}")
            elif acao == "juntar" and not extra.get("em"):
                erros.append(f"'{tokens[0]}': juntar precisa de em='tema-ou-proposta'")
            elif set(extra) - {"nome", "em"}:
                erros.append(f"'{tokens[0]}': tema proposto só leva nome='...' (aprovar) ou em='...' (juntar)")
            else:
                plano.append({"pasta": pasta, "slug": slug, "acao": acao, "extra": extra})
            continue
        if pasta == "concepts":
            if acao not in ACOES_TEMA:
                erros.append(f"'{tokens[0]}' é um tema: responda {', '.join(ACOES_TEMA)}")
            elif ruins or extra:
                erros.append(f"'{tokens[0]}': tema não leva chaves")
            else:
                plano.append({"pasta": pasta, "slug": slug, "acao": acao, "extra": {}})
            continue
        if acao not in DECISOES and acao not in RESULTADOS and acao not in APLICACAO and acao != "visto":
            erros.append(f"'{tokens[0]}': ação '{acao}' não existe")
            continue
        if acao == "testar" and not (extra.get("o_que") and extra.get("como_saber")):
            erros.append(f"'{tokens[0]}': testar precisa de o_que='...' e como_saber='...'")
            continue
        if acao == "aplicar" and not extra.get("destino"):
            erros.append(f"'{tokens[0]}': aplicar precisa de destino='...' (qual turma, cliente ou setup)")
            continue
        if extra.get("posicao") and extra["posicao"] not in POSICOES:
            erros.append(f"'{tokens[0]}': posicao é {', '.join(POSICOES)}")
            continue
        if extra.get("data") and not data(extra["data"]):
            erros.append(f"'{tokens[0]}': data precisa ser AAAA-MM-DD")
            continue
        decididos.add(slug)
        plano.append({"pasta": pasta, "slug": slug, "acao": acao, "extra": extra})
    if any([t.lower() for t in tk] == ["ok"] for tk in pedidos):
        if not rev:
            erros.append("'ok': não há revisão gravada para aceitar")
        else:
            for it in rev["itens"]:
                if it["tipo"] == "nova" and it.get("sugestao") == "guardar" and it["slug"] not in decididos:
                    plano.append({"pasta": "sources", "slug": it["slug"], "acao": "guardar", "extra": {}, "lote": True})
    return plano, erros


def mudancas(fm: dict, p: dict, hoje: dt.date) -> dict:
    acao, ex, h = p["acao"], p["extra"], hoje.isoformat()
    ch: dict = {}
    if acao in DECISOES:
        ch = {"decisao": acao, "decidido_em": h, "decisao_auto": None}
        if acao == "depois":
            ch = {"adiado": int(fm.get("adiado") or 0) + 1, "adiado_em": h}
        else:
            ch["status"] = "revisada"
        if acao == "guardar":
            ch.update({"revisoes": 0, "proxima_revisao": proxima_volta(0, hoje)})
        elif acao in ("descartar", "testar", "aplicar", "ensinar", "aprofundar"):
            ch.update({"proxima_revisao": None, "revisoes": None})
        if acao == "testar":
            prazo = ex.get("data") or (hoje + dt.timedelta(days=TESTE_PRAZO_DIAS)).isoformat()
            ch.update({"teste": {"o_que": ex["o_que"], "como_saber": ex["como_saber"], "data": prazo},
                       "resultado": None, "resultado_em": None})
        if ex.get("destino"):
            ch["destino"] = ex["destino"]
    elif acao in RESULTADOS:
        r = RESULTADOS[acao]
        ch = {"resultado": f"{r}: {ex['nota']}" if ex.get("nota") else r, "resultado_em": h}
    elif acao in APLICACAO:
        ch = {"aplicado": APLICACAO[acao], "aplicado_em": h}
        if ex.get("nota"):
            ch["aplicado_nota"] = ex["nota"]
    elif acao == "visto":
        n = int(fm.get("revisoes") or 0) + 1
        ch = {"revisoes": n, "proxima_revisao": proxima_volta(n, hoje)}
    if ex.get("frase"):
        ch["minha_frase"] = ex["frase"]
    if ex.get("posicao"):
        ch["posicao"] = ex["posicao"]
    return ch


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki")
    ap.add_argument("--today")
    ap.add_argument("--revisao")
    ap.add_argument("--lote", required=True)
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    hoje = data(a.today) or dt.date.today()
    try:
        rev = ultima_revisao(root, a.revisao)
    except (OSError, ValueError) as e:
        print(f"Não consegui ler a revisão: {e}", file=sys.stderr)
        return 1
    try:
        plano, erros = planejar(root, rev, a.lote, hoje)
    except ValueError as e:
        erros, plano = [f"não entendi o lote: {e}"], []
    if erros:
        print("Nada foi gravado. Corrija e mande de novo:")
        for e in erros:
            print(f"- {e}")
        return 1
    if not plano:
        print("Nada para gravar.")
        return 0
    linhas, resumo, combinados = [], [], []
    import wiki_temas
    for p in plano:
        if p["pasta"] == "propostas":
            if p["acao"] == "aprovar":
                cam = wiki_temas.aprovar(root, p["slug"], hoje.isoformat(), p["extra"].get("nome"))
                combinados.append(f"- [[{cam.stem}]]: tema aprovado; a página nasceu como lista (ainda não é síntese).")
            elif p["acao"] == "juntar":
                onde = wiki_temas.juntar(root, p["slug"], p["extra"]["em"], hoje.isoformat())
                combinados.append(f"- {p['slug']}: juntado; agora faz parte d{'a' if onde.startswith('a ') else 'o'} {onde[2:]}.")
            else:
                wiki_temas.cortar(root, p["slug"], hoje.isoformat())
                combinados.append(f"- {p['slug']}: proposta cortada.")
            continue
        if p["pasta"] == "concepts":
            if p["acao"] == "depois":
                W.update_frontmatter(root / "concepts" / f"{p['slug']}.md", {"sintese_adiada_em": hoje.isoformat()})
                resumo.append(f"{p['slug']}→síntese depois")
                linhas.append(f"- [[{p['slug']}]]: síntese fica para depois; o tema volta daqui a 30 dias.")
            else:
                combinados.append(f"- [[{p['slug']}]]: {p['acao']}. Combinado: mostro o plano antes de escrever.")
            continue
        path = root / "sources" / f"{p['slug']}.md"
        fm, _, _ = W.parse_frontmatter(W.read(path))
        fm = fm or {}
        W.update_frontmatter(path, mudancas(fm, p, hoje))
        resumo.append(f"{p['slug']}→{p['acao']}")
        sug = fm.get("sugestao")
        l = f"- [[{p['slug']}]]: {p['acao']}"
        if p["acao"] in DECISOES and p["acao"] != "depois" and sug and not p.get("lote"):
            if sug == p["acao"]:
                l += f". Eu também sugeria {sug}."
            else:
                l += f". Eu sugeria {sug}: {fm.get('sugestao_motivo') or 'sem motivo anotado'}."
        linhas.append(l)
    if resumo:
        log(root, hoje.isoformat(), "decide", f"{len(resumo)} decisão(ões): {', '.join(resumo)}")
        print(f"Gravei {len(resumo)} decisão(ões):")
        print("\n".join(linhas))
    if combinados:
        print("Temas:")
        print("\n".join(combinados))
    return 0


if __name__ == "__main__":
    sys.exit(main())
