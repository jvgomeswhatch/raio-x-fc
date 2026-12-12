"""Tudo o que o pre-commit e o CI conferem, num comando só: ``python -m tools.check [--staged]``.

Roda todos os passos mesmo quando um falha, para mostrar todos os problemas de uma vez, e sai com 1 se algum falhou.
"""

from __future__ import annotations

import argparse
import io
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, get_args

from tools.travas.comum import RAIZ, alterados

COVERAGE_MINIMO = 90
# O passo mais lento (os testes com coverage) leva ~1 min; 15 min só para um processo travado não prender o check.
TIMEOUT_PASSO_S = 900
# Módulos Python com testes próprios. Cada um mede só o próprio coverage.
MODULOS_PY = ("tools", "diagnostico", "mcp", "extrator", "observabilidade", "infra")
# As partes do produto: um PR que só mexe dentro delas testa só elas.
MODULOS_PRODUTO = frozenset({"mcp", "extrator", "observabilidade", "infra", "interface"})
Grupo = Literal["lint", "testes", "travas", "segredos"]
GRUPOS: tuple[Grupo, ...] = get_args(Grupo)
HOOKS = Path(".claude/hooks")
# O do commit nunca tem exceção; o da pasta deixa de fora só as pastas geradas (os dois arquivos explicam o porquê).
GITLEAKS = "tools/gitleaks.toml"
GITLEAKS_PASTA = "tools/gitleaks-pasta.toml"
GITHOOKS = "tools/githooks"


@dataclass(frozen=True)
class Passo:
    nome: str
    comando: tuple[str, ...]
    # Conferência extra sobre a saída do comando: devolve o erro, ou None.
    conferir: Callable[[str], str | None] | None = None


def exigir(programa: str) -> str:
    caminho = shutil.which(programa)
    if caminho is None:
        raise FileNotFoundError(f"'{programa}' não está instalado (veja .claude/project-tools/README.md)")
    return caminho


def hooks_medidos(raiz: Path) -> Callable[[str], str | None]:
    """O node aprova o coverage quando não mede nada: confere que cada hook apareceu no relatório."""
    nomes = sorted(p.name for p in (raiz / HOOKS).glob("*.mjs"))

    def conferir(saida: str) -> str | None:
        faltam = [nome for nome in nomes if not re.search(rf"{re.escape(nome)}\s+\|", saida)]
        return f"o coverage não mediu: {', '.join(faltam)}" if faltam else None

    return conferir


def pre_commit_ligado(saida: str) -> str | None:
    if saida.strip() == GITHOOKS:
        return None
    return f"o pre-commit não está ligado: o usuário roda uma vez `git config core.hooksPath {GITHOOKS}`"


def modulos_a_testar(mudados: set[str]) -> set[str] | None:
    """Os módulos que precisam de teste, ou None para todos.

    Só quando tudo que mudou está dentro de módulos do produto é que se testa só eles; qualquer coisa fora
    (tools/, diagnostico/, .claude/, dependência, configuração da raiz) pode afetar todos (.claude/rules/testes.md).
    """
    tocados = {caminho.split("/", 1)[0] for caminho in mudados}
    return tocados if tocados <= MODULOS_PRODUTO else None


def _lint() -> list[Passo]:
    python = sys.executable
    return [
        Passo("ruff (lint e segurança)", (python, "-m", "ruff", "check", ".")),
        Passo("ruff (formato)", (python, "-m", "ruff", "format", "--check", ".")),
        Passo("pyright (tipos)", (exigir("pyright"),)),
    ]


def _testes(raiz: Path, testar: set[str] | None) -> list[Passo]:
    python = sys.executable
    lista = [
        Passo(
            f"testes de {modulo}/ (coverage ≥ {COVERAGE_MINIMO}%)",
            (python, "-m", "pytest", f"{modulo}/tests", f"--cov={modulo}", "--cov-branch", f"--cov-fail-under={COVERAGE_MINIMO}"),
        )
        for modulo in MODULOS_PY
        if (raiz / modulo / "tests").is_dir() and (testar is None or modulo in testar)
    ]
    if testar is not None:
        return lista
    minimo = str(COVERAGE_MINIMO)
    lista.append(
        Passo(
            f"testes dos hooks (coverage ≥ {COVERAGE_MINIMO}%)",
            (
                exigir("node"),
                "--test",
                "--experimental-test-coverage",
                f"--test-coverage-lines={minimo}",
                f"--test-coverage-branches={minimo}",
                f"--test-coverage-functions={minimo}",
                f"--test-coverage-include={HOOKS.as_posix()}/*.mjs",
                f"{HOOKS.as_posix()}/tests/*.test.mjs",
            ),
            hooks_medidos(raiz),
        )
    )
    return lista


def _travas(staged: bool, base: str | None) -> list[Passo]:
    python = sys.executable
    # No PR, a base decide: doc que não acompanhou o código, controle que saiu da matriz, .gitignore afrouxado.
    com_base = ("--base", base) if base else ()
    modo_docs = ("--staged",) if staged else com_base
    return [
        Passo("trava da documentação", (python, "-m", "tools.travas.docs", *modo_docs)),
        Passo("trava da segurança", (python, "-m", "tools.travas.seguranca", *com_base)),
        Passo("trava da carga", (python, "-m", "tools.travas.carga")),
    ]


def _segredos(staged: bool, base: str | None) -> list[Passo]:
    gitleaks = exigir("gitleaks")
    saida = ("--redact", "--no-banner")
    # O gitleaks git e o dir pulam .svg, .pdf, lockfiles… pelo nome; o gitleaks_diff lê o texto de todo arquivo.
    no_diff = (sys.executable, "-m", "tools.gitleaks_diff")
    if staged:
        comando = (gitleaks, "git", "--pre-commit", "--staged", "--config", GITLEAKS, *saida)
        return [
            Passo("gitleaks (o que vai no commit)", comando),
            Passo("gitleaks no texto de todo arquivo (o que vai no commit)", (*no_diff, "--staged")),
        ]
    if base:
        # Os commits do PR, um por um: um segredo posto e tirado no meio do PR também aparece.
        comando = (gitleaks, "git", f"--log-opts={base}..HEAD", "--config", GITLEAKS, *saida)
        return [
            Passo("gitleaks (os commits do PR)", comando),
            Passo("gitleaks no texto de todo arquivo (os commits do PR)", (*no_diff, "--desde", base)),
        ]
    return [
        Passo("gitleaks (a pasta)", (gitleaks, "dir", ".", "--config", GITLEAKS_PASTA, *saida)),
        Passo("gitleaks no texto de todo arquivo (o histórico)", (*no_diff, "--tudo")),
    ]


def passos(raiz: Path, staged: bool, base: str | None = None, so: Grupo | None = None) -> list[Passo]:
    """Os passos do check. ``so`` escolhe um grupo (cada job do CI roda o seu); ``base`` é o PR."""
    lista = []
    if so in (None, "lint"):
        lista += _lint()
    if so in (None, "testes"):
        lista += _testes(raiz, modulos_a_testar(alterados(raiz, "base", base)) if base else None)
    if so in (None, "travas"):
        lista += _travas(staged, base)
    if so in (None, "segredos"):
        lista += _segredos(staged, base)
    # No computador, sem o pre-commit ligado, um commit passaria sem nada disto. No CI não há commit local.
    if so is None and not os.environ.get("CI"):
        lista.append(Passo("pre-commit ligado", (exigir("git"), "config", "--get", "core.hooksPath"), pre_commit_ligado))
    return lista


Rodar = Callable[[Sequence[str]], subprocess.CompletedProcess[str]]


def rodar_comando(comando: Sequence[str]) -> subprocess.CompletedProcess[str]:
    # Os passos em Python escrevem em UTF-8 também no Windows: a mensagem acentuada de uma trava não quebra a leitura.
    ambiente = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(
        list(comando),
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=TIMEOUT_PASSO_S,
        env=ambiente,
    )


def executar(lista: list[Passo], rodar: Rodar = rodar_comando) -> list[str]:
    """Roda cada passo e devolve os nomes dos que falharam."""
    falharam = []
    for passo in lista:
        print(f"\n▶ {passo.nome}", flush=True)
        resultado = rodar(passo.comando)
        saida = (resultado.stdout or "") + (resultado.stderr or "")
        print(saida.rstrip())
        erro = passo.conferir(saida) if passo.conferir else None
        if erro:
            print(f"✖ {erro}")
        if resultado.returncode != 0 or erro:
            falharam.append(passo.nome)
    return falharam


def main(argv: list[str] | None = None, raiz: Path = RAIZ, rodar: Rodar = rodar_comando) -> int:
    # O console do Windows (cp1252) não tem ▶ nem ✔: sem isto, o check quebra com a saída num arquivo ou num pipe.
    for fluxo in (sys.stdout, sys.stderr):
        if isinstance(fluxo, io.TextIOWrapper):
            fluxo.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true", help="confere só o que vai no próximo commit (pre-commit)")
    parser.add_argument("--base", help="o PR: compara com esta referência (ex.: origin/main)")
    parser.add_argument("--so", choices=GRUPOS, help="roda só um grupo (cada job do CI roda o seu)")
    args = parser.parse_args(argv)
    if args.staged and args.base:
        parser.error("--staged e --base não andam juntos")
    try:
        lista = passos(raiz, args.staged, args.base, args.so)
    except FileNotFoundError as erro:
        print(f"✖ {erro}", file=sys.stderr)
        return 1
    falharam = executar(lista, rodar)
    if falharam:
        print(f"\n✖ falhou: {'; '.join(falharam)}", file=sys.stderr)
        return 1
    print(f"\n✔ tudo verde ({len(lista)} passos)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
