# Arquitetura de tools
![As travas e o check](arquitetura.svg)

`tools/` guarda o que protege o repositório antes do commit. Cada peça tem o seu `.md` e `.svg`.

| Peça | O que faz |
|---|---|
| [check](check.md) | Roda tudo (ruff, testes, hooks, travas, gitleaks) num comando |
| [gitleaks_diff](gitleaks-diff.md) | Manda o texto de todo arquivo ao gitleaks, sem olhar o nome nem a extensão |
| [travas](travas.md) | As três travas: documentação, segurança e carga |
| [baixar](baixar.md) | Instala no CI o gitleaks e o actionlint, com o hash conferido antes de gravar |

A esteira do GitHub (o que roda no PR e na `main`) está em [docs/ci.md](../../docs/ci.md) e no [ADR-022](adr/022-esteira-pr-e-main.md).

O fluxo de trabalho e seus limites aceitos estão no [ADR-020](adr/020-fluxo-de-trabalho.md).
