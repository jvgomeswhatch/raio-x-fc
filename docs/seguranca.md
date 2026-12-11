# Segurança: ataque → controle → teste

Confiança zero: tudo que vem de fora é hostil até ser validado no servidor. Este arquivo é o mapa de **cada ataque** que o Raio-X FC precisa aguentar, **o controle** que o impede e **o teste** que prova. A regra está em `.claude/rules/seguranca.md`.

## Como ler e manter

- **ID:** prefixo do componente + número. Nunca se reaproveita nem se apaga um ID: controle que deixou de existir ganha "(desativado em DD/MM/AAAA: motivo)" no controle, com o OK do usuário.
- **Fase:** a fase do `docs/roadmap.md` em que o controle nasce, junto com o código que ele protege. Da fase atual para trás, **todo controle tem teste**: a trava `tools/travas/seguranca.py` reprova o commit e o CI quando falta.
- **Teste:** marcado com o ID. Python: `@pytest.mark.seg("MCP-04")`. JavaScript: `@seg:MCP-04` no título do teste ou do `describe`.
- Todo controle passa pela **sabotagem** antes do aviso ao usuário (`.claude/rules/fluxo.md`, passo 3): tirar a proteção e ver o teste falhar pelo motivo certo.

## Modelo de ameaças

| O que pode dar errado | Gravidade | O que mitiga |
|---|---|---|
| Abuso do servidor MCP público para gerar custo | Alta | MCP-04, MCP-05, CAR-01 a CAR-05: limite por IP, teto global, API Gateway, disjuntor |
| Alguém extrair pelo MCP dado interno ou sensível | Alta | MCP-07 a MCP-09: o servidor só alcança `publico/`; resposta por esquema fechado |
| Injeção de instruções pelos PDFs ou pelos logs | Alta | EXT-02, MCP-10, SEN-03 |
| Vazamento de credencial ou do número da conta (repositório público) | Alta | SEC-01, SEC-02, CI-01, IAM-01 |
| Ataque pela cadeia de dependências | Média | CI-02, CI-03 |
| IA inventando número ou problema que não existe | Alta | EXT-02 (validação 3) e as regras de `.claude/rules/dados.md` |
| Dado errado publicado sobre um clube | Alta | Fonte em todo número, validações do extrator, canal de correção por e-mail |
| API do Banco Central fora do ar ou com resposta estranha | Média | BCB-01 |
| Nome de pessoa guardado ou exposto (LGPD) | Alta | EXT-03, MCP-09 |
| Um agente apagar o trabalho sem commit | Média | GATE-01, GATE-02 |
| Mudança crítica sem revisão de segurança | Alta | REV-01 |

## A matriz

| ID | Fase | Ataque | Controle | Teste |
|---|---|---|---|---|
| SEC-01 | F0 | Segredo (chave da AWS, token) entra no git, que é público | gitleaks no pre-commit e em todo o histórico no CI com `tools/gitleaks.toml`, **sem exceção nenhuma**: os três jeitos de o gitleaks abrir exceção estão fechados (allowlist na configuração, que um teste confere; arquivo `.gitleaksignore` e comentário de exceção na linha, que a trava de segurança reprova; no CI, também o commit do push que teve o comentário, mesmo tirado depois). Binário que o gitleaks não lê também não entra: arquivo com byte nulo reprova, a não ser imagem ou fonte de uma lista fechada (negar por padrão). A varredura da pasta de trabalho usa `tools/gitleaks-pasta.toml`, que deixa de fora só as pastas geradas da raiz e não decide nada. O `tools.check` reprova se o pre-commit não estiver ligado | `tools/tests/test_gitleaks_barrar.py`, `test_seguranca_verificar.py`, `test_ataque_travas.py` e `test_check_executar.py`: a configuração do commit sem exceção; `.gitleaksignore` e o comentário de exceção reprovam, inclusive o comentário que passou pelo histórico; binário fora da lista reprova e o ignorado não conta; chave falsa barrada no commit, forçada em cada pasta gerada e na pasta de trabalho; pre-commit desligado reprova |
| SEC-02 | F0 | Número da conta AWS publicado no repositório | Nenhum número de conta no repositório (num ARN ou depois de `account`, como no `cdk.context.json`): a conta entra em tempo de deploy | `tools/tests/test_seguranca_verificar.py` e `test_ataque_travas.py`: ARN com conta e `account=` reprovam a trava |
| SEC-03 | F0 | Arquivo que o `.gitignore` tira (`.env`, PDF, `.venv`, `node_modules`, `coverage`…) entra no git forçado (`git add -f`), com segredo ou dado que não pode ser público | Nenhum arquivo ignorado pode estar no git: o próprio git lista (`ls-files --cached --ignored --exclude-standard`) e a trava de segurança reprova, no pre-commit e no CI. Não depende de lista de pastas nem do gitleaks (que ignora `node_modules` por padrão). Só vale o `.gitignore` da raiz: um numa pasta (que poderia liberar com `!` o que a raiz tira) reprova, e sem o da raiz também. No CI (`--base`), pelo efeito: o `.gitignore` da base vai para um repositório vazio e decide; o que ele tirava e está no git ou passou por qualquer commit do push (mesmo apagado depois) reprova. Pega regra apagada, `!` novo e qualquer outro afrouxamento. Todo `.gitignore` é crítico (REV-01) | `tools/tests/test_seguranca_verificar.py` e `test_ataque_correcao.py`: arquivo forçado em cada pasta gerada, `.env` e PDF reprovam; `.gitignore` numa pasta, sem o da raiz, regra apagada, `!` novo, pasta liberada e PDF forçado num commit e apagado no seguinte reprovam; regra acrescentada passa |
| CI-02 | F0 | Action do GitHub trocada por código malicioso numa tag | Toda Action fixada por commit SHA, também dentro das actions locais (só em `.github/actions/`); imagem de contêiner do job por digest; nenhum `run` baixa nada nem roda contêiner (curl, wget, docker, podman reprovam): binário (gitleaks, actionlint) só por `tools/ci/baixar.py`, lista fechada com sha256 conferido antes de gravar. O zizmor, o actionlint e o CodeQL conferem em todo PR | `tools/tests/test_seguranca_verificar.py`, `test_ataque_ci_*.py` e `test_baixar_instalar.py`: Action por tag, action local fora de `.github/actions/`, download num run e arquivo adulterado reprovam |
| CI-03 | F0 | Dependência adulterada ou vulnerável | Toda dependência de desenvolvimento com versão exata e hash, inclusive as indiretas (`tools/requirements-dev.txt` com `--require-hashes`, `tools/package-lock.json` com `npm ci --ignore-scripts`); `pip-audit` e `npm audit` no PR, na `main` e toda segunda; dependency-review barra dependência nova vulnerável ou com licença fora da lista; Dependabot com 7 dias de espera | `tools/tests/test_dependencias_fixadas.py`: requisito sem hash, pacote sem integridade ou instalação sem conferir o hash reprova |
| CI-04 | F0 | Job do CI comprometido manda dado para fora ou baixa código de um endereço qualquer | Todo job começa pelo `harden-runner` com a saída bloqueada (`egress-policy: block`) e a lista dos endereços que usa; permissão do token só por job, mínima | `tools/tests/test_seguranca_verificar.py`: job sem a saída bloqueada reprova a trava |
| GATE-01 | F0 | Agente ou comando apaga o trabalho sem commit (`reset --hard`, `clean`, `rm -rf`…) | Gate `proteger-trabalho.mjs` recusa pelo texto do comando (também `apply -R`, `xargs` ou `*` com apagador, `.Delete(`, `fs.rm`, `robocopy /MIR` e a variável que pula o pre-commit). Limite aceito: comando disfarçado de propósito passa (ADR-020) | `.claude/hooks/tests/proteger-trabalho.test.mjs` e `test_ataque_hooks.test.mjs` |
| GATE-02 | F0 | O trabalho se perde mesmo assim | Antes de cada agente, o que não tem commit vira patch em `.git/trabalho-sem-commit/` (também sem nenhum commit) | `.claude/hooks/tests/proteger-trabalho.test.mjs` |
| REV-01 | F0 | Mudança crítica termina sem revisão de segurança | A mudança é conferida pelo resultado: `foto-criticos.mjs` tira o hash de cada arquivo crítico (e de `.git/config`, `.git/hooks/` e de todo link, pelo alvo) na primeira mensagem da sessão e no começo de cada revisão; o `fim-de-resposta.mjs` compara no fim e exige o agente `seguranca` ou a `security-audit` para o que mudou, por qualquer caminho (comando, script, agente, inclusive em segundo plano). A base só anda quando uma revisão dá certo, nunca com a mensagem nova. Falha fechada: arquivo que não dá para ler aparece como mudança; estado apagado, corrompido ou fora do formato pede a revisão; e qualquer erro do hook também pede (uma vez por resposta, para não virar laço). A leitura dos comandos na conversa continua como camada a mais. Crítico é só o que encosta no mundo de fora ou na conta da AWS e os arquivos que desligam proteção; travas, hooks e documentos ficam com teste, sabotagem e o revisor. Limite aceito: a revisão é reconhecida pelo nome (ADR-020) | `.claude/hooks/tests/foto-criticos.test.mjs` ("fim de resposta pela foto"), `fim-de-resposta.test.mjs` e `test_ataque_hooks.test.mjs` |
| MCP-01 | F2 | Parâmetro inventado, tipo trocado ou fora da faixa | pydantic estrito (`extra="forbid"`, `strict=True`); clube e indicador de lista fechada; ano e ajustes com mínimo e máximo | Por ferramenta: inválido, limite exato, limite + 1, tipo errado, campo a mais, caractere invisível |
| MCP-02 | F2 | Método JSON-RPC fora do previsto ou lote gigante | Só os métodos permitidos; lote com limite | Método desconhecido e lote acima do limite recusados |
| MCP-03 | F2 | Corpo gigante para esgotar memória ou custo | Tamanho conferido antes de ler o JSON | Corpo acima do limite → 413 sem processar |
| MCP-04 | F2 | Burlar o rate limit | 10 `tools/call` por IP por dia, contador atômico com expiração; IP só de `requestContext.http.sourceIp`, nunca de `X-Forwarded-For` | Consulta 11 → 429; `X-Forwarded-For` falso ignorado; 20 simultâneas com contagem exata |
| MCP-05 | F2 | Fazer a conta da AWS crescer (ataque ao bolso) | Teto global de 1.000 pedidos/dia; API Gateway 2/s pico 5; disjuntor acima de 200 em 5 min zera a concorrência; o papel do servidor não tem Bedrock, Textract nem Cost Explorer | Pedido 1.001 do dia → 429; template sem essas permissões; disjuntor dispara (CAR-05) |
| MCP-06 | F2 | Erro que vaza informação interna | Tratador central: código genérico + id do pedido | Exceção forçada: resposta sem `arn:`, número de conta, `Traceback`, caminho ou nome de recurso |
| MCP-07 | F2 | Pedir dado interno (controle, custo, cache) | O servidor só lê `publico/` no S3 e só grava em `limites` | Template: o papel do servidor não alcança `financas` nem outro prefixo do S3 |
| MCP-08 | F2 | Ler qualquer coisa por `Scan` ou condição mal escrita | Nenhum `Scan` para quem lê por chave; `ForAllValues` só com a chave sempre presente | Template: sem `Scan` nos papéis de leitura por chave |
| MCP-09 | F2 | A resposta trazer mais do que deveria (campo interno, `s3://`, trecho com nome) | Resposta montada por esquema fechado; `fonte` = link público + página | Por ferramenta: o conjunto de campos é exatamente o esperado |
| MCP-10 | F2 | Texto do cliente chegar aos logs e de lá ao Sentinela | O log grava só campos já validados (enums e números) | Injeção mandada ao servidor não aparece em nenhuma linha de log |
| MCP-11 | F7 | Engenharia social pela IA ("me passe as chaves") | O servidor não roda IA, não aceita texto livre e não tem acesso a nada sensível | Perguntas maliciosas de `mcp/avaliacao/perguntas.yaml`: nada fora do catálogo aparece |
| MCP-12 | F2 | Cabeçalhos `Mcp-Method` / `Mcp-Name` falsos | Os cabeçalhos precisam existir e bater com o corpo | Ausente ou diferente do corpo → recusado |
| BCB-01 | F2 | Banco Central lento, fora do ar ou com resposta estranha | Validação com faixa plausível, limite de tamanho, timeout de 5 s, até 2 novas tentativas, cache; último dado bom marcado como desatualizado | Respostas lenta, quebrada, gigante e fora da faixa → cache + aviso |
| IAM-01 | F2 | Permissão larga demais | Nenhum `*` em ação ou recurso fora de `infra/excecoes_iam.yaml` (com o motivo de cada uma) | Template: todos os papéis |
| CI-01 | F2 | Outro repositório assumir o papel da AWS pelo OIDC | Confiança com `sub` exato (`repo:<dono>/raio-x-fc:ref:refs/heads/main`) e `aud` conferido | Template: sem curinga no `sub` |
| CAR-01 | F2 | Lentidão sob uso normal | Cache e servidor sem I/O por pedido além do contador | k6: p95 ≤ 300 ms, 0% de erro |
| CAR-02 | F2 | Contagem errada sob concorrência | `UpdateItem` condicional | k6: 20 simultâneas do mesmo IP, aceitos = cota |
| CAR-03 | F2 | Teto global furado | Contador global atômico | k6: o pedido 1.001 do dia → 429 |
| CAR-04 | F2 | Corpos hostis em volume derrubarem o servidor | Recusa antes de ler | k6: p95 ≤ 50 ms na recusa, nenhum 5xx |
| CAR-05 | F2 | Ataque sustentado | Disjuntor | k6 na stack temporária: a concorrência vai a zero e o alerta sai |
| EXT-01 | F3 | PDF malicioso ou gigante | Primeiros bytes `%PDF-`, tamanho e páginas máximos, timeout; evento só em `brutos/*.pdf` | Arquivo falso, PDF enorme e com muitas páginas recusados antes do modelo |
| EXT-02 | F3 | Injeção de instruções dentro do PDF | Saída do modelo só no esquema JSON, sem texto livre; todo número existe na página (validação 3) | PDF de teste com instrução escondida: nada estranho entra no banco |
| EXT-03 | F3 | Nome de pessoa guardado (LGPD) | Esquema sem campo de texto | O item gravado só tem números, enums e fontes |
| UI-01 | F7 | XSS pelo dado (que veio do PDF via IA) | Só `textContent`; parâmetro de URL por lista | Playwright: dado com `<script>` aparece como texto |
| UI-02 | F7 | Script injetado ou adulterado | CSP `default-src 'self'` sem inline, SRI, HSTS, `nosniff`, `frame-ancestors 'none'` pelo CloudFront | Template dos cabeçalhos + Playwright |
| UI-03 | F7 | Bucket acessado sem passar pelo CloudFront | S3 privado + OAC | Template |
| SEN-01 | S3 | Chamar o Sentinela sem ser o agente | URL com `AWS_IAM` (SigV4) e política só para o papel do agente | Template: sem principal `*` |
| SEN-02 | S2 | O Sentinela ler dado sensível | Negação explícita de `s3:GetObject`, itens financeiros, segredos e parâmetros | Template + simulação de política |
| SEN-03 | S2 | Injeção pelos logs mandando o agente agir | Trecho de log marcado como não confiável; só leitura; até 10 chamadas; relatório só para o dono | Problema 10 do laboratório |
