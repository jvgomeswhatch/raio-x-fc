# Mapa da documentação

Comece por aqui e abra só o arquivo que interessa.

## O projeto

| Documento | O que tem |
|---|---|
| [projeto.md](projeto.md) | A especificação completa: produto, dados, indicadores, arquitetura, orçamento, segurança |
| [roadmap.md](roadmap.md) | A fase atual, o que vem a seguir e o que está pronto |
| [arquitetura.md](arquitetura.md) | O sistema hoje (hooks, travas, pre-commit, esteira, proteção da `main`) e os módulos que ainda não têm código, com o diagrama |
| [seguranca.md](seguranca.md) | Modelo de ameaças e a matriz ataque → controle → teste |
| [carga.md](carga.md) | O registro de cada teste de carga, como saiu |
| [ci.md](ci.md) | A esteira do GitHub: o que roda no PR, o que roda na `main` e as defesas |

## Decisões (ADRs)

| ADR | Decisão |
|---|---|
| [020](../tools/docs/adr/020-fluxo-de-trabalho.md) | Fluxo de trabalho com travas automáticas, limites aceitos e a estrutura em módulos (em `tools/`) |
| [021](../mcp/docs/adr/021-servidor-mcp-otimizado.md) | Servidor MCP otimizado, que só alcança o que já é público (em `mcp/`) |
| [022](../tools/docs/adr/022-esteira-pr-e-main.md) | A esteira dividida entre PR e `main`, saída bloqueada, hashes, `baixar.py`, CodeQL no lugar do Semgrep (em `tools/`) |

| [023](adr/023-imagens-dos-clubes.md) | Escudos e fotos de clubes liberados; nenhum binário até a verificação de imagens da F7 (vale para o sistema inteiro) |

Cada ADR fica na pasta da parte que ele decide (`<módulo>/docs/adr/`); o que vale para o sistema inteiro fica em `docs/adr/`. Os ADRs 001 a 019 (seção 15 do `projeto.md`) viram arquivos na F1.

## As ferramentas do projeto

| Documento | O que tem |
|---|---|
| [tools/docs/arquitetura.md](../tools/docs/arquitetura.md) | As travas, o `tools.check`, o `gitleaks_diff` e o `baixar` (o programa do CI) |
| [tools/docs/gitleaks-diff.md](../tools/docs/gitleaks-diff.md) | O gitleaks lendo o texto de todo arquivo, sem olhar o nome |
| [.claude/hooks/docs/arquitetura.md](../.claude/hooks/docs/arquitetura.md) | Os hooks do Claude Code |
| [.claude/project-tools/README.md](../.claude/project-tools/README.md) | Inventário de plugins, skills e programas |

## Como trabalhar

As regras ficam em `.claude/rules/` (um arquivo por tema) e o fluxo obrigatório em `.claude/rules/fluxo.md`.
