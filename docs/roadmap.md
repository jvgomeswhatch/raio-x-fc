# Roadmap

**Fase atual:** F0

A ordem é esta, sem datas: uma fase só começa quando a anterior fecha. O detalhe de cada fase está na seção 20 de `docs/projeto.md`. Uma fase fecha quando: todos os itens estão marcados, todos os controles dela em `docs/seguranca.md` têm teste (a trava cobra a partir da linha "Fase atual"), a carga da fase rodou (`docs/carga.md`) e o usuário conferiu.

## Antes das fases: o workflow

- [x] Regras, agentes, hooks, travas (documentação, segurança, carga), pre-commit e CI (ADR-020)
- [x] Servidor MCP otimizado e limites do rate limit decididos (ADR-021)
- [x] Monolito modular: uma pasta por parte, cada uma com README, arquitetura e ADRs (ADR-020)
- [x] Esteira do GitHub: checks do PR, `main` completa, saída bloqueada, hashes, CodeQL e Scorecard (ADR-022)
- [ ] Ligar o pre-commit (o usuário, uma vez): `git config core.hooksPath tools/githooks`

## F0: conta segura e orçamento

- [ ] MFA no root e usuário administrador com MFA
- [ ] AWS CLI v2 instalada e `aws login` configurado
- [ ] Os 3 orçamentos da seção 16.6 e o Cost Anomaly Detection
- [ ] Repositório público no GitHub, depois do gitleaks em todo o histórico (só com o OK do usuário)
- [ ] Controles da fase testados (SEC-01, SEC-02, CI-02, GATE-01, GATE-02, REV-01)

## F1: regras, esquema e fontes

- [ ] Regulamento do SSF lido; `diagnostico/regras/ssf_limites.yaml` com `confirmado: true`
- [ ] Situação jurídica dos 10 clubes confirmada
- [ ] `extrator/dados/fontes_clubes.yaml` com a página de transparência de cada clube
- [ ] Os 9 PDFs do piloto no S3 (Botafogo SAF, Palmeiras, Corinthians, 2023 a 2025)
- [ ] ADRs 001 a 019

## F2: base na AWS e servidor MCP no ar

- [ ] CDK: API Gateway HTTP API → Lambda (Web Adapter) → S3 `publico/` + tabela `limites`; cdk-nag
- [ ] Ferramentas `listar_clubes` e `contexto_economico`; a exportadora gera `economia.json` (cliente do Banco Central)
- [ ] Rate limit, teto global, limite do API Gateway e disjuntor (`mcp/limites.yaml`)
- [ ] Cenários k6 das ferramentas; carga local registrada
- [ ] Deploy pelo GitHub Actions com OIDC; requisitos com hash
- [ ] Conferir se o SDK do MCP em Python já implementa a especificação 2026-07-28
- [ ] Controles da fase testados

## F3: extração piloto

- [ ] Extrator com as etapas e proteções das seções 14.2 e 16.5; validações 1 a 6
- [ ] Gabarito manual dos 9 balanços; ≥ 98% dos campos batendo
- [ ] Controles da fase testados

## F4: KPIs, juros e SSF

- [ ] Indicadores, spread, sensibilidade à Selic e projeção de 3 anos, com testes
- [ ] `diagnostico/regras/faixas.yaml` e os pilares do SSF

## F5: escalar para 10 clubes × 5 anos

- [ ] ≈ 70 documentos, `diagnostico/dados/anresf.csv`, conferência com os relatórios

## F6: diagnóstico

- [ ] Causas dos 9 gargalos, `diagnostico/regras/catalogo_solucoes.yaml`, simulador em Python e `formulas_teste.json`
- [ ] Ferramentas `raio_x` e `simular_cenario`; resumo de 3 frases com a validação 7

## F7: interface e avaliação

- [ ] Exportadora: um JSON por clube e ano em `publico/`
- [ ] As 4 páginas, com o simulador em JavaScript passando nos mesmos casos
- [ ] Verificação de imagens: refaz o arquivo só com os pixels (nada em metadado nem depois do fim); só depois dela uma imagem entra no repositório (ADR-023)
- [ ] S3 privado + CloudFront com OAC e cabeçalhos de segurança
- [ ] Perguntas de teste e revisão humana
- [ ] Controles da fase testados

## S1 a S4: Sentinela

- [ ] S1: laboratório e gabarito
- [ ] S2: Sentinela no computador
- [ ] S3: Sentinela na AWS e relatório diário
- [ ] S4: avaliação, segurança, documentação e vídeo
