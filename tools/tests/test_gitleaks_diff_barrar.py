"""SEC-01: o gitleaks lê o texto de todo arquivo do diff, inclusive o que o gitleaks git pula pelo nome (.svg)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools import check, gitleaks_diff
from tools.tests.apoio import CHAVE_FALSA, SEGREDO_FALSO, escrever, git, registrar, repo_com_gitleaks
from tools.tests.test_gitleaks_barrar import rodar

CHAVE = f'AWS_ACCESS_KEY_ID = "{CHAVE_FALSA}"\nAWS_SECRET_ACCESS_KEY = "{SEGREDO_FALSO}"\n'
SVG_COM_CHAVE = f"<svg><desc>{CHAVE}</desc></svg>\n"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return repo_com_gitleaks(tmp_path)


@pytest.mark.seg("SEC-01")
def test_chave_num_svg_no_historico_e_barrada(repo: Path) -> None:
    escrever(repo, "docs/fluxo.svg", SVG_COM_CHAVE)
    registrar(repo, "svg")
    # Controle: o gitleaks git pula .svg pelo nome e não vê a chave.
    assert rodar(repo, "git", "--config", check.GITLEAKS).returncode == 0
    assert gitleaks_diff.main(["--tudo"], raiz=repo) != 0
    assert gitleaks_diff.main(["--desde", "HEAD~1"], raiz=repo) != 0


@pytest.mark.seg("SEC-01")
def test_chave_num_svg_no_commit_e_barrada(repo: Path) -> None:
    escrever(repo, "docs/fluxo.svg", SVG_COM_CHAVE)
    git(repo, "add", "docs/fluxo.svg")
    assert gitleaks_diff.main(["--staged"], raiz=repo) != 0


@pytest.mark.seg("SEC-01")
def test_chave_num_arquivo_marcado_sem_diff_e_barrada(repo: Path) -> None:
    # --text: o diff mostra o conteúdo mesmo com -diff no .gitattributes.
    escrever(repo, ".gitattributes", "a.txt -diff\n")
    escrever(repo, "a.txt", CHAVE)
    git(repo, "add", "-A")
    assert gitleaks_diff.main(["--staged"], raiz=repo) != 0


def test_historico_sem_segredo_passa(repo: Path) -> None:
    escrever(repo, "docs/fluxo.svg", "<svg><desc>passo 1</desc></svg>\n")
    registrar(repo, "svg limpo")
    assert gitleaks_diff.main(["--tudo"], raiz=repo) == 0
