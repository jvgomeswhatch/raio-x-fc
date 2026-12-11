"""Ataques do agente seguranca às travas. Cada teste afirma o comportamento SEGURO: se falha, o ataque passou."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from tools.tests.apoio import CHAVE_FALSA, escrever, git
from tools.tests.test_docs_verificar import MD_OK, SVG_OK
from tools.travas import docs, seguranca

RAIZ = Path(__file__).resolve().parents[2]
SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
MATRIZ = "| ID | Fase | A | C | T |\n|---|---|---|---|---|\n| SEC-01 | F0 | x | y | z |\n"


def marca(id_: str) -> str:
    return "seg(" + f'"{id_}"' + ")"


@pytest.fixture
def seg(tmp_path: Path) -> Path:
    escrever(tmp_path, "docs/seguranca.md", MATRIZ)
    escrever(tmp_path, "docs/roadmap.md", "Fase atual: F0\n")
    return tmp_path


def test_marca_num_ajudante_da_pasta_tests_nao_vale_como_teste(seg: Path) -> None:
    # Um comentário num arquivo que não é teste (apoio.py) "cumpre" o controle.
    escrever(seg, "tools/tests/apoio.py", f"# {marca('SEC-01')}\n")
    assert seguranca.verificar(seg) != []


def test_action_em_yaml_de_fluxo_e_conferida(seg: Path) -> None:
    escrever(seg, ".github/workflows/ci.yml", "jobs:\n  a:\n    steps:\n      - {uses: actions/checkout@v4}\n")
    escrever(seg, "tools/tests/test_x.py", f"@pytest.mark.{marca('SEC-01')}\n")
    assert seguranca.actions_sem_sha(seg) != []


def test_numero_da_conta_fora_de_arn_e_barrado(seg: Path) -> None:
    # O cdk.context.json que o CDK grava sozinho tem a conta assim, sem "arn:".
    escrever(seg, "infra/cdk.context.json", '{"availability-zones:account=' + "123456789012" + ':region=sa-east-1": []}\n')
    assert seguranca.textos_proibidos(seg) != []


def test_base_inexistente_nao_aprova_a_matriz(seg: Path) -> None:
    git(seg, "init", "-q")
    escrever(seg, "tools/tests/test_x.py", f"@pytest.mark.{marca('SEC-01')}\n")
    git(seg, "add", "-A")
    git(seg, "commit", "-qm", "inicio")
    # A ref não existe: o certo é falhar, não tratar como "a matriz não existia".
    assert seguranca.main(["--base", "origin/nao-existe"], raiz=seg) == 1


def test_codigo_numa_pasta_chamada_carga_precisa_de_documentacao(tmp_path: Path) -> None:
    escrever(tmp_path, "mod/a.py", "x = 1\n")
    escrever(tmp_path, "mod/docs/a.md", MD_OK)
    escrever(tmp_path, "mod/docs/a.svg", SVG_OK)
    escrever(tmp_path, "mod/docs/b.md", "# b\n")
    escrever(tmp_path, "extrator/carga/handler.py", "import os\nos.system('x')\n")
    assert any("extrator/carga/handler.py" in e for e in docs.verificar(tmp_path, set()))


def test_link_que_sai_da_raiz_e_recusado(tmp_path: Path) -> None:
    projeto = tmp_path / "projeto"
    escrever(tmp_path, "fora.md", "# fora do repositório\n")
    escrever(projeto, "mod/a.py", "x = 1\n")
    escrever(projeto, "mod/docs/a.md", MD_OK.replace("[b](b.md)", "[b](../../../fora.md)"))
    escrever(projeto, "mod/docs/a.svg", SVG_OK)
    assert docs.verificar(projeto, set()) != []


@pytest.mark.seg("SEC-01")
def test_segredo_numa_pasta_coverage_forcada_no_commit_e_barrado(tmp_path: Path) -> None:
    gitleaks = shutil.which("gitleaks")
    assert gitleaks
    git(tmp_path, "init", "-q")
    (tmp_path / "tools").mkdir()
    shutil.copy(RAIZ / "tools" / "gitleaks.toml", tmp_path / "tools" / "gitleaks.toml")
    escrever(tmp_path, "mcp/coverage/config.py", f'chave = "{CHAVE_FALSA}"\n')
    git(tmp_path, "add", "-f", "mcp/coverage/config.py")
    r = subprocess.run(
        [gitleaks, "git", "--pre-commit", "--staged", "--config", "tools/gitleaks.toml", "--redact", "--no-banner"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert r.returncode != 0, "o allowlist de pastas geradas deixou o segredo entrar no commit"
