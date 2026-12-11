"""Trava da carga: toda ferramenta do servidor MCP tem o seu cenário k6 (regra em .claude/rules/testes.md, "Carga").

Para cada ``mcp/ferramentas/<nome>.py`` precisa existir ``mcp/carga/<nome>.js`` com a tag
``ferramenta:<nome>`` e ``thresholds`` (sem eles o k6 nunca reprova). O registro ``docs/carga.md`` precisa existir.

Uso: ``python -m tools.travas.carga``.
"""

from __future__ import annotations

import sys
from pathlib import Path

from tools.travas.comum import RAIZ

FERRAMENTAS = Path("mcp/ferramentas")
CENARIOS = Path("mcp/carga")
REGISTRO = Path("docs/carga.md")


def ferramentas(raiz: Path) -> list[str]:
    pasta = raiz / FERRAMENTAS
    if not pasta.is_dir():
        return []
    return sorted(p.stem for p in pasta.glob("*.py") if p.read_text(encoding="utf-8").strip() and p.stem != "__init__")


def verificar(raiz: Path) -> list[str]:
    erros = [] if (raiz / REGISTRO).is_file() else [f"{REGISTRO.as_posix()}: o registro dos testes de carga não existe"]
    for nome in ferramentas(raiz):
        cenario = raiz / CENARIOS / f"{nome}.js"
        if not cenario.is_file():
            erros.append(f"{(CENARIOS / f'{nome}.js').as_posix()}: a ferramenta '{nome}' não tem cenário de carga")
            continue
        texto = cenario.read_text(encoding="utf-8")
        if f"ferramenta:{nome}" not in texto:
            erros.append(f"{(CENARIOS / f'{nome}.js').as_posix()}: falta a tag 'ferramenta:{nome}'")
        if "thresholds" not in texto:
            erros.append(f"{(CENARIOS / f'{nome}.js').as_posix()}: sem 'thresholds' o k6 nunca reprova")
    return erros


def main(raiz: Path = RAIZ) -> int:
    erros = verificar(raiz)
    for erro in erros:
        print(f"✖ {erro}", file=sys.stderr)
    if erros:
        print(f"trava carga: {len(erros)} problema(s). Regra: .claude/rules/testes.md", file=sys.stderr)
        return 1
    print(f"trava carga: ok ({len(ferramentas(raiz))} ferramenta(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
