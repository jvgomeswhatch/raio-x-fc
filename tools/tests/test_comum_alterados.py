"""Testes do que as travas usam em comum (tools/travas/comum.py)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.tests.apoio import git
from tools.travas import comum


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q")
    (tmp_path / "a.py").write_text("a = 1\n", encoding="utf-8")
    git(tmp_path, "add", "a.py")
    git(tmp_path, "commit", "-qm", "inicio")
    return tmp_path


def test_local_pega_mudado_novo_e_staged(repo: Path) -> None:
    (repo / "a.py").write_text("a = 2\n", encoding="utf-8")
    (repo / "novo.py").write_text("n = 1\n", encoding="utf-8")
    (repo / "staged.py").write_text("s = 1\n", encoding="utf-8")
    git(repo, "add", "staged.py")
    assert comum.alterados(repo, "local") == {"a.py", "novo.py", "staged.py"}


def test_local_respeita_o_gitignore(repo: Path) -> None:
    (repo / ".gitignore").write_text("ignorado.py\n", encoding="utf-8")
    (repo / "ignorado.py").write_text("i = 1\n", encoding="utf-8")
    assert comum.alterados(repo, "local") == {".gitignore"}


def test_staged_so_o_que_vai_no_commit(repo: Path) -> None:
    (repo / "a.py").write_text("a = 2\n", encoding="utf-8")
    (repo / "b.py").write_text("b = 1\n", encoding="utf-8")
    git(repo, "add", "b.py")
    assert comum.alterados(repo, "staged") == {"b.py"}


def test_base_compara_com_a_referencia(repo: Path) -> None:
    (repo / "c.py").write_text("c = 1\n", encoding="utf-8")
    git(repo, "add", "c.py")
    git(repo, "commit", "-qm", "c")
    assert comum.alterados(repo, "base", "HEAD~1") == {"c.py"}


def test_base_sem_referencia_e_modo_desconhecido(repo: Path) -> None:
    with pytest.raises(ValueError, match="precisa da referência"):
        comum.alterados(repo, "base")
    with pytest.raises(ValueError, match="modo desconhecido"):
        comum.alterados(repo, "tudo")


def test_git_fora_do_path(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(comum.shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="git não encontrado"):
        comum.git(repo, "status")


def test_arquivos_poda_as_pastas_geradas(tmp_path: Path) -> None:
    for caminho in ("a/x.md", "a/.venv/y.md", "node_modules/z.md", "b/c/w.md", "b/c/w.txt"):
        (tmp_path / caminho).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / caminho).write_text("x", encoding="utf-8")
    assert [comum.relativo(tmp_path, p) for p in comum.arquivos(tmp_path, "*.md")] == ["a/x.md", "b/c/w.md"]
