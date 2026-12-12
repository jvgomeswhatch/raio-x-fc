import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, test } from 'node:test';
import { fileURLToPath } from 'node:url';

import { MARCA, avaliar, classificador, lerConfiguracao, processar, textoDoUsuario } from '../fim-de-resposta.mjs';

const HOOK = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'fim-de-resposta.mjs');
const PROJETO = path.resolve('/projeto-teste');
const CFG = lerConfiguracao();

// Monta as linhas do transcript como o Claude Code grava.
const usuario = (texto) => JSON.stringify({ type: 'user', message: { content: texto } });
const ferramenta = (id, name, input) => JSON.stringify({ type: 'assistant', message: { content: [{ type: 'tool_use', id, name, input }] } });
const resultado = (id, extra = {}) =>
  JSON.stringify({ type: 'user', message: { content: [{ type: 'tool_result', tool_use_id: id, ...extra.bloco }] }, ...extra.evento });
const aviso = () => JSON.stringify({ type: 'attachment', attachment: { type: 'hook_additional_context', content: `${MARCA} revise` } });

const rodar = (...linhas) => avaliar(linhas, CFG, PROJETO);
const pedeRevisao = (saida) => saida.hookSpecificOutput?.additionalContext?.includes(MARCA) === true;

describe('classificador de arquivos', () => {
  const { arquivoCritico } = classificador(CFG, PROJETO);
  const criticos = [
    ['mcp/ferramentas/raio_x.py', 'Servidor MCP público'],
    ['extrator/handler.py', 'Extração de PDFs'],
    ['infra/stacks/produto.py', 'Infraestrutura'],
    ['observabilidade/server.py', 'Sentinela'],
    ['interface/js/formulas.js', 'Interface'],
    ['diagnostico/custos.py', 'Custo'],
    ['regras/faixas.yaml', 'Regras'],
    ['.github/workflows/qualidade.yml', 'Segredos'],
    ['.claude/settings.json', 'proteção do próprio projeto'],
    ['.gitignore', 'proteção do próprio projeto'],
    ['.gitattributes', 'proteção do próprio projeto'],
    ['tools/githooks/pre-commit', 'proteção do próprio projeto'],
    ['mcp/clienteBedrock.py', 'Servidor MCP público'],
  ];
  for (const [arquivo, categoria] of criticos) {
    test(`${arquivo} é crítico`, () => assert.match(arquivoCritico(path.join(PROJETO, arquivo)), new RegExp(categoria)));
  }
  // As travas, os hooks e os documentos não são críticos: teste, sabotagem e o revisor cobrem (ADR-020).
  const comuns = [
    'tools/travas/docs.py',
    '.claude/hooks/criticos.json',
    'docs/seguranca.md',
    'docs/projeto.md',
    'mcp/docs/raio-x.md',
    '.claude/rules/design.md',
    'README.md',
    '.venv/lib/x.py',
    '../fora/servidor/x.py',
    '',
    undefined,
  ];
  for (const arquivo of comuns) {
    test(`${String(arquivo)} não é crítico`, () => assert.equal(arquivoCritico(arquivo), null));
  }
  test('palavra sozinha só conta inteira', () => {
    assert.match(arquivoCritico('diagnostico/tokens.py'), /Segredos/);
    assert.equal(arquivoCritico('diagnostico/tokenizer.py'), null);
  });
  test('o que é gerado não conta, mesmo numa pasta "sempre"', () => {
    assert.equal(arquivoCritico('node_modules/.claude/hooks/x.mjs'), null);
  });
});

describe('classificador de comandos', () => {
  const { comandoCritico } = classificador(CFG, PROJETO);
  test('comando crítico pelo nome', () => assert.deepEqual(comandoCritico('npx cdk deploy produto'), ['comando "cdk deploy"']));
  test('escrita num arquivo crítico pelo terminal', () => {
    assert.deepEqual(comandoCritico('echo x > mcp/a.py'), ['mcp/a.py (Servidor MCP público)']);
  });
  test('escrita com sed -i e Set-Content', () => {
    assert.equal(comandoCritico('sed -i s/a/b/ extrator/x.py').length, 1);
    assert.equal(comandoCritico('Set-Content -Path infra/app.py -Value x').length, 1);
  });
  test('ler não é escrever', () => assert.deepEqual(comandoCritico('cat mcp/a.py'), []));
  test('redirecionar para o nada não é escrever', () => assert.deepEqual(comandoCritico('pytest 2>/dev/null'), []));
  test('\\n dentro de um script não vira caminho', () => assert.deepEqual(comandoCritico('python -c "print(\'a\\nb\')" > saida.txt'), []));
  test('comando vazio', () => assert.deepEqual(comandoCritico(undefined), []));
});

describe('textoDoUsuario', () => {
  test('mensagem comum', () => assert.equal(textoDoUsuario({ type: 'user', message: { content: 'oi' } }), 'oi'));
  test('mensagem em blocos de texto', () => {
    assert.equal(textoDoUsuario({ type: 'user', message: { content: [{ type: 'text', text: 'a' }, { type: 'text', text: 'b' }] } }), 'a\nb');
  });
  test('não conta: resultado de ferramenta, meta, aviso do hook, aviso automático', () => {
    assert.equal(textoDoUsuario({ type: 'user', message: { content: [{ type: 'tool_result' }] } }), null);
    assert.equal(textoDoUsuario({ type: 'user', isMeta: true, message: { content: 'x' } }), null);
    assert.equal(textoDoUsuario({ type: 'user', message: { content: `${MARCA} x` } }), null);
    assert.equal(textoDoUsuario({ type: 'user', message: { content: 'Stop hook feedback: x' } }), null);
    assert.equal(textoDoUsuario({ type: 'user', message: { content: '<task-notification>x' } }), null);
    assert.equal(textoDoUsuario({ type: 'user', message: {} }), null);
    assert.equal(textoDoUsuario({ type: 'assistant' }), null);
  });
});

describe('avaliar @seg:REV-01', () => {
  test('sem nada crítico: só mostra as skills e agentes', () => {
    const saida = rodar(usuario('faz x'), ferramenta('1', 'Skill', { skill: 'dataviz' }), resultado('1'), ferramenta('2', 'Agent', { subagent_type: 'revisor' }), resultado('2'), ferramenta('3', 'Agent', { subagent_type: 'Explore' }));
    assert.equal(saida.systemMessage, 'Skills usadas: dataviz | Agentes: revisor, Explore');
  });

  test('sem skill nenhuma', () => assert.equal(rodar(usuario('oi')).systemMessage, 'Skills usadas: nenhuma'));

  test('mudança crítica sem revisão: pede a revisão', () => {
    const saida = rodar(usuario('faz'), ferramenta('1', 'Edit', { file_path: path.join(PROJETO, 'mcp/a.py') }));
    assert.ok(pedeRevisao(saida));
    assert.match(saida.systemMessage, /Revisão de segurança obrigatória/);
  });

  test('revisão pelo agente seguranca libera', () => {
    const saida = rodar(
      usuario('faz'),
      ferramenta('1', 'Write', { file_path: 'mcp/a.py' }),
      ferramenta('2', 'Agent', { subagent_type: 'seguranca' }),
      resultado('2'),
    );
    assert.match(saida.systemMessage, /revisão de segurança feita ✓/);
  });

  test('revisão pela skill security-audit libera', () => {
    const saida = rodar(usuario('faz'), ferramenta('1', 'Bash', { command: 'npx cdk destroy lab' }), ferramenta('2', 'Skill', { skill: 'security-audit' }), resultado('2'));
    assert.match(saida.systemMessage, /feita ✓/);
  });

  test('revisão que deu erro não conta', () => {
    const saida = rodar(usuario('faz'), ferramenta('1', 'Edit', { file_path: 'extrator/x.py' }), ferramenta('2', 'Agent', { subagent_type: 'seguranca' }), resultado('2', { bloco: { is_error: true } }));
    assert.ok(pedeRevisao(saida));
  });

  test('mudança crítica depois da revisão: pede de novo', () => {
    const saida = rodar(
      usuario('faz'),
      ferramenta('1', 'Edit', { file_path: 'mcp/a.py' }),
      ferramenta('2', 'Agent', { subagent_type: 'seguranca' }),
      resultado('2'),
      ferramenta('3', 'Edit', { file_path: 'mcp/b.py' }),
    );
    assert.ok(pedeRevisao(saida));
  });

  test('depois de 3 avisos, termina com o alerta ao usuário', () => {
    const saida = rodar(usuario('faz'), ferramenta('1', 'Edit', { file_path: 'mcp/a.py' }), aviso(), aviso(), aviso());
    assert.equal(pedeRevisao(saida), false);
    assert.match(saida.systemMessage, /SEM revisão de segurança/);
  });

  test('alerta quando houve revisão e outra mudança crítica depois, já sem avisos', () => {
    const saida = rodar(
      usuario('faz'),
      ferramenta('1', 'Edit', { file_path: 'mcp/a.py' }),
      ferramenta('2', 'Agent', { subagent_type: 'seguranca' }),
      resultado('2'),
      ferramenta('3', 'Edit', { file_path: 'mcp/b.py' }),
      aviso(),
      aviso(),
      aviso(),
    );
    assert.match(saida.systemMessage, /depois da revisão de segurança/);
  });

  test('agente em segundo plano rodando: avisa que está em andamento', () => {
    const saida = rodar(
      usuario('faz'),
      ferramenta('1', 'Edit', { file_path: 'mcp/a.py' }),
      ferramenta('2', 'Agent', { subagent_type: 'seguranca' }),
      resultado('2', { evento: { toolUseResult: { status: 'async_launched' } } }),
    );
    assert.match(saida.systemMessage, /em andamento/);
  });

  test('agente em segundo plano que terminou bem, avisado por notificação, conta como revisão', () => {
    const notificacao = '<task-notification><tool-use-id>2</tool-use-id><status>completed</status></task-notification>';
    const saida = rodar(
      usuario('faz'),
      ferramenta('1', 'Edit', { file_path: 'mcp/a.py' }),
      ferramenta('2', 'Agent', { subagent_type: 'seguranca' }),
      resultado('2', { evento: { toolUseResult: { status: 'async_launched' } } }),
      JSON.stringify({ type: 'user', message: { content: notificacao } }),
    );
    assert.match(saida.systemMessage, /feita ✓/);
  });

  test('notificação em bloco de texto e em comando na fila', () => {
    const falhou = '<task-notification><tool-use-id>2</tool-use-id><status>failed</status></task-notification>';
    const saida = rodar(
      usuario('faz'),
      ferramenta('1', 'Edit', { file_path: 'mcp/a.py' }),
      ferramenta('2', 'Agent', { subagent_type: 'seguranca' }),
      resultado('2', { evento: { toolUseResult: { status: 'async_launched' } } }),
      JSON.stringify({ type: 'user', message: { content: [{ type: 'text', text: falhou }] } }),
      JSON.stringify({ type: 'attachment', attachment: { type: 'queued_command', prompt: 'sem notificação' } }),
    );
    assert.ok(pedeRevisao(saida));
  });

  test('revisão adiada continua valendo na mensagem seguinte do usuário', () => {
    const saida = rodar(
      usuario('faz'),
      ferramenta('1', 'Edit', { file_path: 'mcp/a.py' }),
      ferramenta('2', 'Agent', { subagent_type: 'seguranca' }),
      resultado('2', { evento: { toolUseResult: { status: 'async_launched' } } }),
      usuario('e agora?'),
    );
    assert.match(saida.systemMessage, /em andamento/);
  });

  test('mensagem nova do usuário zera o que já foi revisado', () => {
    const saida = rodar(usuario('faz'), ferramenta('1', 'Edit', { file_path: 'mcp/a.py' }), ferramenta('2', 'Skill', { skill: 'security-audit' }), resultado('2'), usuario('outra coisa'));
    assert.equal(saida.systemMessage, 'Skills usadas: nenhuma');
  });

  test('mais de 5 mudanças críticas resume a lista', () => {
    const edits = [1, 2, 3, 4, 5, 6].map((n) => ferramenta(String(n), 'Edit', { file_path: `mcp/a${n}.py` }));
    const saida = rodar(usuario('faz'), ...edits, ferramenta('9', 'Skill', { skill: 'security-audit' }), resultado('9'));
    assert.match(saida.systemMessage, /e mais 1/);
  });

  test('ferramenta MCP crítica da configuração', () => {
    const cfg = { ...CFG, ferramentas: ['apagar_tabela'] };
    const saida = avaliar([usuario('faz'), ferramenta('1', 'mcp__x__apagar_tabela', {})], cfg, PROJETO);
    assert.ok(pedeRevisao(saida));
  });

  test('ferramenta qualquer e linhas quebradas são ignoradas', () => {
    const saida = rodar(usuario('faz'), '', '{quebrada', ferramenta('1', 'Read', { file_path: 'mcp/a.py' }), JSON.stringify({ type: 'system' }));
    assert.equal(saida.systemMessage, 'Skills usadas: nenhuma');
  });

  test('edição de notebook e PowerShell crítico', () => {
    const saida = rodar(usuario('faz'), ferramenta('1', 'NotebookEdit', { notebook_path: 'mcp/n.ipynb' }), ferramenta('2', 'PowerShell', { command: 'aws iam list-users' }));
    assert.match(saida.hookSpecificOutput.additionalContext, /aws iam/);
  });
});

describe('processar', () => {
  test('sem transcript, não faz nada', () => {
    assert.equal(processar(JSON.stringify({ transcript_path: path.join(os.tmpdir(), 'nao-existe.jsonl') }), PROJETO, CFG), null);
  });
  test('lê o transcript do disco', () => {
    const arquivo = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'transcript-')), 't.jsonl');
    fs.writeFileSync(arquivo, [usuario('faz'), ferramenta('1', 'Edit', { file_path: path.join(PROJETO, 'mcp/a.py') })].join('\n'));
    assert.ok(pedeRevisao(processar(JSON.stringify({ transcript_path: arquivo, cwd: PROJETO }), undefined, CFG)));
  });
});

describe('o hook rodando de verdade', () => {
  test('escreve o JSON e sai com 0', () => {
    const arquivo = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'transcript-')), 't.jsonl');
    fs.writeFileSync(arquivo, usuario('oi'));
    const r = spawnSync(process.execPath, [HOOK], { input: JSON.stringify({ transcript_path: arquivo, cwd: PROJETO }), encoding: 'utf8' });
    assert.equal(r.status, 0);
    assert.equal(JSON.parse(r.stdout).systemMessage, 'Skills usadas: nenhuma');
  });
  test('sem transcript, sai com 0 sem escrever', () => {
    const r = spawnSync(process.execPath, [HOOK], { input: JSON.stringify({ transcript_path: 'nao-existe' }), encoding: 'utf8' });
    assert.equal(r.status, 0);
    assert.equal(r.stdout, '');
  });
});
