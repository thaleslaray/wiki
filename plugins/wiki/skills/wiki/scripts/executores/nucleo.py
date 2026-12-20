"""O núcleo comum dos executores: manifesto, descoberta, configuração do dono e a escrita na página.

Conector lê uma fonte na entrada. Executor age depois que o dono decide (testar, aprofundar, ensinar,
aplicar) e devolve o resultado para o wiki: uma seção na página da fonte e o resultado em `raw/`.

Todo executor mora numa pasta com:
  manifesto.json  a decisão que ele atende, o campo e a seção que escreve, o custo, o que faz fora do wiki
  executar.py     main(argv): lancar, acompanhar, estado e, se precisar, fechar
  testes/         respostas de fora gravadas e casos.json
  LEIAME.md       custo, o que faz fora, riscos, o que foi provado

A pasta fica em `executores/<nome>/` (executor do plugin) ou fora do plugin, quando usa contas pessoais do
dono; nesse caso o dono diz onde ela está em `~/.config/wiki/executores.json` (`"pasta"`).

O padrão inteiro está em `CLAUDE.md`, nesta pasta; `_modelo/` é o ponto de partida de um executor novo.
Pasta que começa com `_` não é executor. Só a biblioteca padrão do Python.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SCRIPTS = AQUI.parent
sys.path.insert(0, str(SCRIPTS))
import wikilib as W  # noqa: E402
import wiki_segredos as SEG  # noqa: E402
from wiki_revisao import log  # noqa: E402

DECISOES = ("testar", "aprofundar", "ensinar", "aplicar")  # as decisões do dono que pedem ação
ESTADOS = ("rodando", "pronta", "falhou")  # o que o executor grava em <campo>.estado
OBRIGATORIOS = ("lancar", "acompanhar", "estado")
COMANDOS = OBRIGATORIOS + ("fechar",)
SCRIPT = "executar.py"
DO_DONO = ("decisao", "resultado", "status", "decidido_em", "teste", "sugestao", "sugestao_motivo")
ANTES_DE = ("## Limites e ressalvas", "## O que ficou de fora")  # a seção do executor entra antes destas


class Erro(Exception):
    """O executor não fez, com o motivo em uma frase para o dono."""


# ---------------------------------------------------------------- configuração do dono
def arquivo_de_config() -> Path:
    return Path(os.environ.get("WIKI_EXECUTORES_CONFIG", Path.home() / ".config" / "wiki" / "executores.json"))


def config(nome: str | None = None) -> dict:
    """A configuração do dono (~/.config/wiki/executores.json); {} quando não existe."""
    try:
        dados = json.loads(arquivo_de_config().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        dados = {}
    if not isinstance(dados, dict):
        dados = {}
    if nome is None:
        return dados
    no = dados.get(nome)
    return no if isinstance(no, dict) else {}


def ligado(nome: str) -> bool:
    """Todo executor nasce desligado: só roda depois de o dono pôr `"ligado": true` na configuração."""
    return config(nome).get("ligado") is True


# ---------------------------------------------------------------- descoberta
def pasta(nome: str) -> Path | None:
    """A pasta do executor: a do plugin, ou a que o dono apontou na configuração."""
    interna = AQUI / nome
    if (interna / "manifesto.json").is_file():
        return interna
    fora = config(nome).get("pasta")
    return Path(os.path.expanduser(fora)) if isinstance(fora, str) and fora else None


def executores() -> list[str]:
    """Os executores conhecidos (do plugin e os apontados pelo dono), em ordem alfabética."""
    internos = {p.parent.name for p in AQUI.glob("*/manifesto.json") if not p.parent.name.startswith("_")}
    de_fora = {n for n, v in config().items() if isinstance(v, dict) and v.get("pasta")}
    return sorted(internos | de_fora)


def carregar_manifesto(nome: str) -> dict:
    p = pasta(nome)
    if p is None:
        raise Erro(f"não conheço o executor {nome}")
    return json.loads((p / "manifesto.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- o padrão do manifesto
CAMPOS = {"nome": str, "descricao": str, "decisao": str, "campo": str, "secao": str, "custo": str,
          "age_fora": list, "comandos": dict, "preparo": str, "testes": str}
OPCIONAIS = {"quebrado": (str, type(None)), "quando_nao": str, "exige_chaves": list, "exige_programas": list,
             "opcoes": dict}
PODE_SER_VAZIO = ("age_fora",)  # executor que só escreve no wiki diz isso com uma lista vazia


def validar_manifesto(nome: str) -> list[str]:
    """O que no manifesto foge do padrão (ver CLAUDE.md); [] quando está certo."""
    try:
        m = carregar_manifesto(nome)
    except (OSError, ValueError, Erro) as e:
        return [f"manifesto.json: não abre ({type(e).__name__}: {e})"]
    if not isinstance(m, dict):
        return ["manifesto.json: precisa ser um objeto"]
    erros = []
    for k, tipo in CAMPOS.items():
        if k not in m:
            erros.append(f"falta o campo {k}")
        elif not isinstance(m[k], tipo) or (not m[k] and k not in PODE_SER_VAZIO):
            erros.append(f"{k}: vazio ou de tipo errado")
    for k, tipo in OPCIONAIS.items():
        if k in m and not isinstance(m[k], tipo):
            erros.append(f"{k}: tipo errado")
    erros += [f"campo desconhecido {k}" for k in m if k not in CAMPOS and k not in OPCIONAIS]
    if isinstance(m.get("nome"), str) and m["nome"] != nome:
        erros.append(f"nome: é '{m['nome']}', mas o executor é '{nome}'")
    if isinstance(m.get("decisao"), str) and m["decisao"] not in DECISOES:
        erros.append(f"decisao: '{m['decisao']}' não é uma de {', '.join(DECISOES)}")
    if isinstance(m.get("campo"), str) and (not re.fullmatch(r"[a-z][a-z0-9_]*", m["campo"]) or m["campo"] in DO_DONO):
        erros.append("campo: precisa ser um nome simples em minúsculas e não pode ser um campo do dono")
    if isinstance(m.get("secao"), str) and not re.fullmatch(r"## \S.*", m["secao"]):
        erros.append("secao: precisa ser um título de seção, começando por '## '")
    comandos = m.get("comandos") if isinstance(m.get("comandos"), dict) else {}
    erros += [f"comandos: falta {c}" for c in OBRIGATORIOS if c not in comandos]
    for c, texto in comandos.items():
        if c not in COMANDOS:
            erros.append(f"comandos: {c} não é um de {', '.join(COMANDOS)}")
        elif not isinstance(texto, str) or not texto.strip():
            erros.append(f"comandos.{c}: a descrição precisa ser um texto")
    for k in ("age_fora", "exige_chaves", "exige_programas"):
        if isinstance(m.get(k), list) and not all(isinstance(x, str) and x.strip() for x in m[k]):
            erros.append(f"{k}: cada item precisa ser um texto")
    for opcao, texto in (m.get("opcoes") if isinstance(m.get("opcoes"), dict) else {}).items():
        if not isinstance(texto, str) or not texto.strip():
            erros.append(f"opcoes.{opcao}: a descrição precisa ser um texto")
    p = pasta(nome)
    if p is not None:
        if isinstance(m.get("testes"), str) and m["testes"] and not (p / m["testes"]).is_file():
            erros.append(f"testes: não existe {m['testes']} na pasta do executor")
        erros += [f"falta o arquivo {arq}" for arq in (SCRIPT, "LEIAME.md") if not (p / arq).is_file()]
    return erros


# ---------------------------------------------------------------- requisitos e quem está ligado
def requisitos(manifesto: dict) -> str | None:
    """Por que o executor não pode rodar aqui (falta chave ou programa), ou None."""
    for var in manifesto.get("exige_chaves", []):
        if not SEG.segredo(var):
            return f"falta a chave {var} (copie a chave e peça ao Claude para guardar)"
    for prog in manifesto.get("exige_programas", []):
        if not shutil.which(prog) and not Path(os.path.expanduser(prog)).is_file():
            return f"falta o programa {prog}"
    return None


def ligados() -> list[str]:
    """Os executores que o dono ligou e cujo manifesto segue o padrão."""
    return [n for n in executores() if ligado(n) and not validar_manifesto(n)]


def conflitos() -> list[str]:
    """Um executor por decisão: dois ligados para a mesma decisão é erro de configuração."""
    por_decisao: dict[str, list[str]] = {}
    for n in ligados():
        por_decisao.setdefault(carregar_manifesto(n)["decisao"], []).append(n)
    return [f"{d}: {', '.join(ns)}" for d, ns in sorted(por_decisao.items()) if len(ns) > 1]


def da_decisao(decisao: str) -> str | None:
    """O executor ligado para a decisão, ou None. Com conflito, nenhum."""
    nomes = [n for n in ligados() if carregar_manifesto(n)["decisao"] == decisao]
    return nomes[0] if len(nomes) == 1 else None


def chamar(nome: str, comando: str, args: list[str]) -> int:
    """Roda `executar.py <comando>` do executor, depois de conferir manifesto, ligação e requisitos."""
    erros = validar_manifesto(nome)
    if erros:
        raise Erro(f"o executor {nome} está fora do padrão: {'; '.join(erros)}")
    man = carregar_manifesto(nome)
    if man.get("quebrado"):
        raise Erro(f"o executor {nome} está marcado como quebrado: {man['quebrado']}")
    if comando not in man["comandos"]:
        raise Erro(f"o executor {nome} não tem o comando {comando}")
    if not ligado(nome):
        raise Erro(f"o executor {nome} está desligado. Quem liga é o dono, em {arquivo_de_config()}")
    falta = requisitos(man)
    if falta:
        raise Erro(f"o executor {nome} não pode rodar aqui: {falta}")
    env = {**os.environ, "WIKI_SCRIPTS": str(SCRIPTS), "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, str(pasta(nome) / SCRIPT), comando, *args], env=env).returncode


# ---------------------------------------------------------------- a página da fonte
def pagina(root: Path, fonte: str) -> Path:
    slug = (fonte[:-3] if fonte.endswith(".md") else fonte).split("/")[-1]
    p = Path(root) / "sources" / f"{slug}.md"
    if not p.exists():
        raise Erro(f"não achei sources/{slug}.md")
    return p


def cabecalho(p: Path) -> dict:
    fm, _, _ = W.parse_frontmatter(W.read(p))
    return fm or {}


def exigir_decisao(p: Path, manifesto: dict) -> dict:
    """O cabeçalho da página, se a decisão do dono for a deste executor e não houver nada rodando."""
    fm = cabecalho(p)
    if fm.get("decisao") != manifesto["decisao"]:
        raise Erro(f"{p.stem}: a decisão não é \"{manifesto['decisao']}\". Quem decide é o dono, na revisão da manhã")
    atual = fm.get(manifesto["campo"])
    if isinstance(atual, dict) and atual.get("estado") == "rodando":
        raise Erro(f"{p.stem}: já tem um pedido rodando desde {atual.get('lancada_em', '?')}")
    return fm


def abertas(root: Path, campo: str, so: str | None = None) -> list[Path]:
    """As páginas com pedido rodando neste campo. Com `so`, só a da fonte dada, e só se estiver rodando:
    pedido pronto ou que falhou não é refeito (refazer duplicaria a fonte guardada em raw/)."""
    paginas = [pagina(root, so)] if so else sorted((Path(root) / "sources").glob("*.md"))
    out = []
    for p in paginas:
        dados = cabecalho(p).get(campo)
        if isinstance(dados, dict) and dados.get("estado") == "rodando":
            out.append(p)
    return out


def marcar(p: Path, campo: str, dados: dict, atualizada: str | None = None) -> None:
    """Grava o campo do executor no cabeçalho. Nunca um campo do dono: quem decide e quem diz se serviu é ele."""
    if campo in DO_DONO:
        raise Erro(f"{campo} é campo do dono; executor não grava")
    if dados.get("estado") not in ESTADOS:
        raise Erro(f"estado '{dados.get('estado')}' não é um de {', '.join(ESTADOS)}")
    W.update_frontmatter(p, {campo: dados, **({"updated": atualizada} if atualizada else {})})


def gravar_secao(p: Path, titulo: str, nova: str, antes_de: tuple[str, ...] = ANTES_DE) -> None:
    """Põe a seção do executor na página. Se já existe, troca; nunca duplica. `nova` começa pelo título."""
    if not nova.lstrip().startswith(titulo):
        raise Erro(f"a seção precisa começar por {titulo}")
    linhas = W.read(p).splitlines()
    ini = next((i for i, l in enumerate(linhas) if l.strip() == titulo), None)
    if ini is not None:
        fim = next((j for j in range(ini + 1, len(linhas)) if linhas[j].startswith("## ")), len(linhas))
        linhas[ini:fim] = nova.strip().splitlines() + [""]
    else:
        alvo = next((i for i, l in enumerate(linhas)
                     if l.strip() in antes_de or re.match(r"\[\^[^\]]+\]:", l)), len(linhas))
        if alvo and linhas[alvo - 1].strip():
            linhas.insert(alvo, "")
            alvo += 1
        linhas[alvo:alvo] = nova.strip().splitlines() + [""]
    p.write_text("\n".join(linhas).rstrip() + "\n", encoding="utf-8")


def guardar_fonte(root: Path, p: Path, arquivo: str, texto: str, url: str, autor: str, hoje: str) -> str:
    """Guarda o resultado em raw/articles/ como fonte nova (carimbada) e liga à página. Devolve o caminho.

    raw/ é imutável: se o arquivo já existe, o novo ganha um número no fim."""
    raw = Path(root) / "raw" / "articles" / arquivo
    n = 2
    while raw.exists():
        raw = raw.with_name(f"{Path(arquivo).stem}-{n}{Path(arquivo).suffix}")
        n += 1
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_text(texto.rstrip() + "\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPTS / "raw_hash.py"), "stamp", str(raw), "--url", url, "--date", hoje,
                        "--autor", autor, "--completa", "sim"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise Erro(f"não consegui carimbar {raw.name}: {r.stderr.strip()[:200]}")
    rel = raw.relative_to(root).as_posix()
    fontes = W.as_list(cabecalho(p).get("sources"))
    if rel not in fontes:
        W.update_frontmatter(p, {"sources": fontes + [rel]})
    return rel


def registrar(root: Path, texto: str, hoje: str | None = None) -> None:
    log(Path(root), hoje or dt.date.today().isoformat(), "update", texto)


# ---------------------------------------------------------------- a linha de comando de todo executor
def principal(pasta_do_executor: Path, funcoes: dict, argumentos=None, argv: list[str] | None = None) -> int:
    """O `main` de um executor: lê o manifesto ao lado, monta os comandos e chama `funcao(root, a, manifesto)`.

    Todo comando aceita --wiki, --fonte e --simular (com --simular nada é gravado e nada sai do computador).
    `argumentos(comando, parser)` acrescenta os argumentos próprios do executor."""
    man = json.loads((Path(pasta_do_executor) / "manifesto.json").read_text(encoding="utf-8"))
    ap = argparse.ArgumentParser(description=man.get("descricao"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nome in funcoes:
        s = sub.add_parser(nome, help=man.get("comandos", {}).get(nome))
        s.add_argument("--wiki")
        s.add_argument("--fonte", required=nome in ("lancar", "fechar"))
        s.add_argument("--simular", action="store_true")
        if argumentos:
            argumentos(nome, s)
    a = ap.parse_args(argv)
    try:
        return funcoes[a.cmd](W.wiki_root(a.wiki), a, man) or 0
    except Erro as e:
        print(f"Não fiz: {e}", file=sys.stderr)
        return 1
