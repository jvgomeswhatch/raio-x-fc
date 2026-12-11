# Testes de carga

O registro de cada execução dos cenários k6 do servidor MCP, **como saiu**. O que não rodou nunca entra como aprovado. Quem roda e registra é o agente `carga` (`.claude/agents/carga.md`); os cenários ficam em `mcp/carga/<ferramenta>.js` e as metas, em `docs/seguranca.md` (linhas `CAR-`).

| Data | O que mudou | Onde | Cenário | Ferramenta | Pedidos | p50 | p95 | p99 | Erro | 429 esperados × obtidos | Meta |
|---|---|---|---|---|---|---|---|---|---|---|---|

Nenhuma execução ainda: o servidor nasce na F2.
