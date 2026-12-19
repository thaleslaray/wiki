#!/usr/bin/env python3
"""Conector-modelo: lê um item de example.com. Copie a pasta, troque o nome e siga ../CLAUDE.md.

O que o `fetch_source.py` e o `doctor.py` esperam deste arquivo:
  ler(url) -> dict            o resultado do núcleo (N.novo_resultado), com o estado de cada etapa
  para_markdown(res) -> str   o texto que vai para raw/, terminando na tabela "## Captura"
  nome_do_arquivo(res) -> str o nome do arquivo em raw/, sem extensão: minúsculas, números, hífen

usage: ler.py URL [--markdown]     mostra o resultado, sem gravar nada
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from conectores import nucleo as N  # noqa: E402

NOME = Path(__file__).resolve().parent.name  # o nome do conector é o nome da pasta
API = "https://example.com/api/item"


def item_id(url: str) -> str | None:
    m = re.search(r"/item/(\d+)", url)
    return m.group(1) if m else None


# ---------------------------------------------------------------- caminhos: um leitor por caminho do manifesto
# Cada leitor devolve {"id", "texto", "titulo", "autor", "data"} ou None. Toda a rede passa por N.abrir / N.json_de:
# é o que os testes trocam por respostas gravadas.
def _api_publica(iid: str) -> dict | None:
    return N.json_de(f"{API}/{iid}")


def _servico_pago(iid: str) -> dict | None:
    chave = N.segredo("CHAVE_DO_SERVICO_PAGO")  # nunca imprimir, nunca pôr em mensagem de erro
    return N.json_de(f"https://pago.example.com/v1/item/{iid}", {"Authorization": f"Bearer {chave}"})


LEITORES = {"api-publica": _api_publica, "servico-pago": _servico_pago}


# ---------------------------------------------------------------- ler
def ler(url: str) -> dict:
    man = N.carregar_manifesto(NOME)
    minimo = man.get("regras", {}).get("texto_minimo_caracteres", 1)
    res = N.novo_resultado(NOME, url)
    iid = item_id(url)
    if not iid:
        N.etapa(res, "texto", "falhou", motivo="link sem /item/<número>")
        return res

    # etapa "texto": tenta os caminhos na ordem do manifesto e para no primeiro que entrega o item certo
    ultimo = None
    for c in N.caminhos(man, "texto"):
        ultimo = c["caminho"]
        falta = N.requisitos(c)
        if falta:
            N.tentativa(res, "texto", ultimo, "pulou", falta)
            continue
        dados = LEITORES[ultimo](iid)
        texto = ((dados or {}).get("texto") or "").strip()
        if not dados or str(dados.get("id")) != iid or len(texto) < minimo:  # "deu certo" tem regra, não é só "respondeu"
            N.tentativa(res, "texto", ultimo, "falhou", "não devolveu este item")
            continue
        N.tentativa(res, "texto", ultimo, "ok")
        res.update(ok=True, de_onde=ultimo, texto=texto, titulo=dados.get("titulo") or f"Item {iid}",
                   autor=dados.get("autor") or "", data=dados.get("data") or "")
        res[NOME] = {"id": iid}  # o que é só desta fonte fica numa chave com o nome do conector
        N.etapa(res, "texto", "ok", ultimo, caracteres=len(texto))
        break
    else:
        N.etapa(res, "texto", "falhou", ultimo, "nenhum caminho devolveu o item")
        return res

    # Outras etapas (comentarios, imagens, video...) entram aqui, cada uma com os seus caminhos no manifesto.
    # Uma etapa que falha não derruba o resultado: registre "parcial" ou "falhou" com o motivo e siga.
    return res


# ---------------------------------------------------------------- markdown para o raw/
def para_markdown(res: dict) -> str:
    linhas = [f"# {res['titulo']}", "", f"- Autor: {res['autor']}", f"- Data: {res['data']}", f"- Link: {res['url']}",
              "", "## Texto", "", res["texto"] or "(sem texto)"]
    linhas += ["", "## Captura", "", "| Etapa | Estado | Caminho | Observação |", "|---|---|---|---|"]
    for nome, e in res["etapas"].items():
        obs = e.get("motivo") or ", ".join(f"{k}: {v}" for k, v in (e.get("numeros") or {}).items())
        linhas.append(f"| {nome} | {e['estado']} | {e.get('caminho') or '-'} | {obs or '-'} |")
    return "\n".join(linhas).rstrip() + "\n"


def nome_do_arquivo(res: dict) -> str:
    return f"{NOME.strip('_')}-{res[NOME]['id']}"


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Lê um item e mostra o resultado (sem gravar nada).")
    ap.add_argument("url")
    ap.add_argument("--markdown", action="store_true", help="mostra o markdown que iria para o raw/")
    a = ap.parse_args()
    r = ler(a.url)
    if a.markdown and r["ok"]:
        print(para_markdown(r))
    else:
        print(json.dumps({k: v for k, v in r.items() if k != "texto"}, ensure_ascii=False, indent=2))
