"""O núcleo comum dos conectores: manifesto, resultado, etapas, requisitos, configuração e rede.

Todo conector mora numa pasta `conectores/<nome>/` com:
  manifesto.json  o que ele aceita, um link de exemplo, os caminhos de cada etapa e o que cada um exige
  ler.py          ler(url) -> resultado (ver `novo_resultado`)
  entrada.py      (opcional) listar o que é do dono (salvos, curtidas), lembrando onde parou
  testes/         respostas gravadas e casos.json (link, texto esperado, motivo para pular)
  LEIAME.md       caminhos, custos e riscos

Só a biblioteca padrão do Python. O resultado é um dict simples, para virar JSON sem conversão.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
UA = "llm-wiki-skill/1.0 (conectores)"
CONFIG = Path(os.environ.get("WIKI_CONECTORES_CONFIG", Path.home() / ".config" / "wiki" / "conectores.json"))

ESTADOS = ("ok", "parcial", "falhou", "pulou")


# ---------------------------------------------------------------- manifesto
def carregar_manifesto(nome: str) -> dict:
    return json.loads((AQUI / nome / "manifesto.json").read_text(encoding="utf-8"))


def conectores() -> list[str]:
    """Os conectores instalados (pastas com manifesto.json), em ordem alfabética."""
    return sorted(p.parent.name for p in AQUI.glob("*/manifesto.json"))


def escolher(url: str) -> str | None:
    """O conector que aceita o link. Entre vários, vence o padrão mais longo (o mais específico)."""
    melhor, tamanho = None, -1
    for nome in conectores():
        for padrao in carregar_manifesto(nome).get("aceita", []):
            if re.search(padrao, url) and len(padrao) > tamanho:
                melhor, tamanho = nome, len(padrao)
    return melhor


# ---------------------------------------------------------------- configuração do dono
def config(conector: str | None = None) -> dict:
    """A configuração do dono (~/.config/wiki/conectores.json); {} quando não existe."""
    try:
        dados = json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        dados = {}
    return dados.get(conector, {}) if conector else dados


def ligado(conector: str, chave: str) -> bool:
    """Uma opção de ação em nome do dono. Desligada até o dono ligar no arquivo de configuração."""
    no = config(conector)
    for parte in chave.split("."):
        no = no.get(parte, {}) if isinstance(no, dict) else {}
    return no is True


# ---------------------------------------------------------------- chaves num arquivo .env do dono
APELIDOS = {"X_OAUTH2_CLIENT_ID": "X_CLIENT_ID"}
# só estas saem do arquivo: o resto dele (chaves de outros projetos) fica onde está
CHAVES_USADAS = {"X_CLIENT_ID", "X_OAUTH2_CLIENT_ID", "X_CLIENT_SECRET", "X_REDIRECT_URI", "GMAIL_CLIENT_ID",
                 "GMAIL_CLIENT_SECRET", "GMAIL_ADDRESS", "SCRAPECREATORS_API_KEY"}


def carregar_chaves() -> list[str]:
    """Lê o arquivo .env apontado em "arquivo_de_chaves" na configuração do dono e põe no ambiente as
    chaves que ainda não estão lá (nunca sobrescreve). Devolve os nomes carregados, nunca os valores."""
    caminho = config().get("arquivo_de_chaves")
    if not caminho:
        return []
    try:
        linhas = Path(os.path.expanduser(caminho)).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    carregadas = []
    for linha in linhas:
        m = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)", linha)
        if not m or linha.lstrip().startswith("#") or m.group(1) not in CHAVES_USADAS:
            continue
        nome, valor = m.group(1), m.group(2).strip().strip('"').strip("'")
        for n in (nome, APELIDOS.get(nome)):
            if n and valor and not os.environ.get(n):
                os.environ[n] = valor
                carregadas.append(n)
    return carregadas


# ---------------------------------------------------------------- requisitos de um caminho
def requisitos(caminho: dict) -> str | None:
    """Por que o caminho não pode rodar aqui (falta chave, programa ou opção do dono), ou None."""
    for var in caminho.get("exige_chaves", []):
        if not os.environ.get(var):
            return f"falta a chave {var}"
    for prog in caminho.get("exige_programas", []):
        if not shutil.which(prog):
            return f"falta o programa {prog}"
    for opcao in caminho.get("exige_opcao", []):
        conector, _, chave = opcao.partition(":")
        if not ligado(conector, chave):
            return f"opção {opcao} desligada em {CONFIG}"
    return None


def caminhos(manifesto: dict, etapa: str) -> list[dict]:
    return list(manifesto.get("etapas", {}).get(etapa, []))


# ---------------------------------------------------------------- resultado
def novo_resultado(conector: str, url: str) -> dict:
    """O que todo `ler()` devolve. Obrigatórios: url, texto, de_onde. O resto é opcional."""
    return {"conector": conector, "url": url, "ok": False, "texto": "", "de_onde": "",
            "titulo": "", "autor": "", "data": "", "numeros": {}, "etapas": {}, "tentativas": []}


def etapa(res: dict, nome: str, estado: str, caminho: str | None = None, motivo: str | None = None, **numeros):
    """Registra o estado final de uma etapa: ok, parcial, falhou ou pulou."""
    assert estado in ESTADOS, estado
    item = {"estado": estado}
    if caminho:
        item["caminho"] = caminho
    if motivo:
        item["motivo"] = motivo
    if numeros:
        item["numeros"] = numeros
    res["etapas"][nome] = item


def tentativa(res: dict, etapa_nome: str, caminho: str, resultado: str, motivo: str | None = None):
    """Uma tentativa de um caminho, deu certo ou não; o registro guarda todas, na ordem."""
    res["tentativas"].append({"etapa": etapa_nome, "caminho": caminho, "resultado": resultado,
                              **({"motivo": motivo} if motivo else {})})


def completo(res: dict) -> tuple[bool, str]:
    """(veio tudo?, motivo). Parcial ou falhou em alguma etapa = não veio tudo."""
    faltas = [f"{n}: {e['estado']}" + (f" ({e['motivo']})" if e.get("motivo") else "")
              for n, e in res["etapas"].items() if e["estado"] in ("parcial", "falhou")]
    return (not faltas, "; ".join(faltas))


# ---------------------------------------------------------------- rede (um lugar só)
def abrir(url: str, headers: dict | None = None, timeout: int = 40, dados: bytes | None = None,
          metodo: str | None = None) -> bytes:
    """GET (ou POST com dados) e devolve o corpo. Os testes trocam esta função."""
    req = urllib.request.Request(url, data=dados, method=metodo,
                                 headers={"User-Agent": UA, "Accept": "*/*", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def json_de(url: str, headers: dict | None = None, timeout: int = 40, tentativas: int = 2) -> dict | None:
    """O JSON de uma URL, ou None. Uma segunda tentativa só para erro passageiro (rede, 429, 5xx)."""
    for n in range(tentativas):
        try:
            return json.loads(abrir(url, headers, timeout).decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or n + 1 == tentativas:
                return None
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            if n + 1 == tentativas:
                return None
        time.sleep(1.5 * (n + 1))
    return None


# ---------------------------------------------------------------- registro de capturas
def registrar(root: Path, res: dict) -> None:
    """Acrescenta o resultado (sem o texto) em .wiki/capturas.jsonl: o histórico de cada caminho."""
    pasta = Path(root) / ".wiki"
    pasta.mkdir(parents=True, exist_ok=True)
    linha = {k: v for k, v in res.items() if k in ("conector", "url", "ok", "de_onde", "etapas", "tentativas")}
    linha["quando"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with (pasta / "capturas.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(linha, ensure_ascii=False) + "\n")


def acertos(root: Path, ultimas: int = 50) -> dict:
    """Por conector e caminho: quantas tentativas deram certo nas últimas N capturas."""
    arq = Path(root) / ".wiki" / "capturas.jsonl"
    if not arq.exists():
        return {}
    linhas = arq.read_text(encoding="utf-8").splitlines()[-ultimas:]
    placar: dict = {}
    for linha in linhas:
        try:
            item = json.loads(linha)
        except ValueError:
            continue
        for t in item.get("tentativas", []):
            chave = f"{item.get('conector')}/{t['etapa']}/{t['caminho']}"
            p = placar.setdefault(chave, {"ok": 0, "total": 0})
            p["total"] += 1
            p["ok"] += t["resultado"] == "ok"
    return placar


carregar_chaves()
