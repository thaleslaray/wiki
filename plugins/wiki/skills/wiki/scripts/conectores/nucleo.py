"""O núcleo comum dos conectores: manifesto, resultado, etapas, requisitos, configuração e rede.

Todo conector mora numa pasta `conectores/<nome>/` com:
  manifesto.json  o que ele aceita, um link de exemplo, os caminhos de cada etapa e o que cada um exige
  ler.py          ler(url) -> resultado (ver `novo_resultado`)
  entrada.py      (opcional) listar o que é do dono (salvos, curtidas), lembrando onde parou
  testes/         respostas gravadas e casos.json (link, texto esperado, motivo para pular)
  LEIAME.md       caminhos, custos e riscos

O padrão inteiro (campos do manifesto, contrato de cada arquivo, passo a passo) está em `CLAUDE.md`, nesta
pasta; a pasta `_modelo/` é o ponto de partida de um conector novo. Pasta que começa com `_` não é conector.

Só a biblioteca padrão do Python. O resultado é um dict simples, para virar JSON sem conversão.
"""
from __future__ import annotations

import importlib
import json
import os
import re
import shutil
import sys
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
    return sorted(p.parent.name for p in AQUI.glob("*/manifesto.json") if not p.parent.name.startswith("_"))


def escolher(url: str) -> str | None:
    """O conector próprio do link. Entre vários, vence o padrão mais longo (o mais específico).

    O conector geral (`"geral": true`) não entra aqui: ele é a reserva, ver `geral()`."""
    melhor, tamanho = None, -1
    for nome in conectores():
        man = carregar_manifesto(nome)
        if man.get("geral"):
            continue
        for padrao in man.get("aceita", []):
            if re.search(padrao, url) and len(padrao) > tamanho:
                melhor, tamanho = nome, len(padrao)
    return melhor


def geral(url: str | None = None) -> str | None:
    """O conector geral: lê a página quando nenhum conector próprio e nenhum caminho da captura
    (GitHub, PDF, arquivo, imagem) serve. Com `url`, só se ele aceitar o link."""
    for nome in conectores():
        man = carregar_manifesto(nome)
        if man.get("geral") and (url is None or any(re.search(p, url) for p in man.get("aceita", []))):
            return nome
    return None


def modulo(nome: str, parte: str):
    """O módulo `conectores.<nome>.<parte>` (ler, entrada, rotina), ou None quando o conector não tem essa parte.

    Erro dentro do módulo não é escondido: só a falta do arquivo vira None."""
    alvo = f"conectores.{nome}.{parte}"
    try:
        return importlib.import_module(alvo)
    except ModuleNotFoundError as e:
        if e.name in (alvo, f"conectores.{nome}"):
            return None
        raise


def em_uso(root: Path, nome: str) -> bool:
    """O conector já rodou neste wiki: existe algum estado dele em .wiki/<nome>-*.json."""
    return any((Path(root) / ".wiki").glob(f"{nome}-*.json"))


# ---------------------------------------------------------------- o padrão do manifesto
CAMPOS = {"nome": str, "descricao": str, "aceita": list, "exemplo": str, "etapas": dict, "testes": str}
OPCIONAIS = {"quebrado": (str, type(None)), "regras": dict, "entrada": dict, "acoes_em_nome_do_dono": dict,
             "geral": bool}
CAMPOS_DO_CAMINHO = {"caminho": str, "custo": str, "nota": str, "exige_chaves": list, "exige_programas": list,
                     "exige_opcao": list, "melhora_com_programas": list, "ganho": str, "ganho_com": dict}


def _erros_do_caminho(onde: str, c) -> list[str]:
    if not isinstance(c, dict):
        return [f"{onde}: precisa ser um objeto com caminho e custo"]
    erros = [f"{onde}: falta {k}" for k in ("caminho", "custo") if not c.get(k)]
    for k, v in c.items():
        if k not in CAMPOS_DO_CAMINHO:
            erros.append(f"{onde}: campo desconhecido {k}")
        elif not isinstance(v, CAMPOS_DO_CAMINHO[k]):
            erros.append(f"{onde}.{k}: tipo errado")
    return erros


def validar_manifesto(nome: str) -> list[str]:
    """O que no manifesto foge do padrão (ver CLAUDE.md); [] quando está certo."""
    try:
        m = carregar_manifesto(nome)
    except (OSError, ValueError) as e:
        return [f"manifesto.json: não abre ({type(e).__name__}: {e})"]
    if not isinstance(m, dict):
        return ["manifesto.json: precisa ser um objeto"]
    erros = []
    for k, tipo in CAMPOS.items():
        if k not in m:
            erros.append(f"falta o campo {k}")
        elif not isinstance(m[k], tipo) or not m[k]:
            erros.append(f"{k}: vazio ou de tipo errado")
    for k, tipo in OPCIONAIS.items():
        if k in m and not isinstance(m[k], tipo):
            erros.append(f"{k}: tipo errado")
    erros += [f"campo desconhecido {k}" for k in m if k not in CAMPOS and k not in OPCIONAIS]
    if isinstance(m.get("nome"), str) and m["nome"] != nome:
        erros.append(f"nome: é '{m['nome']}', mas a pasta é '{nome}'")
    padroes = []
    for i, p in enumerate(m.get("aceita") if isinstance(m.get("aceita"), list) else []):
        try:
            padroes.append(re.compile(p))
        except (re.error, TypeError) as e:
            erros.append(f"aceita[{i}]: expressão inválida ({e})")
    if isinstance(m.get("exemplo"), str) and not any(p.search(m["exemplo"]) for p in padroes):
        erros.append("exemplo: nenhum padrão de aceita reconhece o link de exemplo")
    for etapa_nome, lista in (m.get("etapas") if isinstance(m.get("etapas"), dict) else {}).items():
        if not isinstance(lista, list) or not lista:
            erros.append(f"etapas.{etapa_nome}: sem caminho (cada etapa precisa de pelo menos um)")
            continue
        for i, c in enumerate(lista):
            erros += _erros_do_caminho(f"etapas.{etapa_nome}[{i}]", c)
    for tipo, c in (m.get("entrada") if isinstance(m.get("entrada"), dict) else {}).items():
        erros += _erros_do_caminho(f"entrada.{tipo}", c)
    for acao, texto in (m.get("acoes_em_nome_do_dono") if isinstance(m.get("acoes_em_nome_do_dono"), dict) else {}).items():
        if not isinstance(texto, str) or not texto.strip():
            erros.append(f"acoes_em_nome_do_dono.{acao}: a descrição precisa ser um texto")
    if isinstance(m.get("testes"), str) and m["testes"] and not (AQUI / nome / m["testes"]).is_file():
        erros.append(f"testes: não existe {m['testes']} na pasta do conector")
    return erros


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


# ---------------------------------------------------------------- chaves: o cofre do wiki
sys.path.insert(0, str(AQUI.parent))
import wiki_segredos as SEG  # noqa: E402


def segredo(nome: str) -> str | None:
    """A chave pelo cofre do wiki: ambiente → cofre do sistema → arquivo protegido. Nunca imprimir."""
    return SEG.segredo(nome)


# ---------------------------------------------------------------- requisitos de um caminho
def requisitos(caminho: dict) -> str | None:
    """Por que o caminho não pode rodar aqui (falta chave, programa ou opção do dono), ou None."""
    for var in caminho.get("exige_chaves", []):
        if not segredo(var):
            return f"falta a chave {var} (copie a chave e peça ao Claude para guardar)"
    for prog in caminho.get("exige_programas", []):
        if not shutil.which(prog):
            return f"falta o programa {prog}"
    for opcao in caminho.get("exige_opcao", []):
        conector, _, chave = opcao.partition(":")
        if not ligado(conector, chave):
            return f"opção {opcao} desligada em {CONFIG}"
    return None


def opcionais(caminho: dict) -> dict[str, bool]:
    """Os programas que melhoram o caminho sem serem exigidos: {programa: está instalado}."""
    return {prog: bool(shutil.which(prog)) for prog in caminho.get("melhora_com_programas", [])}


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
def _recusar_interno(url: str) -> None:
    """As URLs vêm de fora (DM, página, e-mail): só http(s), nunca esta máquina, a rede local ou a nuvem."""
    import fetch_source as F  # tarde: o fetch_source importa os conectores
    problema = ("só http e https" if not url.lower().startswith(("http://", "https://")) else F.host_problem(url))
    if problema:
        raise urllib.error.URLError(f"endereço recusado: {problema}")


class _Redirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _recusar_interno(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def pedir(req: urllib.request.Request, timeout: int):
    """urlopen com o endereço conferido antes e a cada redirecionamento."""
    _recusar_interno(req.full_url)
    return urllib.request.build_opener(_Redirecionamento).open(req, timeout=timeout)


def abrir(url: str, headers: dict | None = None, timeout: int = 40, dados: bytes | None = None,
          metodo: str | None = None) -> bytes:
    """GET (ou POST com dados) e devolve o corpo. Os testes trocam esta função."""
    req = urllib.request.Request(url, data=dados, method=metodo,
                                 headers={"User-Agent": UA, "Accept": "*/*", **(headers or {})})
    with pedir(req, timeout) as r:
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

