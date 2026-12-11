"""Testes da trava da carga (tools/travas/carga.py)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.tests.apoio import escrever
from tools.travas import carga

CENARIO = "export const options = { tags: { 'ferramenta:raio_x': '' }, thresholds: {} };\n"


@pytest.fixture
def projeto(tmp_path: Path) -> Path:
    escrever(tmp_path, "docs/carga.md", "# Carga\n")
    return tmp_path


def test_sem_mcp_ainda(projeto: Path) -> None:
    assert carga.verificar(projeto) == []


def test_sem_registro(tmp_path: Path) -> None:
    assert carga.verificar(tmp_path) == ["docs/carga.md: o registro dos testes de carga não existe"]


def test_ferramenta_com_cenario(projeto: Path) -> None:
    escrever(projeto, "mcp/ferramentas/raio_x.py", "def raio_x(): ...\n")
    escrever(projeto, "mcp/ferramentas/__init__.py", "x = 1\n")
    escrever(projeto, "mcp/ferramentas/vazio.py", "")
    escrever(projeto, "mcp/carga/raio_x.js", CENARIO)
    assert carga.verificar(projeto) == []


def test_ferramenta_sem_cenario(projeto: Path) -> None:
    escrever(projeto, "mcp/ferramentas/comparar.py", "def comparar(): ...\n")
    assert carga.verificar(projeto) == ["mcp/carga/comparar.js: a ferramenta 'comparar' não tem cenário de carga"]


def test_cenario_sem_tag_e_sem_thresholds(projeto: Path) -> None:
    escrever(projeto, "mcp/ferramentas/raio_x.py", "def raio_x(): ...\n")
    escrever(projeto, "mcp/carga/raio_x.js", "export default function () {}\n")
    assert carga.verificar(projeto) == [
        "mcp/carga/raio_x.js: falta a tag 'ferramenta:raio_x'",
        "mcp/carga/raio_x.js: sem 'thresholds' o k6 nunca reprova",
    ]


def test_main(projeto: Path, tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]) -> None:
    assert carga.main(projeto) == 0
    assert "trava carga: ok (0 ferramenta(s))" in capsys.readouterr().out
    assert carga.main(tmp_path_factory.mktemp("vazio")) == 1
    assert "registro dos testes de carga" in capsys.readouterr().err
