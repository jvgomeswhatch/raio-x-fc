# ADR-022: A esteira do GitHub, dividida entre o PR e a main

**Data:** 11/12/2026 · **Status:** aceita

## Contexto

O repositório é público e o CI é a última barreira antes do merge. A primeira esteira (`qualidade.yml` e `seguranca.yml`) rodava tudo em todo PR, instalava programas sem conferir o hash, deixava cada job falar com qualquer endereço e usava o Semgrep, que se mostrou um problema: a versão 1.189.0 trava `mcp 1.29.0` (5 CVEs) e `wcmatch 8.5.2` (1 CVE), e baixa as regras do semgrep.dev sem versão fixa.

## Opções

1. Manter uma esteira só, rodando tudo em todo PR.
2. Dividir: no PR só o que depende do PR e só no que mudou; na `main` o que é caro e não depende do PR.
3. Dividir e ainda fechar a esteira por desenho (saída bloqueada, hash em tudo, download controlado).

## Escolha

A opção 3:

- **PR e main.** `pr.yml` tem 5 jobs paralelos (`lint`, `testes`, `travas`, `segredos`, `dependencias`) e, com o `codeql` do `codeql.yml`, são os 6 checks obrigatórios do ruleset da `main`. Testes e travas usam `--base` e rodam só os módulos de produto que o PR mudou. `main.yml` (push, segunda às 11h UTC, disparo manual) roda o check completo, o gitleaks no histórico inteiro e as dependências. `scorecard.yml` roda o OpenSSF Scorecard. Motivo: gastar minutos de CI só onde o PR muda o resultado.
- **Harden-runner (v2.24.0), `egress-policy: block`.** Todo job começa por ele, com a lista dos endereços que usa. Um job comprometido não manda dado para fora nem baixa código de um endereço qualquer (CI-04, conferido pela trava).
- **Hashes em tudo (CI-03).** `tools/requirements-dev.txt` com `--hash=sha256` para Linux x86_64 e Windows amd64 (Python 3.12), instalado com `--require-hashes`; `npm ci --ignore-scripts` do `tools/package-lock.json` (pyright 1.1.414).
- **`tools/ci/baixar.py` ([peça](../baixar.md)).** O único jeito de o CI baixar gitleaks e actionlint: lista fechada, https, limite de tamanho e tempo, sha256 conferido antes de gravar. A trava reprova download em qualquer `run` (CI-02).
- **PyYAML 6.0.4 como dependência nova.** A trava de segurança passou a ler os YAML de `.github/` com `safe_load`, em vez de caçar texto. Poucas dependências, bem mantida, versão exata e hash.
- **Dependabot** (Actions, pip e npm, toda semana) com `cooldown` de 7 dias: versão recém-publicada, a mais arriscada, não entra na hora.
- **CodeQL no lugar do Semgrep** (`github/codeql-action` v4.39.6, fixado por SHA, `security-extended`; Python, JavaScript/TypeScript e Actions). Motivo: o Semgrep travava dois pacotes com CVE e baixava regras sem versão; o CodeQL é mantido pelo GitHub, não puxa regras de um site de fora e sobe os achados para a aba Security. Consequência: ele pula pasta que começa com ponto, então `paths` lista `.claude/hooks`; JS novo em outra pasta com ponto precisa entrar nessa lista.
- Também entram: zizmor 1.33.1 (modo pedante) e actionlint 1.7.12 sobre os workflows, dependency-review v5.0.1 e Scorecard v2.6.0. Todo workflow começa com `permissions: {}`.

## Consequências

- O PR fica mais rápido e barato: só o que mudou. O que não depende do PR espera a `main` e a segunda-feira.
- Subir versão de gitleaks ou actionlint é decisão: muda a URL e o hash em `baixar.py`, num PR que o dono vê.
- Trocar uma Action ou imagem exige o SHA ou o digest; a trava reprova o resto.
- **O CodeQL vive num workflow só, o `codeql.yml`** (PR, push na `main`, toda segunda e à mão), e saiu do `pr.yml` e do `main.yml`. O GitHub compara a análise do PR com a da `main` pelo arquivo e pelo job que a gerou (`analysis_key`); com o CodeQL em workflows diferentes ele não achava a base ("configuration not found"), e o ruleset, que barra o merge com achado do CodeQL, travou o PR #2. O check continua se chamando `codeql`. **Passo de transição:** depois do merge, apagar no GitHub as análises antigas `main.yml:codeql`, que não servem mais de base. O CodeQL que "pula pasta com ponto" vale agora só para o `codeql.yml`.
- Mais uma dependência de desenvolvimento (PyYAML) para a trava ler YAML de verdade.
- **O `gitleaks git` e o `gitleaks dir` pulam arquivo pelo nome** (`.svg`, `.pdf`, `.png`, lockfiles: a lista padrão dele, sem como desligar). Por isso cada modo de segredos tem um passo a mais, o [gitleaks_diff](../gitleaks-diff.md), que manda o diff inteiro, em bytes e sem filtro, ao `gitleaks stdin`, que não sabe o nome do arquivo e lê o texto de todos. A trava de segurança também reprova arquivo que o git esconde do diff por atributo, e todo binário versionável (SEC-01).

## Limites aceitos

- **Um comando escondido em variável ou base64 não se fecha por palavra.** A trava reprova `curl`, `wget`, `docker` e `podman` num `run`, mas existe sempre outro jeito de escrever o mesmo. Quem segura é o egress bloqueado: sem endereço na lista, o download não sai.
- **A regra `self-repository` do zizmor está desligada** (`.github/zizmor.yml`). O actionlint 1.7.12 recusa a forma `$/` que ela pede; além disso, num PR o workflow e a action vêm do mesmo commit, e PR de fork roda sem segredo e só com leitura. **Sai quando o actionlint aceitar `$/`.**
- **Os endereços do harden-runner vão ser ajustados no primeiro CI real.** A lista foi montada sem rodar no GitHub; se um job falhar por endereço faltando, o log diz qual, e o ajuste entra num PR com o motivo.
- O CodeQL e o Scorecard só gravam na aba Security depois que o repositório for publicado.
