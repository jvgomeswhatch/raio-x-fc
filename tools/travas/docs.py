"""Trava da documentação: código sem .md e .svg não passa (regra em .claude/rules/documentacao.md).

Uso: ``python -m tools.travas.docs [--staged | --base REF]``. Sem opção, compara com tudo que não tem commit.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from xml.etree.ElementTree import ParseError

from defusedxml import DefusedXmlException, ElementTree

from tools.travas.comum import RAIZ, alterados, arquivos, relativo

EXTENSOES_CODIGO = (".py", ".js", ".mjs")
# Testes e cenários de carga são a garantia do código, não peças: a documentação deles é a da peça que testam.
PASTAS_DE_TESTE = frozenset({"tests"})
CENARIOS_DE_CARGA = "mcp/carga/"
SECOES = ("## O que faz", "## Fluxo", "## Onde se integra", "## Segurança", "## Se falhar")

_IMAGEM_SVG = re.compile(r"!\[[^\]]*\]\(([^)\s]+\.svg)\)")
_LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
_PASSO_MD = re.compile(r"^(\d+)\.\s", re.MULTILINE)
_PASSO_SVG = re.compile(r"^passo-(\d+)$")


@dataclass(frozen=True)
class Peca:
    md: Path
    codigo: tuple[str, ...]
    texto: str


def eh_codigo(raiz: Path, caminho: Path) -> bool:
    rel = caminho.relative_to(raiz)
    if not caminho.name.endswith(EXTENSOES_CODIGO) or PASTAS_DE_TESTE.intersection(rel.parts[:-1]):
        return False
    if rel.as_posix().startswith(CENARIOS_DE_CARGA):
        return False
    # Arquivo vazio (o __init__.py de um pacote) não tem o que documentar.
    return caminho.read_text(encoding="utf-8").strip() != ""


def arquivos_de_codigo(raiz: Path) -> set[str]:
    return {relativo(raiz, p) for p in arquivos(raiz, "*") if eh_codigo(raiz, p)}


def ler_peca(md: Path) -> Peca | None:
    """A peça descrita pelo .md, ou None se o .md não tem o cabeçalho ``codigo:`` (uma visão geral, por exemplo)."""
    texto = md.read_text(encoding="utf-8")
    if not texto.startswith("---\n"):
        return None
    fim = texto.find("\n---\n", 4)
    if fim == -1:
        return None
    cabecalho = texto[4:fim].splitlines()
    if "codigo:" not in (linha.strip() for linha in cabecalho):
        return None
    codigo = tuple(linha.strip()[2:].strip() for linha in cabecalho if linha.strip().startswith("- "))
    return Peca(md=md, codigo=codigo, texto=texto)


def secao(texto: str, titulo: str) -> str:
    inicio = texto.find(f"\n{titulo}\n")
    if inicio == -1:
        return ""
    corpo = texto[inicio + len(titulo) + 2 :]
    proxima = corpo.find("\n## ")
    return corpo if proxima == -1 else corpo[:proxima]


def passos_do_svg(svg: Path) -> tuple[list[int], str | None]:
    """Os números dos passos (``<g id="passo-N">``) e o erro de leitura, se houver."""
    try:
        raiz = ElementTree.fromstring(svg.read_text(encoding="utf-8"))
    except (ParseError, DefusedXmlException) as erro:
        # DefusedXmlException: entidade externa ou de expansão (o SVG é escrito à mão e não precisa de nenhuma).
        return [], f"não é XML válido ({erro})"
    if not raiz.tag.endswith("svg"):
        return [], "o elemento principal não é <svg>"
    if not any(el.tag.endswith("title") for el in raiz.iter()):
        return [], "falta o <title>"
    passos = []
    for el in raiz.iter():
        achado = _PASSO_SVG.match(el.get("id", ""))
        if achado:
            passos.append(int(achado.group(1)))
    return passos, None


def dentro(raiz: Path, caminho: Path) -> Path:
    """O caminho resolvido; fora do repositório vira um caminho que não existe (no GitHub o link estaria quebrado)."""
    resolvido = caminho.resolve()
    return resolvido if resolvido.is_relative_to(raiz.resolve()) else raiz.resolve() / "_fora_do_repositorio_"


def verificar_peca(raiz: Path, peca: Peca) -> list[str]:
    nome = relativo(raiz, peca.md)
    erros = [f"{nome}: falta a seção '{titulo}'" for titulo in SECOES if f"\n{titulo}\n" not in peca.texto]
    if not peca.codigo:
        erros.append(f"{nome}: o cabeçalho 'codigo:' não lista nenhum arquivo")
    erros += [f"{nome}: o código '{c}' não existe" for c in peca.codigo if not dentro(raiz, raiz / c).is_file()]

    for alvo in _LINK.findall(peca.texto):
        if alvo.startswith(("http://", "https://", "mailto:", "#")):
            continue
        caminho = dentro(raiz, peca.md.parent / alvo.split("#", 1)[0])
        if not caminho.exists():
            erros.append(f"{nome}: o link '{alvo}' aponta para um arquivo que não existe")

    imagens = _IMAGEM_SVG.findall(peca.texto)
    if not imagens:
        return [*erros, f"{nome}: não mostra o .svg da peça (![...](peca.svg))"]
    svg = dentro(raiz, peca.md.parent / imagens[0])
    if not svg.is_file():
        return [*erros, f"{nome}: o .svg '{imagens[0]}' não existe"]

    passos_md = [int(n) for n in _PASSO_MD.findall(secao(peca.texto, "## Fluxo"))]
    if passos_md != list(range(1, len(passos_md) + 1)) or not passos_md:
        erros.append(f"{nome}: o '## Fluxo' precisa de passos numerados 1, 2, 3… em ordem (achei {passos_md})")
    passos_svg, erro_svg = passos_do_svg(svg)
    if erro_svg:
        return [*erros, f"{relativo(raiz, svg)}: {erro_svg}"]
    if sorted(passos_svg) != sorted(set(passos_md)) or len(passos_svg) != len(set(passos_svg)):
        erros.append(
            f"{relativo(raiz, svg)}: os passos do SVG ({sorted(passos_svg)}) não batem com os do '## Fluxo' ({passos_md})"
        )
    return erros


def verificar(raiz: Path, mudados: set[str]) -> list[str]:
    pecas = [p for md in arquivos(raiz, "*.md") if md.parent.name == "docs" and (p := ler_peca(md))]
    erros: list[str] = []
    dono: dict[str, str] = {}
    for peca in pecas:
        erros += verificar_peca(raiz, peca)
        for c in peca.codigo:
            if c in dono:
                erros.append(f"{c}: aparece em duas peças ({dono[c]} e {relativo(raiz, peca.md)})")
            dono[c] = relativo(raiz, peca.md)

    erros += [
        f"{c}: código sem documentação (nenhum docs/*.md o lista em 'codigo:')"
        for c in sorted(arquivos_de_codigo(raiz) - dono.keys())
    ]

    for peca in pecas:
        md = relativo(raiz, peca.md)
        imagens = _IMAGEM_SVG.findall(peca.texto)
        svg = relativo(raiz, (peca.md.parent / imagens[0]).resolve()) if imagens else ""
        mudou = sorted(set(peca.codigo) & mudados)
        if mudou and md not in mudados and svg not in mudados:
            erros.append(f"{md}: o código mudou ({', '.join(mudou)}) e a documentação não (atualize o .md ou o .svg)")
    return erros


def main(argv: list[str] | None = None, raiz: Path = RAIZ) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--staged", action="store_true", help="compara com o que vai no próximo commit")
    grupo.add_argument("--base", help="compara com uma referência do git (CI)")
    args = parser.parse_args(argv)
    modo = "staged" if args.staged else "base" if args.base else "local"

    erros = verificar(raiz, alterados(raiz, modo, args.base))
    for erro in erros:
        print(f"✖ {erro}", file=sys.stderr)
    if erros:
        print(f"trava docs: {len(erros)} problema(s). Regra: .claude/rules/documentacao.md", file=sys.stderr)
        return 1
    print("trava docs: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
