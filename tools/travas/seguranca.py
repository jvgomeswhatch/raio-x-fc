"""Trava da segurança: cada controle de docs/seguranca.md da fase atual tem teste (regra em .claude/rules/seguranca.md).

Também reprova: ID repetido na matriz, teste que cita um ID que não existe (sinal de linha apagada), Action do GitHub
que não está fixada por commit SHA, o número da conta AWS, qualquer exceção ao gitleaks, arquivo que o .gitignore
tira e que está no git mesmo assim (o repositório é público) e arquivo que um atributo esconde do diff. Com
``--base`` (CI), também: linha da matriz que sumiu, arquivo que o .gitignore da base tirava e que está no git ou
passou por um commit desde ela, e commit com o comentário de exceção do gitleaks.

Uso: ``python -m tools.travas.seguranca [--base REF]``.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from tools.travas.comum import RAIZ, arquivos, git, relativo

MATRIZ = "docs/seguranca.md"
ROADMAP = "docs/roadmap.md"
ORDEM_DAS_FASES = ("F0", "F1", "F2", "F3", "F4", "F5", "F6", "F7", "S1", "S2", "S3", "S4")

_LINHA = re.compile(r"^\|\s*([A-Z]{2,4}-\d{2})\s*\|\s*([FS]\d)\s*\|", re.MULTILINE)
_FASE_ATUAL = re.compile(r"Fase atual:\**\s*([FS]\d)")
# A marca só vale no lugar em que ela marca um teste: no Python, o decorador no começo da linha; no JavaScript,
# dentro do título de test()/it()/describe(). Em comentário ou em texto solto não conta.
_MARCA_PY = re.compile(r"""^\s*@pytest\.mark\.seg\(\s*["']([A-Z]{2,4}-\d{2})["']\s*\)""", re.MULTILINE)
_MARCA_JS = re.compile(r"""\b(?:test|it|describe)\(\s*['"`][^'"`\n]*@seg:([A-Z]{2,4}-\d{2})\b""")
_ARQUIVO_DE_TESTE = re.compile(r"^(test_.+\.py|.+\.test\.m?js)$")
# Action de fora: dono/repo[/pasta]@sha. Começa por letra, número ou '_': o que começa por '.' é caminho local.
_SHA = re.compile(r"^\w[\w.-]*/[\w./-]+@[0-9a-f]{40}$")
_HARDEN_RUNNER = re.compile(r"step-security/harden-runner@[0-9a-f]{40}")
_CHAVES_DO_HARDEN_RUNNER = frozenset({"uses", "with", "name"})
_ACTION_LOCAL = re.compile(r"\./\.github/actions/[\w-]+")
_DIGEST = re.compile(r"@sha256:[0-9a-f]{64}\b")
_PROIBIDO_NO_RUN = re.compile(r"\b(curl|wget|docker|podman)\b", re.IGNORECASE)
# O número de 12 dígitos da conta, num ARN ou depois de account, accountId, account_id, CDK_DEFAULT_ACCOUNT…: o
# repositório é público, e o número da conta não entra nele (SEC-02).
_CONTA = re.compile(r"arn:aws[a-z-]*:[a-z0-9-]*:[a-z0-9-]*:\d{12}:|account[\w-]*[\"'=:\s]+\d{12}\b", re.IGNORECASE)
# O comentário que faz o gitleaks pular a linha. Montado em pedaços: escrito inteiro, este arquivo se reprovaria.
_EXCECAO_GITLEAKS = re.compile("gitleaks" + ":allow", re.IGNORECASE)
_PROIBIDO_NO_TEXTO = (
    (_CONTA, "número da conta AWS (SEC-02). Use o valor da conta em tempo de deploy."),
    (_EXCECAO_GITLEAKS, "comentário de exceção do gitleaks: o commit não tem exceção (SEC-01). Falso positivo: mude o texto"),
)
# Todo arquivo de texto é lido; binário (tem byte nulo no começo, como o git decide) não tem texto para ler.
_AMOSTRA_BINARIO = 8192


@dataclass(frozen=True)
class Base:
    """Como estavam, na referência ``ref``, a matriz e o .gitignore da raiz ("" se ainda não existiam)."""

    ref: str
    matriz: str
    gitignore: str


def ler_matriz(texto: str) -> list[tuple[str, str]]:
    return _LINHA.findall(texto)


def fase_atual(raiz: Path) -> str:
    achado = _FASE_ATUAL.search((raiz / ROADMAP).read_text(encoding="utf-8"))
    if not achado or achado.group(1) not in ORDEM_DAS_FASES:
        raise ValueError(f"{ROADMAP} precisa de uma linha 'Fase atual: F0' (uma de {', '.join(ORDEM_DAS_FASES)})")
    return achado.group(1)


def ids_nos_testes(raiz: Path) -> dict[str, list[str]]:
    """ID -> arquivos de teste que o citam."""
    achados: dict[str, list[str]] = {}
    for caminho in arquivos(raiz, "*"):
        rel = caminho.relative_to(raiz)
        if "tests" not in rel.parts[:-1] or not _ARQUIVO_DE_TESTE.match(caminho.name):
            continue
        texto = caminho.read_text(encoding="utf-8")
        for id_ in {*_MARCA_PY.findall(texto), *_MARCA_JS.findall(texto)}:
            achados.setdefault(id_, []).append(rel.as_posix())
    return achados


def _ler_yamls(pasta: Path, esta_recursivo: bool) -> list[tuple[Path, Any]]:
    """Os YAML da pasta, lidos de verdade (o GitHub lê assim; comentário, aspas e indentação não enganam).
    O que não é YAML válido volta como None: quem confere reprova, em vez de deixar passar."""
    if not pasta.is_dir():
        return []
    buscar = pasta.rglob if esta_recursivo else pasta.glob
    lidos: list[tuple[Path, Any]] = []
    for arquivo in sorted([*buscar("*.yml"), *buscar("*.yaml")]):
        try:
            lidos.append((arquivo, yaml.safe_load(arquivo.read_text(encoding="utf-8"))))
        except yaml.YAMLError:
            lidos.append((arquivo, None))
    return lidos


def _dicionario(valor: Any) -> dict[str, Any]:
    return valor if isinstance(valor, dict) else {}


def _lista(valor: Any) -> list[Any]:
    return valor if isinstance(valor, list) else []


def _passos_usos_e_imagens(dados: Any) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Os steps de todo job (workflow) ou da action composta; todo 'uses' (de step e de job reutilizável); e toda
    imagem de contêiner fora de um 'run' (container do job, services, a imagem de uma action Docker)."""
    dados = _dicionario(dados)
    jobs = [_dicionario(job) for job in _dicionario(dados.get("jobs")).values()]
    runs = _dicionario(dados.get("runs"))
    passos = [_dicionario(p) for job in jobs for p in _lista(job.get("steps"))]
    passos += [_dicionario(p) for p in _lista(runs.get("steps"))]
    usos = [str(p["uses"]) for p in passos if "uses" in p] + [str(job["uses"]) for job in jobs if "uses" in job]
    imagens = [_imagem(job["container"]) for job in jobs if "container" in job]
    imagens += [_imagem(servico) for job in jobs for servico in _dicionario(job.get("services")).values()]
    # Action Docker: a imagem por digest. Um Dockerfile local também reprova (o FROM dele pode ser uma tag).
    if "image" in runs:
        imagens.append(str(runs["image"]))
    return passos, usos, imagens


def _imagem(valor: Any) -> str:
    """'container' e 'services' aceitam a imagem como texto ou como {image: …}."""
    return str(_dicionario(valor).get("image", "")) if isinstance(valor, dict) else str(valor)


def _baixa_ou_roda_container(comando: str) -> str | None:
    """Nenhum 'run' baixa nada nem roda contêiner (CI-02): download só por tools/ci/baixar.py, que confere o sha256;
    contêiner, só pelo 'container'/'services' do job, por digest. Negar por padrão: a palavra basta, em qualquer lugar
    do comando, comentário incluído. A trava não tenta entender o shell; o comando escondido (variável, base64) quem
    segura é a saída bloqueada do harden-runner (CI-04)."""
    achado = _PROIBIDO_NO_RUN.search(comando)
    return achado.group(0) if achado else None


def actions_sem_sha(raiz: Path) -> list[str]:
    """Todo código de fora que o CI roda está fixado (CI-02): Action por commit SHA, imagem por digest, binário por
    sha256. Nos workflows e nas actions locais (.github/actions/*/action.yml)."""
    erros = []
    for arquivo, dados in _ler_yamls(raiz / ".github", esta_recursivo=True):
        rel = relativo(raiz, arquivo)
        if dados is None:
            erros.append(f"{rel}: não é um YAML válido, e a trava não consegue conferir (CI-02)")
            continue
        passos, usos, imagens = _passos_usos_e_imagens(dados)
        erros += [f"{rel}: '{uso}' não está fixada por commit SHA (CI-02)" for uso in usos if not _esta_fixado(uso)]
        erros += [f"{rel}: imagem '{img}' sem digest (@sha256:…) (CI-02)" for img in imagens if not _DIGEST.search(img)]
        for passo in passos:
            if palavra := _baixa_ou_roda_container(str(passo.get("run", ""))):
                erros.append(
                    f"{rel}: '{palavra}' num run; download só por tools/ci/baixar.py, contêiner só por digest no job (CI-02)"
                )
    return erros


def _esta_fixado(uso: str) -> bool:
    # Action local só em .github/actions/<nome>, a pasta que esta trava lê: fora dela, ninguém conferiria o 'run'.
    return bool(_ACTION_LOCAL.fullmatch(uso) or _SHA.match(uso))


def _tem_bloqueio_no_inicio(job: dict[str, Any]) -> bool:
    """O primeiro step é o harden-runner bloqueando, e só isso: 'if', 'continue-on-error' ou qualquer outra chave
    poderiam pular ou desarmar o bloqueio. Negar por padrão."""
    primeiro = _dicionario(next(iter(_lista(job.get("steps"))), None))
    egress = _dicionario(primeiro.get("with")).get("egress-policy")
    tem_so_o_necessario = set(primeiro) <= _CHAVES_DO_HARDEN_RUNNER
    return tem_so_o_necessario and bool(_HARDEN_RUNNER.fullmatch(str(primeiro.get("uses", "")))) and egress == "block"


def jobs_sem_egress_bloqueado(raiz: Path) -> list[str]:
    """Todo job de todo workflow começa pelo harden-runner com a saída bloqueada (CI-04): um job comprometido não
    manda dado nem baixa código de um endereço fora da lista dele. Conferido job por job, no primeiro step."""
    erros = []
    for arquivo, dados in _ler_yamls(raiz / ".github" / "workflows", esta_recursivo=False):
        rel = relativo(raiz, arquivo)
        jobs = _dicionario(_dicionario(dados).get("jobs"))
        if not jobs:
            erros.append(f"{rel}: sem jobs que a trava consiga ler (YAML inválido ou fora do formato) (CI-04)")
        erros += [
            f"{rel}: o job '{nome}' não começa pelo step-security/harden-runner com 'egress-policy: block' (CI-04)"
            for nome, job in jobs.items()
            if not _tem_bloqueio_no_inicio(_dicionario(job))
        ]
    return erros


def textos_proibidos(raiz: Path) -> list[str]:
    """O que não pode existir no projeto: número da conta, exceção ao gitleaks, binário e .gitignore fora da raiz."""
    erros = []
    # O que pode entrar no git (no índice, ou novo e não ignorado); sem git, tudo conta.
    versionaveis = None
    if (raiz / ".git").exists():
        versionaveis = _nomes(git(raiz, "ls-files", "-z", "--cached", "--others", "--exclude-standard"))
    for caminho in arquivos(raiz, "*"):
        rel = relativo(raiz, caminho)
        # O gitleaks tem três jeitos de abrir exceção: allowlist na configuração (um teste confere que não há),
        # este arquivo e o comentário na linha. Nenhum é aceito.
        if caminho.name == ".gitleaksignore":
            erros.append(f"{rel}: lista de exceções do gitleaks. O commit não tem exceção (SEC-01)")
        elif caminho.name == ".gitignore" and caminho.parent != raiz:
            erros.append(f"{rel}: só vale o .gitignore da raiz; um numa pasta pode liberar o que a raiz tira (SEC-03)")
        conteudo = caminho.read_bytes()
        if b"\0" in conteudo[:_AMOSTRA_BINARIO]:
            # Nenhum binário entra: o git não mostra o conteúdo dele e o gitleaks não o lê. Imagem entra só pela
            # verificação de imagens da F7, que refaz o arquivo com os pixels (ADR-023). Só conta o que pode entrar
            # no git: um binário gerado e ignorado (o .coverage, por exemplo) não conta.
            if versionaveis is None or rel in versionaveis:
                erros.append(
                    f"{rel}: binário. O gitleaks não lê binário, e um segredo passaria escondido (SEC-01). "
                    "Imagem entra só pela verificação de imagens da F7 (ADR-023)"
                )
            continue
        texto = conteudo.decode("utf-8", errors="replace")
        erros += [f"{rel}: {mensagem}" for padrao, mensagem in _PROIBIDO_NO_TEXTO if padrao.search(texto)]
    return erros


def forcados_no_git(raiz: Path) -> list[str]:
    """SEC-03: arquivo que o .gitignore tira e que está no git mesmo assim (só entra forçado, com add -f).

    É o próprio git que lista: não há lista de pastas para manter. Pega .env, PDF, .venv, node_modules, coverage…
    em qualquer lugar, inclusive onde o gitleaks não olha (ele ignora node_modules por padrão).
    """
    if not (raiz / ".git").exists():
        return []
    if not (raiz / ".gitignore").is_file():
        return [".gitignore: o da raiz sumiu, e sem ele nada fica fora do git (SEC-03)"]
    forcados = git(raiz, "ls-files", "--cached", "--ignored", "--exclude-standard").splitlines()
    return [
        f"{caminho}: está no git, mas o .gitignore o tira (foi forçado?). Tire do commit; nunca force arquivo ignorado (SEC-03)"
        for caminho in forcados
    ]


def _nomes(saida_z: str) -> set[str]:
    # O nome exato, sem strip: " segredo.txt" é outro arquivo, e perguntar pelo nome errado esconde o certo.
    return {nome for nome in saida_z.split("\0") if nome}


def escondidos_do_diff(raiz: Path) -> list[str]:
    """SEC-01: arquivo que o git mostraria como binário por causa de um atributo (binary, -diff ou diff=<tradutor>).

    O gitleaks lê os commits pelo diff do git: o que o git não mostra, ele não vê. Conferido pelo efeito: o próprio
    git diz o atributo ``diff`` de cada arquivo, venha a marca de qualquer .gitattributes ou de outro lugar.
    """
    if not (raiz / ".git").exists():
        return []
    caminhos = _nomes(git(raiz, "ls-files", "-z", "--cached", "--others", "--exclude-standard"))
    # O CI lê o histórico inteiro com o .gitattributes de agora: conta também quem só existe no histórico.
    caminhos |= _nomes(git(raiz, "log", "--all", "-z", "--format=", "--name-only"))
    entrada = "".join(f"{caminho}\0" for caminho in sorted(caminhos))
    # Conta só o que viaja com o repositório: o atributo do sistema é da máquina (o Git for Windows marca *.pdf com
    # diff=astextplain) e não vale no CI, que é quem lê o histórico público. Com -z, cada arquivo sai em três campos:
    # caminho, atributo e valor.
    campos = git(raiz, "check-attr", "-z", "--stdin", "diff", entrada=entrada, ambiente={"GIT_ATTR_NOSYSTEM": "1"}).split("\0")
    return [
        f"{caminho}: o git não mostra o diff dele (diff: {valor}), então o gitleaks não o lê e um segredo passaria "
        "escondido (SEC-01). Tire a marca do .gitattributes"
        for caminho, valor in zip(campos[0::3], campos[2::3], strict=False)
        if valor not in ("unspecified", "set")
    ]


def gitignore_desde_a_base(raiz: Path, base: Base) -> list[str]:
    """SEC-03 no CI: o que o .gitignore da base tirava do git e que está no git ou passou por um commit desde ela.

    Conferido pelo efeito: o .gitignore da base vai para um repositório vazio, e é ele que decide. Assim pega regra
    apagada, "!" novo e qualquer outro jeito de afrouxar o .gitignore. Um arquivo forçado num commit e apagado no
    seguinte não está mais no índice, mas está no histórico, que é público.
    """
    # Separados por byte nulo (-z): no Windows, a entrada em texto troca \n por \r\n e o caminho deixaria de casar.
    caminhos = _nomes(git(raiz, "ls-files", "-z", "--cached"))
    caminhos |= _nomes(git(raiz, "log", "-z", "--format=", "--name-only", "--diff-filter=d", f"{base.ref}..HEAD"))
    with tempfile.TemporaryDirectory() as pasta:
        vazio = Path(pasta)
        git(vazio, "init", "-q")
        (vazio / ".gitignore").write_text(base.gitignore, encoding="utf-8", newline="\n")
        entrada = "".join(f"{caminho}\0" for caminho in sorted(caminhos))
        ignorados = _nomes(git(vazio, "check-ignore", "--no-index", "-z", "--stdin", entrada=entrada, codigos_ok=(0, 1)))
    return [
        f"{caminho}: o .gitignore de {base.ref} o tira do git, e ele está no git ou passou por um commit desde então. "
        "O histórico é público; afrouxar o .gitignore só com o OK do usuário (SEC-03)"
        for caminho in sorted(ignorados)
    ]


def excecao_no_historico(raiz: Path, base: Base) -> list[str]:
    """SEC-01 no CI: commit desde a base com o comentário de exceção do gitleaks, mesmo que ele já tenha saído.

    O gitleaks do histórico pula a linha marcada em cada commit; a chave ficaria no histórico público.
    """
    # O -G acha o commit que pôs o comentário e o que tirou: os dois mostram a linha.
    commits = git(raiz, "log", f"-G{_EXCECAO_GITLEAKS.pattern}", "-i", "--format=%h", f"{base.ref}..HEAD").split()
    if not commits:
        return []
    return [
        f"o comentário de exceção do gitleaks passou pelo histórico desde {base.ref} (commits {', '.join(commits)}): "
        "ele esconde a linha no histórico público (SEC-01)"
    ]


def verificar(raiz: Path, base: Base | None = None) -> list[str]:
    linhas = ler_matriz((raiz / MATRIZ).read_text(encoding="utf-8"))
    erros: list[str] = []
    if not linhas:
        erros.append(f"{MATRIZ}: nenhuma linha de controle (| ID | Fase | …) encontrada")
    vistos: set[str] = set()
    for id_, _ in linhas:
        if id_ in vistos:
            erros.append(f"{MATRIZ}: o ID {id_} aparece duas vezes")
        vistos.add(id_)

    atual = ORDEM_DAS_FASES.index(fase_atual(raiz))
    citados = ids_nos_testes(raiz)
    for id_, fase in linhas:
        if fase not in ORDEM_DAS_FASES:
            erros.append(f"{MATRIZ}: {id_} tem a fase '{fase}', que não existe")
        elif ORDEM_DAS_FASES.index(fase) <= atual and id_ not in citados:
            erros.append(f'{id_} (fase {fase}): controle sem teste marcado com seg("{id_}") ou @seg:{id_}')
    for id_, onde in sorted(citados.items()):
        if id_ not in vistos:
            erros.append(f"{id_}: citado em {', '.join(onde)}, mas não existe em {MATRIZ} (a linha foi apagada?)")

    if base is not None:
        sumiram = {id_ for id_, _ in ler_matriz(base.matriz)} - vistos
        erros += [f"{id_}: a linha saiu de {MATRIZ}. Controle não se apaga sem o OK do usuário." for id_ in sorted(sumiram)]
        if (raiz / ".git").exists():
            erros += gitignore_desde_a_base(raiz, base) + excecao_no_historico(raiz, base)
    return (
        erros
        + actions_sem_sha(raiz)
        + jobs_sem_egress_bloqueado(raiz)
        + textos_proibidos(raiz)
        + forcados_no_git(raiz)
        + escondidos_do_diff(raiz)
    )


def ler_base(raiz: Path, ref: str) -> Base:
    """A matriz e o .gitignore como estavam em ``ref``. Referência que não existe é erro."""
    try:
        git(raiz, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    except subprocess.CalledProcessError as erro:
        raise ValueError(f"--base {ref}: essa referência não existe no git") from erro

    def ler(caminho: str) -> str:
        try:
            return git(raiz, "show", f"{ref}:{caminho}")
        except subprocess.CalledProcessError:
            return ""  # ainda não existia na base

    return Base(ref=ref, matriz=ler(MATRIZ), gitignore=ler(".gitignore"))


def main(argv: list[str] | None = None, raiz: Path = RAIZ) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="referência do git para conferir o que mudou desde ela (CI)")
    args = parser.parse_args(argv)
    try:
        erros = verificar(raiz, ler_base(raiz, args.base) if args.base else None)
    except (OSError, ValueError) as erro:
        erros = [str(erro)]
    for erro in erros:
        print(f"✖ {erro}", file=sys.stderr)
    if erros:
        print(f"trava seguranca: {len(erros)} problema(s). Regra: .claude/rules/seguranca.md", file=sys.stderr)
        return 1
    print("trava seguranca: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
