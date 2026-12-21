#!/usr/bin/env python3
"""Revisão da manhã: a fila de decisão do wiki, de tamanho fixo.

Monta, nesta ordem:
  1. testes em aberto (teste com mais de 14 dias ganha a pergunta "desistiu?");
  2. até --n fontes novas (status: nova), das mais antigas para as mais novas, agrupadas por tema;
  3. 1 ou 2 fontes que voltam (proxima_revisao vencida);
  4. temas que cresceram: conceito com 3+ fontes sem síntese (propor síntese), com 40+ (propor divisão);
  5. propostas de descarte: fonte adiada 3 vezes.

Antes de montar, a fonte que ficou "nova" por mais de 7 dias vira "guardar" sozinha (nada é apagado),
e isso entra no log. Grava os números da revisão em .wiki/revisao-AAAA-MM-DD.json, que o
wiki_decidir.py usa para entender "1 guardar; 2 testar".

Para testar, aplicar e descartar, o veredito do agente NÃO aparece aqui: o dono decide primeiro,
e o wiki_decidir.py mostra a sugestão depois. Sugestões de "guardar" aparecem e aceitam "ok" em lote.

uso: wiki_revisao.py [--wiki CAMINHO] [--today AAAA-MM-DD] [--n 10] [--json] [--sem-gravar]
     wiki_revisao.py --semana   (placar dos últimos 7 dias)"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wikilib as W  # noqa: E402

DECISOES = ("guardar", "testar", "aplicar", "ensinar", "descartar", "aprofundar", "depois")
STATUS = ("nova", "revisada")
AUTO_GUARDAR_DIAS = 7
TESTE_VELHO_DIAS = 14
APLICAR_COBRA_DIAS = 7
ADIADO_LIMITE = 3
SINTESE_MIN = 3      # 3 fontes: a página de conceito ganha a síntese completa
DIVISAO_MIN = 40     # 40 fontes: propor a divisão
TEMAS_POR_DIA = 2    # propostas de tema por revisão, das maiores para as menores
TEMA_ADIADO_DIAS = 30  # tema que o dono deixou para depois some da revisão por esse tempo
VOLTAS = (7, 30, 90)  # retorno espaçado das fontes guardadas
SECOES_SINTESE = ("Entendimento atual", "Por fonte", "Convergências e divergências",
                  "Contradições e alertas", "Lacunas", "Fontes")


def data(v) -> dt.date | None:
    if v is None:
        return None
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def proxima_volta(revisoes: int, hoje: dt.date) -> str | None:
    """Depois da n-ésima volta, quando a fonte volta de novo; None quando já fez todas."""
    if revisoes >= len(VOLTAS):
        return None
    return (hoje + dt.timedelta(days=VOLTAS[revisoes])).isoformat()


def fontes(root: Path) -> list[dict]:
    out = []
    for p in sorted((root / "sources").glob("*.md")):
        fm, body, _ = W.parse_frontmatter(W.read(p))
        if not fm:
            continue
        out.append({"slug": p.stem, "path": p, "fm": fm, "body": body,
                    "tema": (W.as_list(fm.get("tags")) or ["sem-tema"])[0]})
    return out


def entrou_na_fila(f: dict) -> dt.date | None:
    return data(f["fm"].get("adiado_em")) or data(f["fm"].get("created"))


def secoes_faltando(body: str) -> list[str]:
    tem = {m.strip() for m in re.findall(r"^##\s+(.+?)\s*$", W.strip_code(body), re.M)}
    return [s for s in SECOES_SINTESE if s not in tem]


def apontam(root: Path) -> dict[str, set]:
    """Para cada tema, as páginas de estudo (sources/) que apontam para ele com [[tema]]."""
    out: dict[str, set] = {}
    for s in (root / "sources").glob("*.md"):
        for alvo in set(re.findall(r"\[\[([^\]|#]+)", W.strip_code(W.read(s)))):
            out.setdefault(alvo.strip(), set()).add(s.stem)
    return out


def conceitos(root: Path) -> list[dict]:
    out = []
    links = apontam(root)
    for p in sorted((root / "concepts").glob("*.md")):
        fm, body, _ = W.parse_frontmatter(W.read(p))
        if not fm:
            continue
        no_cabecalho = len([s for s in W.as_list(fm.get("sources")) if s])
        estudo = {s.stem for s in (root / "sources").glob("*.md")}
        saem = {x.strip() for x in re.findall(r"\[\[([^\]|#]+)", W.strip_code(body))} & estudo
        n = max(no_cabecalho, len(links.get(p.stem, set()) | saem))
        out.append({"slug": p.stem, "title": fm.get("title") or p.stem, "n": n,
                    "falta": secoes_faltando(body), "adiado_em": data(fm.get("sintese_adiada_em"))})
    return out


def log(root: Path, hoje: str, acao: str, titulo: str) -> None:
    with (root / "log.md").open("a", encoding="utf-8") as fh:
        fh.write(f"\n## [{hoje}] {acao} | {titulo}\n")


def auto_guardar(root: Path, fs: list[dict], hoje: dt.date, gravar: bool) -> list[str]:
    feitos = []
    for f in fs:
        fm = f["fm"]
        if fm.get("status") != "nova" or fm.get("decisao"):
            continue
        d = entrou_na_fila(f)
        if d and (hoje - d).days > AUTO_GUARDAR_DIAS:
            feitos.append(f["slug"])
            ch = {"status": "revisada", "decisao": "guardar", "decidido_em": hoje.isoformat(),
                  "decisao_auto": True, "revisoes": 0, "proxima_revisao": proxima_volta(0, hoje)}
            fm.update(ch)
            if gravar:
                W.update_frontmatter(f["path"], ch)
    if feitos and gravar:
        log(root, hoje.isoformat(), "decide",
            f"{len(feitos)} fonte(s) guardada(s) sozinha(s) depois de {AUTO_GUARDAR_DIAS} dias: {', '.join(feitos)}")
    return feitos


def avisos_dos_conectores(root: Path) -> dict:
    """O que a rodada da noite de cada conector deixou para o dono: {conector: avisos}. Sem conector em uso, {}.

    Entra o conector que já rodou neste wiki (tem estado em .wiki/<nome>-*.json) e tem `rotina.py`."""
    if not any((root / ".wiki").glob("*-*.json")):
        return {}
    try:
        from conectores import nucleo as N
        nomes = [n for n in N.conectores() if N.em_uso(root, n)]
    except Exception:  # a revisão não para por causa dos conectores
        return {}
    saida = {}
    for nome in nomes:
        try:
            rotina = N.modulo(nome, "rotina")
            if rotina:
                saida[nome] = rotina.avisos(root)
        except Exception as e:
            saida[nome] = {"fazer": [], "esperando": {"quantos": 0}, "saber": [{
                "tipo": "erro", "texto": f"Não consegui ler os avisos do conector {nome}: {type(e).__name__}: {e}"}]}
    return saida


def texto_dos_conectores(avisos: dict) -> list[str]:
    """As seções dos conectores na revisão, cada uma escrita pelo `rotina.py` do próprio conector."""
    L = []
    for nome, a in (avisos or {}).items():
        try:
            from conectores import nucleo as N
            L += N.modulo(nome, "rotina").texto_dos_avisos(a)
        except Exception:  # o conector não soube escrever a seção: o que ele tinha a dizer não some
            linhas = [f"- {i['texto']}" for i in (a.get("fazer") or []) + (a.get("saber") or []) if i.get("texto")]
            if linhas:
                L += [f"## Do conector {nome}", ""] + linhas + [""]
    return L


def montar(root: Path, hoje: dt.date, n: int, gravar: bool) -> dict:
    fs = fontes(root)
    auto = auto_guardar(root, fs, hoje, gravar)
    itens, num = [], 0

    def add(tipo, f, **extra):
        nonlocal num
        num += 1
        fm = f["fm"]
        it = {"id": num, "tipo": tipo, "slug": f["slug"], "titulo": fm.get("title") or f["slug"],
              "resumo": fm.get("summary") or "", "tema": f["tema"],
              "sugestao": fm.get("sugestao"), "sugestao_motivo": fm.get("sugestao_motivo")}
        it.update(extra)
        itens.append(it)

    # 1. testes em aberto
    for f in fs:
        fm = f["fm"]
        if fm.get("decisao") == "testar" and not fm.get("resultado"):
            teste = fm.get("teste") if isinstance(fm.get("teste"), dict) else {}
            desde = data(fm.get("decidido_em"))
            prazo = data(teste.get("data"))
            dias = (hoje - desde).days if desde else 0
            add("teste", f, teste=teste, dias=dias,
                desistiu=dias > TESTE_VELHO_DIAS or bool(prazo and prazo < hoje),
                prova=fm.get("prova") if isinstance(fm.get("prova"), dict) else None)
    # 1b. o que ficou de aplicar e ainda não foi dito se aplicou
    pend = []
    for f in fs:
        fm = f["fm"]
        desde = data(fm.get("decidido_em"))
        if fm.get("decisao") == "aplicar" and not fm.get("aplicado_em") and desde \
                and (hoje - desde).days >= APLICAR_COBRA_DIAS:
            pend.append(((hoje - desde).days, f))
    for dias, f in sorted(pend, key=lambda x: (-x[0], x[1]["slug"]))[:3]:
        add("aplicar", f, destino=f["fm"].get("destino"), dias=dias)
    # 2. novas, mais antigas primeiro, agrupadas por tema
    novas = [f for f in fs if f["fm"].get("status") == "nova" and not f["fm"].get("decisao")]
    novas.sort(key=lambda f: (entrou_na_fila(f) or hoje, f["slug"]))
    escolhidas = novas[:n]
    ordem_tema = []
    for f in escolhidas:
        if f["tema"] not in ordem_tema:
            ordem_tema.append(f["tema"])
    for tema in ordem_tema:
        for f in escolhidas:
            if f["tema"] == tema:
                add("nova", f, adiado=int(f["fm"].get("adiado") or 0))
    # 3. as que voltam
    voltam = [f for f in fs if data(f["fm"].get("proxima_revisao")) and data(f["fm"]["proxima_revisao"]) <= hoje
              and f["fm"].get("decisao") != "descartar"]
    voltam.sort(key=lambda f: (data(f["fm"]["proxima_revisao"]), f["slug"]))
    for f in voltam[:2]:
        add("volta", f, decisao=f["fm"].get("decisao"), minha_frase=f["fm"].get("minha_frase"))
    # 4. temas que cresceram
    temas = []
    for c in conceitos(root):
        if c["adiado_em"] and (hoje - c["adiado_em"]).days < TEMA_ADIADO_DIAS:
            continue
        if c["n"] >= DIVISAO_MIN:
            temas.append({"slug": c["slug"], "titulo": c["title"], "fontes": c["n"], "proposta": "dividir"})
        elif c["n"] >= SINTESE_MIN and c["falta"]:
            temas.append({"slug": c["slug"], "titulo": c["title"], "fontes": c["n"], "proposta": "sintetizar",
                          "falta": c["falta"]})
    temas.sort(key=lambda t: (-t["fontes"], t["slug"]))
    temas_restantes = max(0, len(temas) - TEMAS_POR_DIA)
    temas = temas[:TEMAS_POR_DIA]
    for t in temas:
        num += 1
        t["id"] = num
    # 4b. temas que o agente propôs e o dono ainda não decidiu
    import wiki_temas
    propostos = []
    for pr in wiki_temas.pendentes(root):
        num += 1
        propostos.append({"id": num, "slug": pr["slug"], "nome": pr["nome"], "fontes": pr["fontes"],
                          "porque": pr["porque"]})
    # 5. adiadas demais
    descarte = [f["slug"] for f in novas if int(f["fm"].get("adiado") or 0) >= ADIADO_LIMITE]
    rev = {"data": hoje.isoformat(), "itens": itens, "temas": temas, "temas_propostos": propostos,
           "propor_descarte": descarte,
           "auto_guardadas": auto, "fila_restante": max(0, len(novas) - len(escolhidas)),
           "temas_restantes": temas_restantes}
    rev["conectores"] = avisos_dos_conectores(root)
    if gravar:
        d = root / ".wiki"
        d.mkdir(exist_ok=True)
        gi = root / ".gitignore"
        atual = gi.read_text(encoding="utf-8") if gi.exists() else ""
        if ".wiki/" not in atual.split():
            gi.write_text(atual + ("" if atual.endswith("\n") or not atual else "\n") + ".wiki/\n", encoding="utf-8")
        (d / f"revisao-{hoje.isoformat()}.json").write_text(json.dumps(rev, ensure_ascii=False, indent=1),
                                                            encoding="utf-8")
    return rev


def texto(rev: dict) -> str:
    L = [f"# Revisão de {rev['data']}", ""]
    L += texto_dos_conectores(rev.get("conectores"))
    testes = [i for i in rev["itens"] if i["tipo"] == "teste"]
    novas = [i for i in rev["itens"] if i["tipo"] == "nova"]
    voltam = [i for i in rev["itens"] if i["tipo"] == "volta"]
    if not rev["itens"] and not rev["temas"] and not rev.get("temas_propostos"):
        L.append("Nada para decidir hoje.")
    if testes:
        L += ["## Testes em aberto", ""]
        for i in testes:
            t = i.get("teste") or {}
            q = " **Desistiu?**" if i["desistiu"] else ""
            L.append(f"{i['id']}. [[{i['slug']}]]: {t.get('o_que', '(teste sem descrição)')}. "
                     f"Como saber: {t.get('como_saber', '?')}. Aberto há {i['dias']} dia(s).{q}")
            pv = i.get("prova") or {}
            if pv.get("estado") == "pronta":
                L.append(f"   Prova de conceito pronta, está na página. Veredito do agente: {pv.get('veredito', '?')}")
            elif pv.get("estado") == "rodando":
                L.append(f"   Prova de conceito rodando desde {pv.get('lancada_em', '?')}.")
            elif pv.get("estado") == "falhou":
                L.append(f"   A prova de conceito falhou: {pv.get('veredito', '?')}.")
            L.append("   Responda: serviu, nao-serviu ou desistiu.")
        L.append("")
    aplicar = [i for i in rev["itens"] if i["tipo"] == "aplicar"]
    if aplicar:
        L += ["## Ficou de aplicar", ""]
        for i in aplicar:
            L.append(f"{i['id']}. [[{i['slug']}]]: você ia aplicar em {i.get('destino') or '(sem destino anotado)'}, "
                     f"há {i['dias']} dia(s).")
            L.append("   Responda: aplicado, ou nao-vou-aplicar.")
        L.append("")
    if novas:
        L += ["## Novas", ""]
        tema = None
        for i in novas:
            if i["tema"] != tema:
                if tema is not None:
                    L.append("")
                tema = i["tema"]
                L += [f"### {tema}", ""]
            linha = f"{i['id']}. [[{i['slug']}]]: {i['resumo']}"
            if i["sugestao"] == "guardar":
                linha += f"\n   Sugestão: guardar ({i['sugestao_motivo'] or 'sem motivo'})."
            elif i["sugestao"]:
                linha += "\n   Decida você primeiro; depois eu mostro o que eu sugeria."
            if i.get("adiado"):
                linha += f"\n   Já adiada {i['adiado']} vez(es)."
            L.append(linha)
        L += ["", "Para aceitar todas as sugestões de guardar: ok"]
        if rev["fila_restante"]:
            L.append(f"Ainda há {rev['fila_restante']} nova(s) na fila para os próximos dias.")
        L.append("")
    if voltam:
        L += ["## Voltando", ""]
        for i in voltam:
            f = f"\n   Sua frase: \"{i['minha_frase']}\"" if i.get("minha_frase") else ""
            L.append(f"{i['id']}. [[{i['slug']}]] ({i['decisao'] or 'sem decisão'}): {i['resumo']}{f}")
            L.append("   Ainda vale? Responda: visto, ou mude a decisão.")
        L.append("")
    if rev.get("temas_propostos"):
        L += ["## Temas propostos", "",
              "Agrupei pelo que as fontes ensinam. Só vira página de tema o que você aprovar.", ""]
        for t in rev["temas_propostos"]:
            L.append(f"{t['id']}. **{t['nome']}** ({len(t['fontes'])} fontes): {t['porque']}")
            L.append("   Fontes: " + ", ".join(f"[[{f}]]" for f in t["fontes"]))
            L.append("   Responda: aprovar, aprovar nome='...', juntar em='outro-tema', ou cortar.")
        L.append("")
    if rev["temas"]:
        L += ["## Temas que cresceram", ""]
        for t in rev["temas"]:
            if t["proposta"] == "dividir":
                L.append(f"{t['id']}. [[{t['slug']}]] tem {t['fontes']} fontes: proponho dividir em subtemas.")
                L.append("   Responda: dividir, ou depois.")
            else:
                falta = ("ainda não tem a síntese" if len(t["falta"]) == len(SECOES_SINTESE)
                         else f"a síntese está incompleta (falta: {', '.join(t['falta'])})")
                L.append(f"{t['id']}. [[{t['slug']}]] tem {t['fontes']} fontes e {falta}.")
                L.append("   Responda: sintetizar (antes eu mostro o plano, que pode concluir que ainda não dá), "
                         "ou depois (volta daqui a 30 dias).")
        if rev.get("temas_restantes"):
            L.append(f"Mais {rev['temas_restantes']} tema(s) esperando síntese; aparecem nos próximos dias.")
        L.append("")
    if rev["propor_descarte"]:
        L += ["## Adiadas 3 vezes", "",
              "Proponho descartar: " + ", ".join(f"[[{s}]]" for s in rev["propor_descarte"]), ""]
    if rev["auto_guardadas"]:
        L += [f"Guardei sozinho {len(rev['auto_guardadas'])} fonte(s) que ficaram mais de {AUTO_GUARDAR_DIAS} "
              f"dias sem decisão: " + ", ".join(f"[[{s}]]" for s in rev["auto_guardadas"]) + ".", ""]
    if rev["itens"]:
        L.append('Responda assim: "1 guardar; 2 testar o_que=\'...\' como_saber=\'...\'; 3 aplicar destino=\'...\'".')
    return "\n".join(L).rstrip() + "\n"


def semana(root: Path, hoje: dt.date) -> dict:
    ini = hoje - dt.timedelta(days=6)
    dentro = lambda v: (d := data(v)) is not None and ini <= d <= hoje  # noqa: E731
    p = {"de": ini.isoformat(), "ate": hoje.isoformat(), "entraram": 0, "decididas": 0, "guardadas_sozinhas": 0,
         "testes_abertos": 0, "viraram_algo": [], "descartadas": 0}
    for f in fontes(root):
        fm = f["fm"]
        if dentro(fm.get("created")):
            p["entraram"] += 1
        if dentro(fm.get("decidido_em")):
            dec = fm.get("decisao")
            if fm.get("decisao_auto"):
                p["guardadas_sozinhas"] += 1
            else:
                p["decididas"] += 1
            if dec == "testar":
                p["testes_abertos"] += 1
            if dec in ("aplicar", "ensinar"):
                p["viraram_algo"].append(f"{f['slug']} ({dec})")
            if dec == "descartar":
                p["descartadas"] += 1
        if dentro(fm.get("aplicado_em")) and fm.get("aplicado") != "não":
            p["viraram_algo"].append(f"{f['slug']} (aplicado de verdade)")
        if dentro(fm.get("resultado_em")) and str(fm.get("resultado", "")).startswith("serviu"):
            p["viraram_algo"].append(f"{f['slug']} (teste serviu)")
    return p


def texto_semana(p: dict) -> str:
    L = [f"# Placar da semana ({p['de']} a {p['ate']})", "",
         f"- Entraram: {p['entraram']}",
         f"- Você decidiu: {p['decididas']} (e {p['guardadas_sozinhas']} guardadas sozinhas)",
         f"- Testes começados: {p['testes_abertos']}",
         f"- Viraram algo (aplicado, ensinado ou teste que serviu): {len(p['viraram_algo'])}",
         f"- Descartadas: {p['descartadas']}"]
    if p["viraram_algo"]:
        L += [""] + [f"  - {x}" for x in p["viraram_algo"]]
    else:
        L += ["", "Nada saiu do \"guardar\" nesta semana."]
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki")
    ap.add_argument("--today")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--semana", action="store_true")
    ap.add_argument("--sem-gravar", action="store_true", help="só mostra; não guarda sozinho nem grava a revisão")
    a = ap.parse_args()
    root = W.wiki_root(a.wiki)
    hoje = data(a.today) or dt.date.today()
    if not (root / "sources").is_dir():
        print("Este wiki não tem a pasta sources/: rode wiki_init.py --completar.", file=sys.stderr)
        return 1
    if a.semana:
        p = semana(root, hoje)
        print(json.dumps(p, ensure_ascii=False, indent=1) if a.json else texto_semana(p), end="")
        return 0
    rev = montar(root, hoje, a.n, not a.sem_gravar)
    print(json.dumps(rev, ensure_ascii=False, indent=1) if a.json else texto(rev), end="" if not a.json else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
