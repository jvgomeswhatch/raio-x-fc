# Arquitetura do sistema
![O sistema hoje: ferramentas que existem e módulos que ainda não têm código](arquitetura.svg)

Este documento mostra o que existe de verdade hoje (fase F0) e o que ainda vai nascer. O que existe é o workflow que protege o repositório; os módulos do produto ainda não têm código e nascem nas fases do [roadmap](roadmap.md). O desenho completo do produto na AWS está na seção 14 do [projeto](projeto.md).

## O que existe hoje

| Parte | O que faz | Documentação |
|---|---|---|
| Hooks do Claude Code (`.claude/hooks/`) | Recusam comando perigoso, guardam o trabalho sem commit antes de cada agente e exigem revisão de segurança quando algo crítico muda | [arquitetura dos hooks](../.claude/hooks/docs/arquitetura.md) |
| Travas e `tools.check` (`tools/`) | Barram documentação faltando, segredo, arquivo escondido do gitleaks e ferramenta MCP sem carga; rodam ruff, pyright, testes (coverage ≥ 90%) e gitleaks | [arquitetura de tools](../tools/docs/arquitetura.md), [check](../tools/docs/check.md), [travas](../tools/docs/travas.md), [gitleaks_diff](../tools/docs/gitleaks-diff.md) |
| Pre-commit (`tools/githooks/`) | Roda o `tools.check --staged` antes de cada commit | [check](../tools/docs/check.md) |
| Esteira no GitHub (`.github/`) | `pr.yml` com 5 jobs (lint, testes, travas, segredos, dependencias), `codeql.yml` (PR, `main` e segunda), `main.yml` completo, Scorecard e Dependabot | [ci.md](ci.md), [ADR-022](../tools/docs/adr/022-esteira-pr-e-main.md) |
| Proteção da `main` (ruleset do GitHub) | PR obrigatório, os 6 checks verdes, CodeQL bloqueando e sem force push; o merge é só do dono | [ci.md](ci.md) |

## O que ainda não tem código

| Módulo | Nasce em | O que será |
|---|---|---|
| `infra/` | F2 | A infraestrutura na AWS (CDK) |
| `mcp/` | F2 | O servidor MCP público (a pasta só tem o [ADR-021](../mcp/docs/adr/021-servidor-mcp-otimizado.md)) |
| `extrator/` | F3 | A leitura dos balanços em PDF |
| `diagnostico/` | F4 | A biblioteca de cálculo (indicadores, juros, SSF) |
| `interface/` | F7 | O site, a verificação de imagens e as 4 páginas |
| `observabilidade/` | S1 a S4 | O Sentinela e o laboratório, só para o dono |

Cada módulo ganha `README.md` e `docs/arquitetura.md` com `.svg` quando a pasta nascer. A decisão sobre as imagens do site está no [ADR-023](adr/023-imagens-dos-clubes.md).

## Como as partes se ligam hoje

1. Quem escreve código (a pessoa ou o Claude Code) passa pelos hooks do Claude Code, que protegem o trabalho sem commit.
2. Em cada commit, o pre-commit roda o `tools.check`: testes, travas e gitleaks.
3. No PR, a esteira repete o check em 5 jobs paralelos, mais o CodeQL em workflow próprio; a proteção da `main` só deixa o merge com tudo verde.
4. Depois do merge, a `main` roda o check completo e o gitleaks no histórico inteiro.
