"""Instala no CI um dos programas de uma lista fechada, conferindo o sha256 antes de gravar qualquer coisa.

``python -m tools.ci.baixar gitleaks --destino .venv/bin``

É o único jeito de o CI baixar um programa (CI-02): nenhum workflow tem URL, curl ou wget. O nome vem de uma lista
fechada; o arquivo é lido na memória, com limite de tamanho e de tempo; se o hash não bater, nada é gravado.
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import io
import sys
import tarfile
import urllib.parse
from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path


@dataclass(frozen=True)
class Programa:
    url: str
    sha256: str
    # O executável dentro do .tar.gz.
    dentro: str


# Trocar a versão é decisão (ADR): muda a URL e o sha256 juntos, num PR que o dono vê.
PROGRAMAS = {
    "gitleaks": Programa(
        "https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz",
        "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb",
        "gitleaks",
    ),
    "actionlint": Programa(
        "https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz",
        "8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8",
        "actionlint",
    ),
}
MAX_BYTES = 50 * 1024 * 1024
TIMEOUT_S = 60
PERMISSAO_DE_EXECUTAVEL = 0o755
# O GitHub responde a release com um redirecionamento para o servidor de arquivos dele.
MAX_REDIRECIONAMENTOS = 3
_REDIRECIONAMENTOS = frozenset({301, 302, 303, 307, 308})

Abrir = Callable[[str, float], bytes]


def abrir_url(url: str, timeout: float) -> bytes:
    """GET só por https, seguindo no máximo MAX_REDIRECIONAMENTOS, e lendo no máximo MAX_BYTES + 1 bytes."""
    for _ in range(MAX_REDIRECIONAMENTOS + 1):
        partes = urllib.parse.urlsplit(url)
        if partes.scheme != "https" or not partes.hostname:
            raise ValueError(f"só https: {url}")
        conexao = http.client.HTTPSConnection(partes.hostname, timeout=timeout)
        try:
            conexao.request("GET", urllib.parse.urlunsplit(("", "", partes.path, partes.query, "")))
            resposta = conexao.getresponse()
            if resposta.status in _REDIRECIONAMENTOS:
                url = resposta.getheader("Location") or ""
                continue
            if resposta.status != HTTPStatus.OK:
                raise ValueError(f"HTTP {resposta.status} em {url}")
            return resposta.read(MAX_BYTES + 1)
        finally:
            conexao.close()
    raise ValueError(f"mais de {MAX_REDIRECIONAMENTOS} redirecionamentos")


def baixar(nome: str, destino: Path, abrir: Abrir = abrir_url) -> Path:
    """Baixa, confere o sha256 e só então grava o executável em ``destino``. Devolve o caminho gravado."""
    programa = PROGRAMAS.get(nome)
    if programa is None:
        raise ValueError(f"'{nome}' não está na lista: {', '.join(sorted(PROGRAMAS))}")
    conteudo = abrir(programa.url, TIMEOUT_S)
    if len(conteudo) > MAX_BYTES:
        raise ValueError(f"{nome}: maior que {MAX_BYTES} bytes")
    recebido = hashlib.sha256(conteudo).hexdigest()
    if recebido != programa.sha256:
        raise ValueError(f"{nome}: sha256 {recebido} não é o esperado {programa.sha256}; nada foi gravado")
    with tarfile.open(fileobj=io.BytesIO(conteudo), mode="r:gz") as pacote:
        membro = pacote.getmember(programa.dentro)
        arquivo = pacote.extractfile(membro) if membro.isfile() else None
        if arquivo is None:
            raise ValueError(f"{nome}: '{programa.dentro}' não é um arquivo comum no pacote")
        executavel = arquivo.read()
    destino.mkdir(parents=True, exist_ok=True)
    caminho = destino / nome
    caminho.write_bytes(executavel)
    caminho.chmod(PERMISSAO_DE_EXECUTAVEL)
    return caminho


def main(argv: list[str] | None = None, abrir: Abrir = abrir_url) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nome", choices=sorted(PROGRAMAS))
    parser.add_argument("--destino", type=Path, default=Path(".venv/bin"))
    args = parser.parse_args(argv)
    try:
        caminho = baixar(args.nome, args.destino, abrir)
    except (ValueError, OSError, tarfile.TarError, KeyError) as erro:
        print(f"✖ {erro}", file=sys.stderr)
        return 1
    print(f"✔ {caminho}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
