#!/usr/bin/env python3
"""Health-check an LLM Wiki. Read-only: it never changes a file.

usage: wiki_lint.py [--wiki PATH] [--json] [--today YYYY-MM-DD]

Checks (grouped by severity in the report):
  broken links, duplicate page names, frontmatter, index completeness,
  orphans, source drift, missing/unknown sources, contested and low-confidence
  pages, stale pages, page size, tags outside the taxonomy, outbound-link
  minimum, provenance markers, log rotation, and graph-mode relations.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib as W
import wiki_revisao as R  # noqa: E402
import wiki_regras as RG  # noqa: E402

REQUIRED = ("title", "created", "updated", "type", "tags", "sources")
TYPES = {"entity", "concept", "comparison", "query", "summary"}
LABEL = {
    "broken-link": "link quebrado", "duplicate-name": "nome repetido", "frontmatter": "cabeçalho",
    "summary": "resumo", "tags": "tag", "sources": "fonte", "citation": "citação", "provenance": "origem",
    "contested": "contradição", "contradictions": "contradição", "confidence": "confiança", "size": "tamanho",
    "outbound": "poucos links", "orphan": "página solta", "index": "índice", "raw-frontmatter": "fonte sem cabeçalho",
    "drift": "fonte alterada", "stale": "desatualizada", "uncited-source": "fonte sem uso", "relations": "relação",
    "merge-candidate": "possível duplicata", "log": "registro", "raw-format": "formato da fonte",
    "filename": "nome do arquivo", "schema": "regras", "structure": "estrutura", "citation-lines": "citação sem linha",
    "shallow": "lida por cima", "listed-not-cited": "fonte só listada", "fila": "fila de decisão", "sintese": "síntese",
    "raw-ficha": "fonte sem ficha", "raw-incompleta": "fonte incompleta",
    "citation-wide": "citação larga", "por-cima": "lida por cima",
    "confianca-fontes": "confiança × fontes", "escrito-por": "quem escreveu", "research": "buscado fora da fonte",
    "regra": "regra do dono", "versao-regra": "versão da regra", "duas-donas": "assunto com duas páginas",
}
ESCRITO_POR = ("ia", "dono", "ia-revisado")
RESEARCH_RE = re.compile(r"^>\s*\[!research\][^\n]*(?:\n>[^\n]*)*", re.M | re.I)
_DE_ONDE = re.compile(r"https?://|\^\[raw/|\[\^[^\]\s]+\]|\[\[")

LABEL["superada"] = "afirmação superada"
SUPERADA_RE = re.compile(r"^>\s*\[!superada\][ \t]*(.*)$", re.I)
_CITA = re.compile(r"\[\^[^\]\s]+\]|\^\[raw/[^\]]+\]")


def superadas(body: str) -> list[tuple[int, str]]:
    """Each '> [!superada] AAAA-MM-DD' block needs '> Antes:' and '> Agora:' with its source."""
    lines = W.strip_code(body).splitlines()
    out = []
    for n, line in enumerate(lines, 1):
        m = SUPERADA_RE.match(line)
        if not m:
            continue
        campos = {}
        for nxt in lines[n:]:
            if not nxt.startswith(">"):
                break
            if f := re.match(r"^>\s*(Antes|Agora):\s*(.*)$", nxt, re.I):
                campos[f.group(1).lower()] = f.group(2).strip()
        if not re.search(r"\d{4}-\d{2}-\d{2}", m.group(1)):
            out.append((n, "afirmação superada sem a data (> [!superada] AAAA-MM-DD)"))
        if not campos.get("antes"):
            out.append((n, "afirmação superada sem a afirmação antiga (> Antes: ...)"))
        if not campos.get("agora"):
            out.append((n, "afirmação superada sem a substituta (> Agora: ...)"))
        elif not _CITA.search(campos["agora"]):
            out.append((n, "a substituta da afirmação superada não diz a fonte (nota [^n] no fim de > Agora:)"))
    return out


SEVERITY = [
    ("error", "Corrigir primeiro"),
    ("warn", "Avisos"),
    ("review", "Pede uma decisão sua"),
    ("info", "Para saber"),
]


STOP = {"de", "do", "da", "dos", "das", "e", "o", "a", "os", "as", "the", "of", "and", "em", "no", "na", "para"}
OWNER_DIRS = ("entities/", "concepts/", "comparisons/")  # study pages and queries are not subject owners


def subject_key(name: str) -> str:
    """'Agentes de IA' and 'agente-ia' give the same key: no accents, no stopwords, no plural s."""
    words = [w for w in W.slugify(name).split("-") if w and w not in STOP]
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words)


def date_of(v):
    if v is None:
        return None
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--today")
    ap.add_argument("--stale-days", type=int, default=90)
    ap.add_argument("--max-lines", type=int, default=200)
    ap.add_argument("--min-links", type=int, default=2)
    ap.add_argument("--max-cite-lines", type=int, default=15)
    a = ap.parse_args()

    root = W.wiki_root(a.wiki)
    today = date_of(a.today) or dt.date.today()
    findings: list[dict] = []

    def add(sev, check, path, msg, fix=None):
        findings.append({"severity": sev, "check": check, "path": path, "message": msg, "fix": fix})

    if not root.is_dir():
        print(f"wiki not found: {root}", file=sys.stderr)
        return 2

    schema_text = W.read(root / "SCHEMA.md") if (root / "SCHEMA.md").exists() else ""
    if not schema_text:
        add("error", "schema", "SCHEMA.md", "falta o SCHEMA.md (o arquivo de regras do wiki)")
    taxonomy = W.parse_taxonomy(schema_text)
    if schema_text and taxonomy is None:
        add("warn", "schema", "SCHEMA.md", "não achei a lista de tags no SCHEMA.md (seção '## Tag Taxonomy'); as tags não foram conferidas")
    if taxonomy and W.is_configured(schema_text):
        n_tags = len(taxonomy - set(W.META_GROUP[1]))
        if n_tags > W.TAGS_WARN:
            add("review", "tags", "SCHEMA.md", f"a lista tem {n_tags} tags (mais de {W.TAGS_WARN}): vale juntar as parecidas "
                "ou as pouco usadas", "rode wiki_tags.py list para ver quantas páginas usam cada uma")
    relations_schema = W.parse_relations_table(schema_text)
    for f in ("index.md", "log.md"):
        if not (root / f).exists():
            add("error", "structure", f, f"{f} ausente")
    for f in W.STRUCTURE_FILES:
        if f not in ("SCHEMA.md", "index.md", "log.md") and not (root / f).exists():
            add("warn", "structure", f, f"{f} ausente (todo wiki criado pelo /wiki tem este arquivo)")
    for d in W.STRUCTURE_DIRS:
        if not (root / d).is_dir():
            add("warn", "structure", d + "/", f"falta a pasta {d}/ (todo wiki criado pelo /wiki tem esta pasta)")
    if schema_text and not W.is_configured(schema_text):
        add("review", "schema", "SCHEMA.md", "o wiki ainda não tem assunto e tags definidos",
            "peça ao /wiki para definir; ele grava com wiki_config.py")

    pages = W.wiki_pages(root)
    raws = W.raw_files(root)
    raw_rel = {W.rel(root, p) for p in raws}
    asset_keys = {p.name.lower() for p in raws}

    # ---------------- inventory and name resolution
    by_key: dict[str, list[str]] = defaultdict(list)
    for p in pages:
        by_key[W.link_key(p.name)].append(W.rel(root, p))
    for k, paths in by_key.items():
        if len(paths) > 1:
            add("error", "duplicate-name", ", ".join(paths),
                f"mais de uma página chamada '{k}': [[{k}]] fica ambíguo no Obsidian",
                "renomeie uma delas e reescreva os links")

    info: dict[str, dict] = {}
    inbound: dict[str, set] = defaultdict(set)
    tag_use: dict[str, int] = defaultdict(int)

    for p in pages:
        rp = W.rel(root, p)
        text = W.read(p)
        data, body, err = W.parse_frontmatter(text)
        n_lines = text.count("\n") + 1
        links = W.extract_links(body)
        info[rp] = {"data": data or {}, "body": body, "links": links, "lines": n_lines}

        # filename convention
        stem = p.stem
        if stem != W.slugify(stem):
            add("warn", "filename", rp, f"nome de arquivo fora do padrão (minúsculas, hífens, sem acento): sugerido '{W.slugify(stem)}.md'")

        # frontmatter
        if err:
            add("error", "frontmatter", rp, "cabeçalho da página com erro: " + err)
            continue
        if data is None:
            add("error", "frontmatter", rp, "a página não tem cabeçalho (o bloco entre --- no topo)")
            continue
        missing = [k for k in REQUIRED if k not in data or data[k] in (None, "")]
        if missing:
            add("error", "frontmatter", rp, "faltam campos no cabeçalho: " + ", ".join(missing))
        if not str(data.get("summary") or "").strip():
            add("info", "summary", rp, "falta o resumo de uma linha (summary:) no cabeçalho; o índice mostra a linha antiga ou TODO")
        if data.get("type") and data["type"] not in TYPES:
            add("error", "frontmatter", rp, f"tipo '{data['type']}' inválido no cabeçalho (use {', '.join(sorted(TYPES))})")
        for k in ("created", "updated"):
            if k in data and data[k] and date_of(data[k]) is None:
                add("error", "frontmatter", rp, f"{k} não é uma data no formato AAAA-MM-DD: {data[k]!r}")
        if date_of(data.get("created")) and date_of(data.get("updated")) and date_of(data["updated"]) < date_of(data["created"]):
            add("warn", "frontmatter", rp, "a data de atualização (updated) é anterior à de criação (created)")

        # tags
        for t in W.as_list(data.get("tags")):
            t = str(t).lower()
            tag_use[t] += 1
            if taxonomy is not None and t not in taxonomy:
                add("warn", "tags", rp, f"tag '{t}' não está na lista de tags do SCHEMA.md", "acrescente a tag no SCHEMA.md primeiro ou troque por uma da lista")

        # sources exist
        srcs = [str(s) for s in W.as_list(data.get("sources"))]
        for s in srcs:
            s_clean = s.strip().strip("[]")
            if s_clean.startswith(("http://", "https://")):
                add("warn", "sources", rp, f"a fonte aponta para um link ({s_clean}); deveria apontar para a cópia guardada em raw/")
            elif s_clean and s_clean not in raw_rel and not (root / s_clean).exists():
                add("error", "sources", rp, f"fonte inexistente (não está em raw/): {s_clean}")

        # citation markers ^[raw/x.md] or ^[raw/x.md:10-20, raw/y.md:3]
        cits = W.extract_citations(body)
        no_lines = sum(1 for c in cits for e in re.split(r",\s*(?=[^\d\s])", c["marker"])
                       if (pc := W.parse_citation_entry(e)) and pc[1] is None)
        if len(srcs) >= 3 and no_lines:
            add("info", "citation-lines", rp, f"{no_lines} citação(ões) sem as linhas da fonte: não dá para conferir sem reler a fonte inteira",
                "acrescente :INÍCIO-FIM com raw_hash.py numbered")
        for cit in cits:
            if len(cit["claim"]) < 15:
                add("error", "citation", rp, f"citação solta na linha {cit['line']}: ^[{cit['marker']}] não está no fim de nenhuma frase",
                    "ponha a marca no fim da frase que ela comprova")
            for entry in re.split(r",\s*(?=[^\d\s])", cit["marker"]):
                parsed = W.parse_citation_entry(entry)
                if not parsed:
                    add("error", "citation", rp, f"citação malformada: {cit['marker']}", "use [^n] no fim da frase e, no fim da página, [^n]: raw/pasta/arquivo.md:INÍCIO-FIM")
                    continue
                cpath, start, end = parsed
                cp = root / cpath
                if not cp.is_file():
                    add("error", "citation", rp, f"citação para arquivo inexistente: {cpath}")
                    continue
                if start is not None:
                    n = W.read(cp).count("\n") + 1
                    if start < 1 or end < start or end > n:
                        add("error", "citation", rp, f"intervalo fora do arquivo: {entry} (o arquivo tem {n} linhas)")
                    elif end - start + 1 > a.max_cite_lines:
                        add("warn", "citation-wide", rp, f"citação larga na linha {cit['line']}: {entry.strip()} cobre "
                            f"{end - start + 1} linhas (teto ~{a.max_cite_lines}); faixa larga não prova a frase",
                            "cite a menor faixa que sustenta a frase, ou divida a frase e dê uma nota a cada parte")

        # provenance markers on pages synthesizing 3+ sources
        if len(srcs) >= 3 and not cits:
            add("review", "provenance", rp, f"junta {len(srcs)} fontes e não diz de qual fonte vem cada parágrafo (marcas ^[raw/...])")

        # quality signals
        if data.get("contested") is True or W.as_list(data.get("contradictions")):
            quais = ", ".join(map(str, W.as_list(data.get("contradictions"))))
            add("review", "contested", rp, "contradição em aberto, esperando sua decisão: " + quais if quais else
                "marcada como contestada (contested: true), mas o cabeçalho não diz qual é a contradição; está no texto da página")
        for c in W.as_list(data.get("contradictions")):
            if W.link_key(str(c)) not in by_key:
                add("error", "contradictions", rp, f"a página diz que contradiz '{c}', mas essa página não existe")
        conf = data.get("confidence")
        if conf == "low":
            add("review", "confidence", rp, "confiança baixa (confidence: low): confira antes de usar")
        elif conf is None and len(srcs) == 1:
            add("info", "confidence", rp, "só uma fonte e sem nível de confiança marcado")

        # quem escreveu (escrito_por) e o que veio de fora da fonte (> [!research])
        if data.get("escrito_por") is not None and data["escrito_por"] not in ESCRITO_POR:
            add("error", "escrito-por", rp, f"escrito_por: '{data['escrito_por']}' não vale (use {', '.join(ESCRITO_POR)})")
        for bloco in RESEARCH_RE.findall(W.strip_code(body)):
            if not _DE_ONDE.search(bloco):
                add("info", "research", rp, "bloco [!research] sem dizer de onde veio (link, fonte em raw/ ou página)",
                    "acrescente o link ou a citação; o que é só memória vai para ## A conferir")

        # fila de decisão (páginas de estudo em sources/)
        if rp.startswith("sources/"):
            for campo, validos in (("status", R.STATUS), ("decisao", R.DECISOES), ("sugestao", R.DECISOES),
                                   ("posicao", ("apoia", "contesta", "complica"))):
                v = data.get(campo)
                if v is not None and v not in validos:
                    add("error", "fila", rp, f"{campo}: '{v}' não vale (use {', '.join(validos)})")
            teste = data.get("teste") if isinstance(data.get("teste"), dict) else {}
            if data.get("decisao") == "testar" and not (teste.get("o_que") and teste.get("como_saber")):
                add("warn", "fila", rp, "decisão de testar sem o teste definido (o que testar e como saber se deu certo)",
                    "grave de novo com wiki_decidir.py: testar o_que='...' como_saber='...'")
            if data.get("decisao") == "aplicar" and not data.get("destino"):
                add("warn", "fila", rp, "decisão de aplicar sem destino (qual turma, cliente ou setup)")
            for k in ("decidido_em", "proxima_revisao", "resultado_em", "adiado_em"):
                if data.get(k) and date_of(data[k]) is None:
                    add("error", "fila", rp, f"{k} não é uma data no formato AAAA-MM-DD: {data[k]!r}")

        # síntese por tema (conceitos com 3 fontes ou mais)
        sintese_completa = False
        if rp.startswith("concepts/") and len(srcs) >= R.SINTESE_MIN:
            falta = R.secoes_faltando(body)
            sintese_completa = not falta
            if sintese_completa and str(data.get("sintese", "")).strip() != "completa":
                add("info", "sintese", rp, "síntese completa sem a marca sintese: completa no cabeçalho (é ela que dá a cor no grafo)",
                    "acrescente sintese: completa no cabeçalho da página")
            if len(falta) < len(R.SECOES_SINTESE) - 1 and falta:  # começou a síntese e ficou pela metade
                add("warn", "sintese", rp, "síntese incompleta; faltam as seções: " + ", ".join(falta))
            elif falta:
                add("info", "sintese", rp, f"{len(srcs)} fontes e ainda sem a síntese completa; a revisão da manhã propõe")
            if len(srcs) >= R.DIVISAO_MIN:
                add("review", "sintese", rp, f"{len(srcs)} fontes: vale propor a divisão em subtemas")

        # size (a página de estudo de uma fonte acompanha o tamanho da fonte: não se divide;
        # o conceito com síntese completa divide por número de fontes, não por linhas)
        if n_lines > a.max_lines and not rp.startswith("sources/") and not sintese_completa:
            add("warn", "size", rp, f"{n_lines} linhas (limite {a.max_lines}); divida em páginas menores ligadas entre si, nunca encurte nem resuma para caber")

        # afirmação superada: fica na página, com a data, a substituta e a fonte
        for n, msg in superadas(body):
            add("error", "superada", rp, f"linha {n}: {msg}", "veja a Update Policy no SCHEMA.md")

    # ---------------- links
    for rp, inf in info.items():
        targets = set()
        for l in inf["links"]:
            k = W.link_key(l["target"])
            if not k:
                continue
            if l["embed"] or re.search(r"\.(png|jpe?g|gif|svg|webp|pdf|mp3|mp4)$", l["target"], re.I):
                if k not in asset_keys and l["target"].rsplit("/", 1)[-1].lower() not in asset_keys:
                    add("error", "broken-link", rp, f"imagem ou anexo inexistente: ![[{l['raw']}]] (linha {l['line']})")
                continue
            if k in by_key:
                for tgt in by_key[k]:
                    if tgt != rp:
                        inbound[tgt].add(rp)
                targets.add(k)
            else:
                add("error", "broken-link", rp, f"link quebrado: [[{l['raw']}]] (linha {l['line']})",
                    f"crie a página '{W.slugify(l['target'])}.md' ou corrija o link")
        own = W.link_key(Path(rp).name)
        targets.discard(own)
        if len(targets) < a.min_links:
            add("warn", "outbound", rp, f"aponta para só {len(targets)} outra(s) página(s) (mínimo {a.min_links})")

    for rp in info:
        if not inbound.get(rp):
            add("warn", "orphan", rp, "página solta: nenhuma outra página aponta para ela (o índice não conta)")

    # ---------------- index completeness
    if (root / "index.md").exists():
        idx_text = W.read(root / "index.md")
        idx_links = {W.link_key(l["target"]) for l in W.extract_links(idx_text)}
        for rp in info:
            if W.link_key(Path(rp).name) not in idx_links:
                add("error", "index", rp, "página fora do índice (index.md)")
        for k in sorted(idx_links - set(by_key)):
            add("error", "index", "index.md", f"o índice lista [[{k}]], que não existe")
        m = re.search(r"Total pages:\s*(\d+)", idx_text)
        if m and int(m.group(1)) != len(pages):
            add("warn", "index", "index.md", f"o índice diz 'Total pages: {m.group(1)}', mas há {len(pages)} páginas")

    # ---------------- raw: frontmatter and drift
    newest_mention: dict[str, dt.date] = {}
    raw_bodies = {}
    for p in raws:
        rp = W.rel(root, p)
        if p.suffix.lower() not in (".md", ".markdown", ".txt"):
            continue
        text = W.read(p)
        data, body, err = W.parse_frontmatter(text)
        raw_bodies[rp] = (body.lower(), date_of((data or {}).get("ingested")))
        if data is None:
            add("warn", "raw-frontmatter", rp, "fonte guardada sem cabeçalho (link de origem, data e código de conferência)",
                "rode: raw_hash.py stamp " + rp)
            continue
        for k in ("ingested", "sha256"):
            if not data.get(k):
                add("warn", "raw-frontmatter", rp, f"fonte guardada sem '{k}' no cabeçalho", "rode: raw_hash.py stamp " + rp)
        if data.get("sha256"):
            actual = W.body_sha256(text)
            if actual != str(data["sha256"]).strip():
                add("warn", "drift", rp, "a fonte guardada foi alterada depois de entrar no wiki (o código de conferência não bate)",
                    "fontes em raw/ não devem mudar: veja quem editou; se a fonte mudou de verdade, guarde a nova versão")
        # the ficha (tarefa 06): missing only on sources from before it existed, so just informational
        falta = [k for k in ("tipo", "tamanho", "completa") if data.get(k) in (None, "")]
        if falta:
            add("info", "raw-ficha", rp, f"fonte sem a ficha completa (falta {', '.join(falta)}); normal em fonte antiga",
                "as fontes novas ganham a ficha ao entrar; numa antiga, raw_hash.py stamp " + rp
                + " --tipo ... acrescenta, mas move as linhas do corpo (refaça as citações ^[...:N] a ela)")
        if str(data.get("completa", "")).strip().lower() in ("nao", "não", "false"):
            motivo = str(data.get("motivo_incompleta") or "sem motivo anotado")
            add("review", "raw-incompleta", rp, f"fonte guardada incompleta: {motivo}",
                "busque o texto inteiro (outro leitor, o PDF, colar o texto) e guarde a nova versão; ou aceite como está")

    # confiança da página × confiabilidade das fontes (régua do SCHEMA, "Concept Pages"); aviso leve
    ficha_raw = {}
    for p in raws:
        d, _, _ = W.parse_frontmatter(W.read(p)) if p.suffix.lower() in (".md", ".markdown", ".txt") else (None, "", None)
        if d:
            host = re.sub(r"^www\.", "", re.sub(r"^\w+://([^/]+).*$", r"\1", str(d.get("source_url") or "")))
            ficha_raw[W.rel(root, p)] = (str(d.get("confiabilidade") or ""), str(d.get("autor") or host).lower())
    for rp, inf in info.items():
        conf = inf["data"].get("confidence")
        fichas = [ficha_raw.get(str(s).strip()) for s in W.as_list(inf["data"].get("sources"))]
        if rp.startswith("sources/") or conf not in ("high", "medium") or len(fichas) < 2 or None in fichas:
            continue
        niveis = [n for n, _ in fichas]
        if "" in niveis:
            continue  # fonte antiga sem confiabilidade: a régua não tem com o que comparar
        motivos = []
        if set(niveis) == {"baixa"}:
            motivos.append("só fontes de confiabilidade baixa (post, rede social): a régua pede low")
        if conf == "high" and "alta" not in niveis:
            motivos.append("high sem nenhuma de confiabilidade alta (documentação, artigo, repositório)")
        if conf == "high" and len({o for _, o in fichas}) < 2:
            motivos.append("high com fontes da mesma origem, que contam como uma")
        if motivos:
            add("info", "confianca-fontes", rp, f"confiança {conf}, mas " + "; ".join(motivos),
                "ajuste confidence: pela régua do SCHEMA, ou diga na página por que fica assim")

    # regras do dono (SCHEMA, "Preferências / Não fazer"): páginas que quebram uma regra com termo de busca
    for texto, termos in RG.rules_of(schema_text):
        for rp in RG.breaking_pages(root, termos):
            add("review", "regra", rp, f"quebra a regra do dono: {texto}",
                "mostre ao dono e corrija com o OK dele (wiki_regras.py check lista todas)")

    # stale: page updated far older than the newest raw source mentioning it
    for rp, inf in info.items():
        d = inf["data"]
        upd = date_of(d.get("updated"))
        if not upd:
            continue
        names = {str(d.get("title", "")).lower()} | {str(x).lower() for x in W.as_list(d.get("aliases"))}
        names = {n for n in names if len(n) >= 4}
        newest = None
        for body, ing in raw_bodies.values():
            if ing and any(n in body for n in names):
                newest = ing if newest is None or ing > newest else newest
        if newest and (newest - upd).days > a.stale_days:
            add("review", "stale", rp, f"página atualizada em {upd}, mas há fonte de {newest} que fala do mesmo assunto")

    # orphan raw sources: never cited by any page
    cited = set()
    for inf in info.values():
        for s in W.as_list(inf["data"].get("sources")):
            cited.add(str(s).strip())
    for rp in raw_rel:
        if rp.lower().endswith(".pdf") and rp[:-4] + ".md" in raw_rel:
            continue  # original PDF kept next to its cited .md extraction
        if not rp.startswith("raw/assets/") and rp not in cited:
            add("info", "uncited-source", rp, "nenhuma página usa esta fonte")

    # ---------------- depth: sources read only on the surface, sources listed but never cited
    cov = W.citation_coverage(root)
    shallow = W.shallow_sources(cov)
    hint = ("estude a fonte e acrescente o que importa, com citação; o bloco que não interessa vai, com as linhas, "
            "em fontes_por_cima: no cabeçalho da página que a usa (raw/...:120-180)")
    if len(shallow) > 8:
        add("review", "shallow", f"{len(shallow)} fontes",
            f"{len(shallow)} fontes longas lidas por cima ({W.SHALLOW_MIN_LINES}+ linhas e no máximo "
            f"{W.SHALLOW_MAX_CITES} citação): a lista sai com wiki_cobertura.py --rasas", hint)
    else:
        for s in shallow:
            v = cov["sources"][s]
            add("review", "shallow", s, f"fonte lida por cima: {v['lines']} linhas e {v['cites']} citação(ões) nas páginas", hint)
    antigas = [(prp, entry) for prp, pv in cov["pages"].items()
               for entry, why in pv.get("light_bad", []) if why == "inteira-antiga"]
    forma = ("na forma nova, só os blocos sem conteúdo reutilizável, com as linhas (raw/pasta/fonte.md:INÍCIO-FIM), "
             "e estude o resto; até lá a fonte continua isenta")
    if len(antigas) > 8:
        add("info", "por-cima", f"{len(antigas)} páginas",
            f"{len(antigas)} páginas antigas marcam a fonte inteira em fontes_por_cima (a regra 1.1 pedia isso): "
            "a regra atual marca só blocos, com as linhas", forma)
    else:
        for prp, entry in antigas:
            src = W.parse_citation_entry(entry)
            src = src[0] if src else entry
            add("info", "por-cima", prp, f"página antiga marca a fonte inteira em fontes_por_cima ({entry}); a regra "
                f"atual marca só os blocos, assim: {src}:120-180", forma)
    for prp, pv in cov["pages"].items():
        for entry, why in pv.get("light_bad", []):
            if why == "inteira-antiga":
                continue
            if why == "fora":
                add("error", "por-cima", prp, f"fontes_por_cima: bloco fora do arquivo: {entry}")
            else:
                add("error", "por-cima", prp, f"fontes_por_cima marca a fonte inteira ({entry}); marque só os blocos sem "
                    "conteúdo reutilizável, um a um, com as linhas", "use raw/pasta/fonte.md:INÍCIO-FIM para cada bloco "
                    "(instalação, licença, código) e estude o resto")
    for prp, pv in cov["pages"].items():
        listed = [s for s in pv["listed"] if s.startswith("raw/") and not s.startswith("raw/assets/")]
        if len(listed) < 3:
            continue  # a page with one or two sources may rely on sources: alone
        idle = [s for s in listed if s not in pv["cited"] and s not in pv["light_ok"]]
        if idle:
            add("review", "listed-not-cited", prp,
                f"{len(idle)} fonte(s) na lista sources: sem nenhuma frase que as cite: " + ", ".join(Path(s).name for s in idle[:6])
                + (" …" if len(idle) > 6 else ""),
                "cite a fonte na frase que ela sustenta, ou tire da lista se a página não usa nada dela")

    # ---------------- graph mode
    if relations_schema is not None:
        for rp, inf in info.items():
            d = inf["data"]
            my_tags = {str(t).lower() for t in W.as_list(d.get("tags"))}
            for r in W.as_list(d.get("relations")):
                if not isinstance(r, dict):
                    add("error", "relations", rp, f"relação malformada: {r!r}")
                    continue
                name = r.get("rel")
                to = W.link_key(str(r.get("to", "")).strip("[]"))
                if name not in relations_schema:
                    add("error", "relations", rp, f"relação '{name}' não está na tabela do SCHEMA.md")
                    continue
                frm, tto = relations_schema[name]
                if frm not in my_tags:
                    add("error", "relations", rp, f"{name}: a página não tem a tag de origem '{frm}'")
                if to not in by_key:
                    add("error", "relations", rp, f"{name}: destino inexistente [[{to}]]")
                else:
                    tgt_tags = {str(t).lower() for t in W.as_list(info[by_key[to][0]]["data"].get("tags"))}
                    if tto not in tgt_tags:
                        add("error", "relations", rp, f"{name}: o destino [[{to}]] não tem a tag '{tto}'")
                if not r.get("evidence") or not r.get("source"):
                    add("error", "relations", rp, f"{name} → {to}: falta evidence ou source")
        alias_owner: dict[str, list[str]] = defaultdict(list)
        for rp, inf in info.items():
            for al in W.as_list(inf["data"].get("aliases")):
                alias_owner[str(al).lower()].append(rp)
        for al, owners in alias_owner.items():
            if len(owners) > 1:
                add("review", "merge-candidate", ", ".join(owners), f"o apelido '{al}' aparece em mais de uma página (talvez sejam a mesma coisa; só junte com aprovação)")

    # ---------------- log
    if (root / "log.md").exists():
        n = len(re.findall(r"^## \[\d{4}-\d{2}-\d{2}\]", W.read(root / "log.md"), re.M))
        if n > 500:
            add("warn", "log", "log.md", f"o registro tem {n} entradas (mais de 500): renomeie para log-{today.year}.md e comece outro")
        bad = [l for l in W.read(root / "log.md").splitlines() if l.startswith("## ") and not re.match(r"^## \[\d{4}-\d{2}-\d{2}\] \w+ \| ", l)]
        for l in bad[:5]:
            add("info", "log", "log.md", f"entrada do registro fora do formato '## [AAAA-MM-DD] ação | assunto': {l[:60]}")
        acts = re.findall(r"^## \[\d{4}-\d{2}-\d{2}\] (\w+) \|", W.read(root / "log.md"), re.M)
        for act in sorted({x for x in acts if x not in W.LOG_ACTIONS}):
            add("warn", "log", "log.md", f"ação '{act}' no registro não está na lista ({', '.join(W.LOG_ACTIONS)})",
                "troque pela ação certa da lista, em geral 'update'")

    # raw files Obsidian would parse as notes but that are not clean markdown
    for p in raws:
        if p.suffix.lower() == ".md":
            _, body, _ = W.parse_frontmatter(W.read(p))
            if W.needs_txt(body):
                add("warn", "raw-format", W.rel(root, p),
                    "fonte em wikitexto ou HTML gravada como .md: o Obsidian vai criar links fantasmas com os [[...]] dela",
                    "renomeie para .txt (e ajuste sources:/citações) ou recapture em markdown")

    # ---------------- rule version: which pages were written by an older rule (to redo only those)
    por_regra: dict[str, list[str]] = defaultdict(list)
    for rp, inf in info.items():
        v = inf["data"].get("regra")
        por_regra[str(v).strip() if v not in (None, "") else "sem regra"].append(rp)
    antigas = {v: ps for v, ps in por_regra.items() if v != W.REGRA}
    if antigas:
        n = sum(len(ps) for ps in antigas.values())
        add("info", "versao-regra", f"{n} páginas", f"{n} de {len(info)} páginas não são da regra atual ({W.REGRA}): "
            + ", ".join(f"{v} ({len(ps)})" for v, ps in sorted(antigas.items())) + "; normal em página antiga",
            "a lista por versão sai em --json (por_regra); refaça só as antigas, quando quiser")

    # ---------------- one subject, two owner pages (similar titles or aliases)
    names = {}
    for rp, inf in info.items():
        if rp.startswith(OWNER_DIRS):
            d = inf["data"]
            ks = {subject_key(str(x)) for x in [d.get("title") or "", Path(rp).stem, *W.as_list(d.get("aliases"))]}
            names[rp] = {k for k in ks if k}
    by_subject: dict[str, list[str]] = defaultdict(list)
    for rp in sorted(names):
        for k in names[rp]:
            by_subject[k].append(rp)
    seen = set()
    pares = []
    for k in sorted(by_subject):
        ps = by_subject[k]
        for i, p1 in enumerate(ps):
            for p2 in ps[i + 1:]:
                if (p1, p2) not in seen:
                    seen.add((p1, p2))
                    pares.append((p1, p2, k))
    velhos = [pp for pp in pares if all(str(info[x]["data"].get("regra") or "") != W.REGRA for x in pp[:2])]
    for p1, p2, k in pares:
        if (p1, p2, k) not in velhos:
            add("review", "duas-donas", f"{p1}, {p2}", f"o assunto '{k}' tem duas páginas donas: junte numa só e faça a outra ligar para ela "
                "(só junte com sua aprovação)")
    if velhos:
        add("info", "duas-donas", f"{len(velhos)} pares", f"{len(velhos)} pares de páginas antigas com título ou apelido parecido "
            "(talvez o mesmo assunto): " + "; ".join(f"{Path(a_).stem} × {Path(b_).stem}" for a_, b_, _ in velhos[:6])
            + (" …" if len(velhos) > 6 else ""), "a lista inteira sai em --json; junte só com aprovação")
        findings[-1]["pares"] = [[a_, b_] for a_, b_, _ in velhos]

    # collapse noisy informational findings
    for check in ("confidence", "summary", "uncited-source", "raw-ficha"):
        group = [f for f in findings if f["check"] == check and f["severity"] == "info"]
        if len(group) > 8:
            findings[:] = [f for f in findings if f not in group]
            add("info", check, f"{len(group)} arquivos", group[0]["message"] + f" (e mais {len(group) - 1} iguais; use --json para a lista)")

    heavy = {"broken-link", "citation", "duplicate-name"}
    health = 100
    for f in findings:
        if f["check"] in heavy:
            health -= 4
        elif f["check"] == "contested":
            health -= 2
        elif f["severity"] in ("error", "warn", "review"):
            health -= 1
    health = max(0, health)

    summary = {
        "wiki": str(root),
        "health": health,
        "pages": len(pages),
        "raw_files": len(raws),
        "tags_in_use": dict(sorted(tag_use.items(), key=lambda x: -x[1])),
        "counts": {s: sum(1 for f in findings if f["severity"] == s) for s, _ in SEVERITY},
        "findings": findings,
        "por_regra": {v: sorted(ps) for v, ps in sorted(por_regra.items())},
    }
    if a.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"# Verificação do wiki — {today}\n")
        print(f"Wiki: `{root}` · {len(pages)} páginas · {len(raws)} fontes guardadas · nota de organização {health} de 100 (mede a forma, não se o conteúdo está certo)\n")
        if not findings:
            print("Nada fora do lugar. Isso confere a forma do wiki, não se o conteúdo está certo.")
        for sev, label in SEVERITY:
            group = [f for f in findings if f["severity"] == sev]
            if not group:
                continue
            print(f"## {label} ({len(group)})\n")
            for f in sorted(group, key=lambda x: (x["check"], x["path"])):
                line = f"- [{LABEL.get(f['check'], f['check'])}] `{f['path']}`: {f['message']}"
                if f.get("fix"):
                    line += f" → {f['fix']}"
                print(line)
            print()
        if tag_use:
            print("## Tags em uso\n")
            print(", ".join(f"{t} ({n})" for t, n in summary["tags_in_use"].items()))
    return 1 if summary["counts"]["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
