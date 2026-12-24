#!/usr/bin/env python3
"""Conector github: cataloga um repositório do GitHub sem baixá-lo inteiro.

O catálogo responde "o que é, para que serve e o que tem dentro": os dados do repositório (descrição,
estrelas, licença, última atualização, commit), o README, a estrutura (pastas e quantos arquivos e
documentos cada uma tem) e o mapa dos documentos (caminho e tamanho de cada .md, sem cópias, traduções e
testes). SKILL.md, AGENTS.md ou CLAUDE.md da raiz entram só quando o README é curto ou não existe.
Ler o resto é o "aprofundar", que o dono decide depois: `ler_arquivos(url, caminhos)` traz só os
arquivos escolhidos do mapa, no mesmo commit.

Caminhos, na ordem do manifesto: a API do GitHub (3 pedidos; os arquivos vêm do raw.githubusercontent.com,
fora do limite) e, de reserva, o git (cópia rasa sem o conteúdo, que baixa só o que for lido).
Com o gh conectado, a API usa o token dele (5.000 pedidos por hora em vez de 60, e os repositórios
privados do dono). O token nunca é impresso.

  ler(url)                         o catálogo
  ler_arquivos(url, caminhos)      o aprofundar: os arquivos escolhidos, no commit de hoje
  para_markdown(res), nome_do_arquivo(res)

usage: ler.py URL [--markdown] [--arquivos a.md,docs/b.md]     mostra o resultado, sem gravar nada
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402

NOME = Path(__file__).resolve().parent.name
API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"

DOC_EXT = (".md", ".mdx", ".rst")
INSTRUCOES = ("skill.md", "agents.md", "claude.md")
FORA = {"node_modules", "vendor", "dist", "build", "out", "target", ".next", "coverage", "__pycache__", ".git"}
TESTES = {"test", "tests", "__tests__", "fixture", "fixtures", "e2e", "spec", "specs", "testdata", "__snapshots__"}
# pastas de ferramenta de agente: costumam guardar cópias geradas dos mesmos arquivos (fica o original)
ESPELHOS = {".agents", ".claude", ".cursor", ".codex", ".gemini", ".opencode", ".github", ".windsurf", ".kiro",
            ".trae", ".qoder", ".roo", ".cline", ".continue", ".augment", ".junie"}
_LANGS = ("ar", "bn", "cn", "cs", "de", "el", "es", "fa", "fr", "he", "hi", "id", "it", "ja", "jp", "ko", "kr",
          "nl", "pl", "ru", "sv", "th", "tr", "tw", "uk", "ur", "vi", "zh")
_LANG = "(?:" + "|".join(_LANGS) + r")(?:[-_][a-z]{2,4})?"


class Recusa(Exception):
    """Um caminho não conseguiu ler. `tipo`: nao_existe (404, privado sem acesso), limite (403/429), rede."""

    def __init__(self, tipo: str, motivo: str):
        super().__init__(motivo)
        self.tipo, self.motivo = tipo, motivo


def _F():
    import fetch_source  # a lista das páginas do próprio site do GitHub mora na captura
    return fetch_source


def alvo(url: str) -> tuple[str, str] | None:
    """(dono, repositório) de um link da raiz de um repositório ou de /tree/..., ou None."""
    u = urllib.parse.urlparse(url)
    if u.netloc.lower() not in ("github.com", "www.github.com"):
        return None
    partes = [urllib.parse.unquote(p) for p in u.path.split("/") if p]
    if len(partes) < 2 or (len(partes) > 2 and partes[2] != "tree"):
        return None
    dono, repo = partes[0], partes[1].removesuffix(".git")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", dono) or not re.fullmatch(r"[A-Za-z0-9._-]+", repo):
        return None
    if repo in (".", "..") or dono.lower() in _F()._GH_SITE:
        return None
    return dono, repo


# ---------------------------------------------------------------- o token do gh (nunca impresso)
_TOKEN: list = []


def _token() -> str | None:
    if _TOKEN:
        return _TOKEN[0]
    tok = None
    if not os.environ.get("LLM_WIKI_GITHUB_SEM_GH"):
        gh = shutil.which("gh")
        if gh:
            try:
                r = subprocess.run([gh, "auth", "token"], capture_output=True, text=True, timeout=15,
                                   env=dict(os.environ, GH_PROMPT_DISABLED="1"), encoding="utf-8", errors="replace")
                tok = r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None
            except (OSError, subprocess.TimeoutExpired):
                tok = None
    _TOKEN.append(tok)
    return tok


# ---------------------------------------------------------------- caminho 1: a API do GitHub
class FonteApi:
    caminho = "api-do-github"

    def __init__(self, dono: str, repo: str):
        self.dono, self.repo, self.sha = dono, repo, ""
        self.token = _token()

    def _pedir(self, caminho: str, accept: str = "application/vnd.github+json") -> bytes:
        h = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        try:
            return N.abrir(API + caminho, h, timeout=40)
        except urllib.error.HTTPError as e:
            e.close()
            if e.code == 404:
                raise Recusa("nao_existe", "o repositório não existe ou é privado (a API respondeu 404)")
            if e.code in (403, 429):
                raise Recusa("limite", f"a API recusou ({e.code}): limite de pedidos por hora"
                             + ("" if self.token else "; sem login são 60 por hora (gh auth login sobe para 5.000)"))
            raise Recusa("rede", f"a API respondeu {e.code}")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise Recusa("rede", f"sem resposta da API ({getattr(e, 'reason', e)})")

    def dados(self) -> dict:
        base = f"/repos/{self.dono}/{self.repo}"
        try:
            m = json.loads(self._pedir(base).decode("utf-8", errors="replace"))
        except ValueError:
            raise Recusa("rede", "a API devolveu uma resposta que não é JSON")
        ramo = m.get("default_branch") or "main"
        sha = self._pedir(f"{base}/commits/{urllib.parse.quote(ramo, safe='')}", "application/vnd.github.sha")
        self.sha = sha.decode("utf-8", errors="replace").strip()
        if not re.fullmatch(r"[0-9a-f]{40}", self.sha):
            raise Recusa("rede", "a API não devolveu o commit do ramo principal")
        return {"nome": m.get("full_name") or f"{self.dono}/{self.repo}", "descricao": m.get("description") or "",
                "ramo": ramo, "commit": self.sha, "estrelas": m.get("stargazers_count"),
                "linguagem": m.get("language") or "", "licenca": (m.get("license") or {}).get("spdx_id") or "",
                "atualizado": (m.get("pushed_at") or "")[:10], "criado": (m.get("created_at") or "")[:10],
                "pagina": m.get("homepage") or "", "topicos": m.get("topics") or [],
                "arquivado": bool(m.get("archived")), "fork": bool(m.get("fork")), "privado": bool(m.get("private"))}

    def arvore(self) -> tuple[list[dict], bool]:
        d = json.loads(self._pedir(f"/repos/{self.dono}/{self.repo}/git/trees/{self.sha}?recursive=1")
                       .decode("utf-8", errors="replace"))
        itens = [{"caminho": t["path"], "tamanho": t.get("size") or 0, "blob": t.get("sha") or ""}
                 for t in d.get("tree", []) if t.get("type") == "blob"]
        return itens, bool(d.get("truncated"))

    def arquivo(self, caminho: str) -> bytes:
        cam = urllib.parse.quote(caminho)
        try:
            return N.abrir(f"{RAW}/{self.dono}/{self.repo}/{self.sha}/{cam}", timeout=60)
        except urllib.error.HTTPError as e:
            e.close()
            if e.code != 404 or not self.token:  # repositório privado: o raw não abre, a API com o token abre
                raise Recusa("nao_existe" if e.code == 404 else "rede",
                         f"{caminho}: não está no repositório" if e.code == 404 else f"{caminho}: o GitHub respondeu {e.code}")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise Recusa("rede", f"{caminho}: sem resposta ({getattr(e, 'reason', e)})")
        try:
            return self._pedir(f"/repos/{self.dono}/{self.repo}/contents/{cam}?ref={self.sha}",
                               "application/vnd.github.raw")
        except Recusa as e:
            raise Recusa(e.tipo, f"{caminho}: não está no repositório" if e.tipo == "nao_existe" else e.motivo)

    def fechar(self):
        pass


# ---------------------------------------------------------------- caminho 2: o git (reserva)
class FonteGit:
    caminho = "git"

    def __init__(self, dono: str, repo: str):
        self.dono, self.repo, self.sha = dono, repo, ""
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name) / "repo"
        r = self._git("clone", "--depth", "1", "--filter=blob:none", "--no-checkout", "--quiet",
                      f"https://github.com/{dono}/{repo}.git", str(self.pasta), dentro=False, timeout=240)
        if r.returncode != 0:
            self.fechar()
            raise Recusa("nao_existe", "o git não conseguiu copiar (repositório privado, inexistente ou sem rede)")

    def _git(self, *args, dentro: bool = True, timeout: int = 120, texto: bool = True):
        cmd = [shutil.which("git") or "git"] + (["-C", str(self.pasta)] if dentro else []) + list(args)
        try:
            return subprocess.run(cmd, capture_output=True, timeout=timeout, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
                                  **({"text": True, "encoding": "utf-8", "errors": "replace"} if texto else {}))
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Recusa("rede", f"o git não respondeu ({e})")

    def dados(self) -> dict:
        self.sha = self._git("rev-parse", "HEAD").stdout.strip()
        ramo = self._git("symbolic-ref", "--short", "HEAD").stdout.strip() or "main"
        return {"nome": f"{self.dono}/{self.repo}", "descricao": "", "ramo": ramo, "commit": self.sha}

    def arvore(self) -> tuple[list[dict], bool]:
        # sem -l: na cópia sem conteúdo, saber o tamanho baixaria cada arquivo, um por um
        r = self._git("ls-tree", "-r", "-z", "HEAD")
        if r.returncode != 0:
            raise Recusa("rede", "o git não listou os arquivos")
        itens = []
        for linha in r.stdout.split("\0"):
            if "\t" not in linha:
                continue
            info, caminho = linha.split("\t", 1)
            p = info.split()
            if len(p) >= 3 and p[1] == "blob":
                itens.append({"caminho": caminho, "tamanho": None, "blob": p[2]})
        return itens, False

    def arquivo(self, caminho: str) -> bytes:
        r = self._git("show", f"HEAD:{caminho}", texto=False)
        if r.returncode != 0:
            raise Recusa("nao_existe", f"{caminho}: não está no repositório")
        return r.stdout

    def fechar(self):
        self._tmp.cleanup()


FONTES = {"api-do-github": FonteApi, "git": FonteGit}


def _abrir_fonte(res: dict, man: dict, etapa: str, dono: str, repo: str):
    """(fonte, dados) pelo primeiro caminho que responde, ou (None, motivo)."""
    motivo = "nenhum caminho disponível"
    for c in N.caminhos(man, etapa):
        nome = c["caminho"]
        falta = N.requisitos(c)
        if nome == "git" and os.environ.get("LLM_WIKI_GITHUB_SEM_GIT"):
            falta = "LLM_WIKI_GITHUB_SEM_GIT=1"
        if falta:
            N.tentativa(res, etapa, nome, "pulou", falta)
            continue
        fonte = None
        try:
            fonte = FONTES[nome](dono, repo)
            dados = fonte.dados()
        except Recusa as e:
            if fonte:
                fonte.fechar()
            N.tentativa(res, etapa, nome, "falhou", e.motivo)
            motivo = e.motivo
            if e.tipo == "nao_existe" and nome == "api-do-github" and _token():
                break  # com o login do dono a API vê os privados: 404 é não ter acesso, o git não vai achar
            continue
        N.tentativa(res, etapa, nome, "ok")
        return fonte, dados
    return None, motivo


def _texto(b: bytes) -> str | None:
    return None if b"\x00" in b[:4096] else b.decode("utf-8", errors="replace").replace("\r\n", "\n")


def _cortar(t: str, limite: int) -> tuple[str, bool]:
    return (t, False) if len(t) <= limite else (t[:limite], True)


# ---------------------------------------------------------------- o mapa dos documentos
def _traducao(p: PurePosixPath) -> bool:
    if re.fullmatch(r"readme[._-]" + _LANG + r"\.(md|mdx|rst|txt)", p.name.lower()):
        return True
    return any(re.fullmatch(_LANG, d.lower()) for d in p.parts[:-1])


def _espelho(caminho: str) -> bool:
    """Arquivo numa pasta de ferramenta (.claude/, .cursor/...): perde para o original quando há cópia."""
    return any(d.lower() in ESPELHOS or (d.startswith(".") and d != ".github")
               for d in PurePosixPath(caminho).parts[:-1])


def _documento(p: PurePosixPath) -> bool:
    nome = p.name.lower()
    return nome.endswith(DOC_EXT) or (p.parts[0].lower() in ("docs", "doc", "documentation") and nome.endswith(".txt"))


def mapear(itens: list[dict], fora: set[str], limite: int) -> dict:
    """A estrutura (por pasta) e o mapa dos documentos: sem cópias iguais, traduções, testes e pastas geradas."""
    pastas: dict[str, list[int]] = {}
    raiz: list[str] = []
    candidatos, contas = [], {"traducoes": 0, "testes": 0, "geradas": 0, "copias": 0}
    for it in itens:
        p = PurePosixPath(it["caminho"])
        doc = _documento(p)
        if len(p.parts) == 1:
            raiz.append(p.name)
        else:
            c = pastas.setdefault(p.parts[0], [0, 0])
            c[0] += 1
            c[1] += doc
        if not doc or it["caminho"] in fora:
            continue
        dirs = {d.lower() for d in p.parts[:-1]}
        if dirs & FORA:
            contas["geradas"] += 1
        elif dirs & TESTES:
            contas["testes"] += 1
        elif _traducao(p):
            contas["traducoes"] += 1
        else:
            candidatos.append(it)
    ordem = lambda it: (_espelho(it["caminho"]), it["caminho"].count("/"), it["caminho"])
    por_blob: dict[str, dict] = {}
    for it in sorted(candidatos, key=ordem):
        chave = it["blob"] or it["caminho"]
        if chave in por_blob:
            por_blob[chave]["copias"] += 1
            contas["copias"] += 1
        else:
            por_blob[chave] = {**it, "copias": 0}
    # cópia gerada para cada ferramenta (.claude/, .cursor/, plugin/...) muda uma linha ou outra: mesmo nome, mesma
    # pasta de cima e tamanho parecido contam como cópia do original
    por_rabo: dict[str, list[dict]] = {}
    for it in sorted(por_blob.values(), key=ordem):
        rabo = "/".join(PurePosixPath(it["caminho"]).parts[-2:]).lower()
        if "/" not in rabo:
            continue
        for orig in por_rabo.setdefault(rabo, []):
            if it["tamanho"] is None or orig["tamanho"] is None:
                continue  # sem o tamanho (caminho git) só as cópias exatas contam
            if abs(it["tamanho"] - orig["tamanho"]) <= 0.15 * max(orig["tamanho"], 1):
                orig["copias"] += 1 + it["copias"]
                contas["copias"] += 1  # as cópias exatas dele já foram contadas
                it["copia_de"] = orig["caminho"]
                break
        else:
            por_rabo[rabo].append(it)
    docs = sorted((it for it in por_blob.values() if not it.get("copia_de")),
                  key=lambda it: (it["caminho"].count("/"), it["caminho"].lower()))
    return {"total": len(itens), "pastas": pastas, "raiz": sorted(raiz, key=str.lower), "documentos": docs[:limite],
            "documentos_total": len(docs), "fora": contas}


# ---------------------------------------------------------------- ler: o catálogo
def ler(url: str) -> dict:
    man = N.carregar_manifesto(NOME)
    regras = man.get("regras", {})
    res = N.novo_resultado(NOME, url)
    quem = alvo(url)
    if not quem:
        N.etapa(res, "texto", "falhou", motivo="o link não é a raiz de um repositório do GitHub")
        return res
    dono, repo = quem
    fonte, dados = _abrir_fonte(res, man, "texto", dono, repo)
    if not fonte:
        N.etapa(res, "texto", "falhou", motivo=dados)
        return res
    g = {"dono": dono, "repo": repo, "caminho": fonte.caminho, **dados, "readme": "", "readme_caminho": "",
         "readme_cortado": False, "instrucoes": [], "mapa": None, "truncada": False}
    res[NOME] = g
    try:
        itens = []
        try:
            itens, g["truncada"] = fonte.arvore()
            N.etapa(res, "estrutura", "parcial" if g["truncada"] else "ok", fonte.caminho,
                    "o GitHub cortou a árvore (repositório enorme)" if g["truncada"] else None, arquivos=len(itens))
        except Recusa as e:
            N.etapa(res, "estrutura", "falhou", fonte.caminho, e.motivo)
        raiz = {PurePosixPath(i["caminho"]).name.lower(): i["caminho"] for i in itens if "/" not in i["caminho"]}
        readmes = [raiz[n] for n in ("readme.md", "readme.mdx", "readme.rst", "readme.txt", "readme") if n in raiz]
        readmes += [c for n, c in sorted(raiz.items()) if n.startswith("readme") and c not in readmes
                    and not _traducao(PurePosixPath(c))]
        if not itens:
            readmes = ["README.md"]
        for cam in readmes[:1]:
            try:
                t = _texto(fonte.arquivo(cam))
            except Recusa as e:
                N.tentativa(res, "texto", fonte.caminho, "falhou", e.motivo)
                continue
            # atalho (symlink): o corpo é só o caminho do README de verdade, como no R2R em 23/12/2026
            alvo_do_atalho = _limpo(t) if t and "\n" not in t.strip() else None
            if alvo_do_atalho in {i["caminho"] for i in itens}:
                try:
                    t, cam = _texto(fonte.arquivo(alvo_do_atalho)) or t, alvo_do_atalho
                except Recusa as e:
                    N.tentativa(res, "texto", fonte.caminho, "falhou", e.motivo)
            if t and t.strip():
                g["readme"], g["readme_cortado"] = _cortar(t.strip(), int(regras.get("readme_max_caracteres", 60000)))
                g["readme_caminho"] = cam
        # o README sozinho diz o que é; curto ou ausente, as instruções da raiz completam
        curto = len(g["readme"]) < int(regras.get("readme_curto_caracteres", 2000))
        lidas = []
        if curto:
            for n in INSTRUCOES:
                if n in raiz:
                    try:
                        t = _texto(fonte.arquivo(raiz[n]))
                    except Recusa:
                        continue
                    if t and t.strip():
                        corpo, cortado = _cortar(t.strip(), int(regras.get("instrucoes_max_caracteres", 30000)))
                        g["instrucoes"].append({"caminho": raiz[n], "texto": corpo, "cortado": cortado})
                        lidas.append(raiz[n])
            if lidas:
                N.etapa(res, "instrucoes", "ok", fonte.caminho, arquivos=len(lidas))
            else:
                N.etapa(res, "instrucoes", "pulou", motivo="sem SKILL.md, AGENTS.md ou CLAUDE.md na raiz")
        else:
            N.etapa(res, "instrucoes", "pulou", motivo="o README basta para catalogar")
        fora = {g["readme_caminho"], *lidas}
        g["mapa"] = mapear(itens, fora, int(regras.get("documentos_no_mapa", 300))) if itens else None
    finally:
        fonte.fechar()

    texto = g["readme"] or "\n\n".join(i["texto"] for i in g["instrucoes"])
    if not texto and not g.get("descricao"):
        N.etapa(res, "texto", "falhou", fonte.caminho, "o repositório não tem README nem descrição")
        return res
    if g["readme"]:
        N.etapa(res, "texto", "parcial" if g["readme_cortado"] else "ok", fonte.caminho,
                "o README passou do teto e foi cortado" if g["readme_cortado"] else None, caracteres=len(g["readme"]))
    else:
        N.etapa(res, "texto", "parcial", fonte.caminho, "o repositório não tem README")
    res.update(ok=True, de_onde=fonte.caminho, texto=texto or g["descricao"],
               titulo=f"Repositório {g['nome']}", autor=dono, data=g.get("atualizado") or "")
    return res


# ---------------------------------------------------------------- ler_arquivos: o aprofundar
def _limpo(caminho: str) -> str | None:
    c = caminho.strip().strip("`").replace("\\", "/")
    if not c or c.startswith("/") or ".." in PurePosixPath(c).parts:
        return None
    while c.startswith("./"):
        c = c[2:]
    return c or None


def ler_arquivos(url: str, caminhos: list[str]) -> dict:
    """Os arquivos escolhidos do mapa, no commit de hoje, com os tetos das regras."""
    man = N.carregar_manifesto(NOME)
    regras = man.get("regras", {})
    res = N.novo_resultado(NOME, url)
    quem = alvo(url)
    invalidos = [x.strip() for x in caminhos if x.strip() and not _limpo(x)]
    pedidos = list(dict.fromkeys(c for c in (_limpo(x) for x in caminhos) if c))
    if not quem or not pedidos:
        N.etapa(res, "arquivos", "falhou", motivo="link de repositório e pelo menos um caminho de arquivo")
        return res
    dono, repo = quem
    fonte, dados = _abrir_fonte(res, man, "arquivos", dono, repo)
    if not fonte:
        N.etapa(res, "arquivos", "falhou", motivo=dados)
        return res
    max_arq = int(regras.get("aprofundar_max_arquivos", 60))
    por_arq = int(regras.get("aprofundar_max_por_arquivo", 60000))
    teto = int(regras.get("aprofundar_max_caracteres", 400000))
    lidos, faltas, cortados, total = [], [(x, "caminho inválido (absoluto ou com ..)") for x in invalidos], [], 0
    try:
        for cam in pedidos:
            if len(lidos) >= max_arq or total >= teto:
                faltas.append((cam, "passou do teto do aprofundar"))
                continue
            try:
                t = _texto(fonte.arquivo(cam))
            except Recusa as e:
                faltas.append((cam, e.motivo.removeprefix(f"{cam}: ")))
                continue
            if t is None:
                faltas.append((cam, "arquivo binário"))
                continue
            corpo, cortado = _cortar(t.strip(), min(por_arq, teto - total))
            if cortado:
                cortados.append(f"{cam}: cortado em {len(corpo)} de {len(t.strip())} caracteres")
            lidos.append((cam, corpo))
            total += len(corpo)
    finally:
        fonte.fechar()
    res[NOME] = {"dono": dono, "repo": repo, "caminho": fonte.caminho, **dados, "aprofundar": True,
                 "lidos": [c for c, _ in lidos], "faltas": faltas, "cortados": cortados}
    if not lidos:
        N.etapa(res, "arquivos", "falhou", fonte.caminho, "nenhum arquivo pedido veio: " + "; ".join(m for _, m in faltas))
        return res
    N.etapa(res, "arquivos", "parcial" if faltas else "ok", fonte.caminho,
            f"{len(faltas)} de {len(pedidos) + len(invalidos)} não vieram" if faltas else None, arquivos=len(lidos), caracteres=total)
    res.update(ok=True, de_onde=fonte.caminho, titulo=f"Repositório {dados['nome']}: arquivos escolhidos",
               autor=dono, texto="\n\n".join(f"## Arquivo: {c}\n\n{t}" for c, t in lidos))
    return res


# ---------------------------------------------------------------- markdown para o raw/
def _kb(n: int | None) -> str:
    if n is None:
        return "tamanho não informado"
    return f"{n / 1024:.0f} KB" if n >= 1024 else f"{n} bytes"


def _captura(res: dict) -> list[str]:
    linhas = ["", "## Captura", "", "| Etapa | Estado | Caminho | Observação |", "|---|---|---|---|"]
    for nome, e in res["etapas"].items():
        obs = e.get("motivo") or ", ".join(f"{k}: {v}" for k, v in (e.get("numeros") or {}).items())
        linhas.append(f"| {nome} | {e['estado']} | {e.get('caminho') or '-'} | {obs or '-'} |")
    return linhas


def _cabecalho(g: dict, url: str) -> list[str]:
    l = [f"- Link: {url}", f"- Commit: {g.get('commit', '')} (ramo {g.get('ramo', '')})"]
    for rotulo, chave in (("Descrição", "descricao"), ("Linguagem", "linguagem"), ("Licença", "licenca"),
                          ("Criado em", "criado"), ("Última atualização", "atualizado"), ("Página", "pagina")):
        if g.get(chave):
            l.append(f"- {rotulo}: {g[chave]}")
    if g.get("estrelas") is not None:
        l.append(f"- Estrelas: {g['estrelas']}")
    if g.get("topicos"):
        l.append(f"- Tópicos: {', '.join(g['topicos'])}")
    for rotulo, chave in (("arquivado pelo autor", "arquivado"), ("é um fork", "fork"), ("privado", "privado")):
        if g.get(chave):
            l.append(f"- Atenção: {rotulo}")
    return l


def para_markdown(res: dict) -> str:
    g = res[NOME]
    if g.get("aprofundar"):
        linhas = [f"# {res['titulo']}", "", *_cabecalho(g, res["url"]),
                  f"- Leitura: aprofundar, {len(g['lidos'])} arquivos escolhidos do mapa do repositório", "",
                  "## Arquivos lidos", "", *[f"- {c}" for c in g["lidos"]]]
        if g["faltas"] or g["cortados"]:
            linhas += ["", "## Ficou de fora", "", *[f"- {c}: {m}" for c, m in g["faltas"]], *[f"- {c}" for c in g["cortados"]]]
        linhas += ["", res["texto"]]
        return "\n".join(linhas + _captura(res)).rstrip() + "\n"

    linhas = [f"# {res['titulo']}", "", *_cabecalho(g, res["url"]),
              "- Leitura: catálogo. Veio o README, a estrutura e o mapa dos documentos; o conteúdo dos outros "
              "arquivos não foi lido (é o aprofundar).", ""]
    if g["readme"]:
        linhas += [f"## README (`{g['readme_caminho']}`)", "", g["readme"]]
        if g["readme_cortado"]:
            linhas += ["", "(README cortado no teto do catálogo.)"]
        linhas.append("")
    for i in g["instrucoes"]:
        linhas += [f"## Instruções da raiz (`{i['caminho']}`)", "", i["texto"], ""]
        if i["cortado"]:
            linhas += ["(cortado no teto do catálogo)", ""]
    m = g.get("mapa")
    if m:
        linhas += ["## Estrutura", "", f"- Arquivos: {m['total']}" + (" (o GitHub cortou a lista)" if g["truncada"] else ""),
                   f"- Na raiz: {', '.join(m['raiz']) or 'nada'}", "", "| Pasta | Arquivos | Documentos |", "|---|---|---|"]
        for pasta, (n, d) in sorted(m["pastas"].items(), key=lambda kv: (-kv[1][0], kv[0].lower())):
            linhas.append(f"| {pasta}/ | {n} | {d} |")
        f = m["fora"]
        linhas += ["", "## Documentos do repositório (para aprofundar)", "",
                   f"{m['documentos_total']} documentos, sem contar {f['copias']} cópias (o mesmo arquivo em outra pasta), {f['traducoes']} "
                   f"traduções, {f['testes']} em pastas de teste e {f['geradas']} em pastas geradas. Caminho e tamanho; "
                   "o conteúdo não foi lido.", ""]
        for d in m["documentos"]:
            extra = (f", mais {d['copias']} cópia{'s' if d['copias'] > 1 else ''}" if d["copias"] else "")
            linhas.append(f"- `{d['caminho']}` ({_kb(d['tamanho'])}{extra})")
        if m["documentos_total"] > len(m["documentos"]):
            linhas.append(f"- … e mais {m['documentos_total'] - len(m['documentos'])} documentos fora da lista")
    return "\n".join(linhas + _captura(res)).rstrip() + "\n"


def nome_do_arquivo(res: dict) -> str:
    g = res[NOME]
    base = re.sub(r"[^a-z0-9]+", "-", f"{g['dono']}-{g['repo']}".lower()).strip("-")
    return f"repo-{base}" + ("-aprofundado" if g.get("aprofundar") else "")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Cataloga um repositório do GitHub (sem gravar nada).")
    ap.add_argument("url")
    ap.add_argument("--markdown", action="store_true", help="mostra o markdown que iria para o raw/")
    ap.add_argument("--arquivos", help="aprofundar: caminhos separados por vírgula")
    a = ap.parse_args()
    r = ler_arquivos(a.url, a.arquivos.split(",")) if a.arquivos else ler(a.url)
    if a.markdown and r["ok"]:
        print(para_markdown(r))
    else:
        print(json.dumps({k: v for k, v in r.items() if k not in ("texto", NOME)}, ensure_ascii=False, indent=2))
