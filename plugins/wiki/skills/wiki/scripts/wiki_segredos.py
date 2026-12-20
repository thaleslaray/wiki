#!/usr/bin/env python3
"""O cofre do wiki: guarda chaves de API e tokens no cofre do próprio sistema, sem instalar nada.

  Mac      Chaves do macOS (comando `security`), serviço "wiki", conta = nome da chave
  Windows  Gerenciador de Credenciais do Windows, alvo "wiki:NOME" (biblioteca padrão, ctypes)
  Reserva  arquivo segredos.env só do dono (0600), em ~/.config/wiki/ ou %APPDATA%\\wiki\\,
           quando o sistema não tem cofre ou o cofre não responde

Para ler, a ordem é: variável de ambiente → cofre do sistema → arquivo de reserva.
O nome de cada chave guardada fica em segredos-nomes.json (só nomes, nunca valores).

Uso (a chave nunca passa pelo chat):
  wiki_segredos.py guardar NOME --da-area-de-transferencia
                                           o dono copia a chave; o script lê a área de transferência, guarda no
                                           cofre e limpa a área de transferência (o Claude roda; não vê o valor)
  wiki_segredos.py guardar NOME            no terminal: pergunta o valor sem mostrar
  wiki_segredos.py importar ARQ.env [--so A,B]  traz chaves de um .env (sem mostrar valores)
  wiki_segredos.py listar                  nomes, onde está cada um e se existe
  wiki_segredos.py apagar NOME
  wiki_segredos.py cofre                   qual cofre este computador está usando
"""
from __future__ import annotations

import getpass
import json
import os
import platform
import re
import stat
import subprocess
import sys
from pathlib import Path


def _saida_em_utf8() -> None:
    """No Windows, com Python anterior ao 3.15, a saída usa a página de código antiga: acento e seta saem
    trocados ou derrubam o script. Passa a entrada e a saída para UTF-8, que é o que o Claude lê."""
    for nome in ("stdout", "stderr", "stdin"):
        s = getattr(sys, nome, None)
        try:
            if s is not None and (s.encoding or "").lower().replace("-", "") != "utf8":
                s.reconfigure(encoding="utf-8", **({} if nome == "stdin" else {"errors": "replace"}))
        except (AttributeError, ValueError, OSError):
            pass


_saida_em_utf8()

SERVICO = "wiki"
TEMPO = 5  # segundos: o cofre que não responde (pedido de permissão que ninguém vê) não trava a rotina
NOME_OK = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
# as chaves que o plugin conhece; `importar` sem --so traz só estas
CONHECIDAS = ("SCRAPECREATORS_API_KEY", "CONTEXT_DEV_API_KEY", "FIRECRAWL_API_KEY", "X_CLIENT_ID",
              "X_OAUTH2_CLIENT_ID", "X_CLIENT_SECRET", "GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_ADDRESS")
APELIDOS = {"X_OAUTH2_CLIENT_ID": "X_CLIENT_ID"}


def pasta() -> Path:
    if os.environ.get("WIKI_SEGREDOS_DIR"):
        return Path(os.environ["WIKI_SEGREDOS_DIR"])
    if platform.system() == "Windows":
        return Path(os.environ.get("APPDATA", Path.home())) / "wiki"
    return Path.home() / ".config" / "wiki"


# ---------------------------------------------------------------- cofres
class Arquivo:
    nome = "arquivo protegido"

    def _arq(self) -> Path:
        return pasta() / "segredos.env"

    def disponivel(self) -> bool:
        return True

    def _ler_tudo(self) -> dict:
        try:
            linhas = self._arq().read_text(encoding="utf-8").splitlines()
        except OSError:
            return {}
        dados = {}
        for linha in linhas:
            if "=" in linha and not linha.lstrip().startswith("#"):
                k, v = linha.split("=", 1)
                dados[k.strip()] = json.loads(v) if v.startswith('"') else v
        return dados

    def ler(self, nome: str) -> str | None:
        return self._ler_tudo().get(nome)

    def gravar(self, nome: str, valor: str) -> None:
        dados = self._ler_tudo()
        dados[nome] = valor
        arq = self._arq()
        arq.parent.mkdir(parents=True, exist_ok=True)
        tmp = arq.with_suffix(".tmp")
        antes = os.umask(0o077)
        try:
            tmp.write_text("".join(f"{k}={json.dumps(v)}\n" for k, v in sorted(dados.items())), encoding="utf-8")
        finally:
            os.umask(antes)
        if os.name != "nt":
            os.chmod(tmp, 0o600)
        os.replace(tmp, arq)

    def apagar(self, nome: str) -> None:
        dados = self._ler_tudo()
        if nome in dados:
            del dados[nome]
            self._arq().unlink(missing_ok=True)
            for k, v in dados.items():
                self.gravar(k, v)

    def aviso(self) -> str | None:
        arq = self._arq()
        if os.name != "nt" and arq.exists() and stat.S_IMODE(arq.stat().st_mode) & 0o077:
            return f"{arq} pode ser lido por outros usuários: rode chmod 600 {arq}"
        return None


def _para_b64(valor: str) -> str:
    import base64
    return valor if valor.isascii() and not valor.startswith("b64:") else "b64:" + base64.b64encode(valor.encode()).decode()


def _de_b64(guardado: str) -> str:
    import base64
    return base64.b64decode(guardado[4:]).decode() if guardado.startswith("b64:") else guardado


class ChavesMac:
    nome = "Chaves do macOS"

    def disponivel(self) -> bool:
        return platform.system() == "Darwin" and Path("/usr/bin/security").exists()

    def ler(self, nome: str) -> str | None:
        r = subprocess.run(["/usr/bin/security", "find-generic-password", "-s", SERVICO, "-a", nome, "-w"],
                           capture_output=True, text=True, timeout=TEMPO, encoding="utf-8", errors="replace")
        return _de_b64(r.stdout.rstrip("\n")) if r.returncode == 0 else None

    def gravar(self, nome: str, valor: str) -> None:
        # o valor vai pela entrada padrão (security -i), nunca na linha de comando (que aparece no `ps`);
        # fora do ASCII, o `security -w` devolveria hexadecimal: guarda codificado em base64
        bruto = _para_b64(valor)
        esc = bruto.replace("\\", "\\\\").replace('"', '\\"')
        cmd = f'add-generic-password -U -s "{SERVICO}" -a "{nome}" -l "wiki: {nome}" -w "{esc}"\n'
        r = subprocess.run(["/usr/bin/security", "-i"], input=cmd, capture_output=True, text=True, timeout=TEMPO * 6, encoding="utf-8", errors="replace")
        if r.returncode != 0 or self.ler(nome) != valor:
            raise RuntimeError("as Chaves do macOS recusaram a gravação")

    def apagar(self, nome: str) -> None:
        subprocess.run(["/usr/bin/security", "delete-generic-password", "-s", SERVICO, "-a", nome],
                       capture_output=True, timeout=TEMPO)

    def aviso(self) -> str | None:
        return None


class CredenciaisWindows:
    nome = "Gerenciador de Credenciais do Windows"

    def disponivel(self) -> bool:
        return platform.system() == "Windows"

    def _api(self):
        import ctypes
        from ctypes import wintypes

        class CREDENTIAL(ctypes.Structure):
            _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                        ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
                        ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_char)),
                        ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD),
                        ("Attributes", ctypes.c_void_p), ("TargetAlias", wintypes.LPWSTR),
                        ("UserName", wintypes.LPWSTR)]
        return ctypes, CREDENTIAL, ctypes.WinDLL("advapi32", use_last_error=True)

    def ler(self, nome: str) -> str | None:
        ctypes, CREDENTIAL, adv = self._api()
        p = ctypes.POINTER(CREDENTIAL)()
        if not adv.CredReadW(f"{SERVICO}:{nome}", 1, 0, ctypes.byref(p)):
            return None
        try:
            return ctypes.string_at(p.contents.CredentialBlob, p.contents.CredentialBlobSize).decode("utf-8")
        finally:
            adv.CredFree(p)

    def gravar(self, nome: str, valor: str) -> None:
        ctypes, CREDENTIAL, adv = self._api()
        dados = valor.encode("utf-8")
        if len(dados) > 2560:
            raise RuntimeError("valor grande demais para o Gerenciador de Credenciais (2.560 bytes)")
        buf = ctypes.create_string_buffer(dados, len(dados))
        c = CREDENTIAL(Type=1, TargetName=f"{SERVICO}:{nome}", CredentialBlobSize=len(dados),
                       CredentialBlob=ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)), Persist=2, UserName=nome)
        if not adv.CredWriteW(ctypes.byref(c), 0):
            raise RuntimeError(f"o Windows recusou a gravação (erro {ctypes.get_last_error()})")

    def apagar(self, nome: str) -> None:
        _, _, adv = self._api()
        adv.CredDeleteW(f"{SERVICO}:{nome}", 1, 0)

    def aviso(self) -> str | None:
        return None


def cofre_do_sistema():
    """O cofre deste computador, ou None. WIKI_SEGREDOS_COFRE=arquivo força a reserva (testes)."""
    if os.environ.get("WIKI_SEGREDOS_COFRE") == "arquivo":
        return None
    for c in (ChavesMac(), CredenciaisWindows()):
        if c.disponivel():
            return c
    return None


# ---------------------------------------------------------------- índice de nomes
def _indice() -> tuple[Path, dict]:
    arq = pasta() / "segredos-nomes.json"
    try:
        return arq, json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return arq, {}


def _anotar(nome: str, onde: str | None) -> None:
    arq, idx = _indice()
    if onde:
        idx[nome] = onde
    else:
        idx.pop(nome, None)
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- uso pelos scripts
_CACHE: dict[str, str] = {}


def segredo(nome: str) -> str | None:
    """O valor da chave, ou None. Ambiente → cofre do sistema → arquivo de reserva. Nunca imprime."""
    if os.environ.get(nome):
        return os.environ[nome]
    if nome in _CACHE:
        return _CACHE[nome]
    valor = None
    cofre = cofre_do_sistema()
    if cofre:
        try:
            valor = cofre.ler(nome)
        except (subprocess.TimeoutExpired, OSError, RuntimeError):
            valor = None
    if valor is None:
        valor = Arquivo().ler(nome)
    if valor is None and nome in APELIDOS.values():  # X_CLIENT_ID guardado com o nome antigo
        for antigo, novo in APELIDOS.items():
            if novo == nome:
                valor = segredo(antigo)
    if valor:
        _CACHE[nome] = valor
    return valor


def guardar(nome: str, valor: str) -> str:
    """Guarda no cofre do sistema (ou na reserva, se não houver cofre). Devolve onde guardou."""
    if not NOME_OK.match(nome):
        raise ValueError("nome deve ser em MAIÚSCULAS com _, como SCRAPECREATORS_API_KEY")
    if not valor:
        raise ValueError("valor vazio")
    cofre = cofre_do_sistema()
    if cofre:
        try:
            cofre.gravar(nome, valor)
            Arquivo().apagar(nome)  # não deixa cópia na reserva
            _anotar(nome, cofre.nome)
            _CACHE[nome] = valor
            return cofre.nome
        except (subprocess.TimeoutExpired, OSError, RuntimeError):
            pass
    Arquivo().gravar(nome, valor)
    _anotar(nome, Arquivo.nome)
    _CACHE[nome] = valor
    return Arquivo.nome


def apagar(nome: str) -> None:
    cofre = cofre_do_sistema()
    if cofre:
        try:
            cofre.apagar(nome)
        except (subprocess.TimeoutExpired, OSError, RuntimeError):
            pass
    Arquivo().apagar(nome)
    _anotar(nome, None)
    _CACHE.pop(nome, None)


def onde_esta(nome: str) -> str | None:
    if os.environ.get(nome):
        return "variável de ambiente"
    cofre = cofre_do_sistema()
    if cofre:
        try:
            if cofre.ler(nome):
                return cofre.nome
        except (subprocess.TimeoutExpired, OSError, RuntimeError):
            pass
    return Arquivo.nome if Arquivo().ler(nome) else None


# ---------------------------------------------------------------- área de transferência (Mac e Windows)
def ler_area_de_transferencia() -> str:
    if platform.system() == "Darwin":
        r = subprocess.run(["/usr/bin/pbpaste"], capture_output=True, text=True, timeout=TEMPO, encoding="utf-8", errors="replace")
    elif platform.system() == "Windows":
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
                           capture_output=True, text=True, timeout=TEMPO * 3, encoding="utf-8", errors="replace")
    else:
        raise RuntimeError("área de transferência só no Mac e no Windows")
    return r.stdout if r.returncode == 0 else ""


def limpar_area_de_transferencia() -> bool:
    try:
        if platform.system() == "Darwin":
            subprocess.run(["/usr/bin/pbcopy"], input="", text=True, timeout=TEMPO, check=True, encoding="utf-8", errors="replace")
        elif platform.system() == "Windows":
            subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value $null"],
                           timeout=TEMPO * 3, check=True)
        else:
            return False
        return True
    except (subprocess.SubprocessError, OSError):
        return False


def conferir_valor(valor: str) -> str | None:
    """Por que o que veio da área de transferência não parece uma chave, ou None."""
    if not valor:
        return "a área de transferência está vazia: copie a chave e tente de novo"
    if "\n" in valor or "\r" in valor:
        return "a área de transferência tem várias linhas: copie só a chave"
    if any(c.isspace() for c in valor):
        return "a área de transferência tem espaços: copie só a chave, sem texto em volta"
    if len(valor) > 4096:
        return "a área de transferência tem texto demais para ser uma chave"
    return None


def guardar_da_area_de_transferencia(nome: str) -> dict:
    """Lê a chave da área de transferência, guarda no cofre e limpa a área de transferência.
    Devolve só o tamanho e os 4 últimos caracteres, para o dono conferir que era a chave certa."""
    valor = ler_area_de_transferencia().strip()
    problema = conferir_valor(valor)
    if problema:
        return {"ok": False, "erro": problema}
    onde = guardar(nome, valor)
    return {"ok": True, "guardada": nome, "onde": onde, "caracteres": len(valor), "termina_em": "…" + valor[-4:],
            "area_de_transferencia": "limpa" if limpar_area_de_transferencia() else "não deu para limpar: limpe à mão"}


# ---------------------------------------------------------------- máscara
_PADROES = re.compile(r"(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}|ya29\.[0-9A-Za-z_-]{20,}"
                      r"|xox[abprs]-[A-Za-z0-9-]{10,}|Bearer\s+[A-Za-z0-9._~+/=-]{16,}|EAA[A-Za-z0-9]{30,})")


def mascarar(texto: str) -> str:
    """Troca por ‹segredo› os valores já lidos nesta execução e os formatos comuns de chave."""
    for v in sorted(_CACHE.values(), key=len, reverse=True):
        if v and len(v) >= 8:
            texto = texto.replace(v, "‹segredo›")
    return _PADROES.sub("‹segredo›", texto)


# ---------------------------------------------------------------- linha de comando
def _ler_env(arq: Path) -> dict:
    dados = {}
    for linha in arq.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)", linha)
        if m and not linha.lstrip().startswith("#"):
            dados[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return dados


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Cofre do wiki: chaves no cofre do sistema, nunca no chat.")
    sub = ap.add_subparsers(dest="acao", required=True)
    g = sub.add_parser("guardar")
    g.add_argument("nome")
    g.add_argument("--da-area-de-transferencia", action="store_true",
                   help="lê a chave que o dono copiou, guarda e limpa a área de transferência")
    i = sub.add_parser("importar")
    i.add_argument("arquivo")
    i.add_argument("--so", help="nomes separados por vírgula (padrão: as chaves que o plugin conhece)")
    sub.add_parser("listar")
    a = sub.add_parser("apagar")
    a.add_argument("nome")
    sub.add_parser("cofre")
    args = ap.parse_args()

    if args.acao == "guardar" and args.da_area_de_transferencia:
        r = guardar_da_area_de_transferencia(args.nome)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["ok"] else 2
    if args.acao == "guardar":
        if not sys.stdin.isatty():
            print("sem terminal: copie a chave e use --da-area-de-transferencia.", file=sys.stderr)
            return 2
        valor = getpass.getpass(f"Cole o valor de {args.nome} (não aparece na tela) e aperte Enter: ").strip()
        print(json.dumps({"ok": True, "guardada": args.nome, "onde": guardar(args.nome, valor)}, ensure_ascii=False))
        return 0
    if args.acao == "importar":
        dados = _ler_env(Path(os.path.expanduser(args.arquivo)))
        nomes = [n.strip() for n in args.so.split(",")] if args.so else [n for n in CONHECIDAS if n in dados]
        feitas = []
        for n in nomes:
            if dados.get(n):
                destino = APELIDOS.get(n, n)
                feitas.append({"nome": destino, "onde": guardar(destino, dados[n])})
        print(json.dumps({"ok": True, "importadas": feitas,
                          "fora": sorted(set(dados) - set(nomes))}, ensure_ascii=False, indent=2))
        return 0
    if args.acao == "listar":
        _, idx = _indice()
        nomes = sorted(set(idx) | {n for n in CONHECIDAS if os.environ.get(n)})
        print(json.dumps([{"nome": n, "onde": onde_esta(n) or "não encontrada"} for n in nomes],
                         ensure_ascii=False, indent=2))
        return 0
    if args.acao == "apagar":
        apagar(args.nome)
        print(json.dumps({"ok": True, "apagada": args.nome}, ensure_ascii=False))
        return 0
    cofre = cofre_do_sistema()
    avisos = [x for x in [Arquivo().aviso()] if x]
    print(json.dumps({"cofre": cofre.nome if cofre else None, "reserva": str(Arquivo()._arq()),
                      "avisos": avisos}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
