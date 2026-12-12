"""Testes da trava da segurança (tools/travas/seguranca.py)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.tests.apoio import escrever, git
from tools.travas import seguranca

MATRIZ = """# Segurança

| ID | Fase | Ataque | Controle | Teste |
|---|---|---|---|---|
| MCP-01 | F2 | x | y | z |
| SEC-01 | F0 | x | y | z |
"""

SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"


# Montadas em pedaços: escritas inteiras, este arquivo contaria como teste desses controles de verdade.
def marca_py(id_: str) -> str:
    return "seg(" + f'"{id_}"' + ")"


def marca_js(id_: str) -> str:
    return "@seg" + f":{id_}"


@pytest.fixture
def projeto(tmp_path: Path) -> Path:
    escrever(tmp_path, "docs/seguranca.md", MATRIZ)
    escrever(tmp_path, "docs/roadmap.md", "**Fase atual:** F0\n")
    escrever(tmp_path, "tools/tests/test_x.py", f"@pytest.mark.{marca_py('SEC-01')}\ndef test_x(): ...\n")
    escrever(tmp_path, ".gitignore", "coverage/\n")
    return tmp_path


def test_fase_atual_com_todos_os_testes(projeto: Path) -> None:
    assert seguranca.verificar(projeto) == []


def test_controle_da_fase_sem_teste(projeto: Path) -> None:
    escrever(projeto, "docs/roadmap.md", "Fase atual: F2\n")
    assert seguranca.verificar(projeto) == [
        f"MCP-01 (fase F2): controle sem teste marcado com {marca_py('MCP-01')} ou {marca_js('MCP-01')}"
    ]


def test_teste_em_javascript_tambem_conta(projeto: Path) -> None:
    escrever(projeto, "docs/roadmap.md", "Fase atual: F2\n")
    escrever(projeto, "interface/tests/a.test.mjs", f"test('bloqueia {marca_js('MCP-01')}', () => {{}});\n")
    assert seguranca.verificar(projeto) == []


def test_marca_fora_de_pasta_de_teste_nao_conta(projeto: Path) -> None:
    escrever(projeto, "docs/roadmap.md", "Fase atual: F2\n")
    escrever(projeto, "mcp/app.py", f"# {marca_py('MCP-01')}\n")
    escrever(projeto, "mcp/tests/notas.txt", f"{marca_py('MCP-01')}\n")
    assert len(seguranca.verificar(projeto)) == 1


def test_marca_num_arquivo_da_pasta_tests_que_nao_e_teste_nao_conta(projeto: Path) -> None:
    escrever(projeto, "docs/roadmap.md", "Fase atual: F2\n")
    escrever(projeto, "mcp/tests/apoio.py", f"@pytest.mark.{marca_py('MCP-01')}\n")
    escrever(projeto, "mcp/tests/conftest.py", f"@pytest.mark.{marca_py('MCP-01')}\n")
    assert len(seguranca.verificar(projeto)) == 1


def test_no_python_so_a_marca_do_pytest_conta(projeto: Path) -> None:
    escrever(projeto, "docs/roadmap.md", "Fase atual: F2\n")
    escrever(projeto, "mcp/tests/test_a.py", f"# {marca_py('MCP-01')}\n")
    assert len(seguranca.verificar(projeto)) == 1


def test_id_repetido_e_fase_inexistente(projeto: Path) -> None:
    escrever(projeto, "docs/seguranca.md", MATRIZ + "| SEC-01 | F0 | x | y | z |\n| UI-01 | F9 | x | y | z |\n")
    erros = seguranca.verificar(projeto)
    assert "docs/seguranca.md: o ID SEC-01 aparece duas vezes" in erros
    assert "docs/seguranca.md: UI-01 tem a fase 'F9', que não existe" in erros


def test_matriz_vazia(projeto: Path) -> None:
    escrever(projeto, "docs/seguranca.md", "# nada\n")
    erros = seguranca.verificar(projeto)
    assert erros[0].startswith("docs/seguranca.md: nenhuma linha de controle")


def test_teste_que_cita_id_apagado_da_matriz(projeto: Path) -> None:
    escrever(projeto, "tools/tests/test_y.py", f"@pytest.mark.{marca_py('GATE-09')}\n")
    assert any("GATE-09: citado em tools/tests/test_y.py, mas não existe" in e for e in seguranca.verificar(projeto))


def test_linha_que_sumiu_desde_a_base(projeto: Path) -> None:
    base = MATRIZ + "| CI-09 | F7 | x | y | z |\n"
    assert seguranca.verificar(projeto, seguranca.Base(ref="main", matriz=base, gitignore="")) == [
        "CI-09: a linha saiu de docs/seguranca.md. Controle não se apaga sem o OK do usuário."
    ]


@pytest.mark.parametrize("roadmap", ["sem fase\n", "Fase atual: F9\n"])
def test_roadmap_sem_fase_atual(projeto: Path, roadmap: str) -> None:
    escrever(projeto, "docs/roadmap.md", roadmap)
    with pytest.raises(ValueError, match="Fase atual"):
        seguranca.verificar(projeto)


@pytest.mark.seg("CI-02")
@pytest.mark.parametrize(
    ("uso", "passa"),
    [
        (f"actions/checkout@{SHA}", True),
        (f"actions/checkout@{SHA} # v7.0.1", True),
        ("./.github/actions/local", True),
        # Começa por '.': é caminho local, mesmo com um '@sha' no fim. Fora de .github/actions/ reprova.
        (f"./tools/acao@{SHA}", False),
        (f"../x/y@{SHA}", False),
        (f".x/y@{SHA}", False),
        ("actions/checkout@v7", False),
        ("actions/checkout@main", False),
        (f"actions/checkout@{SHA[:7]}", False),
        ("docker://alpine:3", False),
    ],
)
def test_actions_fixadas_por_sha(projeto: Path, uso: str, passa: bool) -> None:
    escrever(projeto, ".github/workflows/ci.yml", f"jobs:\n  a:\n    steps:\n      - uses: {uso}\n")
    assert (seguranca.actions_sem_sha(projeto) == []) is passa


_HARDEN = f"      - uses: step-security/harden-runner@{SHA}\n        with:\n"


@pytest.mark.seg("CI-04")
def test_todo_job_com_egress_bloqueado(projeto: Path) -> None:
    bloqueado = f"    runs-on: ubuntu-latest\n    steps:\n{_HARDEN}          egress-policy: block\n"
    so_auditando = f"    runs-on: ubuntu-latest\n    steps:\n{_HARDEN}          egress-policy: audit\n"
    escrever(projeto, ".github/workflows/ok.yml", f"jobs:\n  a:\n{bloqueado}  b:\n{bloqueado}")
    escrever(projeto, ".github/workflows/ruim.yml", f"jobs:\n  a:\n{bloqueado}  b:\n{so_auditando}  c:\n    runs-on: x\n")
    escrever(projeto, ".github/workflows/sem-jobs.yml", "on: push\n")
    fim = "não começa pelo step-security/harden-runner com 'egress-policy: block' (CI-04)"
    assert seguranca.verificar(projeto) == [
        f".github/workflows/ruim.yml: o job 'b' {fim}",
        f".github/workflows/ruim.yml: o job 'c' {fim}",
        ".github/workflows/sem-jobs.yml: sem jobs que a trava consiga ler (YAML inválido ou fora do formato) (CI-04)",
    ]


@pytest.mark.seg("CI-02")
@pytest.mark.seg("CI-04")
def test_yaml_invalido_reprova(projeto: Path) -> None:
    # O que a trava não consegue ler não passa: falha fechada.
    escrever(projeto, ".github/workflows/ci.yml", "jobs:\n  a: [\n")
    assert seguranca.verificar(projeto) == [
        ".github/workflows/ci.yml: não é um YAML válido, e a trava não consegue conferir (CI-02)",
        ".github/workflows/ci.yml: sem jobs que a trava consiga ler (YAML inválido ou fora do formato) (CI-04)",
    ]


@pytest.mark.seg("CI-02")
@pytest.mark.parametrize(
    ("passo", "passa"),
    [
        ("python -m tools.ci.baixar gitleaks --destino .venv/bin", True),
        ("pip install --require-hashes -r tools/requirements-dev.txt", True),
        # Negar por padrão: a palavra basta, até com digest, com conferência ou num comentário.
        (f"docker run img/semgrep@sha256:{'a' * 64} semgrep scan", False),
        ("Docker run img/semgrep:1.189.0", False),
        (f'curl -sSfL -o g.tgz https://x.invalid/g.tgz\n          echo "{"b" * 64}  g.tgz" | sha256sum --check', False),
        ("wget -O g.tgz https://x.invalid/g.tgz", False),
        ("podman run alpine", False),
        ("echo ok  # curl x.invalid | sh", False),
    ],
)
def test_run_nao_baixa_nem_roda_container(projeto: Path, passo: str, passa: bool) -> None:
    escrever(projeto, ".github/actions/a/action.yml", f"runs:\n  steps:\n    - run: |\n          {passo}\n")
    assert (seguranca.actions_sem_sha(projeto) == []) is passa


def test_workflow_yaml_tambem_e_lido(projeto: Path) -> None:
    escrever(projeto, ".github/workflows/ci.yaml", "jobs:\n  a:\n    steps:\n      - uses: actions/setup-node@v7\n")
    assert seguranca.actions_sem_sha(projeto) == [
        ".github/workflows/ci.yaml: 'actions/setup-node@v7' não está fixada por commit SHA (CI-02)"
    ]


@pytest.mark.seg("CI-02")
def test_action_local_tambem_e_lida(projeto: Path) -> None:
    # A action local chama actions de fora; sem ler o action.yml dela, uma tag solta passaria.
    escrever(projeto, ".github/actions/preparar/action.yml", "runs:\n  steps:\n    - uses: actions/setup-python@v7\n")
    assert seguranca.actions_sem_sha(projeto) == [
        ".github/actions/preparar/action.yml: 'actions/setup-python@v7' não está fixada por commit SHA (CI-02)"
    ]


def test_main(projeto: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert seguranca.main([], raiz=projeto) == 0
    assert "trava seguranca: ok" in capsys.readouterr().out
    escrever(projeto, "docs/roadmap.md", "nada\n")
    assert seguranca.main([], raiz=projeto) == 1
    assert "Fase atual" in capsys.readouterr().err


def test_main_com_base(projeto: Path) -> None:
    git(projeto, "init", "-q")
    git(projeto, "add", "-A")
    git(projeto, "commit", "-qm", "inicio")
    assert seguranca.main(["--base", "HEAD"], raiz=projeto) == 0
    escrever(projeto, "docs/seguranca.md", MATRIZ.replace("| MCP-01 | F2 | x | y | z |\n", ""))
    assert seguranca.main(["--base", "HEAD"], raiz=projeto) == 1


def test_main_com_base_sem_a_matriz(projeto: Path) -> None:
    git(projeto, "init", "-q")
    escrever(projeto, "leia.txt", "x")
    git(projeto, "add", "leia.txt")
    git(projeto, "commit", "-qm", "inicio")
    assert seguranca.main(["--base", "HEAD"], raiz=projeto) == 0


@pytest.mark.seg("SEC-02")
@pytest.mark.parametrize(
    ("texto", "passa"),
    [
        ("role = 'arn:aws:iam::" + "123456789012" + ":role/x'", False),
        ("arn:aws:lambda:us-east-1:" + "123456789012" + ":function:f", False),
        ("arn:aws:s3:::bucket-sem-conta/*", True),
        ("Stack.of(self).account", True),
    ],
)
def test_arn_com_numero_da_conta(projeto: Path, texto: str, passa: bool) -> None:
    escrever(projeto, "infra/app.py", f"{texto}\n")
    assert (seguranca.verificar(projeto) == []) is passa


@pytest.mark.seg("SEC-03")
@pytest.mark.parametrize("arquivo", ["coverage/x.py", "node_modules/pacote/index.js", ".venv/x.py", ".env", "mcp/balanco.pdf"])
def test_arquivo_ignorado_forcado_no_git_reprova(projeto: Path, arquivo: str) -> None:
    git(projeto, "init", "-q")
    escrever(projeto, ".gitignore", "coverage/\nnode_modules/\n.venv/\n.env\n*.pdf\n")
    escrever(projeto, arquivo, "x\n")
    git(projeto, "add", "-f", arquivo)
    assert seguranca.verificar(projeto) == [
        f"{arquivo}: está no git, mas o .gitignore o tira (foi forçado?). Tire do commit; nunca force arquivo ignorado (SEC-03)"
    ]


def test_arquivo_normal_e_o_exemplo_liberado_passam(projeto: Path) -> None:
    git(projeto, "init", "-q")
    escrever(projeto, ".gitignore", ".env*\n!.env.example\n")
    escrever(projeto, ".env.example", "CHAVE=\n")
    escrever(projeto, "mcp/app.py", "x = 1\n")
    git(projeto, "add", "-A")
    assert seguranca.verificar(projeto) == []


def test_sem_o_gitignore_da_raiz_reprova(projeto: Path) -> None:
    git(projeto, "init", "-q")
    (projeto / ".gitignore").unlink()
    assert seguranca.verificar(projeto) == [".gitignore: o da raiz sumiu, e sem ele nada fica fora do git (SEC-03)"]


@pytest.mark.seg("SEC-03")
def test_gitignore_numa_pasta_reprova(projeto: Path) -> None:
    # Com "!*.pdf" numa pasta, o PDF entraria no git sem add -f, e o git não o listaria como ignorado.
    git(projeto, "init", "-q")
    escrever(projeto, ".gitignore", "*.pdf\n")
    escrever(projeto, "balancos/.gitignore", "!*.pdf\n")
    escrever(projeto, "balancos/clube.pdf", "x\n")
    git(projeto, "add", "-A")
    assert seguranca.verificar(projeto) == [
        "balancos/.gitignore: só vale o .gitignore da raiz; um numa pasta pode liberar o que a raiz tira (SEC-03)"
    ]


def _registrar(projeto: Path, mensagem: str) -> None:
    git(projeto, "add", "-A")
    git(projeto, "commit", "-qm", mensagem)


@pytest.mark.seg("SEC-03")
@pytest.mark.parametrize(
    ("gitignore_novo", "arquivo"),
    [
        ("coverage/\n", "mcp/balanco.pdf"),  # a regra saiu
        ("coverage/\n*.pdf\n!mcp/*.pdf\n", "mcp/balanco.pdf"),  # um "!" novo libera
        ("*.pdf\n", "coverage/x.py"),  # pasta inteira liberada
    ],
)
def test_gitignore_afrouxado_desde_a_base_reprova_pelo_efeito(projeto: Path, gitignore_novo: str, arquivo: str) -> None:
    git(projeto, "init", "-q")
    escrever(projeto, ".gitignore", "# gerados\ncoverage/\n*.pdf\n")
    _registrar(projeto, "base")
    escrever(projeto, ".gitignore", gitignore_novo)
    escrever(projeto, arquivo, "x\n")
    _registrar(projeto, "afrouxado")  # sem add -f: o .gitignore novo deixa entrar
    assert seguranca.verificar(projeto, seguranca.ler_base(projeto, "HEAD~1")) == [
        f"{arquivo}: o .gitignore de HEAD~1 o tira do git, e ele está no git ou passou por um commit desde então. "
        "O histórico é público; afrouxar o .gitignore só com o OK do usuário (SEC-03)"
    ]


def test_gitignore_mudado_sem_liberar_nada_passa(projeto: Path) -> None:
    git(projeto, "init", "-q")
    escrever(projeto, ".gitignore", "*.pdf\n")
    escrever(projeto, "mcp/app.py", "x = 1\n")
    _registrar(projeto, "base")
    escrever(projeto, ".gitignore", "*.pdf\n.env\n")
    _registrar(projeto, "mais uma regra")
    assert seguranca.verificar(projeto, seguranca.ler_base(projeto, "HEAD~1")) == []


@pytest.mark.seg("SEC-01")
def test_binario_reprova(projeto: Path) -> None:
    # Byte nulo no começo: o git o trata como binário e o gitleaks não lê. Uma imagem de verdade pode levar texto
    # nos metadados ou depois do fim; até a verificação de imagens da F7, nenhum binário entra (ADR-023).
    (projeto / "mcp").mkdir()
    (projeto / "mcp" / "dados.py").write_bytes(b"\0\0bin\nCHAVE = 'x'\n")
    (projeto / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\0CHAVE = 'x'\n")
    aviso = (
        "binário. O gitleaks não lê binário, e um segredo passaria escondido (SEC-01). "
        "Imagem entra só pela verificação de imagens da F7 (ADR-023)"
    )
    assert seguranca.verificar(projeto) == [f"logo.png: {aviso}", f"mcp/dados.py: {aviso}"]


def test_binario_ignorado_pelo_gitignore_nao_conta(projeto: Path) -> None:
    git(projeto, "init", "-q")
    (projeto / ".coverage").write_bytes(b"SQLite format 3\0")
    escrever(projeto, ".gitignore", ".coverage\n")
    assert seguranca.verificar(projeto) == []


@pytest.mark.seg("SEC-01")
@pytest.mark.parametrize("marca", ["binary", "-diff", "diff=tradutor"])
def test_texto_marcado_para_o_git_nao_mostrar_o_diff_reprova(projeto: Path, marca: str) -> None:
    # O gitleaks lê o commit pelo diff: com a marca, a chave em segredo.txt passaria sem ser vista.
    git(projeto, "init", "-q")
    escrever(projeto, "segredo.txt", "CHAVE = 'x'\n")
    escrever(projeto, ".gitattributes", f"* text=auto eol=lf\nsegredo.txt {marca}\n")
    valor = {"binary": "unset", "-diff": "unset", "diff=tradutor": "tradutor"}[marca]
    assert seguranca.verificar(projeto) == [
        f"segredo.txt: o git não mostra o diff dele (diff: {valor}), então o gitleaks não o lê e um segredo passaria "
        "escondido (SEC-01). Tire a marca do .gitattributes"
    ]


def test_marca_de_texto_no_gitattributes_nao_reprova(projeto: Path) -> None:
    git(projeto, "init", "-q")
    escrever(projeto, "a.txt", "x\n")
    escrever(projeto, ".gitattributes", "* text=auto eol=lf\na.txt diff\n*.cmd text eol=crlf\n")
    assert seguranca.verificar(projeto) == []


@pytest.mark.seg("SEC-01")
def test_excecao_ao_gitleaks_que_passou_pelo_historico_reprova(projeto: Path) -> None:
    git(projeto, "init", "-q")
    _registrar(projeto, "base")
    # O comentário montado em pedaços: escrito inteiro, este arquivo de teste se reprovaria. Em maiúscula: o -i do log.
    escrever(projeto, "mcp/a.py", "CHAVE = 'x'  # GITLEAKS" + ":ALLOW\n")
    _registrar(projeto, "com a exceção")
    escrever(projeto, "mcp/a.py", "CHAVE = 'x'\n")
    _registrar(projeto, "sem a exceção")
    erros = seguranca.verificar(projeto, seguranca.ler_base(projeto, "HEAD~2"))
    pos, tirou = (seguranca.git(projeto, "log", "-1", "--format=%h", ref).strip() for ref in ("HEAD~1", "HEAD"))
    assert erros == [
        f"o comentário de exceção do gitleaks passou pelo histórico desde HEAD~2 (commits {tirou}, {pos}): "
        "ele esconde a linha no histórico público (SEC-01)"
    ]


@pytest.mark.seg("SEC-03")
def test_arquivo_forcado_num_commit_e_apagado_no_seguinte_reprova(projeto: Path) -> None:
    git(projeto, "init", "-q")
    escrever(projeto, ".gitignore", "*.pdf\n")
    _registrar(projeto, "base")
    escrever(projeto, "mcp/balanco.pdf", "x\n")
    git(projeto, "add", "-f", "mcp/balanco.pdf")
    _registrar(projeto, "forçado")
    (projeto / "mcp" / "balanco.pdf").unlink()
    _registrar(projeto, "apagado")
    assert seguranca.verificar(projeto, seguranca.ler_base(projeto, "HEAD~2")) == [
        "mcp/balanco.pdf: o .gitignore de HEAD~2 o tira do git, e ele está no git ou passou por um commit desde então. "
        "O histórico é público; afrouxar o .gitignore só com o OK do usuário (SEC-03)"
    ]


@pytest.mark.seg("SEC-01")
def test_excecao_ao_gitleaks_reprova(projeto: Path) -> None:
    # O comentário montado em pedaços: escrito inteiro, este arquivo de teste se reprovaria.
    escrever(projeto, "mcp/a.py", "CHAVE = 'x'  # gitleaks" + ":allow\n")
    escrever(projeto, "mcp/.gitleaksignore", "a.py:aws-access-token:1\n")
    assert seguranca.verificar(projeto) == [
        "mcp/.gitleaksignore: lista de exceções do gitleaks. O commit não tem exceção (SEC-01)",
        "mcp/a.py: comentário de exceção do gitleaks: o commit não tem exceção (SEC-01). Falso positivo: mude o texto",
    ]
