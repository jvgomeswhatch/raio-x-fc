---
codigo: []
---
# A esteira (CI)
![A esteira do PR e da main](ci.svg)

## O que faz
Confere no GitHub, sem nunca chamar a AWS, que o código, os testes, as dependências e os segredos estão em ordem antes do merge (PR) e de novo, por inteiro, depois dele (`main`).

## Fluxo
1. Alguém abre ou atualiza um PR. O `.github/workflows/pr.yml` dispara com `permissions: {}` e cada job pede só o que precisa (`contents: read`). Um PR novo cancela a rodada anterior do mesmo PR.
2. Cinco jobs do `pr.yml` rodam em paralelo, cada um num servidor limpo. Junto com o `codeql` (que mora em outro workflow, passo 6), são os seis checks obrigatórios do ruleset da `main`:
   - `lint`: `tools.check --so lint` (ruff e pyright), mais actionlint e zizmor no modo pedante.
   - `testes`: `tools.check --so testes --base`, só os módulos de produto que o PR mudou (tudo, se mudou `tools`, `diagnostico`, a raiz ou dependência). Instala o gitleaks, porque os testes das travas o rodam de verdade.
   - `travas`: `tools.check --so travas --base`, as três [travas](../tools/docs/travas.md) comparando com a base.
   - `segredos`: gitleaks nos commits do PR (`base..HEAD`).
   - `dependencias`: dependency-review (licenças permitidas, severidade `low`), pip-audit e npm audit.
3. Todo job começa pelo harden-runner em `egress-policy: block`, que só deixa o servidor falar com a lista de endereços do job (CI-04). Depois vem o `checkout` sem guardar credencial e a action composta `preparar` (`.github/actions/preparar/action.yml`): Python 3.12, `pip install --require-hashes`, Node 24 com `npm ci --ignore-scripts` e, quando preciso, gitleaks e actionlint pelo [baixar](../tools/docs/baixar.md).
4. Com o PR aprovado e os seis checks verdes (cinco do `pr.yml` e o `codeql`), o dono faz o merge (nunca o Claude).
5. No push da `main`, toda segunda às 11h UTC e no disparo manual, o `.github/workflows/main.yml` roda o que é caro e não depende do PR: o check completo, o gitleaks no histórico inteiro e as dependências.
6. O `.github/workflows/codeql.yml` roda o CodeQL (job `codeql`, Python, JavaScript/TypeScript e Actions, com `security-extended`) no PR, no push da `main`, toda segunda às 11h UTC e no disparo manual. Fica num workflow só de propósito: o GitHub compara a análise do PR com a da `main` pelo arquivo e pelo job que a gerou; em workflows diferentes ele não acha a base ("configuration not found") e o ruleset, que barra o merge com achado do CodeQL, trava o PR. Os achados vão para a aba Security. O CodeQL pula pasta que começa com ponto, então lê `.claude/hooks` só porque ela está em `paths`; JS novo em outra pasta que começa com ponto precisa entrar nessa lista (em `codeql.yml`).
7. O `.github/workflows/scorecard.yml` roda o OpenSSF Scorecard (push e toda segunda) e grava o resultado em SARIF na aba Security.
8. O Dependabot (`.github/dependabot.yml`) abre PR toda semana para as Actions, o pip e o npm, com 7 dias de espera (`cooldown`) para uma versão recém-publicada não entrar na hora.

## Onde se integra
- Quem chama: o GitHub, a cada PR, push na `main`, segunda-feira e disparo manual.
- O que chama: o [check](../tools/docs/check.md) (cada job com o seu `--so`), as [travas](../tools/docs/travas.md) e o [baixar](../tools/docs/baixar.md); fora, o GitHub Releases, o PyPI, o npm e a API do GitHub (só os endereços da lista do harden-runner).
- Nunca chama a AWS, o Bedrock nem o Banco Central. O deploy por OIDC (CI-01) só nasce na F2.
- Decisão e limites: [ADR-022](../tools/docs/adr/022-esteira-pr-e-main.md). Visão do módulo: [tools](../tools/docs/arquitetura.md).

## Segurança
- Cumpre CI-02 (Action por SHA, imagem por digest, download só pelo `baixar`), CI-03 (hash em toda dependência, dependency-review, Dependabot com espera) e CI-04 (saída bloqueada) de `docs/seguranca.md`, e SEC-01 (gitleaks).
- Defesas: harden-runner em `block`; `permissions: {}` no topo e permissão mínima por job; Action por SHA; `--require-hashes` e `npm ci --ignore-scripts`; zizmor pedantic, actionlint e CodeQL (inclusive sobre os próprios workflows); Scorecard; PR de fork roda sem segredo e só com leitura.
- Limites aceitos: um comando escondido em variável ou base64 não se fecha por palavra, e quem segura é o egress bloqueado; a exceção `self-repository` do zizmor (`.github/zizmor.yml`) sai quando o actionlint aceitar `$/`; os endereços do harden-runner vão ser ajustados no primeiro CI real. Detalhe no ADR-022.

## Se falhar
- Um job vermelho barra o merge (ruleset). Jobs paralelos: um falhar não esconde os outros.
- Rodar duas vezes dá o mesmo resultado, e só leem o repositório. Um PR novo cancela a rodada anterior dele; na `main`, as rodadas não gravam nada além do CodeQL e do Scorecard na aba Security. No `codeql.yml`, um push novo cancela só a análise velha do PR; na `main`, cada commit é analisado até o fim.
- Egress bloqueado demais: o job falha ao tentar um endereço fora da lista, e o log do harden-runner mostra qual. Corrigir é decisão (entra no PR, com motivo).
- Como perceber: o X vermelho no PR; na `main`, o e-mail de falha do GitHub.
