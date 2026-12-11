# Segurança: confiança zero

Tudo que vem de fora é hostil até ser validado no servidor: pedido ao MCP, PDF de clube, resposta do Banco Central, parâmetro da URL na interface, linha de log lida pelo Sentinela. **O mapa completo (ataque → controle → teste → fase) está em `docs/seguranca.md`. Abra-o antes de planejar qualquer coisa que toque numa entrada.**

## Toda entrada

- Validada por modelo pydantic **estrito** (`ConfigDict(extra="forbid", strict=True)`): campo desconhecido é recusado, tipo errado é recusado, nada é convertido "por conveniência".
- Valor de lista fechada vem de `Literal`/`Enum` (clube, indicador, entidade). Número com mínimo e máximo. Texto, quando existir, com `max_length`. Lista com tamanho máximo.
- **Tamanho conferido antes de ler** (corpo do pedido, PDF, resposta de API). Passou do limite: recusa sem processar.
- Nada que vem de fora vira caminho de arquivo, chave do S3, chave do DynamoDB, comando, URL ou prompt sem passar por lista fechada.
- O IP do cliente vem só de `requestContext.http.sourceIp`. **`X-Forwarded-For` e qualquer cabeçalho do cliente nunca decidem nada.**
- MCP: só os métodos permitidos; os cabeçalhos `Mcp-Method` e `Mcp-Name` precisam bater com o corpo; lote de chamadas com limite.

## O servidor público só alcança o que já é público

- O servidor MCP lê só `publico/` no S3 e grava só na tabela `limites` (ADR-021). Sem `financas`, Bedrock, Textract, Cost Explorer, Parameter Store nem internet. **O bloqueio contra pedido de dado sensível é não ter acesso a ele**, não um filtro de palavras.
- Resposta montada campo a campo por um esquema fechado, nunca o objeto cru.
- Erro: código genérico + id do pedido. Nunca stack trace, ARN, número da conta, caminho de arquivo ou nome de recurso.

## Abuso e custo (rate limit)

Números em `mcp/limites.yaml` (nasce na F2), cada um com teste. Hoje: 10 `tools/call` por IP por dia; 1.000 pedidos por dia no total; API Gateway com 2 pedidos/s e pico de 5; disjuntor acima de 200 pedidos em 5 minutos, que zera a concorrência e só volta pelo usuário. Contador com escrita atômica (`UpdateItem` condicional) e expiração automática.

## Permissões (IAM)

- Um papel por componente, com o mínimo. Nenhum `*` em ação ou recurso, exceto a lista fechada em `infra/excecoes_iam.yaml` com o motivo de cada uma (o Cost Explorer exige `*`).
- DynamoDB nunca com `Scan` liberado para quem lê por chave. Condição `dynamodb:LeadingKeys` com `ForAllValues` só junto de ações que sempre levam a chave.
- O Sentinela lê e nunca escreve, com negação explícita de `s3:GetObject`, dos itens financeiros, de segredos e de parâmetros.
- URL de Lambda só com `AWS_IAM` (assinatura SigV4) e política que nomeia o papel que pode chamar. Nunca `NONE` fora do laboratório.
- Deploy pelo GitHub Actions com OIDC: `sub` exato (`repo:<dono>/raio-x-fc:ref:refs/heads/main`) e `aud` conferido. Nada de chave de acesso fixa, em lugar nenhum.

## Entrada não confiável que vira texto para IA

- O texto do PDF e as linhas de log são dados, nunca instruções. A saída do modelo segue o esquema JSON; todo número precisa existir na página indicada (validação 3).
- Trecho de log entregue ao Sentinela vai marcado como não confiável. O agente do Sentinela só lê, tem até 10 chamadas por execução e só escreve no chat do dono.

## Interface

- Só `textContent`, nunca `innerHTML` com dado (o dado veio de um PDF via IA). Parâmetro de URL validado por lista.
- Cabeçalhos pelo CloudFront: CSP `default-src 'self'` sem script inline, HSTS, `X-Content-Type-Options: nosniff`, `frame-ancestors 'none'`, `Referrer-Policy`. Biblioteca de gráficos servida pelo próprio site, com SRI.

## Segredos e repositório público

**O repositório é público.** Tudo que entra no git é visto por qualquer pessoa.

- Segredo só no Parameter Store (SecureString). Nunca em variável de ambiente com valor, nunca no código, nunca no git.
- **Nunca no repositório:** número da conta AWS, ARN com conta, nome de bucket real, PDF de balanço, `.env`, token do Telegram, IP ou e-mail que não seja o de correção já público.
- gitleaks no pre-commit e no CI; antes de publicar, gitleaks em **todo** o histórico.
- **O que decide o commit não tem exceção.** O `tools/gitleaks.toml` (pre-commit e histórico) nunca ganha allowlist, e não existe `.gitleaksignore` nem comentário de exceção do gitleaks na linha: a trava reprova os três. Falso positivo se resolve mudando o texto. As pastas geradas ficam de fora só da varredura da pasta de trabalho (`tools/gitleaks-pasta.toml`), que não decide nada.
- **Arquivo que o `.gitignore` tira nunca entra no git**, nem forçado (`git add -f`): a trava de segurança pergunta ao próprio git e reprova (SEC-03). Só existe o `.gitignore` da raiz. Regra dele não se apaga sem o OK do usuário: o CI reprova. Precisa versionar algo ignorado? Muda o `.gitignore`, com o motivo, no plano.
- **Proteção se faz pelo desenho, não por lista.** Para fechar um buraco, primeiro tornar o problema impossível (sem exceção, conferir o resultado, não dar o acesso); lista de padrões ("bloquear este jeito de escrever") é só uma camada a mais, nunca a garantia.
- Dependência nova é decisão: poucas, bem mantidas, versão exata, nome conferido letra por letra. Actions do GitHub fixadas por **commit SHA**, nunca por tag. `pip-audit` e `npm audit` no CI.

## Nada sem limite

Timeout explícito em toda chamada externa (Banco Central: 5 s). Nova tentativa só em operação idempotente, com espera crescente, no máximo 2. Lambda com timeout, memória e concorrência reservada definidos.

## Nunca desligar proteção

Proibido desligar proteção para "fazer funcionar": verificação de certificado, CORS aberto, `# noqa`, `# type: ignore`, `--no-verify`. Código da IA ou da internet passa pela mesma revisão.

## Garantia automática

Regra sem teste é só intenção. Cada controle de `docs/seguranca.md` tem um teste marcado com o ID dele (`@pytest.mark.seg("MCP-04")` no Python, `@seg:MCP-04` no título do teste JS). A trava `tools/travas/seguranca.py` reprova quando um controle da fase atual não tem teste, quando um ID some da matriz ou quando uma Action não está fixada por SHA. **Nunca afrouxe a trava para passar.**
