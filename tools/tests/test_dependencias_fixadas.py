"""CI-03: toda dependência de desenvolvimento tem versão exata e hash, e o CI só instala conferindo o hash."""

from __future__ import annotations

import json
import re

import pytest

from tools.travas.comum import RAIZ

REQUISITOS = RAIZ / "tools" / "requirements-dev.txt"
LOCK = RAIZ / "tools" / "package-lock.json"
PREPARAR = RAIZ / ".github" / "actions" / "preparar" / "action.yml"


def _requisitos() -> list[str]:
    """Cada requisito com as linhas de continuação juntas, sem os comentários."""
    texto = re.sub(r"\\\n\s*", " ", REQUISITOS.read_text(encoding="utf-8"))
    return [linha for linha in texto.splitlines() if linha.strip() and not linha.startswith("#")]


@pytest.mark.seg("CI-03")
def test_todo_requisito_do_python_tem_versao_exata_e_hash() -> None:
    requisitos = _requisitos()
    assert requisitos
    for requisito in requisitos:
        assert re.match(r"^[\w.-]+==[\w.]+ ", requisito), requisito
        assert re.search(r"--hash=sha256:[0-9a-f]{64}", requisito), requisito


@pytest.mark.seg("CI-03")
def test_todo_pacote_do_node_tem_integridade() -> None:
    pacotes = json.loads(LOCK.read_text(encoding="utf-8"))["packages"]
    instalados = {nome: dados for nome, dados in pacotes.items() if nome}
    assert instalados
    for nome, dados in instalados.items():
        assert str(dados.get("integrity", "")).startswith("sha512-"), nome


@pytest.mark.seg("CI-03")
def test_o_ci_so_instala_conferindo_o_hash() -> None:
    preparar = PREPARAR.read_text(encoding="utf-8")
    assert "pip install --quiet --require-hashes -r tools/requirements-dev.txt" in preparar
    assert "npm ci --prefix tools --ignore-scripts" in preparar
    assert "npm install" not in preparar
