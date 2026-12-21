"""Ponte com o Telegram pela Telethon, rodada à parte pelo `uv run --with telethon` (a Telethon não é da
biblioteca padrão; o resto do conector é). Lê as credenciais do ambiente, nunca da linha de comando, e escreve
JSON na saída. Só lê: não envia, não apaga, não marca nada como lido.

  ler [--min-id N] [--limite N]   mensagens das "Mensagens salvas" com id maior que N (mais nova primeiro)
  conferir                        diz se a sessão ainda vale (só conecta)
  importar ARQUIVO.session        converte uma sessão em arquivo (a do Grid) em texto, para o cofre
  autorizar                       login pelo número e pelo código do Telegram, no terminal
Ambiente: TELEGRAM_API_ID, TELEGRAM_API_HASH e, para ler, TELEGRAM_SESSAO.
"""
import asyncio
import json
import os
import re
import sys

from telethon import TelegramClient
from telethon.sessions import SQLiteSession, StringSession

URL = re.compile(r"https?://[^\s<>\"')\]]+", re.I)


def _cliente(sessao):
    return TelegramClient(sessao, int(os.environ["TELEGRAM_API_ID"]), os.environ["TELEGRAM_API_HASH"])


async def ler(min_id: int, limite: int | None) -> None:
    c = _cliente(StringSession(os.environ["TELEGRAM_SESSAO"]))
    await c.connect()
    if not await c.is_user_authorized():
        print(json.dumps({"ok": False, "tipo": "autorizar", "motivo": "a sessão do Telegram não vale mais"}))
        return
    msgs = []
    async for m in c.iter_messages("me", min_id=min_id, limit=limite):
        urls = URL.findall(m.message or "")
        urls += [e.url for e in (m.entities or []) if getattr(e, "url", None)]
        wp = getattr(getattr(m, "media", None), "webpage", None)
        if getattr(wp, "url", None):
            urls.append(wp.url)
        de = ""
        if m.forward:
            ch, quem = getattr(m.forward, "chat", None), getattr(m.forward, "sender", None)
            de = (getattr(ch, "title", "") or getattr(ch, "username", "") or
                  " ".join(x for x in (getattr(quem, "first_name", ""), getattr(quem, "last_name", "")) if x) or
                  getattr(quem, "username", "") or getattr(m.fwd_from, "from_name", "") or "")
        msgs.append({"id": m.id, "data": m.date.isoformat(), "texto": m.message or "", "de": de,
                     "urls": list(dict.fromkeys(u.rstrip(".,;") for u in urls)), "encaminhada": m.fwd_from is not None})
    await c.disconnect()
    print(json.dumps({"ok": True, "mensagens": msgs}, ensure_ascii=False))


async def conferir() -> None:
    c = _cliente(StringSession(os.environ["TELEGRAM_SESSAO"]))
    await c.connect()
    ok = await c.is_user_authorized()
    await c.disconnect()
    print(json.dumps({"ok": ok}))


async def importar(arquivo: str) -> None:
    base = arquivo[:-8] if arquivo.endswith(".session") else arquivo
    c = _cliente(SQLiteSession(base))
    await c.connect()
    ok = await c.is_user_authorized()
    texto = StringSession.save(c.session) if ok else None
    await c.disconnect()
    print(json.dumps({"ok": ok, "sessao": texto}))


async def autorizar() -> None:
    c = _cliente(StringSession())
    await c.start()  # pede o número e o código no terminal
    print(json.dumps({"ok": True, "sessao": StringSession.save(c.session)}))
    await c.disconnect()


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["ler"]:
        min_id = int(a[a.index("--min-id") + 1]) if "--min-id" in a else 0
        limite = int(a[a.index("--limite") + 1]) if "--limite" in a else None
        asyncio.run(ler(min_id, limite))
    elif a[:1] == ["conferir"]:
        asyncio.run(conferir())
    elif a[:1] == ["importar"]:
        asyncio.run(importar(a[1]))
    elif a[:1] == ["autorizar"]:
        asyncio.run(autorizar())
    else:
        print(__doc__)
        sys.exit(2)
