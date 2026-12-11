"""SEC-01: segredo não entra no git. Roda o gitleaks de verdade, com as configurações do projeto."""

from __future__ import annotations

import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

from tools import check
from tools.tests.apoio import CHAVE_FALSA, SEGREDO_FALSO, escrever, git

RAIZ = Path(__file__).resolve().parents[2]
# Todas as pastas que o gitleaks-pasta.toml deixa de fora: no commit, nenhuma delas esconde nada.
PASTAS_GERADAS = (".venv", "node_modules", "coverage", "htmlcov", "test-results", "playwright-report", ".pytest_cache")


def gitleaks() -> str:
    caminho = shutil.which("gitleaks")
    assert caminho, "o gitleaks precisa estar instalado (winget install Gitleaks.Gitleaks)"
    return caminho


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q")
    (tmp_path / "tools").mkdir()
    for config in (check.GITLEAKS, check.GITLEAKS_PASTA):
        shutil.copy(RAIZ / config, tmp_path / config)
    return tmp_path


def rodar(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [gitleaks(), *args, "--redact", "--no-banner"], cwd=repo, capture_output=True, text=True, check=False, timeout=120
    )


def no_commit(repo: Path) -> subprocess.CompletedProcess[str]:
    return rodar(repo, "git", "--pre-commit", "--staged", "--config", check.GITLEAKS)


@pytest.mark.seg("SEC-01")
def test_a_configuracao_do_commit_nao_tem_excecao_nenhuma() -> None:
    config = tomllib.loads((RAIZ / check.GITLEAKS).read_text(encoding="utf-8"))
    assert config == {"title": config["title"], "extend": {"useDefault": True}}


@pytest.mark.seg("SEC-01")
def test_commit_com_chave_da_aws_e_barrado(repo: Path) -> None:
    escrever(repo, "config.py", f'AWS_ACCESS_KEY_ID = "{CHAVE_FALSA}"\nAWS_SECRET_ACCESS_KEY = "{SEGREDO_FALSO}"\n')
    git(repo, "add", "config.py")
    resultado = no_commit(repo)
    assert resultado.returncode != 0, resultado.stdout + resultado.stderr


@pytest.mark.seg("SEC-01")
# node_modules fica de fora daqui: o gitleaks a ignora por padrão, sem como desligar. Quem barra qualquer pasta
# forçada no git, node_modules inclusive, é a trava de segurança (SEC-03, test_seguranca_verificar.py).
@pytest.mark.parametrize("pasta", [*(p for p in PASTAS_GERADAS if p != "node_modules"), "mcp/coverage", "infra/cdk.out"])
def test_segredo_forcado_numa_pasta_gerada_e_barrado_no_commit(repo: Path, pasta: str) -> None:
    escrever(repo, f"{pasta}/config.py", f'chave = "{CHAVE_FALSA}"\n')
    git(repo, "add", "-f", f"{pasta}/config.py")
    resultado = no_commit(repo)
    assert resultado.returncode != 0, f"segredo em {pasta}/ entrou no commit"


@pytest.mark.seg("SEC-01")
def test_pasta_de_trabalho_com_segredo_e_barrada(repo: Path) -> None:
    escrever(repo, "mcp/app.py", f'chave = "{CHAVE_FALSA}"\n')
    resultado = rodar(repo, "dir", ".", "--config", check.GITLEAKS_PASTA)
    assert resultado.returncode != 0, resultado.stdout + resultado.stderr


def test_na_pasta_de_trabalho_as_pastas_geradas_da_raiz_ficam_de_fora(repo: Path) -> None:
    for pasta in PASTAS_GERADAS:
        escrever(repo, f"{pasta}/x.py", f'chave = "{CHAVE_FALSA}"\n')
    escrever(repo, "limpo.py", "x = 1\n")
    resultado = rodar(repo, "dir", ".", "--config", check.GITLEAKS_PASTA)
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr


@pytest.mark.seg("SEC-01")
def test_o_pre_commit_do_projeto_roda_o_check_com_gitleaks() -> None:
    pre_commit = (RAIZ / "tools" / "githooks" / "pre-commit").read_text(encoding="utf-8")
    assert "tools.check --staged" in pre_commit
    assert "set -e" in pre_commit
