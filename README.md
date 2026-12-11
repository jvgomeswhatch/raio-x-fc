# Raio-X FC

Uma plataforma que lê os balanços dos 10 maiores clubes do Brasil e mostra, para cada um, **onde estão os gargalos financeiros, o que os causa e quais caminhos podem melhorar a situação**, inclusive simulando o efeito dos juros na dívida. Cada número mostra de qual página do balanço saiu.

O **Sentinela** é a parte de observabilidade: uma IA que vigia a infraestrutura na AWS e manda um relatório toda manhã.

> Estimativa feita a partir das demonstrações financeiras publicadas pelos clubes. Não é uma avaliação oficial da Anresf nem da CBF.

## Estado

Fase **F0** (`docs/roadmap.md`). O workflow de desenvolvimento está pronto; o produto começa na F1.

## Onde está cada coisa

Monolito modular: cada parte na sua pasta, cada pasta com `README.md` e `docs/` (arquitetura, diagramas e as decisões dela).

| Pasta | O que é |
|---|---|
| [mcp/](mcp/) | Servidor MCP público: as ferramentas que o Claude e outros clientes chamam |
| [interface/](interface/) | O site |
| [observabilidade/](observabilidade/) | O Sentinela e o laboratório, só para o dono |
| [extrator/](extrator/) | Leitura dos balanços em PDF |
| [diagnostico/](diagnostico/) | A biblioteca de cálculo: indicadores, juros, SSF, causas, simulador |
| [infra/](infra/) | A infraestrutura na AWS (CDK) |
| [tools/](tools/) | As travas, o `check` e o pre-commit |
| [docs/](docs/) | O que é do sistema inteiro; comece pelo [mapa](docs/README.md) |
| [.claude/](.claude/) | Como o projeto é desenvolvido com o Claude Code: regras, agentes e hooks |

## Como rodar as verificações

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install --require-hashes -r tools/requirements-dev.txt
npm install --global pyright@1.1.414
winget install Gitleaks.Gitleaks
.venv\Scripts\python -m tools.check
```

O `tools.check` roda o ruff, o pyright, os testes com coverage ≥ 90%, os testes dos hooks, as travas de documentação, segurança e carga, e o gitleaks. `--so lint|testes|travas|segredos` roda um grupo só; `--base origin/main` compara com a base, como no PR.

## A esteira (GitHub Actions)

- **`pr.yml`**, em todo PR: seis jobs em paralelo (`lint`, `testes`, `travas`, `segredos`, `codeql`, `dependencias`), cada um só no que o PR mudou. São os checks obrigatórios para o merge na `main`.
- **`main.yml`**, depois do merge e toda segunda: o check completo, o gitleaks no histórico inteiro, o CodeQL no código todo e as dependências.
- **`scorecard.yml`**: a nota de segurança da OpenSSF.

Detalhes em [docs/ci.md](docs/ci.md).

Pedido de correção de um dado: joaogomesvitor@hotmail.com.
