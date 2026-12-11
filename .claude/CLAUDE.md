# Raio-X FC

Plataforma que lê os balanços dos 10 maiores clubes do Brasil e mostra gargalo → causa → possíveis soluções, com a fonte (documento e página) de cada número. O **Sentinela** é a parte de observabilidade do projeto, só para o dono. Especificação completa: `docs/projeto.md`.

Responder e documentar em português (pt-BR).

## O fluxo é obrigatório, em toda tarefa

`.claude/rules/fluxo.md`: **plano → OK do usuário → execução → testes + segurança → revisor → documentação (.md + .svg) → aviso ao usuário antes do commit.** Sem OK explícito, nada é mudado nem instalado. Nenhum commit até o usuário liberar. O merge é sempre do usuário.

## Estrutura

Monolito modular: cada parte do produto na sua pasta, com fronteira clara (`.claude/rules/codigo.md`). Toda pasta de módulo tem `README.md` e `docs/` com a arquitetura e os ADRs dela; o código entra na fase em que é usado (`docs/roadmap.md`).

| Pasta | O que é |
|---|---|
| `mcp/` | Servidor MCP público |
| `interface/` | O site |
| `observabilidade/` | O Sentinela e o laboratório, só para o dono |
| `extrator/` | Leitura dos balanços em PDF |
| `diagnostico/` | A biblioteca de cálculo |
| `infra/` | A infraestrutura na AWS (CDK) |
| `tools/` | As travas (documentação, segurança, carga), o `check`, o pre-commit (`tools/githooks/`), o gitleaks e as dependências de desenvolvimento |
| `docs/` | Só o que é do sistema inteiro: `README.md` (mapa de toda a documentação; comece por ele), `projeto.md`, `arquitetura.md/.svg`, `roadmap.md`, `seguranca.md` (matriz ataque → controle → teste), `carga.md` |
| `.claude/rules/` | O padrão de produção, um arquivo por tema. O Claude Code carrega todos |
| `.claude/agents/` | `seguranca`, `revisor`, `visual`, `documentador`, `carga`: um arquivo por agente |
| `.claude/hooks/` | `proteger-trabalho` (recusa comando destrutivo e guarda o trabalho antes de cada agente) e `fim-de-resposta` (exige revisão de segurança quando algo crítico mudou) |
| `.claude/project-tools/README.md` | Inventário de plugins, skills e ferramentas, com versão e atualização |

Todo módulo tem `README.md` e `docs/` com `arquitetura.md/.svg` e um `.md` + `.svg` por peça. **Código sem documentação e SVG não passa** (`.claude/rules/documentacao.md`, trava `tools/travas/docs.py`).

## Comandos

- `.venv\Scripts\python -m tools.check`: tudo o que o pre-commit roda (ruff, testes com coverage ≥ 90%, testes dos hooks, as três travas, gitleaks).
- Nunca rode o que está em `.claude/rules/comandos.md`.

## Skills e plugins

Lista completa, versão e auditoria em `.claude/project-tools/README.md`. Ao instalar, remover ou trocar qualquer um, atualize esse arquivo.

- **Design:** `taste-skill` cria, `impeccable` critica e lapida (`.claude/rules/design.md`). `dataviz` nos gráficos.
- **Código:** `ponytail` (todos os projetos) e `pyright-lsp` (tipos do Python, só neste projeto).
- **Segurança:** o agente `seguranca` ataca só o diff do que é crítico, com até 15 voltas; a `security-audit` roda só no fechamento de fase.

Skill própria do projeto fica em `.claude/skills/<categoria>-<nome>/`, uma pasta por skill, direto dentro de `skills/`.

## Regra de organização

Só entra no projeto o que vai ser usado. Um agente por arquivo, uma skill por pasta, uma regra por tema.
