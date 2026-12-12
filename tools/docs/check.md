---
codigo:
  - tools/check.py
---
# check
![Fluxo do tools.check](check.svg)

## O que faz
Roda, num comando só, tudo o que o pre-commit e o CI conferem, e mostra todos os problemas de uma vez.

## Fluxo
1. O desenvolvedor, o pre-commit (`tools/githooks/`) ou o CI chama `python -m tools.check`. As opções `--staged` (pre-commit), `--base REF` (PR no CI) e `--so lint|testes|travas|segredos` (um grupo só, que é o que cada job do [CI](../../docs/ci.md) roda) são validadas pelo `argparse`; `--staged` junto com `--base` dá erro.
2. Roda ruff, pyright e os testes de cada módulo Python com coverage mínimo de 90%. Com `--base`, `modulos_a_testar` olha o que mudou desde a base e testa só os módulos de produto tocados; se mudou `tools`, `diagnostico`, a raiz ou uma dependência, testa todos.
3. Roda os testes dos hooks (`node --test`, só quando todos os módulos rodam) e as três [travas](travas.md), uma a uma, com `--base` quando for PR.
4. Roda o gitleaks, sempre em dois passos por modo. O primeiro olha por arquivo e pula alguns pela extensão (`.svg`, `.pdf`, `.png`, lockfiles): `tools/gitleaks.toml` no commit (`--staged`), `gitleaks git --log-opts base..HEAD` nos commits do PR (`--base`) e `tools/gitleaks-pasta.toml` na pasta de trabalho (check completo). O segundo, "gitleaks no texto de todo arquivo", chama o [gitleaks_diff](gitleaks-diff.md) com `--staged`, `--desde base` ou `--tudo` (o histórico inteiro) e lê o texto de todo arquivo, sem olhar o nome. No computador, confere também que o pre-commit está ligado na configuração do git.
5. Imprime o que falhou e sai com 1; sem falha, sai com 0. Todos os passos rodam mesmo se um falhar, e cada um tem o limite `TIMEOUT_PASSO_S` de 900 s.

## Onde se integra
- Quem chama: o pre-commit, os jobs `lint`, `testes`, `travas` e `segredos` do `pr.yml` (ver [a esteira](../../docs/ci.md)), o `main.yml` (check completo) e quem estiver desenvolvendo.
- O que chama: ruff, pyright, pytest, node, gitleaks e git, todos locais; as [travas](travas.md) e o [gitleaks_diff](gitleaks-diff.md). Os programas do CI chegam pelo [baixar](baixar.md).
- Visão geral: [arquitetura](arquitetura.md).

## Segurança
- Cumpre SEC-01 de `docs/seguranca.md` (gitleaks sem exceção, texto de todo arquivo lido pelo gitleaks e pre-commit ligado).
- Não lê nada de fora nem chama a AWS. Quem não passa aqui não commita.

## Se falhar
- Um passo falhando não esconde os outros; o código de saída é 1.
- Rodar duas vezes dá o mesmo resultado, sem gravar nada além das pastas geradas (coverage).
- Se uma ferramenta (gitleaks, node) não existir, o passo conta como falha.
- A saída é sempre UTF-8, mesmo no console do Windows (cp1252) ou num pipe: os símbolos ▶, ✔ e ✖ não quebram o check.
