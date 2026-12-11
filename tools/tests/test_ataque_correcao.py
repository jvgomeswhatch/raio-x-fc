"""Ataques do agente seguranca à correção da 1ª rodada. Cada teste afirma o comportamento SEGURO: se falha, o ataque passou."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.tests.apoio import CHAVE_FALSA, escrever, git
from tools.travas import seguranca

# Montado em pedaços: o número inteiro escrito aqui seria o próprio vazamento que a trava procura.
CONTA = "".join(("1234", "5678", "9012"))


@pytest.mark.seg("SEC-03")
@pytest.mark.parametrize("pasta", ["coverage", ".venv", "node_modules", "htmlcov", "infra/cdk.out"])
def test_segredo_em_pasta_gerada_da_raiz_forcada_no_commit_e_barrado(tmp_path: Path, pasta: str) -> None:
    # Pasta gerada só entra no git forçada (add -f). O gitleaks não vê node_modules (exceção embutida nele), então a
    # garantia é a trava: nenhum arquivo que o .gitignore tira pode estar no git, com ou sem segredo.
    git(tmp_path, "init", "-q")
    escrever(tmp_path, ".gitignore", "coverage/\n.venv/\nnode_modules/\nhtmlcov/\ncdk.out/\n")
    escrever(tmp_path, f"{pasta}/config.py", f'chave = "{CHAVE_FALSA}"\n')
    git(tmp_path, "add", "-f", f"{pasta}/config.py")
    assert seguranca.forcados_no_git(tmp_path) != [], f"{pasta}/config.py entrou no git forçado sem a trava ver"


@pytest.mark.seg("SEC-02")
@pytest.mark.parametrize(
    ("arquivo", "texto"),
    [
        # O .gitignore libera o .env.example para o git.
        (".env.example", f"CDK_DEFAULT_ACCOUNT={CONTA}\n"),
        ("infra/app.tsx", f"const env = {{ account: '{CONTA}' }}\n"),
        ("infra/stack.ts", f"const accountId = '{CONTA}';\n"),
        ("infra/stack.py", f"account_id = '{CONTA}'\n"),
    ],
)
def test_numero_da_conta_e_barrado(tmp_path: Path, arquivo: str, texto: str) -> None:
    escrever(tmp_path, arquivo, texto)
    assert seguranca.textos_proibidos(tmp_path) != []


@pytest.mark.seg("CI-02")
@pytest.mark.parametrize("linha", ['- "uses": actions/checkout@v4', "- 'uses': actions/checkout@v4"])
def test_action_com_chave_entre_aspas_e_conferida(tmp_path: Path, linha: str) -> None:
    # YAML aceita a chave entre aspas, e o GitHub Actions também.
    escrever(tmp_path, ".github/workflows/ci.yml", f"jobs:\n  a:\n    steps:\n      {linha}\n")
    assert seguranca.actions_sem_sha(tmp_path) != []


def test_marca_num_comentario_de_arquivo_de_teste_nao_vale(tmp_path: Path) -> None:
    escrever(tmp_path, "docs/seguranca.md", "| ID | Fase | A | C | T |\n|---|---|---|---|---|\n| SEC-01 | F0 | x | y | z |\n")
    escrever(tmp_path, "docs/roadmap.md", "Fase atual: F0\n")
    marca = "@pytest.mark.seg(" + '"SEC-01"' + ")"
    escrever(tmp_path, "tools/tests/test_x.py", f"# {marca}: o teste ainda vai ser escrito\n")
    assert seguranca.verificar(tmp_path) != []
