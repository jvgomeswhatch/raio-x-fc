# Ferramentas do projeto

Tudo o que o Claude usa no Raio-X FC, por categoria. Atualizado em 10/12/2026.

- **Só neste projeto:** ligado no `.claude/settings.json` desta pasta.
- **Todos os projetos:** ligado em `~/.claude/settings.json` (`~` = `C:\Users\<você>`).
- **Roda sozinho:** tem automações que agem sem você chamar.

## Design

| Nome | Tipo | O que faz | Como chamar | Vale para | Roda sozinho |
| --- | --- | --- | --- | --- | --- |
| [taste-skill](https://github.com/Leonxlnx/taste-skill) | plugin, 2.5.1 | Compõe e constrói páginas | `/taste-skill:design-taste-frontend` | Só neste projeto | Só quando está em uso: confere a página num Chrome no fim |
| [impeccable](https://github.com/pbakaus/impeccable) | plugin, 4.13.1 | Critica, audita e lapida (`critique`, `polish`, `audit`, `harden`…) | `/impeccable:impeccable` | Só neste projeto | Sim: ao abrir, depois de editar e no fim de cada resposta |
| dataviz | skill da conta | Cores, eixos e formas dos gráficos | Pela ferramenta Skill | Todos os projetos | Não |

A taste cria, a impeccable lapida, a dataviz cuida dos gráficos (`.claude/rules/design.md`).

## Código

| Nome | Tipo | O que faz | Como chamar | Vale para | Roda sozinho |
| --- | --- | --- | --- | --- | --- |
| [ponytail](https://github.com/DietrichGebert/ponytail) | plugin | Solução mais simples e curta; o agente `revisor` usa o `ponytail-review` | `/ponytail:ponytail-review` | Todos os projetos | Sim: a cada mensagem |
| pyright-lsp (Anthropic) | plugin | O Claude entende os tipos do Python como um editor | Não tem comando | Só neste projeto | Sim: analisa os `.py` enquanto o Claude trabalha |
| pyright | programa do npm, 1.1.414 | O mesmo verificador de tipos, rodado pelo `tools.check` | `pyright` | Instalado no computador | Não |
| ruff | pacote Python, 0.17.7 | Lint (inclusive as regras de segurança `S`) e formato | Pelo `tools.check` | Este projeto (`.venv`) | Não |
| pytest + pytest-cov | pacote Python, 9.2.0 / 7.1.0 | Testes e coverage ≥ 90% | Pelo `tools.check` | Este projeto (`.venv`) | Não |
| defusedxml | pacote Python, 0.7.1 | Lê os SVG na trava da documentação sem os ataques de XML | Pela trava | Este projeto (`.venv`) | Não |

## Segurança

| Nome | Tipo | O que faz | Como chamar | Vale para | Roda sozinho |
| --- | --- | --- | --- | --- | --- |
| [security-audit](https://github.com/cloudflare/security-audit-skill) (Cloudflare) | skill | Revisão da fase; o agente `seguranca` a usa só no fechamento de fase | Pela ferramenta Skill | Todos os projetos | Não |
| security-guidance (Anthropic) | plugin | Avisa padrões perigosos a cada edição | Não tem comando | Todos os projetos | Sim: o tempo todo |
| claude-security (Anthropic) | plugin | Varredura profunda | `/claude-security:claude-security` | Todos os projetos | Sim |
| gitleaks | programa, 8.30.1 | Segredo no código: pre-commit, pasta e todo o histórico no CI | Pelo `tools.check` | Instalado no computador | Sim: no commit |
| CodeQL (`github/codeql-action`) | Action, v4.39.6, por SHA | Padrão perigoso no código (Python, JavaScript/TypeScript e Actions, `security-extended`); no lugar do Semgrep (ADR-022) | `pr.yml` (job `codeql`) e `main.yml` | Este projeto | Sim: PR, push na `main` e toda segunda |
| zizmor | pacote Python, 1.33.1 | Segurança dos workflows, modo pedante | Job `lint` do `pr.yml` | Este projeto (`.venv`) | Sim: no PR |
| actionlint | programa, 1.7.12 | Erros nos workflows | Job `lint`; instalado pelo `tools/ci/baixar.py` | Só no CI | Sim: no PR |
| harden-runner (`step-security`) | Action, v2.24.0, por SHA | Bloqueia a saída de rede do job, menos a lista de endereços | Primeiro passo de todo job | Este projeto | Sim: em todo job |
| dependency-review | Action, v5.0.1, por SHA | Barra dependência nova vulnerável ou com licença fora da lista | Job `dependencias` do `pr.yml` | Este projeto | Sim: no PR |
| OpenSSF Scorecard | Action, v2.6.0, por SHA | Nota de boas práticas do repositório, em SARIF | `scorecard.yml` | Este projeto | Sim: push na `main` e toda segunda |
| Dependabot | serviço do GitHub | PR semanal de Actions, pip e npm, com 7 dias de espera | `.github/dependabot.yml` | Este projeto | Sim: toda semana |
| pip-audit | pacote Python, 2.10.1 | Dependência com vulnerabilidade conhecida | CI | Este projeto | Sim: no CI |
| PyYAML | pacote Python, 6.0.4 | Lê os YAML de `.github/` na trava de segurança (`safe_load`) | Pela trava | Este projeto (`.venv`) | Não |

## Carga

| Nome | Tipo | O que faz | Como chamar | Vale para | Roda sozinho |
| --- | --- | --- | --- | --- | --- |
| k6 (Grafana) | programa, instalado pelo winget | Teste de carga e estresse do servidor MCP | O agente `carga` | Instalado no computador | Não |
| DynamoDB Local | imagem Docker (nasce na F2) | O banco dos contadores do rate limit no teste local | O agente `carga` | Docker do computador | Não |

## Automação do projeto (feita para o Raio-X FC)

| O quê | Onde | O que faz |
| --- | --- | --- |
| Gate de comandos | `.claude/hooks/proteger-trabalho.mjs` | Recusa comando destrutivo e guarda o trabalho sem commit antes de cada agente |
| Revisão obrigatória | `.claude/hooks/fim-de-resposta.mjs` + `criticos.json` | Mostra skills e agentes usados; exige revisão de segurança quando algo crítico mudou |
| Travas | `tools/travas/` | Documentação, segurança e carga, no pre-commit e no CI |
| Tudo de uma vez | `tools/check.py` | `.venv\Scripts\python -m tools.check` |
| Pre-commit | `tools/githooks/pre-commit` | Roda o `tools.check --staged`. Liga com `git config core.hooksPath tools/githooks` (só o usuário, uma vez; o `tools.check` reprova enquanto não estiver ligado) |
| Configuração do gitleaks | `tools/gitleaks.toml` | Regras padrão + as pastas geradas que ficam de fora, ancoradas na raiz |

## Agentes do projeto

Em `.claude/agents/`, um por arquivo, chamados nos passos de `.claude/rules/fluxo.md`. Nenhum faz commit nem merge.

| Agente | Quando entra | O que faz |
| --- | --- | --- |
| `seguranca` | Mudança em algo de `criticos.json` | Ataca a mudança, cobra teste e sabotagem de cada controle, ataca só o diff, com até 15 voltas (a `security-audit` só no fechamento de fase), responde com evidência |
| `carga` | Mudança em `mcp/` ou nos limites; fechamento de fase | Cenários k6 por ferramenta, rate limit, teto global, disjuntor; registra em `docs/carga.md` |
| `visual` | Mudança em `interface/` | Playwright em 360, 390 e 1280 px, axe, console, XSS na tela, regras de design |
| `revisor` | Sempre | Plano cumprido, regras, testes que testam, débito, código a mais (`ponytail-review`) |
| `documentador` | Sempre, no fim | `.md` + `.svg` de cada peça, visões, ADR, roadmap, até a trava passar |

## Atualizações

| Nome | Versão em 10/12/2026 | Atualiza sozinho? | Atualizar na mão |
| --- | --- | --- | --- |
| taste-skill | 2.5.1 | Sim | `claude plugin update taste-skill@taste-skill` |
| impeccable | 4.13.1 | Sim | `claude plugin update impeccable@impeccable` |
| pyright-lsp | catálogo oficial | Sim | `claude plugin update pyright-lsp@claude-plugins-official` |
| pyright | 1.1.414 | **Não** | `npm update -g pyright` (e a versão no `tools/package-lock.json`, que o CI instala) |
| gitleaks | 8.30.1 | **Não** | `winget upgrade Gitleaks.Gitleaks` (e a URL e o hash em `tools/ci/baixar.py`) |
| actionlint, zizmor, Actions do CI | ver Segurança | Dependabot abre o PR (Actions, pip e npm); actionlint só na mão | Trocar a versão e o hash em `tools/ci/baixar.py` (é decisão: ADR) |
| k6 | instalado em 10/12/2026 | **Não** | `winget upgrade GrafanaLabs.k6` |
| Pacotes Python | `tools/requirements-dev.txt` | **Não** | Trocar a versão no arquivo (é decisão: ADR) |

## Regra

Ao instalar, remover ou trocar qualquer plugin, skill ou ferramenta, atualize este arquivo.
