"""Testes da trava da documentação (tools/travas/docs.py)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.tests.apoio import escrever, git
from tools.travas import docs

SVG_OK = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
  <title>Peça</title>
  <rect width="100" height="100"/>
  <g id="passo-1"><text>1</text></g>
  <g id="passo-2"><text>2</text></g>
</svg>
"""

MD_OK = """---
codigo:
  - mod/a.py
---
# a

![Fluxo](a.svg)

## O que faz

Faz a.

## Fluxo

1. Recebe.
2. Devolve.

## Onde se integra

Chama [b](b.md).

## Segurança

MCP-01.

## Se falhar

Erro genérico.
"""


@pytest.fixture
def projeto(tmp_path: Path) -> Path:
    escrever(tmp_path, "mod/a.py", "x = 1\n")
    escrever(tmp_path, "mod/docs/a.md", MD_OK)
    escrever(tmp_path, "mod/docs/a.svg", SVG_OK)
    escrever(tmp_path, "mod/docs/b.md", "# b, visão geral sem cabeçalho\n")
    return tmp_path


def test_projeto_completo_passa(projeto: Path) -> None:
    assert docs.verificar(projeto, set()) == []


def test_codigo_sem_documentacao(projeto: Path) -> None:
    escrever(projeto, "mod/novo.py", "y = 2\n")
    assert docs.verificar(projeto, set()) == ["mod/novo.py: código sem documentação (nenhum docs/*.md o lista em 'codigo:')"]


@pytest.mark.parametrize(
    "caminho",
    ["mod/tests/test_a.py", "mcp/carga/raio_x.js", "mod/__init__.py", "mod/leia.txt", ".venv/x.py", "node_modules/y.js"],
)
def test_o_que_nao_e_peca_nao_cobra_documentacao(projeto: Path, caminho: str) -> None:
    conteudo = "" if caminho.endswith("__init__.py") else "z = 3\n"
    escrever(projeto, caminho, conteudo)
    assert docs.verificar(projeto, set()) == []


def test_js_e_mjs_tambem_sao_codigo(projeto: Path) -> None:
    escrever(projeto, "interface/js/formulas.js", "export const a = 1;\n")
    escrever(projeto, ".claude/hooks/x.mjs", "export const b = 1;\n")
    erros = docs.verificar(projeto, set())
    assert len(erros) == 2


def test_mesmo_codigo_em_duas_pecas(projeto: Path) -> None:
    escrever(projeto, "mod/docs/c.md", MD_OK.replace("![Fluxo](a.svg)", "![Fluxo](a.svg)"))
    assert any("aparece em duas peças" in e for e in docs.verificar(projeto, set()))


@pytest.mark.parametrize("titulo", docs.SECOES)
def test_falta_secao(projeto: Path, titulo: str) -> None:
    escrever(projeto, "mod/docs/a.md", MD_OK.replace(f"\n{titulo}\n", "\n## Outra\n"))
    assert any(f"falta a seção '{titulo}'" in e for e in docs.verificar(projeto, set()))


def test_cabecalho_sem_arquivos(projeto: Path) -> None:
    escrever(projeto, "mod/docs/a.md", MD_OK.replace("  - mod/a.py\n", ""))
    erros = docs.verificar(projeto, set())
    assert any("não lista nenhum arquivo" in e for e in erros)
    assert any("mod/a.py: código sem documentação" in e for e in erros)


def test_codigo_listado_que_nao_existe(projeto: Path) -> None:
    escrever(projeto, "mod/docs/a.md", MD_OK.replace("  - mod/a.py\n", "  - mod/a.py\n  - mod/sumiu.py\n"))
    assert "mod/docs/a.md: o código 'mod/sumiu.py' não existe" in docs.verificar(projeto, set())


def test_link_quebrado(projeto: Path) -> None:
    escrever(
        projeto,
        "mod/docs/a.md",
        MD_OK.replace("[b](b.md)", "[b](nao-existe.md) [web](https://x.y) [ancora](#fluxo) [e](mailto:a@b.c)"),
    )
    assert docs.verificar(projeto, set()) == ["mod/docs/a.md: o link 'nao-existe.md' aponta para um arquivo que não existe"]


def test_link_com_ancora_para_arquivo_que_existe(projeto: Path) -> None:
    escrever(projeto, "mod/docs/a.md", MD_OK.replace("[b](b.md)", "[b](b.md#secao)"))
    assert docs.verificar(projeto, set()) == []


def test_sem_svg_no_md(projeto: Path) -> None:
    escrever(projeto, "mod/docs/a.md", MD_OK.replace("![Fluxo](a.svg)\n", ""))
    assert any("não mostra o .svg" in e for e in docs.verificar(projeto, set()))


def test_svg_que_nao_existe(projeto: Path) -> None:
    (projeto / "mod/docs/a.svg").unlink()
    assert any("o .svg 'a.svg' não existe" in e for e in docs.verificar(projeto, set()))


@pytest.mark.parametrize(
    ("svg", "mensagem"),
    [
        ("<svg><g>", "não é XML válido"),
        ('<?xml version="1.0"?><!DOCTYPE s [<!ENTITY x "y">]><svg><title>t</title></svg>', "não é XML válido"),
        ("<html><title>t</title></html>", "não é <svg>"),
        ('<svg xmlns="http://www.w3.org/2000/svg"><g id="passo-1"/><g id="passo-2"/></svg>', "falta o <title>"),
    ],
)
def test_svg_invalido(projeto: Path, svg: str, mensagem: str) -> None:
    escrever(projeto, "mod/docs/a.svg", svg)
    assert any(mensagem in e for e in docs.verificar(projeto, set()))


def test_passos_do_svg_diferentes_do_texto(projeto: Path) -> None:
    escrever(projeto, "mod/docs/a.svg", SVG_OK.replace('<g id="passo-2"><text>2</text></g>', ""))
    assert any("não batem" in e for e in docs.verificar(projeto, set()))


def test_passo_repetido_no_svg(projeto: Path) -> None:
    escrever(projeto, "mod/docs/a.svg", SVG_OK.replace("</svg>", '<g id="passo-2"/></svg>'))
    assert any("não batem" in e for e in docs.verificar(projeto, set()))


@pytest.mark.parametrize("fluxo", ["1. a\n3. c\n", "2. b\n", "Sem lista.\n"])
def test_fluxo_mal_numerado(projeto: Path, fluxo: str) -> None:
    escrever(projeto, "mod/docs/a.md", MD_OK.replace("1. Recebe.\n2. Devolve.\n", fluxo))
    assert any("passos numerados" in e for e in docs.verificar(projeto, set()))


def test_fluxo_como_ultima_secao(projeto: Path) -> None:
    texto = MD_OK.replace("## Fluxo\n\n1. Recebe.\n2. Devolve.\n\n", "") + "\n## Fluxo\n\n1. Recebe.\n2. Devolve.\n"
    escrever(projeto, "mod/docs/a.md", texto)
    assert docs.verificar(projeto, set()) == []


def test_md_sem_cabecalho_ou_sem_codigo_nao_e_peca(tmp_path: Path) -> None:
    assert docs.ler_peca(escrever(tmp_path, "docs/x.md", "# x\n")) is None
    assert docs.ler_peca(escrever(tmp_path, "docs/y.md", "---\ntitulo: y\n")) is None
    assert docs.ler_peca(escrever(tmp_path, "docs/z.md", "---\ntitulo: z\n---\n# z\n")) is None


def test_codigo_mudou_sem_a_documentacao(projeto: Path) -> None:
    assert docs.verificar(projeto, {"mod/a.py"}) == [
        "mod/docs/a.md: o código mudou (mod/a.py) e a documentação não (atualize o .md ou o .svg)"
    ]


@pytest.mark.parametrize("doc", ["mod/docs/a.md", "mod/docs/a.svg"])
def test_codigo_mudou_com_a_documentacao(projeto: Path, doc: str) -> None:
    assert docs.verificar(projeto, {"mod/a.py", doc}) == []


def test_codigo_mudou_numa_peca_sem_svg(projeto: Path) -> None:
    escrever(projeto, "mod/docs/a.md", MD_OK.replace("![Fluxo](a.svg)\n", ""))
    assert any("o código mudou" in e for e in docs.verificar(projeto, {"mod/a.py"}))


def test_main_no_modo_local(projeto: Path, capsys: pytest.CaptureFixture[str]) -> None:
    git(projeto, "init", "-q")
    assert docs.main([], raiz=projeto) == 0
    assert "trava docs: ok" in capsys.readouterr().out
    escrever(projeto, "mod/novo.py", "y = 2\n")
    assert docs.main([], raiz=projeto) == 1
    assert "mod/novo.py: código sem documentação" in capsys.readouterr().err


def test_main_staged_e_base(projeto: Path) -> None:
    git(projeto, "init", "-q")
    git(projeto, "add", "-A")
    git(projeto, "commit", "-qm", "inicio")
    escrever(projeto, "mod/a.py", "x = 2\n")
    git(projeto, "add", "mod/a.py")
    assert docs.main(["--staged"], raiz=projeto) == 1
    git(projeto, "commit", "-qm", "muda a")
    assert docs.main(["--base", "HEAD~1"], raiz=projeto) == 1
    assert docs.main(["--base", "HEAD"], raiz=projeto) == 0
