# ADR-021: Servidor MCP otimizado, que só alcança o que já é público

**Data:** 10/12/2026 · **Status:** aceita · **Muda:** seções 6, 12, 14, 16.5 e 17.2 de `docs/projeto.md`

## Contexto

O plano original tinha 11 ferramentas, e o "raio-x" de um clube precisava de 4 chamadas (`kpis` → `diagnostico` → `juros` → `simular_ssf`). O servidor lia o DynamoDB e consultava o Banco Central a cada pedido. O usuário quer um rate limit rigoroso (cerca de 10 consultas por dia) e confiança zero.

Fatos conferidos em 10/12/2026:

- A especificação do MCP de 28/07/2026 acabou com o `initialize` e com as sessões: cada pedido é independente, e a lista de ferramentas traz `ttlMs` para o cliente guardar em cache. Uma chamada de ferramenta é 1 pedido HTTP.
- Os conectores em todos os apps do Claude (claude.ai, Desktop, Cowork, celular) saem dos servidores da Anthropic (artigo de suporte "custom connectors"; faixas 160.79.104.0/21 e 153.61.208.0/20). Quem usa por esses apps divide o mesmo IP.

## Escolha

- **6 ferramentas:** `listar_clubes`, `raio_x(clube, ano)`, `comparar`, `evolucao`, `simular_cenario`, `contexto_economico`. O `raio_x` devolve tudo numa chamada só. O `fonte` virou parte de cada número (link público + página, sem trecho de texto).
- **O servidor lê os mesmos JSON que o site** (`publico/` no S3), guardados na memória da Lambda. A exportadora atualiza o `economia.json` uma vez por dia. O servidor não acessa o DynamoDB `financas` nem a internet.
- **Rate limit:** 10 `tools/call` por IP por dia; 1.000 pedidos por dia no total; API Gateway com 2 pedidos/s e pico de 5; disjuntor acima de 200 pedidos em 5 minutos, que zera a concorrência até o usuário religar. Contadores na tabela `limites`, com escrita atômica e expiração automática. Números em `mcp/limites.yaml`, cada um com teste.
- **Opção (a), aceita com ressalva:** os usuários dos apps do Claude dividem a mesma cota diária, e a mensagem de limite diz isso.
- **Canal de correção:** link de e-mail para joaogomesvitor@hotmail.com, sem formulário nem servidor.

## Opções descartadas

- 11 ferramentas e o prompt `raio_x` com 4 chamadas: 4× mais pedidos e leituras por pergunta.
- Tabela `controle` separada da `financas`: desnecessária, porque o servidor não acessa nenhuma das duas.
- WAF para o limite por IP: custa no mínimo cerca de US$ 5 por mês, proibido pela seção 16.5.
- Cota separada para os IPs da Anthropic (opção b): recusada pelo usuário.

## Consequências

- Uma pergunta = 1 pedido. O limite por IP passa a ser exato.
- **Dado sensível não sai pelo MCP porque o servidor não tem acesso a ele**, e não por causa de um filtro.
- Interface e MCP mostram exatamente os mesmos números (o mesmo JSON).
- Falta confirmar na F2 se o SDK do MCP em Python já implementa a especificação 2026-07-28.
