"""Shared helpers for the llm-wiki scripts. Standard library only.

Frontmatter is parsed with PyYAML when it is installed; otherwise a small
parser handles the subset this wiki uses: scalars, inline lists [a, b],
block lists, and lists of mappings (the `relations:` field).
"""
from __future__ import annotations

import hashlib
import os
import json
import re
import unicodedata
from pathlib import Path

try:  # optional
    import yaml  # type: ignore
except Exception:  # pragma: no cover
    yaml = None

WIKI_DIRS = ("sources", "entities", "concepts", "comparisons", "queries")
SPECIAL = {"SCHEMA.md", "index.md", "log.md"}


# ---------------------------------------------------------------- structure
# What every wiki has, always the same. wiki_init.py creates exactly this and the
# lint checks it, so a wiki never depends on what a model chose to write.
RAW_DIRS = ("raw/articles", "raw/papers", "raw/transcripts", "raw/assets")
STRUCTURE_DIRS = RAW_DIRS + WIKI_DIRS
STRUCTURE_FILES = ("SCHEMA.md", "index.md", "log.md", "CLAUDE.md", ".gitignore")
# Obsidian settings that every new wiki gets (attachments in raw/assets, a graph of the pages
# with one colour per folder). Kept apart from STRUCTURE_FILES: a wiki used without Obsidian is fine.
OBSIDIAN_FILES = ("app.json", "graph.json")
# Things a folder may already hold and still count as empty (Obsidian opened it first).
IGNORABLE = (".DS_Store", ".obsidian")
LOG_ACTIONS = ("create", "ingest", "update", "query", "lint", "merge", "archive", "delete", "decide", "synthesize")

PENDING_DOMAIN = "(ainda não definido: o /wiki pergunta o assunto e as tags no primeiro uso)"
PENDING_TAGS = "- (tags ainda não definidas)"
META_GROUP = ("Meta", ("comparison", "timeline", "controversy", "prediction"))
TAGS_MIN, TAGS_MAX = 10, 20
SINTESE_QUERY = "[sintese:completa]"  # graph colour of concept pages with the full synthesis
REGRA = "1.4"  # version of the page-writing rule; each page records it as `regra:` (changes only when the rule does)
TAGS_WARN = 30  # the lint asks the owner to merge tags past this
TAG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def parse_tags_arg(text: str) -> list[tuple[str, list[str]]]:
    """'IA: ia, agentes; Marketing: seo, copy' -> [('IA', ['ia', 'agentes']), ...].
    Raises ValueError with a message in plain Portuguese when the list breaks a rule."""
    groups: list[tuple[str, list[str]]] = []
    seen: set[str] = set()
    for chunk in [c.strip() for c in re.split(r"[;\n]", text or "") if c.strip()]:
        if ":" not in chunk:
            raise ValueError(f"grupo sem nome: '{chunk}' (use 'Grupo: tag1, tag2')")
        name, rest = (s.strip() for s in chunk.split(":", 1))
        if not name:
            raise ValueError(f"grupo sem nome: '{chunk}'")
        if name.lower() == META_GROUP[0].lower():
            raise ValueError("o grupo Meta é fixo e o script já coloca; não o inclua")
        tags = [t.strip() for t in rest.split(",") if t.strip()]
        if not tags:
            raise ValueError(f"o grupo '{name}' está sem tags")
        for t in tags:
            if not TAG_RE.fullmatch(t):
                raise ValueError(f"tag '{t}' fora do formato: minúsculas, sem acento, palavras separadas por hífen")
            if t in seen or t in META_GROUP[1]:
                raise ValueError(f"tag '{t}' repetida")
            seen.add(t)
        groups.append((name, tags))
    n = len(seen)
    if not TAGS_MIN <= n <= TAGS_MAX:
        raise ValueError(f"são {n} tags; o wiki pede de {TAGS_MIN} a {TAGS_MAX} (fora o grupo Meta)")
    return groups


def render_taxonomy(groups: list[tuple[str, list[str]]]) -> str:
    lines = [f"- {g}: {', '.join(ts)}" for g, ts in groups]
    lines.append(f"- {META_GROUP[0]}: {', '.join(META_GROUP[1])}")
    return "\n".join(lines)


_NOT_CLEAN_MD = re.compile(r"\{\{[^}]+\}\}|\[\[(?:Ficheiro|File|Arquivo|Imagem|Image|Categoria|Category):"
                           r"|<(?:div|span|table|script)\b", re.I)


def needs_txt(text: str) -> bool:
    """A source that is wikitext or HTML must be saved as .txt: as .md, Obsidian would read its
    [[...]] as links. One rule for fetch_source.py (when saving) and wiki_lint.py (when checking)."""
    return bool(_NOT_CLEAN_MD.search(text or ""))


def is_configured(schema_text: str) -> bool:
    return PENDING_DOMAIN not in schema_text and PENDING_TAGS not in schema_text


# ---------------------------------------------------------------- location
DEFAULT_WIKI = Path.home() / "workspace" / "wiki"


def is_wiki(folder: Path) -> bool:
    """A wiki folder has the trio SCHEMA.md + index.md + log.md (a lone SCHEMA.md, like
    brain/clientes/SCHEMA.md, is not a wiki)."""
    return all((folder / f).is_file() for f in ("SCHEMA.md", "index.md", "log.md"))


def wiki_from_cwd(cwd: Path | None = None) -> Path | None:
    """The wiki the session is in: the current folder or the nearest parent that is a wiki."""
    here = (cwd or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if is_wiki(folder):
            return folder
        if folder == Path.home():
            break
    return None


def wiki_root(arg: str | None = None) -> Path:
    """Where the wiki is, most specific first:
    1. --wiki PATH (a path the user said in the conversation);
    2. $WIKI_PATH;
    3. the current folder (or a parent) when it already is a wiki;
    4. ~/workspace/wiki."""
    if arg:
        return Path(os.path.expanduser(arg)).resolve()
    if os.environ.get("WIKI_PATH"):
        return Path(os.path.expanduser(os.environ["WIKI_PATH"])).resolve()
    return wiki_from_cwd() or DEFAULT_WIKI.resolve()


def wiki_state(root: Path) -> str:
    """criar (no folder, or empty) | configurar (wiki without subject/tags) | pronto | ocupada (other things)."""
    if is_wiki(root):
        return "pronto" if is_configured((root / "SCHEMA.md").read_text(encoding="utf-8")) else "configurar"
    if not root.exists() or not any(p.name not in IGNORABLE for p in root.iterdir()):
        return "criar"
    return "ocupada"


# ---------------------------------------------------------------- frontmatter
FM_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)


def split_frontmatter(text: str) -> tuple[str | None, str]:
    """Return (frontmatter_text or None, body). Body is everything after the
    closing --- line, byte for byte."""
    m = FM_RE.match(text)
    if not m:
        return None, text
    return m.group(1), text[m.end():]


def _scalar(v: str):
    v = v.strip()
    if v == "" or v in ("~", "null"):
        return None
    if v[0] == '"' and v[-1] == '"' and len(v) >= 2:
        try:
            return json.loads(v)
        except ValueError:
            return v[1:-1]
    if v[0] == "'" and v[-1] == "'" and len(v) >= 2:
        return v[1:-1].replace("''", "'")
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        if not inner:
            return []
        return [_scalar(x) for x in _split_inline(inner)]
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    return v


def _split_inline(s: str) -> list[str]:
    out, buf, depth, q = [], "", 0, None
    for ch in s:
        if q:
            buf += ch
            if ch == q:
                q = None
            continue
        if ch in "\"'":
            q = ch
            buf += ch
        elif ch in "[{":
            depth += 1
            buf += ch
        elif ch in "]}":
            depth -= 1
            buf += ch
        elif ch == "," and depth == 0:
            out.append(buf)
            buf = ""
        else:
            buf += ch
    if buf.strip():
        out.append(buf)
    return out


def _strip_comment(line: str) -> str:
    # remove ' # comment' outside quotes
    q = None
    for i, ch in enumerate(line):
        if q:
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i].rstrip()
    return line.rstrip()


def _mini_yaml(src: str) -> dict:
    lines = [_strip_comment(l) for l in src.splitlines()]
    lines = [l for l in lines if l.strip()]
    data: dict = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^([A-Za-z0-9_\-]+):\s*(.*)$", line)
        if not m or line.startswith(" "):
            i += 1
            continue
        key, rest = m.group(1), m.group(2)
        if rest.strip():
            data[key] = _scalar(rest)
            i += 1
            continue
        # block value
        i += 1
        items: list = []
        while i < len(lines) and lines[i].startswith((" ", "-")):
            l = lines[i]
            im = re.match(r"^(\s*)-\s*(.*)$", l)
            if im:
                indent = len(im.group(1))
                first = im.group(2)
                kv = re.match(r"^([A-Za-z0-9_\-]+):\s*(.*)$", first)
                if kv:  # list of mappings
                    obj = {kv.group(1): _scalar(kv.group(2))}
                    i += 1
                    while i < len(lines):
                        sub = re.match(r"^(\s+)([A-Za-z0-9_\-]+):\s*(.*)$", lines[i])
                        if sub and len(sub.group(1)) > indent:
                            obj[sub.group(2)] = _scalar(sub.group(3))
                            i += 1
                        else:
                            break
                    items.append(obj)
                else:
                    items.append(_scalar(first))
                    i += 1
            else:
                sub = re.match(r"^\s+([A-Za-z0-9_\-]+):\s*(.*)$", l)
                if sub:  # nested mapping
                    if not isinstance(items, dict):
                        items = {}
                    items[sub.group(1)] = _scalar(sub.group(2))
                i += 1
        data[key] = items
    return data


def parse_frontmatter(text: str) -> tuple[dict | None, str, str | None]:
    """Return (data or None, body, error or None)."""
    fm, body = split_frontmatter(text)
    if fm is None:
        return None, body, None
    try:
        if yaml is not None:
            data = yaml.safe_load(fm) or {}
            if not isinstance(data, dict):
                return None, body, "frontmatter is not a mapping"
        else:
            data = _mini_yaml(fm)
        # normalise dates to ISO strings
        for k, v in list(data.items()):
            if hasattr(v, "isoformat"):
                data[k] = v.isoformat()
        return data, body, None
    except Exception as e:  # pragma: no cover
        return None, body, f"invalid YAML: {e}"


_PLAIN_RE = re.compile(r"[\w][\w\-]*", re.U)
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def yaml_value(v) -> str:
    """One scalar as YAML text: dates, numbers and single words stay bare; any other text
    goes in double quotes (JSON escaping is valid YAML)."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    s = str(v)
    if _DATE_RE.fullmatch(s) or (_PLAIN_RE.fullmatch(s) and s.lower() not in ("true", "false", "null", "yes", "no", "on", "off")
                                 and not re.fullmatch(r"-?\d+(\.\d+)?", s)):
        return s
    return json.dumps(s, ensure_ascii=False)


def _yaml_block(key: str, v) -> list[str]:
    if isinstance(v, dict):
        out = [f"{key}:"]
        for k, x in v.items():
            if x is not None:
                out.append(f"  {k}: {json.dumps(str(x), ensure_ascii=False)}")
        return out
    if isinstance(v, list):
        return [f"{key}: [{', '.join(yaml_value(x) for x in v)}]"]
    return [f"{key}: {yaml_value(v)}"]


def set_frontmatter(text: str, changes: dict) -> str:
    """Set or replace top-level keys of the frontmatter; a value of None removes the key.
    Every other line and the body stay byte for byte. New keys go at the end of the block."""
    m = FM_RE.match(text)
    if not m:
        raise ValueError("a página não tem cabeçalho (frontmatter)")
    nl = "\r\n" if "\r\n" in m.group(0) else "\n"
    lines = m.group(1).split(nl) if m.group(1) else []
    pending = dict(changes)
    out: list[str] = []
    i = 0
    while i < len(lines):
        km = re.match(r"^([A-Za-z0-9_\-]+):", lines[i])
        j = i + 1
        while j < len(lines) and lines[j][:1] in (" ", "\t", "-") and lines[j].strip():
            j += 1  # continuation of a block value
        if km and km.group(1) in pending:
            v = pending.pop(km.group(1))
            if v is not None:
                out.extend(_yaml_block(km.group(1), v))
        else:
            out.extend(lines[i:j])
        i = j
    for k, v in pending.items():
        if v is not None:
            out.extend(_yaml_block(k, v))
    return "---" + nl + nl.join(out) + nl + "---" + nl + text[m.end():]


def update_frontmatter(path: Path, changes: dict) -> None:
    path.write_text(set_frontmatter(read(path), changes), encoding="utf-8")


def as_list(v) -> list:
    if v is None:
        return []
    if isinstance(v, list):
        return v
    return [v]


# ---------------------------------------------------------------- hashing
def body_sha256(text: str) -> str:
    _, body = split_frontmatter(text)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- slugs & links
def slugify(title: str) -> str:
    """'Gestão de Tráfego Pago' -> 'gestao-de-trafego-pago'."""
    s = unicodedata.normalize("NFKD", title)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


FENCE_RE = re.compile(r"^(\s{0,3})(`{3,}|~{3,})(.*)$")
INLINE_CODE_RE = re.compile(r"(`+)(?:(?!\1).)+?\1")
WIKILINK_RE = re.compile(r"(!?)\[\[([^\[\]\n]+?)\]\]")


def strip_code(body: str) -> str:
    """Blank out fenced code blocks and inline code spans so that example
    [[links]] inside code are not treated as links (a false positive the
    Lipowczan course documents)."""
    out, fence = [], None
    for line in body.splitlines():
        m = FENCE_RE.match(line)
        if fence is None and m:
            fence = (m.group(2)[0], len(m.group(2)))
            out.append("")
            continue
        if fence is not None:
            if m and m.group(2)[0] == fence[0] and len(m.group(2)) >= fence[1] and not m.group(3).strip():
                fence = None
            out.append("")
            continue
        out.append(INLINE_CODE_RE.sub(lambda mm: " " * len(mm.group(0)), line))
    return "\n".join(out)


def extract_links(body: str) -> list[dict]:
    """Every [[target|alias]] / [[target#heading]] / ![[embed]] outside code."""
    links = []
    for ln, line in enumerate(strip_code(body).splitlines(), 1):
        for m in WIKILINK_RE.finditer(line):
            raw = m.group(2)
            target = raw.split("|", 1)[0]
            target = target.split("#", 1)[0].split("^", 1)[0].strip()
            links.append({"embed": m.group(1) == "!", "raw": raw, "target": target, "line": ln})
    return links


def link_key(target: str) -> str:
    """Obsidian resolves [[x]] by file name, case-insensitively, with or
    without .md and with or without a folder path."""
    t = target.strip().replace("\\", "/")
    t = t.rsplit("/", 1)[-1]
    if t.lower().endswith(".md"):
        t = t[:-3]
    return t.lower()


CITE_RE = re.compile(r"\^\[([^\]]+)\]")
FOOTDEF_RE = re.compile(r"^\[\^([^\]\s]+)\]:[ \t]*(raw/\S.*?)[ \t]*$", re.M)


def expand_footnotes(body: str) -> str:
    """Citations can also be footnotes, easier to read: 'claim. [^1]' with '[^1]: raw/x.md:10-20' at the
    end of the page. Turn each one into the inline form ^[raw/x.md:10-20] and blank the definition lines
    (keeping the line count), so every check reads both forms the same way."""
    defs = {m.group(1): m.group(2) for m in FOOTDEF_RE.finditer(body)}
    if not defs:
        return body
    body = FOOTDEF_RE.sub("", body)
    return re.sub(r"\[\^([^\]\s]+)\](?!:)", lambda m: f"^[{defs[m.group(1)]}]" if m.group(1) in defs else m.group(0), body)


def extract_citations(body: str) -> list[dict]:
    """Every ^[...] marker (or [^n] footnote pointing to raw/) outside code, with the claim it closes:
    the text between the previous marker (or blank line) and this marker."""
    clean = strip_code(expand_footnotes(body))
    out = []
    prev_end = None
    for m in CITE_RE.finditer(clean):
        line = clean[:m.start()].count("\n") + 1
        gap = clean[prev_end:m.start()] if prev_end is not None else None
        if out and gap is not None and not gap.strip() and not re.search(r"\n\s*\n", gap):
            claim = out[-1]["claim"]  # chained markers ^[a] ^[b] close the same sentence
        else:
            seg = re.split(r"\^\[[^\]]+\]|\n\s*\n", clean[:m.start()])[-1]
            claim = re.sub(r"\s+", " ", seg).strip()
            claim = re.sub(r"^[-*>#|\s]+", "", claim)
        out.append({"marker": m.group(1), "claim": claim, "line": line})
        prev_end = m.end()
    return out


def parse_citation_entry(entry: str):
    """'raw/x.md:10-20' -> ('raw/x.md', 10, 20); 'raw/x.md' -> ('raw/x.md', None, None)."""
    m = re.match(r"^(.+?\.(?:md|markdown|txt|pdf))(?::(\d+)(?:-(\d+))?)?$", entry.strip())
    if not m:
        return None
    a = int(m.group(2)) if m.group(2) else None
    b = int(m.group(3)) if m.group(3) else a
    return m.group(1), a, b


# ---------------------------------------------------------------- inventory
def wiki_pages(root: Path) -> list[Path]:
    pages = []
    for d in WIKI_DIRS:
        base = root / d
        if base.is_dir():
            pages += sorted(p for p in base.rglob("*.md") if not any(part.startswith(".") for part in p.parts))
    return pages


def raw_files(root: Path) -> list[Path]:
    base = root / "raw"
    if not base.is_dir():
        return []
    # names starting with "_" are control files kept by the scripts (raw/_fila.md), not sources
    return sorted(p for p in base.rglob("*") if p.is_file() and not p.name.startswith((".", "_")))


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")


def rel(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix()


# ---------------------------------------------------------------- schema
def parse_taxonomy(schema_text: str) -> set[str] | None:
    """Tags declared under '## Tag Taxonomy'. Accepts lines like
    '- Models: model, architecture' or '- model' or '`model`'.
    Returns None when the section is missing."""
    m = re.search(r"^##\s+(?:Tag Taxonomy|Taxonomia(?: de| das)? [Tt]ags)\s*$(.*?)(?=^##\s|\Z)",
                  schema_text, re.S | re.M | re.I)
    if not m:
        return None
    tags: set[str] = set()
    for line in m.group(1).splitlines():
        s = line.strip()
        if not s.startswith(("-", "*")) or s.startswith("**"):
            if not s.startswith(("- ", "* ")):
                continue
        s = s[1:].strip().replace("**", "")
        if s.lower().startswith("rule:") or s.startswith("<!--"):
            continue
        if ":" in s:
            s = s.split(":", 1)[1]
        for t in s.split(","):
            t = t.strip().strip("`").strip()
            t = re.sub(r"\s*\(.*\)$", "", t)
            if t and re.fullmatch(r"[\w\-/]+", t):
                tags.add(t.lower())
    return tags


def parse_relations_table(schema_text: str) -> dict[str, tuple[str, str]] | None:
    """Graph mode: '## Relations' table rows | REL | from | to | notes |."""
    m = re.search(r"^##\s+(?:Relations|Relações|Relacoes)\s*$(.*?)(?=^##\s|\Z)", schema_text, re.S | re.M | re.I)
    if not m:
        return None
    rels = {}
    for line in m.group(1).splitlines():
        cells = [c.strip().strip("`*").strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and re.fullmatch(r"[A-Z][A-Z0-9_]*", cells[0] or ""):
            rels[cells[0]] = (cells[1].lower(), cells[2].lower())
    return rels




# ---------------------------------------------------------------- depth
SHALLOW_MIN_LINES = 150   # a source this long...
SHALLOW_MAX_CITES = 1     # ...with this many citations or fewer was read only on the surface


def body_lines(text: str) -> set:
    """Line numbers (as raw_hash.py numbered counts them) of the non-blank lines after the frontmatter."""
    lines = text.split("\n")
    start = 0
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        start = end + 1 if end is not None else 0
    return {i + 1 for i in range(start, len(lines)) if lines[i].strip()}


def light_blocks(data: dict, sources: dict) -> tuple[dict, list]:
    """`fontes_por_cima:` lists blocks of a source with nothing reusable, one by one, with the lines
    (raw/x.md:120-180). Returns ({path: set(lines)} of the valid blocks, [(entry, why)] refused):
    an entry without lines, outside the file, or whose blocks cover the whole source is refused ("inteira").
    Rule 1.1 told the agent to mark the whole source: on a page not of the current rule (`regra:` other than
    REGRA, or none) that comes as "inteira-antiga", a light notice, and the old exemption stays."""
    old = str(data.get("regra") or "").strip() != REGRA
    whole = "inteira-antiga" if old else "inteira"
    ok: dict = {}
    bad: list = []
    for x in as_list(data.get("fontes_por_cima")):
        e = str(x).strip()
        pc = parse_citation_entry(e)
        if not pc or pc[1] is None:
            bad.append((e, whole))
            continue
        path, a, b = pc
        n = sources.get(path, {}).get("lines")
        if n is not None and (a < 1 or b < a or b > n):
            bad.append((e, "fora"))
            continue
        ok.setdefault(path, set()).update(range(a, b + 1))
    for path in list(ok):
        body = sources.get(path, {}).get("body")
        if body and body <= ok[path]:
            bad.append((path, whole))
            del ok[path]
    return ok, bad


def citation_coverage(root: Path) -> dict:
    """How the pages use each raw source:
    {"sources": {raw_rel: {"cites": n, "lines_cited": set, "lines": total, "light": set}},
     "pages": {page_rel: {"listed": [...], "cited": set(...), "light_ok": set(...), "light_bad": [...]}}}"""
    root = Path(root)
    sources: dict = {}
    for f in raw_files(root):
        if f.suffix.lower() in (".md", ".txt"):
            t = read(f)
            sources[rel(root, f)] = {"cites": 0, "lines_cited": set(), "lines": t.count("\n") + 1,
                                     "body": body_lines(t), "light": set()}
    pages: dict = {}
    for p in wiki_pages(root):
        data, body, _ = parse_frontmatter(read(p))
        data = data or {}
        cited: set = set()
        for c in extract_citations(body):
            for e in re.split(r",\s*(?=[^\d\s])", c["marker"]):
                pc = parse_citation_entry(e)
                if not pc:
                    continue
                path, a, b = pc
                cited.add(path)
                if path in sources:
                    sources[path]["cites"] += 1
                    if a is not None:
                        sources[path]["lines_cited"].update(range(a, (b or a) + 1))
        blocks, bad = light_blocks(data, sources)
        for path, ls in blocks.items():
            if path in sources:
                sources[path]["light"] |= ls
        for entry, why in bad:  # the old whole-source mark (rule 1.1) keeps its exemption on old pages
            pc = parse_citation_entry(entry) if why == "inteira-antiga" else None
            if pc and pc[0] in sources:
                sources[pc[0]]["light_whole"] = True
        pages[rel(root, p)] = {"listed": [str(x).strip() for x in as_list(data.get("sources"))],
                               "cited": cited, "light_ok": set(blocks), "light_bad": bad}
    return {"sources": sources, "pages": pages}


def shallow_sources(cov: dict) -> list[str]:
    """Long sources with almost no citation. Blocks a page declared light on purpose (fontes_por_cima,
    one by one) do not count toward the length; the rest still has to be studied. A source an old page
    (not of the current rule) marked whole, as rule 1.1 asked, stays exempt."""
    return sorted(s for s, v in cov["sources"].items() if not v.get("light_whole")
                  and v["lines"] - len(v.get("light", set())) >= SHALLOW_MIN_LINES and v["cites"] <= SHALLOW_MAX_CITES)


# ---------------------------------------------------------------- blocks (from bench/scripts/medir.py)
BLOCO = 40          # a source is read in blocks of this many lines...
FAIXA_CURTA = 15    # ...and a block counts as cited only by a citation of up to this many lines
LEFT_OUT_RE = re.compile(r"^##\s+O que ficou de fora\s*$(.*?)(?=^##\s|\Z)", re.S | re.M | re.I)
_LEFT_OUT_ITEM = re.compile(r"^\s*[-*]\s*(?:linhas?\s+)?((?:raw/\S+?\.(?:md|txt):)?\d+(?:\s*[-–]\s*\d+)?"
                            r"(?:\s*,\s*(?:raw/\S+?\.(?:md|txt):)?\d+(?:\s*[-–]\s*\d+)?)*)", re.M | re.I)


def _left_out(body: str, listed: list[str]) -> list[tuple[str, int, int]]:
    """Ranges listed in '## O que ficou de fora' ('- 81-120: licença', '- raw/x.md:5-9: ...').
    A bare range belongs to the page's only source."""
    out = []
    m = LEFT_OUT_RE.search(expand_footnotes(body))
    if not m:
        return out
    sec = m.group(1)
    only = listed[0] if len(listed) == 1 else None
    for item in _LEFT_OUT_ITEM.finditer(sec):
        for part in item.group(1).split(","):
            pm = re.match(r"\s*(?:(raw/\S+?\.(?:md|txt)):)?(\d+)(?:\s*[-–]\s*(\d+))?", part)
            src = pm.group(1) or only
            if src:
                out.append((src, int(pm.group(2)), int(pm.group(3) or pm.group(2))))
    for c in CITE_RE.finditer(sec):  # a citation inside the section also marks the lines as left out
        for e in re.split(r",\s*(?=[^\d\s])", c.group(1)):
            pc = parse_citation_entry(e)
            if pc and pc[1] is not None:
                out.append(pc)
    return out


# A captured repository (fetch_source 1.3) has up to 600 thousand characters, hundreds of blocks: only the files
# that explain the project need a destination, up to TETO_REPO blocks; the rest (code, the file list, the tree) is
# reported as informed, not failed. 75 blocks = 3000 lines: a README at the per-file limit of the capture
# (60 thousand characters, ~1500 lines) plus as much again of docs and SKILL/AGENTS/CLAUDE.md, about the longest
# source a single ingestion studies whole.
TETO_REPO = 75
_REPO_FILE_RE = re.compile(r"^##\s+Arquivo:\s*(.+?)\s*$")
_REPO_LOW = ("changelog", "changes", "history", "news", "license", "licence", "copying", "notice", "authors")


def _explains_project(path: str) -> bool:
    """README, docs and SKILL/AGENTS/CLAUDE.md: the files of a repository that explain it."""
    parts = [x.lower() for x in path.strip().split("/") if x]
    if not parts:
        return False
    name = parts[-1]
    if name.startswith(_REPO_LOW):
        return False
    if name.startswith("readme") or name in ("skill.md", "agents.md", "claude.md"):
        return True
    return parts[0] in ("docs", "doc", "documentation") and name.endswith((".md", ".mdx", ".txt", ".rst"))


def is_repository(text: str) -> bool:
    """A source captured from a repository: `tipo: repositorio` in the ficha or the heading '# Repositório ...'."""
    data, body, _ = parse_frontmatter(text)
    if str((data or {}).get("tipo", "")).strip().lower() in ("repositorio", "repositório"):
        return True
    first = next((l for l in body.splitlines() if l.strip()), "")
    return bool(re.match(r"^#\s+Reposit[óo]rio\b", first))


def _explaining_lines(lines: list) -> set:
    """Line numbers (1-based) inside the '## Arquivo: ...' sections of the files that explain the project."""
    out, inside = set(), False
    for n, l in enumerate(lines, 1):
        m = _REPO_FILE_RE.match(l)
        if m:
            inside = _explains_project(m.group(1))
        if inside:
            out.add(n)
    return out


def block_coverage(root: Path) -> dict:
    """Per raw source, its blocks of BLOCO lines: each needs a citation of up to FAIXA_CURTA lines or to be
    listed in '## O que ficou de fora' (or in `fontes_por_cima:` with the lines). Header and blank lines need nothing.
    In a repository only the blocks of the files that explain it count, up to TETO_REPO; the others are "informados".
    {raw_rel: {"blocos": [(a, b)], "cobertos": [(a, b)], "sem_destino": [(a, b)], "citacoes": n, "informados": n}}"""
    from collections import defaultdict
    root = Path(root)
    ranges: dict = defaultdict(list)
    left: dict = defaultdict(list)
    for p in wiki_pages(root):
        data, body, _ = parse_frontmatter(read(p))
        listed = [str(x).strip() for x in as_list((data or {}).get("sources"))]
        m = LEFT_OUT_RE.search(expand_footnotes(body))
        cited_part = expand_footnotes(body)
        if m:
            cited_part = cited_part[:m.start()] + cited_part[m.end():]
        for c in extract_citations(cited_part):
            for e in re.split(r",\s*(?=[^\d\s])", c["marker"]):
                pc = parse_citation_entry(e)
                if pc and pc[1] is not None:
                    ranges[pc[0]].append((pc[1], pc[2]))
        for src, a, b in _left_out(body, listed):
            left[src].append((a, b))
        for x in as_list((data or {}).get("fontes_por_cima")):  # blocks marked light one by one, with the lines
            pc = parse_citation_entry(str(x))
            if pc and pc[1] is not None:
                left[pc[0]].append((pc[1], pc[2]))
    out = {}
    for f in raw_files(root):
        if f.suffix.lower() not in (".md", ".txt"):
            continue
        rf = rel(root, f)
        text = read(f)
        lines = text.splitlines()
        fm = FM_RE.match(text)
        head = fm.group(0).count("\n") if fm else 0
        explains = _explaining_lines(lines) if is_repository(text) else None
        blocks, covered, missing, informed = [], [], [], 0
        for i in range(0, len(lines), BLOCO):
            a, b = i + 1, min(i + BLOCO, len(lines))
            content = [n for n in range(a, b + 1) if n > head and lines[n - 1].strip()]
            unused = [n for n in content if any(x <= n <= y for x, y in left[rf])]
            if not content or len(unused) >= len(content) / 2:
                continue
            if explains is not None and (len(blocks) >= TETO_REPO or not any(n in explains for n in content)):
                informed += 1
                continue
            blocks.append((a, b))
            if any(x <= b and y >= a and y - x + 1 <= FAIXA_CURTA for x, y in ranges[rf]):
                covered.append((a, b))
            else:
                missing.append((a, b))
        out[rf] = {"blocos": blocks, "cobertos": covered, "sem_destino": missing, "citacoes": len(ranges[rf]),
                   "informados": informed}
    return out

if __name__ == "__main__":
    # `python3 wikilib.py [CAMINHO]` prints the resolved wiki folder;
    # `python3 wikilib.py --status [CAMINHO]` prints "<estado> <pasta>".
    import sys as _sys
    _args = [x for x in _sys.argv[1:] if x != "--status"]
    _root = wiki_root(_args[0] if _args else None)
    print(f"{wiki_state(_root)} {_root}" if "--status" in _sys.argv else _root)
