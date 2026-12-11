# Dados financeiros

- **O balanço é a fonte da verdade.** Todo número guardado tem documento e página de origem (`fontes`). Número sem fonte não entra no banco: a validação recusa.
- **Dinheiro em reais inteiros** (`int`), nunca `float`. O extrator converte "R$ mil" na entrada e guarda a unidade original. Taxas e percentuais em `Decimal` com a precisão definida, formatados só na tela.
- **Dado ausente é informação:** status `publicado`, `nao_publicado`, `publicado_com_atraso` ou `nao_calculavel`. Nunca zero no lugar de "não informado"; campo não informado é `None`.
- Uma linha por **clube + ano + entidade** (`associacao`, `saf`, `consolidado`). O consolidado é calculado, nunca extraído (ADR-013).
- **Nenhum nome de pessoa** é extraído ou guardado (LGPD): só valores agregados. O esquema não tem campo de texto livre.
- **Idempotência da extração:** o hash SHA-256 do PDF é a chave. PDF já processado não é processado de novo; reprocessar é decisão explícita.
- Regras que mudam (limites do SSF, faixas, catálogo de soluções) ficam em `regras/*.yaml` versionado, nunca no código. A interface mostra a versão.
- **O que é público e o que é interno:** a exportadora grava em `publico/` (S3) só o que o site e o servidor MCP podem mostrar. Itens de controle (`DOC#`, `ANRESF#`, `BCB#`, gasto do dia) nunca saem da tabela `financas`.
- `fonte` pública = link do PDF no site do clube + página. Nunca trecho de texto, nunca o caminho `s3://`.
- Correção de um dado: registrada (o quê, quando, de onde veio o pedido, o valor antigo e o novo) e reprocessada pela validação.
- Projeção de juros é cenário, nunca previsão: sempre com os limites da seção 10.3 do `docs/projeto.md`.
