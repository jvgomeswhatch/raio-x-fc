"""Ataques da 3ª revisão à trava do CI (CI-02 e CI-04): workflows válidos que ferem o controle sem nenhum 'run'
suspeito. O esperado é a trava reprovar; o caso legítimo passa."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.tests.apoio import escrever
from tools.travas import seguranca

SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
DIGEST = "a" * 64
HARDEN = f"      - uses: step-security/harden-runner@{SHA}\n        with:\n          egress-policy: block\n"


def _job(extra: str = "", passos: str = "      - run: echo oi\n") -> str:
    return f"jobs:\n  a:\n    runs-on: ubuntu-latest\n{extra}    steps:\n{HARDEN}{passos}"


def test_caso_legitimo_passa(tmp_path: Path) -> None:
    extra = f"    container: node@sha256:{DIGEST}\n    services:\n      db:\n        image: dynamo@sha256:{DIGEST}\n"
    escrever(tmp_path, ".github/workflows/ci.yml", _job(extra))
    assert seguranca.jobs_sem_egress_bloqueado(tmp_path) == []
    assert seguranca.actions_sem_sha(tmp_path) == []


@pytest.mark.seg("CI-04")
@pytest.mark.parametrize("chave", ["        if: false\n", "        continue-on-error: true\n"])
def test_harden_runner_que_pode_ser_pulado(tmp_path: Path, chave: str) -> None:
    passos = f"    steps:\n{HARDEN}{chave}      - run: ./x.sh\n"
    escrever(tmp_path, ".github/workflows/ci.yml", f"jobs:\n  a:\n    runs-on: ubuntu-latest\n{passos}")
    assert seguranca.jobs_sem_egress_bloqueado(tmp_path) != []


@pytest.mark.seg("CI-02")
@pytest.mark.parametrize(
    "extra",
    [
        "    container: node:latest\n",
        "    container:\n      image: node:latest\n",
        "    services:\n      db:\n        image: amazon/dynamodb-local:latest\n",
        "    services:\n      db: redis:7\n",
    ],
)
def test_imagem_do_job_por_tag(tmp_path: Path, extra: str) -> None:
    escrever(tmp_path, ".github/workflows/ci.yml", _job(extra))
    assert seguranca.actions_sem_sha(tmp_path) != []


@pytest.mark.seg("CI-02")
@pytest.mark.parametrize("imagem", ["docker://alpine:latest", "Dockerfile"])
def test_action_docker_sem_digest(tmp_path: Path, imagem: str) -> None:
    escrever(tmp_path, ".github/actions/x/action.yml", f"name: x\nruns:\n  using: docker\n  image: {imagem}\n")
    assert seguranca.actions_sem_sha(tmp_path) != []


@pytest.mark.seg("CI-02")
@pytest.mark.parametrize(
    "depois",
    [
        # A conferência só num comentário.
        '          # echo "{d}  g.tgz" | sha256sum --check\n          tar -xzf g.tgz\n',
        # O arquivo é aberto antes de ser conferido.
        '          tar -xzf g.tgz\n          echo "{d}  g.tgz" | sha256sum --check\n',
    ],
)
def test_download_conferido_tarde_demais(tmp_path: Path, depois: str) -> None:
    run = "      - run: |\n          curl -sSfL -o g.tgz https://x.invalid/g.tgz\n" + depois.format(d=DIGEST)
    escrever(tmp_path, ".github/workflows/ci.yml", _job(passos=run))
    assert seguranca.actions_sem_sha(tmp_path) != []
