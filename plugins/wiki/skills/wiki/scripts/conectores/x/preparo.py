"""Preparo do X: a autorização dos salvos e curtidas, o chat das DMs, o Gmail e a caixa do post isca."""
from __future__ import annotations

from conectores import nucleo as N
from conectores import preparo as P

ITEM_X = "autorização do X (salvos e curtidas)"
ITEM_CHAT = "chat do X (ler a DM do post isca)"
ITEM_GMAIL = "Gmail (ler o e-mail do post isca)"
ITEM_CAIXA = "caixa de e-mail do post isca"


def _autorizacao(ao_vivo: bool) -> dict:
    if not N.segredo("X_CLIENT_ID"):
        return P.item(ITEM_X, "opcional", "falta o app do X (X_CLIENT_ID)",
                      "crie o app no portal do X, copie o Client ID e peça ao Claude para guardar (LEIAME do x)")
    if not N.segredo("X_OAUTH_TOKEN"):
        return P.item(ITEM_X, "falta", "o app existe, mas o X ainda não foi autorizado",
                      "peça ao Claude para rodar `conectores/x/entrada.py autorizar` e permita no navegador")
    if not ao_vivo:
        return P.item(ITEM_X, "ok", "autorização guardada (sem testar)")
    from conectores.x import entrada as E
    try:
        usuario = E.eu().get("username", "")
        return P.item(ITEM_X, "ok", f"funcionando, como @{usuario}" if usuario else "funcionando")
    except SystemExit:
        return P.item(ITEM_X, "falta", "a autorização guardada não é válida",
                      "peça ao Claude para rodar `conectores/x/entrada.py autorizar` e permita no navegador")
    except Exception as e:  # noqa: BLE001
        if P.recusou(e):
            return P.item(ITEM_X, "vencida", "o X recusou a autorização guardada",
                          "peça ao Claude para rodar `conectores/x/entrada.py autorizar` e permita no navegador")
        return P.item(ITEM_X, "sem_teste", f"não deu para testar agora ({type(e).__name__})")


def _chat() -> dict:
    from conectores.x import chat
    falta = chat.pronto()
    if not falta:
        return P.item(ITEM_CHAT, "ok", "destravado")
    estado = "falta" if N.ligado("x", "isca.ler_dm") else "opcional"
    return P.item(ITEM_CHAT, estado, falta, "veja o LEIAME do x, seção do post isca")


def _gmail(ao_vivo: bool) -> dict:
    ligado = N.ligado("x", "isca.cadastrar_email")
    if not N.segredo("GMAIL_OAUTH_TOKEN"):
        return P.item(ITEM_GMAIL, "falta" if ligado else "opcional", "o Gmail ainda não foi autorizado",
                      "peça ao Claude para rodar `conectores/x/isca.py --autorizar-gmail` e permita no navegador")
    if not ao_vivo:
        return P.item(ITEM_GMAIL, "ok", "autorização guardada (sem testar)")
    from conectores.x import isca
    try:
        isca._gmail("/profile")
        return P.item(ITEM_GMAIL, "ok", "funcionando")
    except Exception as e:  # noqa: BLE001
        if P.recusou(e):
            return P.item(ITEM_GMAIL, "vencida", "o Google recusou a autorização guardada do Gmail",
                          "peça ao Claude para rodar `conectores/x/isca.py --autorizar-gmail` e permita no navegador")
        return P.item(ITEM_GMAIL, "sem_teste", f"não deu para testar agora ({type(e).__name__})")


def _caixa() -> dict:
    from conectores.x import caixa
    falta = caixa.pronta()
    if not falta:
        return P.item(ITEM_CAIXA, "ok", "configurada")
    estado = "falta" if N.ligado("x", "isca.cadastrar_email") else "opcional"
    return P.item(ITEM_CAIXA, estado, falta, "docs/tecnicas/caixa-de-email-do-agente.md")


def conferir(ao_vivo: bool = True) -> list[dict]:
    return [_autorizacao(ao_vivo), _chat(), _gmail(ao_vivo), _caixa()]
