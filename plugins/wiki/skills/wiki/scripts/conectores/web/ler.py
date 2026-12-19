#!/usr/bin/env python3
"""Conector web: lê uma página comum (artigo, blog, documentação) e devolve o texto em markdown.

É o conector geral: o `fetch_source.py` só chega aqui depois dos caminhos próprios (outro conector,
GitHub, PDF, arquivo, imagem). Os caminhos, na ordem do manifesto: crw (neste computador, grátis),
Exa grátis, context.dev e Firecrawl (pagos, de reserva) e, por último, o conversor próprio.
Com o defuddle instalado (opcional), o crw busca a página e o defuddle extrai o texto do HTML; fica a
leitura do defuddle quando ela não perdeu texto perto da do crw (`_com_defuddle`).

Um caminho vale quando o que ele trouxe é uma leitura: não é página de erro, de login nem só o menu
(`fetch_source.nao_leitura`), não veio cortado e, quando há o HTML para comparar, trouxe pelo menos
metade das palavras da página (`fetch_source.conferir_tamanho`). Leitura recusada passa para o
caminho seguinte. Leitura menor que o HTML faz esperar fica, marcada como parcial.

  ler(url, html=None)   html: os bytes do HTML já baixado; None = este módulo baixa; False = não veio
  para_markdown(res)    o texto e a tabela "## Captura"
  nome_do_arquivo(res)

usage: ler.py URL [--markdown]     mostra o resultado, sem gravar nada
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402
from conectores.web import leitores as L  # noqa: E402

NOME = Path(__file__).resolve().parent.name
ETAPA = "texto"


def _F():
    """A captura, importada na hora: as réguas de julgamento e o conversor próprio moram lá.
    Os leitores moram ao lado, em `leitores.py` (`L`), e os testes trocam cada um por nome."""
    import fetch_source
    return fetch_source


# ---------------------------------------------------------------- julgar uma leitura
def julgar(texto: str | None, html, minimo: int = 200) -> tuple[str, str]:
    """("ok" | "parcial" | "recusada", motivo). `html`: bytes da página, ou None/False sem comparação."""
    F = _F()
    if not texto or len(texto.strip()) < minimo:
        return "recusada", "veio vazio ou curto demais"
    corte = L.exa_cortado(texto)
    if corte is not None:
        return "recusada", f"veio cortado no caractere {corte}"
    motivo = F.nao_leitura(texto)
    if motivo:
        return "recusada", motivo
    if html:
        tamanho = F.conferir_tamanho(texto, html)
        if not tamanho["completa"]:
            return "parcial", tamanho["motivo_incompleta"]
    fim = F.termina_no_meio(texto)
    if fim:
        return "parcial", (f"o texto termina no meio de uma frase (\"{fim}\"): veio só o começo; "
                           "a página pode ser fechada para assinantes.")
    return "ok", ""


# ---------------------------------------------------------------- caminhos
class NaoExiste(Exception):
    """A página não existe (404, 410): nenhum outro leitor vai achar, e os de reserva custam."""


# Cada leitor devolve (texto | None, motivo de não ter texto, números para a tabela de captura).
def _crw(url: str, html, regras: dict) -> tuple[str | None, str, dict]:
    F = _F()
    espera = int(regras.get("crw_espera_segundos", 120))
    duas = L.via_crw_leituras(url, espera=espera, com_html=L.defuddle_disponivel())
    if duas and duas.get("bloqueio"):
        return None, f"o site barrou a leitura ({duas['bloqueio']})", {}
    d = duas["principal"] if duas else L.via_crw(url, espera=espera)
    if not d:
        return None, "o crw não respondeu", {}
    if d.get("status") in (404, 410):
        raise NaoExiste(f"a página não existe (o site respondeu {d['status']})")
    if isinstance(d.get("status"), int) and d["status"] >= 400:
        return None, f"a página respondeu {d['status']}", {}
    bloqueio = next((a for a in d.get("avisos", []) if L._CRW_BLOQUEIO_RE.search(a)), None)
    if bloqueio:
        return None, f"o site barrou a leitura ({bloqueio})", {}
    numeros = {"modo": "conteúdo principal", "renderizado": d.get("renderizado") or "http"}
    # O corte de "conteúdo principal" às vezes leva o corpo junto (uma discussão, uma lista de comentários).
    # Sinal: pouco texto corrido perto do que o HTML tem. Aí pede a página inteira e fica com ela só se
    # trouxer bem mais texto corrido; senão o corte estava certo (o HTML é que tinha menu demais).
    prosa = F._palavras_de_prosa(d["texto"])
    if duas:
        # As duas leituras vieram: a página inteira sem os menus é a régua. Se ela tem bem mais texto
        # corrido que o corte (comentários, notas de rodapé, respostas), fica ela. Senão o corte estava
        # certo, e não é preciso comparar com o HTML: a comparação já foi feita com a página inteira.
        limpa = duas.get("limpa")
        if not limpa:
            return d["texto"], "", numeros
        if F._palavras_de_prosa(limpa["texto"]) >= prosa * float(regras.get("crw_limpa_vezes", 1.25)):
            texto, numeros = limpa["texto"], {"modo": "página inteira, sem os menus", "conferida": "com a página inteira",
                                              "renderizado": limpa.get("renderizado") or "http"}
        else:
            texto, numeros = d["texto"], dict(numeros, conferida="com a página inteira")
        return _com_defuddle(url, duas.get("html"), texto, numeros, regras)
    # Sem o modo de duas leituras (crw antigo): a regra de antes, pela linha de comando.
    base = F._palavras(F.html_to_text(html)[0]) if html else 0
    if base >= F._HTML_MINIMO and prosa < base * float(regras.get("crw_prosa_minima_do_html", 0.5)):
        inteira = L.via_crw(url, raw=True, espera=espera)
        if inteira and F._palavras_de_prosa(inteira["texto"]) >= prosa * float(regras.get("crw_inteira_vezes", 2)):
            return inteira["texto"], "", {"modo": "página inteira", "renderizado": inteira.get("renderizado") or "http"}
    return d["texto"], "", numeros


def _com_defuddle(url: str, html: str | None, texto: str, numeros: dict, regras: dict) -> tuple[str, str, dict]:
    """A leitura do crw, ou a do defuddle sobre o mesmo HTML quando ele está instalado e não perdeu texto.

    O defuddle limpa melhor (tira rodapé de site, aplica regra por site), mas às vezes fica só com um
    pedaço (num fórum, a pergunta e a primeira resposta). A leitura do crw é a régua: o defuddle só fica
    se tiver quase todo o texto corrido dela (`defuddle_minimo_do_crw`) e passar no mesmo julgamento."""
    F = _F()
    if not html or not L.defuddle_disponivel():
        return texto, "", numeros
    d = L.via_defuddle(html, url, espera=int(regras.get("defuddle_espera_segundos", 60)))
    if not d:
        return texto, "", dict(numeros, extrator="crw (o defuddle não devolveu texto)")
    minimo = F._palavras_de_prosa(texto) * float(regras.get("defuddle_minimo_do_crw", 0.85))
    if F._palavras_de_prosa(d["texto"]) < minimo:
        return texto, "", dict(numeros, extrator="crw (o defuddle trouxe menos texto)")
    if julgar(d["texto"], False, int(regras.get("texto_minimo_caracteres", 200)))[0] != "ok":
        return texto, "", dict(numeros, extrator="crw (a leitura do defuddle não passou)")
    extrator = "defuddle" + (f", regra do site: {d['regra']}" if d["regra"] else "")
    ficha = {k: d[k] for k in ("titulo", "autor", "data") if d[k]}
    return d["texto"], "", dict(numeros, modo="extraído do HTML pelo defuddle", extrator=extrator, _ficha=ficha)


def _texto_de(nome_da_funcao: str):
    def leitor(url: str, html, regras: dict) -> tuple[str | None, str, dict]:
        texto = getattr(L, nome_da_funcao)(url)
        return (texto, "", {}) if texto else (None, "não devolveu a página", {})
    return leitor


def _stdlib(url: str, html, regras: dict) -> tuple[str | None, str, dict]:
    if not html:
        return None, "sem o HTML da página para converter", {}
    return _F().html_to_text(html)[0], "", {}


LEITORES = {"crw": _crw, "exa (grátis)": _texto_de("via_exa_keyless"), "context-dev": _texto_de("via_context_dev"),
            "firecrawl": _texto_de("via_firecrawl"), "stdlib-html": _stdlib}


# ---------------------------------------------------------------- ler
def ler(url: str, html=None) -> dict:
    F = _F()
    man = N.carregar_manifesto(NOME)
    regras = man.get("regras", {})
    minimo = int(regras.get("texto_minimo_caracteres", 200))
    res = N.novo_resultado(NOME, url)
    res[NOME] = {"recusada": None}
    recusa = F.secret_in_url(url) or F.host_problem(url)
    if recusa:  # o crw lê o endereço que recebe, inclusive deste computador: a recusa é aqui
        N.etapa(res, ETAPA, "falhou", motivo=f"URL recusada: {recusa}")
        return res
    if html is None:  # chamado sozinho (doctor, linha de comando): baixa o HTML para ter com o que comparar
        try:
            corpo, tipo, _ = F.http_get(url)
            html = corpo if "html" in tipo.lower() or corpo.lstrip()[:1] == b"<" else False
        except Exception:
            html = False
    if html:
        res["titulo"] = F.html_to_text(html)[1]

    algum_texto = False
    for c in N.caminhos(man, ETAPA):
        caminho = c["caminho"]
        if caminho == "stdlib-html" and algum_texto:
            N.tentativa(res, ETAPA, caminho, "pulou", "um leitor já tinha devolvido texto")
            continue
        try:
            texto, motivo, numeros = LEITORES[caminho](url, html, regras)
        except NaoExiste as e:
            N.tentativa(res, ETAPA, caminho, "falhou", str(e))
            N.etapa(res, ETAPA, "falhou", caminho, str(e))
            res[NOME]["nao_existe"] = True
            return res
        except Exception as e:  # um leitor que quebra não derruba os outros
            texto, motivo, numeros = None, f"{type(e).__name__}: {e}", {}
        if not texto:  # cada leitor confere sozinho o que precisa; o manifesto diz o que faltou
            falta = N.requisitos(c)
            N.tentativa(res, ETAPA, caminho, "pulou" if falta else "falhou", falta or motivo)
            continue
        algum_texto = True
        ficha = numeros.pop("_ficha", {})  # título, autor e data que o extrator achou na página
        conferida = caminho == "stdlib-html" or bool(numeros.get("conferida"))  # já comparada com a página
        estado, motivo = julgar(texto, False if conferida else html, minimo)
        if estado == "ok":
            N.tentativa(res, ETAPA, caminho, "ok")
            res.update(ok=True, texto=texto, de_onde=caminho)
            res.update({k: v for k, v in ficha.items() if k != "titulo" or not res["titulo"]})
            N.etapa(res, ETAPA, "ok", caminho, palavras=F._palavras(texto), **numeros)
            return res
        if estado == "parcial":
            # É uma leitura, só menor que o HTML faz esperar (muitas vezes o HTML é que tem menu demais).
            # Para aqui, dita como parcial: outro leitor traria o mesmo corpo, e os de reserva são pagos.
            N.tentativa(res, ETAPA, caminho, "ok", motivo)
            res.update(ok=True, texto=texto, de_onde=caminho)
            res.update({k: v for k, v in ficha.items() if k != "titulo" or not res["titulo"]})
            N.etapa(res, ETAPA, "parcial", caminho, motivo, palavras=F._palavras(texto), **numeros)
            return res
        N.tentativa(res, ETAPA, caminho, "falhou", motivo)
        if res[NOME]["recusada"] is None:  # a primeira leitura recusada: a captura ainda tenta o espelho da documentação
            res[NOME]["recusada"] = {"texto": texto, "caminho": caminho, "motivo": motivo}

    recusada = res[NOME]["recusada"]
    N.etapa(res, ETAPA, "falhou", recusada["caminho"] if recusada else None,
            recusada["motivo"] if recusada else "nenhum caminho devolveu a página")
    return res


# ---------------------------------------------------------------- markdown para o raw/
def para_markdown(res: dict) -> str:
    linhas = [res["texto"].rstrip(), "", "## Captura", "", "| Etapa | Estado | Caminho | Observação |", "|---|---|---|---|"]
    for nome, e in res["etapas"].items():
        obs = e.get("motivo") or ", ".join(f"{k}: {v}" for k, v in (e.get("numeros") or {}).items())
        linhas.append(f"| {nome} | {e['estado']} | {e.get('caminho') or '-'} | {obs or '-'} |")
    return "\n".join(linhas).rstrip() + "\n"


def nome_do_arquivo(res: dict) -> str:
    return _F().default_name(res["url"], res.get("titulo") or "")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Lê uma página e mostra o resultado (sem gravar nada).")
    ap.add_argument("url")
    ap.add_argument("--markdown", action="store_true", help="mostra o markdown que iria para o raw/")
    a = ap.parse_args()
    r = ler(a.url)
    if a.markdown and r["ok"]:
        print(para_markdown(r))
    else:
        print(json.dumps({k: v for k, v in r.items() if k not in ("texto", NOME)}, ensure_ascii=False, indent=2))
