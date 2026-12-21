"""Preparo do Telegram: o login das Mensagens salvas (a sessão da Telethon no cofre)."""
from __future__ import annotations

import shutil

from conectores import nucleo as N
from conectores import preparo as P

ITEM = "login do Telegram (Mensagens salvas)"
COMO = ("se usa o Grid, peça \"importa o Telegram do Grid\"; senão, rode num terminal "
        "`conectores/telegram/entrada.py autorizar` e digite o número e o código")


def conferir(ao_vivo: bool = True) -> list[dict]:
    if not shutil.which("uv"):
        return [P.item(ITEM, "opcional", "falta o uv, que roda a Telethon", "instale o uv: https://docs.astral.sh/uv/")]
    if not (N.segredo("TELEGRAM_API_ID") and N.segredo("TELEGRAM_API_HASH") and N.segredo("TELEGRAM_SESSAO")):
        return [P.item(ITEM, "falta", "o Telegram ainda não foi ligado", COMO)]
    if not ao_vivo:
        return [P.item(ITEM, "ok", "sessão guardada (sem testar)")]
    from conectores.telegram import entrada as E
    try:
        d = E.ponte("conferir", timeout=120)
    except E.Recusa as r:
        return [P.item(ITEM, "vencida" if r.tipo == "autorizar" else "sem_teste", r.motivo, COMO if r.tipo == "autorizar" else "")]
    except Exception as e:  # noqa: BLE001
        return [P.item(ITEM, "sem_teste", f"não deu para testar agora ({type(e).__name__})")]
    if d.get("ok"):
        return [P.item(ITEM, "ok", "funcionando")]
    return [P.item(ITEM, "vencida", "a sessão do Telegram não vale mais", COMO)]
