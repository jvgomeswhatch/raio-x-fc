"""Ataque ao tools/gitleaks_diff.py (SEC-01): jeitos de a chave num .svg (que o gitleaks git pula) sumir do texto."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools import gitleaks_diff
from tools.tests.apoio import CHAVE_FALSA, SEGREDO_FALSO, escrever, git, registrar, repo_com_gitleaks

CHAVE = f'AWS_ACCESS_KEY_ID = "{CHAVE_FALSA}"\nAWS_SECRET_ACCESS_KEY = "{SEGREDO_FALSO}"'


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return repo_com_gitleaks(tmp_path)


@pytest.mark.seg("SEC-01")
def test_chave_depois_de_um_cr_solto_na_mesma_linha_do_git(repo: Path) -> None:
    # Para o git é uma linha só ("+<svg>\r...\r</svg>"); o text=True do subprocess e o splitlines quebram no \r,
    # e o pedaço com a chave fica sem o "+" e é jogado fora.
    (repo / "fluxo.svg").write_bytes(f"<svg>\r{CHAVE.replace(chr(10), chr(13))}\r</svg>\n".encode())
    registrar(repo, "svg")
    assert gitleaks_diff.main(["--tudo"], raiz=repo) != 0


@pytest.mark.seg("SEC-01")
def test_chave_posta_so_no_commit_de_merge(repo: Path) -> None:
    # "git log -p" não mostra o diff de merge: a chave posta na resolução do merge não aparece.
    git(repo, "switch", "-q", "-c", "lado")
    escrever(repo, "a.txt", "a\n")
    registrar(repo, "lado")
    git(repo, "switch", "-q", "-")
    escrever(repo, "b.txt", "b\n")
    registrar(repo, "principal")
    git(repo, "merge", "-q", "--no-ff", "--no-commit", "lado")
    escrever(repo, "fluxo.svg", f"<svg><desc>{CHAVE}</desc></svg>\n")
    registrar(repo, "merge")
    assert gitleaks_diff.main(["--tudo"], raiz=repo) != 0
