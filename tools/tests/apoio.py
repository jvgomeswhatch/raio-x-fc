"""O que vários testes das travas usam: escrever arquivo num projeto de mentira e rodar git num repositório temporário."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def escrever(raiz: Path, caminho: str, texto: str) -> Path:
    arquivo = raiz / caminho
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(texto, encoding="utf-8")
    return arquivo


def git(raiz: Path, *args: str) -> None:
    executavel = shutil.which("git")
    assert executavel, "o git precisa estar instalado"
    subprocess.run(
        [executavel, "-C", str(raiz), "-c", "user.name=t", "-c", "user.email=t@exemplo.invalid", *args],
        check=True,
        capture_output=True,
    )


def registrar(repo: Path, mensagem: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", mensagem)


def repo_com_gitleaks(pasta: Path) -> Path:
    """Um repositório com a configuração de commit do gitleaks do projeto e um primeiro commit limpo."""
    git(pasta, "init", "-q")
    (pasta / "tools").mkdir()
    shutil.copy(Path(__file__).resolve().parents[2] / "tools" / "gitleaks.toml", pasta / "tools" / "gitleaks.toml")
    escrever(pasta, "README.md", "# x\n")
    registrar(pasta, "base")
    return pasta


# Chaves no formato da AWS, montadas em tempo de execução: escritas inteiras (ou com "a" + "b", que o Python junta
# ao compilar), elas apareceriam no arquivo ou no __pycache__ e o próprio gitleaks do projeto acusaria.
CHAVE_FALSA = "".join(("AKIA", "Z7Q3LXW2N4R6T6YB"))
SEGREDO_FALSO = "".join(("wJalr", "XUtnFEMI/K7MDENG/bPxRfiCYZ7Q3LXW2N4R8"))
