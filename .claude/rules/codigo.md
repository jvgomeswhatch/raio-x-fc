# Código

## Monolito modular

- Um repositório, um módulo por parte do produto, cada um na sua pasta:

  | Pasta | Parte |
  |---|---|
  | `mcp/` | Servidor MCP público |
  | `interface/` | O site |
  | `observabilidade/` | O Sentinela e o laboratório (`observabilidade/lab/`), só para o dono |
  | `extrator/` | Leitura dos balanços em PDF |
  | `diagnostico/` | A biblioteca de cálculo |
  | `infra/` | A infraestrutura na AWS (CDK) |
  | `tools/` | As travas, o `check`, o pre-commit e a configuração do gitleaks |

- Todo módulo existe desde o começo com `README.md` e `docs/` (`arquitetura.md` + `.svg` e os ADRs dele em `docs/adr/`); o código entra na fase em que é usado (`docs/roadmap.md`).
- Na raiz fica só o que uma ferramenta exige lá (`README.md`, `pyproject.toml`, `.gitignore`, `.gitattributes`, `.github/`, `.claude/`) e `docs/`, que é do sistema inteiro.
- **Um módulo nunca importa arquivo de outro.** A exceção é `diagnostico/`, que é a biblioteca de cálculo (função pura, sem AWS nem rede) usada pelo `mcp/` e pela exportadora. Nada de AWS dentro dela.
- Dentro do módulo, pastas por funcionalidade, não por tipo. Função auxiliar nasce perto de quem usa e só sobe quando um segundo lugar precisar.
- Termos do negócio em português, sem acento nem ç (`receita_recorrente`, `divida_liquida`, `nao_publicado`); termos técnicos em inglês (`handler`, `client`). Nunca `revenue` num arquivo e `receita` no outro.
- Nomes que contam o que acontece: `calcular_spread()`, não `process()`. Booleano começa com `pode_`, `tem_` ou `esta_`.

## O código calcula, a IA interpreta

- **Toda conta é feita por código testado.** A IA nunca calcula número, nunca escolhe solução fora do catálogo e nunca deduz causa (ADRs 011, 016, 017).
- Regra de negócio em **função pura**, sem I/O: `calcular_spread(juros, divida_media, selic_media)`. I/O (S3, DynamoDB, HTTP, Bedrock) fica na borda, num lugar só por módulo.
- As fórmulas existem em Python (`diagnostico/`) e em JavaScript (`interface/js/formulas.js`). Uma não muda sem a outra, e as duas passam no mesmo `formulas_teste.json`.

## Funções e tipos

- Cada função faz uma coisa. Retorno antecipado em vez de `if` aninhado. Mais de 3 parâmetros vira objeto (dataclass ou modelo pydantic). Nada de booleano solto na chamada: argumento nomeado.
- **Sem número mágico:** `90_000` vira `MAX_TOKENS_POR_CHAMADA`. Limites ficam em constante ou em `regras/*.yaml`.
- Type hints em tudo; o pyright confere. Nada de `Any` sem validação: entrada desconhecida é validada por pydantic antes de usar.
- Estado impossível não existe: `Literal["publicado", "nao_publicado", "publicado_com_atraso", "nao_calculavel"]`, não string solta.
- Comentário explica o porquê, não o quê. Código comentado vai embora: o git guarda.
- Atalho com limite conhecido leva `# shortcut: <o limite>, <quando trocar>`.

## Acessibilidade desde o primeiro componente

HTML semântico (botão é `<button>`), `label` em todo campo, `alt` em toda imagem, foco visível, contraste suficiente, navegação completa por teclado. Semáforo sempre com texto.

## Não repetir, sem exagerar

Regra de três: copiou uma vez, tudo bem; na terceira, extrai. Fonte única: o mesmo modelo pydantic valida a entrada e gera o tipo. Status, faixas e categorias numa constante só.

## Verificação

Antes de terminar: `.venv\Scripts\python -m tools.check`. Não desligue regra do ruff, do pyright ou do coverage para passar (`# noqa`, `# type: ignore`, `# pragma: no cover`): simplifique o código. Exceção só com o motivo no comentário e no plano aprovado.
