#!/usr/bin/env python3
"""Os salvos antigos do Instagram pela exportação oficial da Meta: nenhum pedido ao Instagram, nenhum risco.

O dono pede na Central de Contas: Suas informações e permissões > Exportar suas informações > Instagram >
Personalizar: só "Salvos", formato JSON. Chega um ZIP com `your_instagram_activity/saved/saved_posts.json`
(e `saved_collections.json`). Este script lê o ZIP, a pasta descompactada ou o JSON e devolve os links, do
salvo mais recente ao mais antigo, com a data em que o dono salvou (a API não dá essa data).

Dois formatos conhecidos (pesquisa de 20/12/2026; os rótulos podem vir no idioma da conta):
  antigo: {"saved_saved_media": [{"title": "autor", "string_map_data": {"Saved on": {"href", "timestamp"}}}]}
  novo:   [{"timestamp": ..., "label_values": [{"label": "URL", "href": ...}, ...]}]

  ler(caminho) -> [{"codigo", "url", "autor", "salvo_em"}]
  exportacao.py importar CAMINHO [--wiki W] [--lista ARQ] [--marcar]
      --lista grava os links para o `fetch_source.py --lista`; --marcar lembra todos como vistos (a rodada da
      noite não traz de novo)
"""
from __future__ import annotations

import datetime as dt
import io
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

CODIGO_RE = re.compile(r"instagram\.com/(?:[^/]+/)?(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)")


def _json_do_caminho(caminho: Path) -> object:
    if caminho.is_dir():
        achados = sorted(caminho.rglob("saved_posts.json"))
        if not achados:
            raise FileNotFoundError(f"não achei saved_posts.json dentro de {caminho}")
        return json.loads(achados[0].read_text(encoding="utf-8"))
    if caminho.suffix.lower() == ".zip":
        with zipfile.ZipFile(caminho) as z:
            nomes = [n for n in z.namelist() if n.endswith("saved_posts.json")]
            if not nomes:
                raise FileNotFoundError("o ZIP não tem saved_posts.json: na exportação, marque \"Salvos\" e o formato JSON")
            return json.load(io.TextIOWrapper(z.open(nomes[0]), encoding="utf-8"))
    return json.loads(caminho.read_text(encoding="utf-8"))


def _itens(dados: object) -> list[dict]:
    if isinstance(dados, dict):
        for chave in ("saved_saved_media", "saved_media"):
            if isinstance(dados.get(chave), list):
                return dados[chave]
        listas = [v for v in dados.values() if isinstance(v, list)]
        return listas[0] if listas else []
    return dados if isinstance(dados, list) else []


def _hrefs(no: object) -> list[tuple[str, int | None]]:
    """Todo par (href, timestamp) dentro de um item, onde quer que esteja (o rótulo muda com o idioma)."""
    out = []
    if isinstance(no, dict):
        if isinstance(no.get("href"), str):
            out.append((no["href"], no.get("timestamp") if isinstance(no.get("timestamp"), int) else None))
        for v in no.values():
            out += _hrefs(v)
    elif isinstance(no, list):
        for v in no:
            out += _hrefs(v)
    return out


def ler(caminho: str | Path) -> list[dict]:
    dados = _json_do_caminho(Path(caminho).expanduser())
    out, vistos = [], set()
    for it in _itens(dados):
        pares = _hrefs(it)
        ts = it.get("timestamp") if isinstance(it, dict) and isinstance(it.get("timestamp"), int) else None
        for href, t in pares:
            m = CODIGO_RE.search(href)
            if not m or m.group(1) in vistos:
                continue
            cod = m.group(1)
            vistos.add(cod)
            quando = t or ts
            autor = (it.get("title") or "") if isinstance(it, dict) else ""
            if not autor and isinstance(it, dict):
                autor = next((lv.get("value", "") for lv in it.get("label_values") or []
                              if isinstance(lv, dict) and str(lv.get("label", "")).lower() in ("username", "nome de usuário", "autor")), "")
            out.append({"codigo": cod, "url": f"https://www.instagram.com/p/{cod}/", "autor": autor,
                        "salvo_em": dt.datetime.fromtimestamp(quando).date().isoformat() if quando else ""})
            break
    out.sort(key=lambda x: x["salvo_em"], reverse=True)
    return out


def main() -> int:
    import argparse
    import wikilib as W
    from conectores.instagram import entrada as E
    ap = argparse.ArgumentParser(description="Os salvos do Instagram pela exportação oficial da Meta.")
    ap.add_argument("acao", choices=["importar"])
    ap.add_argument("caminho", help="o ZIP da exportação, a pasta descompactada ou o saved_posts.json")
    ap.add_argument("--wiki")
    ap.add_argument("--lista", help="grava os links, um por linha (para o fetch_source --lista)")
    ap.add_argument("--marcar", action="store_true", help="lembra todos como vistos: a rodada da noite não traz de novo")
    a = ap.parse_args()
    posts = ler(a.caminho)
    if a.lista:
        Path(a.lista).write_text("".join(p["url"] + "\n" for p in posts), encoding="utf-8")
    marcados = E.marcar_vistos(W.wiki_root(a.wiki), [p["codigo"] for p in posts]) if a.marcar else 0
    print(json.dumps({"ok": True, "quantos": len(posts), "marcados": marcados,
                      "mais_recente": posts[0]["salvo_em"] if posts else None,
                      "mais_antigo": posts[-1]["salvo_em"] if posts else None,
                      "lista": a.lista}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
