"""O que as três travas usam: a raiz do projeto, as pastas que não contam e os arquivos que o git mudou."""

from __future__ import annotations

import fnmatch
import os
import shutil
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

# Pastas geradas ou de terceiros: nunca são código do projeto.
PASTAS_FORA = frozenset(
    {
        ".git",
        ".venv",
        "node_modules",
        "__pycache__",
        "cdk.out",
        "coverage",
        "htmlcov",
        "test-results",
        "playwright-report",
        ".pytest_cache",
        ".ruff_cache",
    }
)


def arquivos(raiz: Path, padrao: str) -> list[Path]:
    """Os arquivos do padrão dentro do projeto, sem as pastas geradas, em ordem.

    Anda pela árvore podando as pastas geradas, em vez de listar tudo e filtrar: a .venv sozinha tem milhares de arquivos.
    """
    achados: list[Path] = []
    for pasta, subpastas, nomes in os.walk(raiz):
        subpastas[:] = [nome for nome in subpastas if nome not in PASTAS_FORA]
        achados.extend(Path(pasta, nome) for nome in nomes if fnmatch.fnmatch(nome, padrao))
    return sorted(achados)


def relativo(raiz: Path, caminho: Path) -> str:
    return caminho.relative_to(raiz).as_posix()


def git(
    raiz: Path,
    *args: str,
    entrada: str | None = None,
    codigos_ok: tuple[int, ...] = (0,),
    ambiente: dict[str, str] | None = None,
) -> str:
    """A saída do git. ``codigos_ok``: os códigos de saída que não são erro (o check-ignore sai com 1 quando nada casa).
    ``ambiente``: variáveis a mais para o git, somadas às do processo."""
    executavel = shutil.which("git")
    if executavel is None:
        raise RuntimeError("git não encontrado no PATH")
    comando = [executavel, "-C", str(raiz), *args]
    env = {**os.environ, **ambiente} if ambiente else None
    resultado = subprocess.run(
        comando, input=entrada, capture_output=True, text=True, encoding="utf-8", check=False, timeout=60, env=env
    )
    if resultado.returncode not in codigos_ok:
        raise subprocess.CalledProcessError(resultado.returncode, comando, resultado.stdout, resultado.stderr)
    return resultado.stdout


def alterados(raiz: Path, modo: str, base: str | None = None) -> set[str]:
    """Os arquivos mudados, conforme o modo.

    - ``staged``: o que vai no próximo commit (pre-commit).
    - ``base``: o que mudou desde ``base`` (CI, no PR).
    - ``local``: tudo que não tem commit, inclusive arquivo novo (enquanto se trabalha sem commit).
    """
    if modo == "staged":
        saida = git(raiz, "diff", "--cached", "--name-only", "--no-renames")
    elif modo == "base":
        if not base:
            raise ValueError("o modo base precisa da referência (--base)")
        saida = git(raiz, "diff", "--name-only", "--no-renames", f"{base}...HEAD")
    elif modo == "local":
        saida = git(raiz, "ls-files", "--others", "--modified", "--exclude-standard")
        saida += git(raiz, "diff", "--cached", "--name-only", "--no-renames")
    else:
        raise ValueError(f"modo desconhecido: {modo}")
    return {linha.strip() for linha in saida.splitlines() if linha.strip()}
