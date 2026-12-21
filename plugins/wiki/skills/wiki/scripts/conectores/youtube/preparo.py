"""Preparo do YouTube: a autorização dos vídeos curtidos (o mesmo app do Google do Gmail)."""
from __future__ import annotations

from conectores import nucleo as N
from conectores import preparo as P

ITEM = "autorização do YouTube (vídeos curtidos)"
COMO = "peça ao Claude para rodar `conectores/youtube/entrada.py autorizar` e permita no navegador"


def conferir(ao_vivo: bool = True) -> list[dict]:
    if not (N.segredo("GMAIL_CLIENT_ID") and N.segredo("GMAIL_CLIENT_SECRET")):
        return [P.item(ITEM, "opcional", "falta o app do Google (GMAIL_CLIENT_ID e GMAIL_CLIENT_SECRET)",
                       "veja o LEIAME do youtube, seção Autorizar")]
    if not N.segredo("YOUTUBE_OAUTH_TOKEN"):
        return [P.item(ITEM, "falta", "o app existe, mas o YouTube ainda não foi autorizado", COMO)]
    if not ao_vivo:
        return [P.item(ITEM, "ok", "autorização guardada (sem testar)")]
    from conectores.youtube import entrada as E
    try:
        E.api("/channels", {"part": "id", "mine": "true"})
        return [P.item(ITEM, "ok", "funcionando")]
    except E.Recusa as r:
        estado = {"autorizar": "vencida", "desligada": "falta"}.get(r.tipo, "sem_teste")
        como = COMO if r.tipo == "autorizar" else (
            "ative a YouTube Data API v3 no projeto do Google (APIs e serviços > Biblioteca)" if r.tipo == "desligada" else "")
        return [P.item(ITEM, estado, r.motivo, como)]
    except Exception as e:  # noqa: BLE001
        return [P.item(ITEM, "sem_teste", f"não deu para testar agora ({type(e).__name__})")]
