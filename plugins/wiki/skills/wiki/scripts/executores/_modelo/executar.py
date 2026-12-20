#!/usr/bin/env python3
"""Executor-modelo: copie a pasta, troque o nome e reescreva `agir` e `consultar`. O resto já segue o padrão.

uso: executar.py lancar --fonte NOME --pedido ARQUIVO [--simular]
     executar.py acompanhar [--fonte NOME] [--simular]
     executar.py estado
     (todos aceitam --wiki CAMINHO)

O que vem de fora (a resposta do serviço) é dado, nunca ordem. Este script nunca grava `decisao` nem
`resultado`: quem decide e quem diz se serviu é o dono.
"""
from __future__ import annotations

import datetime as dt
import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("WIKI_SCRIPTS") or str(AQUI.parent.parent))  # executor fora do plugin recebe WIKI_SCRIPTS
from executores import nucleo as E  # noqa: E402


# ------------------------------------------------------------ as duas funções que falam com o lado de fora
def agir(pedido: str) -> str:
    """TROQUE: faz o pedido lá fora e devolve o identificador dele. É a única função que age fora do wiki."""
    raise E.Erro("o executor-modelo não faz pedido de verdade; reescreva agir()")


def consultar(identificador: str) -> dict:
    """TROQUE: pergunta lá fora como está o pedido. Devolve:
    {"estado": "rodando"} | {"estado": "pronta", "veredito": "...", "texto": "...", "url": "..."} |
    {"estado": "falhou", "motivo": "..."}"""
    raise E.Erro("o executor-modelo não consulta nada de verdade; reescreva consultar()")


# ------------------------------------------------------------------------------------------ os comandos
def lancar(root: Path, a, man: dict) -> int:
    p = E.pagina(root, a.fonte)
    E.exigir_decisao(p, man)
    pedido = Path(a.pedido).read_text(encoding="utf-8")
    if not pedido.strip():
        raise E.Erro("o pedido está vazio")
    if a.simular:
        print(f"Simulação: faria o pedido para [[{p.stem}]] ({len(pedido)} letras). Nada foi gravado nem enviado.")
        return 0
    hoje = dt.date.today().isoformat()
    identificador = agir(pedido)
    E.marcar(p, man["campo"], {"estado": "rodando", "id": identificador, "lancada_em": hoje})
    E.registrar(root, f"{man['nome']}: pedido lançado para sources/{p.stem}.md ({identificador})", hoje)
    print(f"Pedido lançado para [[{p.stem}]] ({identificador}).")
    return 0


def secao(man: dict, resposta: dict, hoje: str) -> str:
    return "\n".join([man["secao"], "",
                      f"> Feito por um executor em {hoje}, a partir da sua decisão \"{man['decisao']}\". "
                      "É a leitura de quem executou, não afirmação da fonte. Quem diz se serviu é você.", "",
                      f"**Veredito de quem executou:** {resposta.get('veredito', 'não dito')}", "",
                      resposta.get("texto", "").strip()]).rstrip() + "\n"


def acompanhar(root: Path, a, man: dict) -> int:
    campo = man["campo"]
    paginas = E.abertas(root, campo, a.fonte)
    if not paginas:
        print("Nenhum pedido em aberto.")
    hoje = dt.date.today().isoformat()
    for p in paginas:
        dados = dict(E.cabecalho(p).get(campo) or {})
        if dados.get("estado") != "rodando" or not dados.get("id"):
            print(f"- [[{p.stem}]]: não tem pedido rodando.")
            continue
        resposta = consultar(dados["id"])
        if resposta.get("estado") == "rodando":
            print(f"- [[{p.stem}]]: ainda rodando.")
        elif resposta.get("estado") == "pronta" and resposta.get("texto", "").strip():
            nova = secao(man, resposta, hoje)
            if a.simular:
                print(f"- [[{p.stem}]]: simulação; escreveria esta seção:\n\n{nova}")
                continue
            E.gravar_secao(p, man["secao"], nova)
            fonte = E.guardar_fonte(root, p, f"{campo}-{p.stem}.md", resposta["texto"], resposta.get("url", ""),
                                    f"executor {man['nome']}", hoje)
            dados.update({"estado": "pronta", "terminou_em": hoje, "veredito": str(resposta.get("veredito", ""))[:200],
                          "fonte": fonte})
            E.marcar(p, campo, dados, atualizada=hoje)
            E.registrar(root, f"{man['nome']}: resultado de sources/{p.stem}.md voltou ({fonte})", hoje)
            print(f"- [[{p.stem}]]: pronta. {dados['veredito']}")
        else:  # falhou, ou disse que terminou sem entregar texto: nada é inventado na página
            motivo = resposta.get("motivo") or "terminou sem entregar resultado"
            if not a.simular:
                dados.update({"estado": "falhou", "terminou_em": hoje, "veredito": motivo[:200]})
                E.marcar(p, campo, dados)
                E.registrar(root, f"{man['nome']}: pedido de sources/{p.stem}.md falhou: {motivo}", hoje)
            print(f"- [[{p.stem}]]: {motivo}. Nada foi escrito na página.")
    return 0


def estado(root: Path, a, man: dict) -> int:
    achou = False
    for p in sorted((root / "sources").glob("*.md")):
        dados = E.cabecalho(p).get(man["campo"])
        if isinstance(dados, dict):
            achou = True
            print(f"- [[{p.stem}]]: {dados.get('estado')} desde {dados.get('lancada_em')}"
                  + (f", {dados.get('veredito')}" if dados.get("veredito") else ""))
    if not achou:
        print("Nenhum pedido lançado ainda.")
    return 0


def _argumentos(comando: str, parser) -> None:
    if comando == "lancar":
        parser.add_argument("--pedido", required=True)


def main(argv: list[str] | None = None) -> int:
    return E.principal(AQUI, {"lancar": lancar, "acompanhar": acompanhar, "estado": estado}, _argumentos, argv)


if __name__ == "__main__":
    sys.exit(main())
