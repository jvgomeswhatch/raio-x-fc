---
codigo:
  - tools/gitleaks_diff.py
---
# gitleaks_diff
![Fluxo do gitleaks_diff](gitleaks-diff.svg)

## O que faz
Manda o texto de todo arquivo mudado para o gitleaks, sem olhar o nome nem a extensão, porque o `gitleaks git` pula `.svg`, `.pdf`, `.png` e lockfiles sem ler.

## Fluxo
1. O [check](check.md) chama `python -m tools.gitleaks_diff` com um destes modos, validados pelo `argparse` (exatamente um é obrigatório): `--staged` (pre-commit), `--desde REF` (PR) ou `--tudo` (histórico inteiro, na `main`).
2. O `diff_de` pede ao `git` o diff inteiro, em bytes: `git diff --cached` no `--staged`; `git log -p --format= --diff-merges=first-parent` com `REF..HEAD` no `--desde` ou `--all` no `--tudo`. Sempre com `--no-color --no-ext-diff --no-textconv --text`: sem tradutor, e o conteúdo aparece mesmo do que o git acha binário. Não filtra linha nenhuma: um `\r` solto ou um `+++` no texto enganariam o filtro. O `--diff-merges` existe porque o log, sem ele, não mostra o que entra só na resolução de um merge.
3. Os bytes do diff vão para `gitleaks stdin --config tools/gitleaks.toml --redact`. O `stdin` não recebe o nome do arquivo, então nenhuma extensão fica de fora. A configuração é a mesma do commit, sem exceção.
4. O programa imprime o que o gitleaks disse (com o segredo escondido por `--redact`) e sai com o código dele: 0 limpo, diferente de 0 achou segredo ou deu erro. Cada chamada tem o limite `TIMEOUT_S` de 300 s.

## Onde se integra
- Quem chama: o [check](check.md), um passo a mais em cada modo de segredos (pre-commit, PR e check completo). Os jobs `segredos` e o `main.yml` da [esteira](../../docs/ci.md) chegam aqui pelo check.
- O que chama: `git` e `gitleaks`, ambos locais (o gitleaks chega ao CI pelo [baixar](baixar.md)). Nenhum serviço de fora.
- Complementa o `gitleaks git` e o `gitleaks dir`, que olham por arquivo e pulam por extensão. Limites: [ADR-022](adr/022-esteira-pr-e-main.md). Visão do módulo: [arquitetura](arquitetura.md).

## Segurança
- Cumpre SEC-01 de `docs/seguranca.md`: segredo em arquivo que o gitleaks normal não lê (um `.svg` com uma chave) é barrado, e a [trava de segurança](travas.md) reprova o arquivo que o git esconde do diff por atributo.
- Falha fechada: `git` ou `gitleaks` ausente, erro do git ou tempo esgotado fazem o passo falhar. Sem filtro, sem lista de exceção, e a configuração do gitleaks nunca ganha allowlist.
- Limite: linha apagada e de contexto também são lidas, de propósito (já estiveram num commit). O texto escondido dentro dos pixels de uma imagem não é achado por nenhum leitor de texto; ver o [ADR-023](../../docs/adr/023-imagens-dos-clubes.md).

## Se falhar
- Achou segredo: o commit ou o PR são barrados, e a mensagem mostra a regra e o arquivo, com o valor escondido.
- Rodar duas vezes ou ao mesmo tempo: só lê o repositório e dá o mesmo resultado.
- Como perceber: o passo "gitleaks no texto de todo arquivo" vermelho no [check](check.md) e o código de saída diferente de 0.
