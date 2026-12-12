"""Testes do comando que roda tudo (tools/check.py)."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from tools import check


def falso(codigos: dict[str, int] | None = None, saida: str = "") -> tuple[check.Rodar, list[tuple[str, ...]]]:
    """Um rodar() que não executa nada: devolve o código pedido pelo trecho do comando, e anota cada chamada."""
    chamadas: list[tuple[str, ...]] = []

    def rodar(comando: Sequence[str]) -> subprocess.CompletedProcess[str]:
        chamadas.append(tuple(comando))
        texto = " ".join(comando)
        codigo = next((c for trecho, c in (codigos or {}).items() if trecho in texto), 0)
        return subprocess.CompletedProcess(comando, codigo, stdout=saida, stderr="")

    return rodar, chamadas


@pytest.fixture
def projeto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "tools" / "tests").mkdir(parents=True)
    (tmp_path / ".claude" / "hooks").mkdir(parents=True)
    (tmp_path / ".claude" / "hooks" / "a.mjs").write_text("x", encoding="utf-8")
    monkeypatch.setattr(check.shutil, "which", lambda nome: f"/bin/{nome}")
    monkeypatch.setenv("CI", "true")
    return tmp_path


def test_passos_locais(projeto: Path) -> None:
    nomes = [p.nome for p in check.passos(projeto, staged=False)]
    assert nomes == [
        "ruff (lint e segurança)",
        "ruff (formato)",
        "pyright (tipos)",
        "testes de tools/ (coverage ≥ 90%)",
        "testes dos hooks (coverage ≥ 90%)",
        "trava da documentação",
        "trava da segurança",
        "trava da carga",
        "gitleaks (a pasta)",
        "gitleaks no texto de todo arquivo (o histórico)",
    ]
    assert check.passos(projeto, staged=False)[-1].comando[-2:] == ("tools.gitleaks_diff", "--tudo")


def test_passos_do_pre_commit(projeto: Path) -> None:
    lista = check.passos(projeto, staged=True)
    assert lista[-1].comando[-2:] == ("tools.gitleaks_diff", "--staged")
    assert lista[-2].comando == (
        "/bin/gitleaks",
        "git",
        "--pre-commit",
        "--staged",
        "--config",
        "tools/gitleaks.toml",
        "--redact",
        "--no-banner",
    )
    docs = next(p for p in lista if p.nome == "trava da documentação")
    assert docs.comando[-1] == "--staged"


def test_cada_modulo_com_testes_mede_o_proprio_coverage(projeto: Path) -> None:
    (projeto / "mcp" / "tests").mkdir(parents=True)
    comandos = [p.comando for p in check.passos(projeto, staged=False) if p.nome.startswith("testes de ")]
    assert [c[3:6] for c in comandos] == [
        ("tools/tests", "--cov=tools", "--cov-branch"),
        ("mcp/tests", "--cov=mcp", "--cov-branch"),
    ]
    assert all(c[-1] == "--cov-fail-under=90" for c in comandos)


@pytest.mark.parametrize(
    ("mudados", "testar"),
    [
        ({"mcp/a.py", "mcp/docs/a.md"}, {"mcp"}),
        ({"mcp/a.py", "infra/b.py"}, {"mcp", "infra"}),
        ({"mcp/a.py", "tools/check.py"}, None),
        ({"diagnostico/kpis.py"}, None),
        ({"pyproject.toml"}, None),
        ({".claude/hooks/a.mjs"}, None),
        (set(), set()),
    ],
)
def test_modulos_a_testar(mudados: set[str], testar: set[str] | None) -> None:
    assert check.modulos_a_testar(mudados) == testar


def test_no_pr_testa_so_o_modulo_mudado(projeto: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (projeto / "mcp" / "tests").mkdir(parents=True)
    monkeypatch.setattr(
        check, "alterados", lambda _raiz, modo, base: {"mcp/a.py"} if (modo, base) == ("base", "origin/main") else set()
    )
    lista = check.passos(projeto, staged=False, base="origin/main")
    nomes = [p.nome for p in lista]
    assert [n for n in nomes if n.startswith("testes")] == ["testes de mcp/ (coverage ≥ 90%)"]
    comandos = {p.nome: p.comando for p in lista}
    assert comandos["trava da documentação"][-2:] == ("--base", "origin/main")
    assert comandos["trava da segurança"][-2:] == ("--base", "origin/main")
    assert comandos["gitleaks (os commits do PR)"][1:3] == ("git", "--log-opts=origin/main..HEAD")
    assert comandos["gitleaks no texto de todo arquivo (os commits do PR)"][-2:] == ("--desde", "origin/main")


def test_so_um_grupo(projeto: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    # O job de testes não tem pyright nem gitleaks instalados: só o grupo dele é montado.
    monkeypatch.setattr(check.shutil, "which", lambda nome: f"/bin/{nome}" if nome == "node" else None)
    rodar, chamadas = falso(saida="a.mjs | 100.00 |")
    assert check.main(["--so", "testes"], raiz=projeto, rodar=rodar) == 0
    assert len(chamadas) == 2
    assert "tudo verde (2 passos)" in capsys.readouterr().out


@pytest.mark.parametrize("grupo", check.GRUPOS)
def test_cada_grupo_tem_passo(projeto: Path, grupo: check.Grupo) -> None:
    assert check.passos(projeto, staged=False, so=grupo)


def test_console_sem_utf8_nao_quebra_o_check(tmp_path: Path) -> None:
    # Saída num pipe com cp1252, como no Windows: o "✖" do aviso de programa faltando não pode virar UnicodeEncodeError.
    ambiente = {"PYTHONIOENCODING": "cp1252", "PATH": str(tmp_path), "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
    resultado = subprocess.run(
        [sys.executable, "-m", "tools.check", "--so", "segredos"],
        cwd=Path(__file__).resolve().parents[2],
        env=ambiente,
        capture_output=True,
        check=False,
        timeout=60,
    )
    erro = resultado.stderr.decode("utf-8")
    assert resultado.returncode == 1
    assert "✖ 'gitleaks' não está instalado" in erro
    assert "UnicodeEncodeError" not in erro


def test_mensagem_acentuada_de_um_passo_e_lida(monkeypatch: pytest.MonkeyPatch) -> None:
    # No Windows o filho escreveria em cp1252 e a leitura em UTF-8 quebraria; a mensagem da trava sumiria.
    monkeypatch.setenv("PYTHONIOENCODING", "cp1252")
    resultado = check.rodar_comando([sys.executable, "-c", "print('código sem documentação')"])
    assert resultado.stdout.strip() == "código sem documentação"


def test_staged_e_base_juntos_e_erro(projeto: Path) -> None:
    with pytest.raises(SystemExit):
        check.main(["--staged", "--base", "origin/main"], raiz=projeto)


def test_programa_que_falta(projeto: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(check.shutil, "which", lambda nome: None if nome == "gitleaks" else f"/bin/{nome}")
    assert check.main([], raiz=projeto) == 1
    assert "'gitleaks' não está instalado" in capsys.readouterr().err


def test_tudo_verde(projeto: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rodar, chamadas = falso(saida="    a.mjs   | 100.00 |")
    assert check.main([], raiz=projeto, rodar=rodar) == 0
    assert len(chamadas) == 10
    assert "tudo verde (10 passos)" in capsys.readouterr().out


def test_um_passo_falha_e_os_outros_rodam(projeto: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rodar, chamadas = falso({"tools.travas.docs": 1}, saida="a.mjs | 100.00 |")
    assert check.main([], raiz=projeto, rodar=rodar) == 1
    assert len(chamadas) == 10
    assert "falhou: trava da documentação" in capsys.readouterr().err


def test_coverage_dos_hooks_sem_medir_nada_reprova(projeto: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rodar, _ = falso(saida="all files | 100.00 |")
    assert check.main([], raiz=projeto, rodar=rodar) == 1
    saida = capsys.readouterr()
    assert "o coverage não mediu: a.mjs" in saida.out
    assert "testes dos hooks" in saida.err


def test_rodar_comando_de_verdade() -> None:
    resultado = check.rodar_comando(["git", "--version"])
    assert resultado.returncode == 0
    assert resultado.stdout.startswith("git version")


@pytest.mark.seg("SEC-01")
def test_no_computador_confere_que_o_pre_commit_esta_ligado(projeto: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CI")
    passo = check.passos(projeto, staged=False)[-1]
    assert passo.nome == "pre-commit ligado"
    assert passo.conferir is not None
    assert passo.conferir("tools/githooks\n") is None
    assert "não está ligado" in (passo.conferir("") or "")
    assert "não está ligado" in (passo.conferir(".git/hooks\n") or "")
