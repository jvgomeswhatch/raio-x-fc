"""Ataque à trava escondidos_do_diff (SEC-01): dois jeitos de um .gitattributes esconder um segredo do gitleaks git.

Cada teste mostra o efeito com o gitleaks de verdade (o mesmo repositório sem a marca é barrado) e cobra a trava.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tools import check
from tools.tests.apoio import CHAVE_FALSA, SEGREDO_FALSO, escrever, registrar, repo_com_gitleaks
from tools.tests.test_gitleaks_barrar import rodar
from tools.travas import seguranca

CHAVE = f'AWS_ACCESS_KEY_ID = "{CHAVE_FALSA}"\nAWS_SECRET_ACCESS_KEY = "{SEGREDO_FALSO}"\n'


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return repo_com_gitleaks(tmp_path)


def _gitleaks_no_historico_acha(repo: Path) -> bool:
    return rodar(repo, "git", "--config", check.GITLEAKS).returncode != 0


@pytest.mark.seg("SEC-01")
def test_marca_para_arquivo_que_so_existe_no_historico(repo: Path) -> None:
    escrever(repo, "segredo.txt", CHAVE)
    registrar(repo, "1")
    assert _gitleaks_no_historico_acha(repo)  # controle: sem a marca, o CI barra
    (repo / "segredo.txt").unlink()
    escrever(repo, ".gitattributes", "segredo.txt -diff\n")
    registrar(repo, "2")
    assert not _gitleaks_no_historico_acha(repo)  # o CI lê o histórico com o .gitattributes de agora: não vê a chave
    assert seguranca.escondidos_do_diff(repo) != []


@pytest.mark.seg("SEC-01")
def test_caminho_com_espaco_no_comeco(repo: Path) -> None:
    escrever(repo, " segredo.txt", CHAVE)
    registrar(repo, "1")
    assert _gitleaks_no_historico_acha(repo)
    escrever(repo, ".gitattributes", "?segredo.txt -diff\n")
    registrar(repo, "2")
    assert not _gitleaks_no_historico_acha(repo)
    assert seguranca.escondidos_do_diff(repo) != []
