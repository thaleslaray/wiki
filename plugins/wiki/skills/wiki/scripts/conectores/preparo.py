"""O preparo: confere, antes de usar, o que cada conector precisa (programa, chave, autorização, extensão).

Parte comum a todos (pelo manifesto) mais a parte própria de cada conector, quando ele tem um `preparo.py`
na pasta com a função `conferir(ao_vivo: bool) -> list[dict]`. Cada item:

    {"item": "o que é", "estado": ESTADO, "detalhe": "o que se viu", "como": "o passo para resolver"}

Estados:
    ok          pronto e, quando dá para testar, funcionando de verdade
    falta       precisa do dono antes de usar (ou a parte foi ligada e não funciona)
    vencida     estava pronta e deixou de funcionar (autorização revogada ou vencida)
    opcional    não está pronto, mas o conector funciona sem: melhora ou abre uma parte nova
    sem_teste   existe, mas não deu para testar agora (sem rede, serviço fora do ar)

Nunca mostra o valor de uma chave. O teste ao vivo só lê (quem é você, um perfil, uma lista curta).
"""
from __future__ import annotations

import importlib
import shutil
import subprocess
import urllib.error

from conectores import nucleo as N

PRECISA_DO_DONO = ("falta", "vencida")


def item(nome: str, estado: str, detalhe: str = "", como: str = "") -> dict:
    return {"item": nome, "estado": estado, "detalhe": detalhe, "como": como}


def erro_de_rede(e: BaseException) -> bool:
    return isinstance(e, (urllib.error.URLError, TimeoutError, ConnectionError)) and not isinstance(e, urllib.error.HTTPError)


def recusou(e: BaseException) -> bool:
    """O serviço respondeu e disse não (400/401/403): a autorização não vale mais."""
    return isinstance(e, urllib.error.HTTPError) and e.code in (400, 401, 403)


def do_manifesto(nome: str) -> list[dict]:
    """O que o manifesto diz: etapas sem nenhum caminho pronto, reservas pagas e programas que melhoram."""
    man = N.carregar_manifesto(nome)
    itens = []
    for etapa, caminhos in man.get("etapas", {}).items():
        prontos = [c for c in caminhos if N.requisitos(c) is None]
        if not prontos:
            falta = N.requisitos(caminhos[0]) if caminhos else "nenhum caminho"
            itens.append(item(f"ler: {etapa}", "falta", falta,
                              f"instale ou guarde o que falta para o caminho {caminhos[0]['caminho']}" if caminhos else ""))
            continue
        itens.append(item(f"ler: {etapa}", "ok", f"pelo caminho {prontos[0]['caminho']}"))
        for c in caminhos:
            motivo = N.requisitos(c)
            if motivo:
                itens.append(item(f"ler: {etapa}, reserva {c['caminho']}", "opcional", motivo,
                                  f"só se quiser a reserva ({c.get('custo', '')})"))
        for prog, tem in N.opcionais(prontos[0]).items():
            if not tem:
                itens.append(item(f"ler: {etapa}, programa {prog}", "opcional", "não instalado (o caminho roda sem ele)",
                                  f"instale o {prog} para melhorar (veja o LEIAME do conector)"))
    for tipo, c in man.get("entrada", {}).items():
        motivo = N.requisitos(c)
        if motivo:
            itens.append(item(f"entrada: {tipo}", "opcional", motivo, c.get("ganho", "")))
    return itens


def conferir(nome: str, ao_vivo: bool = True) -> list[dict]:
    """Os itens de um conector: os do manifesto e os da parte própria dele, se houver."""
    itens = do_manifesto(nome)
    if (N.AQUI / nome / "preparo.py").exists():
        try:
            mod = importlib.import_module(f"conectores.{nome}.preparo")
            itens += mod.conferir(ao_vivo)
        except Exception as e:  # o preparo nunca quebra: o defeito vira um item
            itens.append(item("preparo do conector", "sem_teste", f"o preparo deste conector falhou: {type(e).__name__}"))
    return itens


def programa_logado(prog: str, args: list[str], ok_se: str | None = None, timeout: int = 20) -> bool | None:
    """Roda `prog args`; True se saiu bem (e, com ok_se, se o texto aparece), None se o programa não existe."""
    caminho = shutil.which(prog)
    if not caminho:
        return None
    try:
        r = subprocess.run([caminho, *args], capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
    except (subprocess.TimeoutExpired, OSError):
        return False
    if r.returncode != 0:
        return False
    return ok_se is None or ok_se in (r.stdout + r.stderr)
