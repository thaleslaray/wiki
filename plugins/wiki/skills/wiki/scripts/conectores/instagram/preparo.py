"""Preparo do Instagram: o Chrome pronto para ler os salvos (opencli e a extensão ligada)."""
from __future__ import annotations

from conectores import nucleo as N
from conectores import preparo as P

ITEM = "Chrome para os salvos do Instagram (opencli e extensão)"


def conferir(ao_vivo: bool = True) -> list[dict]:
    ligado = N.ligado("instagram", "salvos.ler_pelo_chrome")
    if not ligado:
        return [P.item(ITEM, "opcional", "a leitura dos salvos pelo Chrome está desligada",
                       "veja o LEIAME do instagram: ela vai contra os termos do Instagram e só liga com o seu sim")]
    if not ao_vivo:
        return [P.item(ITEM, "ok", "ligada (sem testar)")]
    from conectores.instagram import entrada as E
    p = E.ponte()
    if p.get("ok"):
        return [P.item(ITEM, "ok", "o Chrome responde e a extensão está ligada")]
    return [P.item(ITEM, "falta", p.get("motivo", ""),
                   "abra o Chrome logado no Instagram e confira a extensão OpenCLI em chrome://extensions")]
