# Testes

## Coverage: mínimo de 90% em tudo

- **Todo módulo e toda ferramenta do projeto têm coverage ≥ 90%** em linhas, ramos e funções. Abaixo disso o teste falha, o pre-commit barra e o CI fica vermelho. Vale também para as travas (`tools/`) e para os hooks (`.claude/hooks/`).
- Python: `pytest --cov=<módulo> --cov-branch --cov-fail-under=90`. JavaScript: `node --test` com `--test-coverage-lines=90 --test-coverage-branches=90 --test-coverage-functions=90`. Páginas da interface: Playwright com coverage V8 (`monocart-coverage-reports`) e o mesmo mínimo (nasce na F7).
- Teste escrito só para subir o número é proibido: linha sem cobertura é suspeita de código sem uso. Antes de testar, confira se ela precisa existir.
- Proibido `# pragma: no cover`, `--cov-fail-under` menor ou arquivo tirado da medição para passar.

## Como testar

- Python: `pytest`. Função pura testada direto, com os casos de borda: zero, limite exato, valor negativo, `None`, estado errado, rodar duas vezes.
- Propriedade (Hypothesis) nas funções de dinheiro e de projeção: a dívida projetada nunca fica negativa, o consolidado é a soma das entidades, a ordem das chamadas não muda o resultado.
- **Fórmulas nos dois lados:** `formulas_teste.json` roda em `pytest` (Python) e em `node --test` (JavaScript), com os mesmos casos e o mesmo resultado.
- **O CI nunca chama a AWS, o Bedrock nem o Banco Central.** PDFs de teste e respostas de API ficam gravados em `tests/fixtures/` (PDF de teste é sintético, nunca de clube). AWS nos testes só por mocks locais ou pelo DynamoDB Local no Docker.
- Teste da infraestrutura: `cdk synth` + asserções no template e cdk-nag. Sem deploy.
- Nome do arquivo: `test_<assunto>_<acao>.py`, perto do código, em `<módulo>/tests/`.
- Sem espera fixa (`time.sleep`, `waitForTimeout`): espere pelo estado. Teste instável se corrige na hora; nunca `skip`, `xfail` ou `.only`.
- Corrigiu um bug? Primeiro o teste que reproduz, falhando pelo motivo certo. Depois a correção.

## Segurança

Cada controle de `docs/seguranca.md` tem teste marcado com o ID (`@pytest.mark.seg("MCP-01")`). Toda proteção passa pela sabotagem (`fluxo.md`, passo 3). Para cada ferramenta MCP, no mínimo: valor inválido, limite exato, tipo errado, campo a mais, tamanho acima do limite, injeção de texto, resposta com os campos exatos, log sem dado do cliente.

## Interface (visual)

Toda mudança visual é testada com Playwright: prints em 360, 390 e 1280 px, axe sem violação, console sem erro, teclado, e os itens de `design.md`.

## Carga

Toda ferramenta MCP nasce com o seu cenário k6 em `mcp/carga/<ferramenta>.js` (a trava `tools/travas/carga.py` cobra). O agente `carga` roda os cenários locais a cada mudança no servidor e o cenário na AWS temporária no fechamento da fase. Resultado em `docs/carga.md`, como saiu.

## Só roda o que mudou

O pre-commit e o CI rodam os testes dos módulos que mudaram. Tudo roda quando muda dependência, configuração da raiz, `diagnostico/` ou `tools/`.
