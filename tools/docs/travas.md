---
codigo:
  - tools/travas/comum.py
  - tools/travas/docs.py
  - tools/travas/seguranca.py
  - tools/travas/carga.py
---
# travas
![Fluxo das travas](travas.svg)

## O que faz
As três travas que barram o commit e o CI: `docs` (código sem `.md` e `.svg`), `seguranca` (controle sem teste, segredo, arquivo ignorado no git) e `carga` (ferramenta MCP sem cenário k6). O `comum.py` é o que elas dividem.

## Fluxo
1. O [check](check.md), o pre-commit ou o CI chama `python -m tools.travas.<trava>` (opções `--staged` ou `--base REF`, validadas pelo `argparse`).
2. O `comum.py` lista os arquivos do projeto (fora de `.git`, `.venv` e pastas geradas) e os que o git mudou, pelo próprio `git`. A função `git()` aceita `ambiente`, variáveis a mais só para aquela chamada.
3. Cada trava lê os arquivos que lhe cabem: `docs` lê `.md`, `.svg` e o código; `seguranca` lê `docs/seguranca.md`, os testes, os YAML de `.github/` (com PyYAML `safe_load`; YAML inválido reprova) e o `.gitignore`; `carga` lê `mcp/ferramentas/` e `mcp/carga/`.
4. `seguranca` ainda confere: `textos_proibidos` (número da conta, comentário de exceção do gitleaks, `.gitleaksignore`, `.gitignore` fora da raiz, e todo arquivo versionável com byte nulo: nenhum binário entra até a verificação de imagens da F7, então não há lista de permitidos), `forcados_no_git`, `escondidos_do_diff` (SEC-01, descrito abaixo), `actions_sem_sha` (CI-02: Action fixada por SHA, ou local só em `./.github/actions/<nome>`; imagem de `container`, `services` e `runs.image` só por digest; nenhum `run` com curl, wget, docker ou podman, a palavra basta, sem tentar entender o shell) e `jobs_sem_egress_bloqueado` (CI-04: o primeiro step de todo job é o harden-runner em `egress-policy: block`, só com as chaves `uses`, `with` e `name`). Com `--base`: `gitignore_desde_a_base` (o `.gitignore` da base num repositório temporário vazio, conferido pelo efeito) e `excecao_no_historico`.
   O `escondidos_do_diff` pergunta ao `git` (`git check-attr -z --stdin diff`) o atributo `diff` de todo arquivo versionável e de todo caminho que já passou pelo histórico (`git log --all --name-only`), porque o CI lê o histórico com o `.gitattributes` de agora. Reprova qualquer valor que não seja `unspecified` ou `set` (`binary`, `-diff` ou `diff=<tradutor>`): o git deixaria de mostrar o texto e o gitleaks não o leria. Roda com `GIT_ATTR_NOSYSTEM=1`, porque o atributo do sistema é da máquina (o Git for Windows marca `*.pdf` com `diff=astextplain`) e não vale no CI. Os nomes são lidos exatos, sem `strip`.
5. Cada problema vai para o erro padrão e a trava sai com 1; sem problema, imprime `ok` e sai com 0.

## Onde se integra
- Quem chama: [check](check.md), `tools/githooks/` (pre-commit) e o GitHub Actions.
- O que chama: só `git` local, PyYAML e o sistema de arquivos. Nenhum serviço de fora.
- Visão geral: [arquitetura](arquitetura.md).

## Segurança
- Cumprem SEC-01, SEC-02 e SEC-03 de `docs/seguranca.md` (segredo, número da conta, arquivo ignorado forçado no git), CI-02 (Action e imagem fixadas; download só pelo [baixar](baixar.md)), CI-04 (saída do job bloqueada) e a exigência de teste por ID da matriz.
- O XML do SVG é lido com `defusedxml`. A trava nunca ganha lista de exceção.
- Falha fechada: arquivo ilegível ou git com erro reprova.

## Se falhar
- Reprovou: o commit e o CI são barrados, com a lista do que corrigir.
- Rodar duas vezes ou ao mesmo tempo: só leem; o resultado é o mesmo.
- Como perceber: a mensagem de erro com `✖` e o código de saída 1.
