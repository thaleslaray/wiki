"""Preparo do GitHub: o `gh` conectado sobe o limite e abre os repositórios privados (opcional)."""
from __future__ import annotations

from conectores import preparo as P

ITEM = "gh conectado (privados e 5.000 pedidos por hora)"


def conferir(ao_vivo: bool = True) -> list[dict]:
    logado = P.programa_logado("gh", ["auth", "status"]) if ao_vivo else None
    if logado:
        return [P.item(ITEM, "ok", "conectado")]
    if logado is None and ao_vivo:
        return [P.item(ITEM, "opcional", "o programa gh não está instalado (o conector roda sem ele)",
                       "instale o gh e rode `gh auth login` para abrir os seus repositórios privados")]
    if not ao_vivo:
        return [P.item(ITEM, "sem_teste", "não testado (sem rede)")]
    return [P.item(ITEM, "opcional", "o gh não está conectado (o conector roda sem ele)", "rode `gh auth login`")]
