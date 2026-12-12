"""O gitleaks no texto do diff, sem olhar o nome do arquivo: ``python -m tools.gitleaks_diff (--staged | --desde REF | --tudo)``.

O ``gitleaks git`` pula pela extensão, sem ler, .svg, .pdf, .png, lockfiles e outros (a lista padrão dele, sem como
desligar). Aqui ele recebe o diff inteiro pelo ``gitleaks stdin``, que não sabe de qual arquivo veio cada linha:
nenhum arquivo fica de fora pelo nome (SEC-01).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from tools.check import GITLEAKS, exigir
from tools.travas.comum import RAIZ

# O histórico inteiro leva segundos; 5 min só para um git ou gitleaks travado não prender o check.
TIMEOUT_S = 300
# --text: mostra o conteúdo mesmo do que o git acha binário; sem tradutor nem diff externo: o texto como está.
_DIFF = ("--no-color", "--no-ext-diff", "--no-textconv", "--text")


def diff_de(raiz: Path, *, staged: bool, desde: str | None) -> bytes:
    """O diff inteiro, em bytes e sem filtro: nada de separar linhas, que um \\r solto ou um "+++" no texto enganariam.

    Linha apagada e de contexto também vão: já estiveram num commit, e um segredo nelas também é segredo.
    """
    if staged:
        args = ("diff", "--cached", *_DIFF)
    else:
        intervalo = (f"{desde}..HEAD",) if desde else ("--all",)
        # Sem --diff-merges o log não mostra o commit de merge, e o que entra só na resolução passaria.
        args = ("log", "-p", "--format=", "--diff-merges=first-parent", *_DIFF, *intervalo)
    return subprocess.run([exigir("git"), "-C", str(raiz), *args], capture_output=True, check=True, timeout=TIMEOUT_S).stdout


def main(argv: list[str] | None = None, raiz: Path = RAIZ) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--staged", action="store_true", help="o que vai no próximo commit (pre-commit)")
    modo.add_argument("--desde", help="os commits desde esta referência (PR)")
    modo.add_argument("--tudo", action="store_true", help="o histórico inteiro (main)")
    args = parser.parse_args(argv)
    resultado = subprocess.run(
        [exigir("gitleaks"), "stdin", "--config", str(raiz / GITLEAKS), "--redact", "--no-banner"],
        input=diff_de(raiz, staged=args.staged, desde=args.desde),
        capture_output=True,
        check=False,
        timeout=TIMEOUT_S,
    )
    print((resultado.stdout + resultado.stderr).decode("utf-8", errors="replace").rstrip())
    return resultado.returncode


if __name__ == "__main__":
    sys.exit(main())
