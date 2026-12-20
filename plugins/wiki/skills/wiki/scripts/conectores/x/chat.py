#!/usr/bin/env python3
"""Conector do X, peça do chat: ler as mensagens diretas (X Chat, cifradas de ponta a ponta) pela API.

As DMs do X saíram de `/2/dm_events` e foram para `/2/chat/*`: a API entrega os eventos cifrados e
quem decifra é a biblioteca oficial Chat XDK (`pip install chatxdk`), com as chaves do dono. As
chaves saem do X uma única vez, com o PIN do chat, e ficam no cofre do wiki (`X_CHAT_CHAVES`); o
PIN nunca é guardado. 20 PINs errados apagam as chaves no X: `destravar` tenta uma vez e para.

O Chat XDK não é da biblioteca padrão. Ele mora num ambiente à parte
(`~/.config/wiki/venv-xchat`, ou `x.chat.python` na configuração) e este arquivo o chama como
subprocesso, passando tudo pela entrada padrão; o resto do plugin segue só com a biblioteca padrão.

  chat.py pronto                   diz se dá para ler as DMs e, se não, o que falta
  chat.py destravar                lê o PIN da área de transferência, guarda as chaves e limpa
  chat.py mensagens <@ ou id>      as mensagens da conversa com uma pessoa, em JSON
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from conectores import nucleo as N  # noqa: E402
from conectores.x import entrada as E  # noqa: E402

CHAVES_NOME = "X_CHAT_CHAVES"
URL_RE = re.compile(r"https?://[^\s<>\"']+")
TEMPO = 90


def python_xdk() -> Path:
    """O Python que tem o Chat XDK instalado."""
    pedido = (N.config("x").get("chat") or {}).get("python")
    return Path(pedido).expanduser() if pedido else Path.home() / ".config" / "wiki" / "venv-xchat" / "bin" / "python"


def pronto() -> str | None:
    """None quando dá para ler as DMs; senão, a frase que diz o que falta."""
    if not python_xdk().exists():
        return f"falta o Chat XDK: crie o ambiente e rode `pip install chatxdk` (esperado em {python_xdk()})"
    if not N.segredo(CHAVES_NOME):
        return "o chat do X ainda não foi destravado: copie o PIN do chat e peça ao Claude para rodar `chat.py destravar`"
    return None


def _xdk(pedido: dict) -> dict:
    """Roda uma operação no ambiente do Chat XDK. Tudo vai pela entrada padrão, nada pela linha de comando."""
    r = subprocess.run([str(python_xdk()), "-I", str(Path(__file__).resolve()), "_xdk"], input=json.dumps(pedido),
                       capture_output=True, text=True, timeout=TEMPO, encoding="utf-8", errors="replace")
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise RuntimeError(f"o Chat XDK não respondeu: {(r.stderr or r.stdout).strip()[-200:]}")


def _iso(msec: int) -> str:
    return dt.datetime.fromtimestamp(msec / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def destravar(pin: str) -> dict:
    """Uma tentativa de tirar as chaves do X com o PIN; guarda as chaves no cofre. Nunca repete."""
    uid = E.eu()["id"]
    registro = E.api(f"/users/{uid}/public_keys")["data"][0]
    r = _xdk({"op": "destravar", "juicebox": registro["juicebox_config"], "pin": pin,
              "public_key": registro["public_key"]})
    if not r.get("ok"):
        return {**r, "limite_de_tentativas": registro["juicebox_config"].get("max_guess_count")}
    onde = N.SEG.guardar(CHAVES_NOME, json.dumps({"chaves": r["chaves"], "versao": registro["public_key_version"],
                                                  "user_id": uid}))
    return {"ok": True, "guardado_em": onde, "confere_com_o_registro": r.get("confere")}


def mensagens(participante_id: str) -> list[dict]:
    """As mensagens da conversa com uma pessoa, da mais antiga à mais nova:
    [{'de_id', 'minha', 'quando' (ISO, UTC), 'texto', 'links'}]. Só a primeira página (até 100 eventos)."""
    falta = pronto()
    if falta:
        raise RuntimeError(falta)
    guardado = json.loads(N.segredo(CHAVES_NOME))
    d = E.api(f"/chat/conversations/{participante_id}/events", {"max_results": 100})
    eventos = [e["encoded_event"] for e in d.get("data") or [] if e.get("encoded_event")]
    if not eventos:
        return []
    chaves_da_conversa = [k if isinstance(k, str) else k.get("encoded_event")
                          for k in (d.get("meta") or {}).get("conversation_key_events") or []]
    publicas = {u: E.api(f"/users/{u}/public_keys").get("data") or [] for u in {guardado["user_id"], str(participante_id)}}
    r = _xdk({"op": "decifrar", **guardado, "eventos": [k for k in chaves_da_conversa if k] + eventos, "publicas": publicas})
    if not r.get("ok"):
        raise RuntimeError(f"não decifrou a conversa: {r.get('motivo')}")
    saida = []
    for ev in r["eventos"]:
        if ev.get("type") != "Message":
            continue
        texto = (ev.get("content") or {}).get("text") or ""
        saida.append({"de_id": ev.get("sender_id", ""), "minha": ev.get("sender_id") == guardado["user_id"],
                      "quando": _iso(ev.get("created_at_msec") or 0), "texto": texto,
                      "links": [u.rstrip(".,;:!?)") for u in URL_RE.findall(texto)]})
    return sorted(saida, key=lambda m: m["quando"])


# ---------------------------------------------------------------- o lado que roda com o Chat XDK
def _lado_xdk() -> int:
    import chat_xdk as X

    p = json.loads(sys.stdin.read())
    try:
        if p["op"] == "destravar":
            chat = X.Chat(json.dumps(p["juicebox"]))
            try:
                chat.unlock(p["pin"])
            except X.InvalidPinError as e:
                print(json.dumps({"ok": False, "motivo": "PIN recusado", "detalhe": str(e)[:160], "tentativa_gasta": True}))
                return 0
            bruto = chat.export_keys()
            saida = {"ok": True, "chaves": base64.b64encode(bytes(bruto)).decode(),
                     "confere": chat.matches_registered_key(p["public_key"])}
            bruto[:] = b"\x00" * len(bruto)
            print(json.dumps(saida))
            return 0
        chat = X.Chat()
        chat.import_keys(X.ImportKeysParams(base64.b64decode(p["chaves"]), signing_key_version=p["versao"]))
        chat.set_identity(X.SetIdentityParams(p["user_id"], p["versao"]))
        chat.add_public_keys(p["publicas"])
        r = chat.decrypt_events(X.DecryptEventsParams(p["eventos"]))
        print(json.dumps({"ok": True, "eventos": [d["event"] for d in r["events"]], "erros": len(r["errors"])}, default=str))
    except Exception as e:
        print(json.dumps({"ok": False, "motivo": f"{type(e).__name__}: {e}"[:300], "tentativa_gasta": False}))
    return 0


def main() -> int:
    acao = sys.argv[1] if len(sys.argv) > 1 else "pronto"
    if acao == "_xdk":
        return _lado_xdk()
    if acao == "pronto":
        falta = pronto()
        print(falta or "pronto: dá para ler as DMs")
        return 1 if falta else 0
    if acao == "destravar":
        pin = N.SEG.ler_area_de_transferencia().strip()
        limpou = N.SEG.limpar_area_de_transferencia()
        if not pin or len(pin) > 64 or "\n" in pin:
            print("a área de transferência não tem um PIN (vazia, longa ou com várias linhas); nenhuma tentativa foi gasta")
            return 2
        r = destravar(pin)
        print(json.dumps({**r, "area_de_transferencia": "limpa" if limpou else "limpe à mão"}, ensure_ascii=False))
        return 0 if r.get("ok") else 3
    if acao == "mensagens" and len(sys.argv) > 2:
        quem = sys.argv[2].lstrip("@")
        pid = quem if quem.isdigit() else E.api(f"/users/by/username/{quem}")["data"]["id"]
        print(json.dumps(mensagens(pid), ensure_ascii=False, indent=1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
