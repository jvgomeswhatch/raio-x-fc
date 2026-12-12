import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, test } from 'node:test';
import { fileURLToPath } from 'node:url';

import { MARCA, avaliar, classificador, falhou, lerConfiguracao, processar as fimDeResposta } from '../fim-de-resposta.mjs';
import { arquivoDoEstado, diferenca, ehRevisao, gravarEstado, lerEstado, lerOuErro, processar, tirarFoto } from '../foto-criticos.mjs';

const HOOK = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'foto-criticos.mjs');
const FIM = path.join(path.dirname(HOOK), 'fim-de-resposta.mjs');
const CFG = lerConfiguracao();
const SESSAO = 'sessao-1';

/** Um projeto de mentira, com .git, um arquivo crítico, um comum e uma pasta gerada. */
function projeto() {
  const raiz = fs.mkdtempSync(path.join(os.tmpdir(), 'foto-'));
  const escrever = (rel, texto) => {
    fs.mkdirSync(path.dirname(path.join(raiz, rel)), { recursive: true });
    fs.writeFileSync(path.join(raiz, rel), texto);
  };
  escrever('.git/config', '[core]\n');
  escrever('.git/hooks/pre-commit', '#!/bin/sh\n');
  escrever('mcp/app.py', 'x = 1\n');
  escrever('README.md', 'oi\n');
  escrever('.venv/tools/x.py', 'y = 1\n');
  return { raiz, escrever, critico: classificador(CFG, raiz).arquivoCritico };
}

const entrada = (raiz, extra) => JSON.stringify({ session_id: SESSAO, cwd: raiz, ...extra });
const usuario = (texto) => JSON.stringify({ type: 'user', message: { content: texto } });
const ferramenta = (id, name, input) => JSON.stringify({ type: 'assistant', message: { content: [{ type: 'tool_use', id, name, input }] } });
const resultado = (id) => JSON.stringify({ type: 'user', message: { content: [{ type: 'tool_result', tool_use_id: id }] } });
const pedeRevisao = (saida) => saida.hookSpecificOutput?.additionalContext?.includes(MARCA) === true;
const revisaoDoAgente = (id) => [ferramenta(id, 'Agent', { subagent_type: 'seguranca' }), resultado(id)];
const comecarRevisao = (raiz, critico, id, ferramentaDaRevisao = 'Agent', input = { subagent_type: 'seguranca' }) =>
  processar(entrada(raiz, { hook_event_name: 'PreToolUse', tool_name: ferramentaDaRevisao, tool_use_id: id, tool_input: input }), raiz, critico);

describe('tirarFoto e diferenca', () => {
  test('só os arquivos críticos, sem pastas geradas, com a configuração e os hooks do git', () => {
    const { raiz, critico } = projeto();
    assert.deepEqual(Object.keys(tirarFoto(raiz, critico)).sort(), ['.git/config', '.git/hooks/pre-commit', 'mcp/app.py']);
  });
  test('sem .git/config nem .git/hooks, só o resto', () => {
    const raiz = fs.mkdtempSync(path.join(os.tmpdir(), 'foto-'));
    fs.mkdirSync(path.join(raiz, '.git'));
    fs.mkdirSync(path.join(raiz, 'mcp'));
    fs.writeFileSync(path.join(raiz, 'mcp', 'a.py'), 'a');
    assert.deepEqual(Object.keys(tirarFoto(raiz, classificador(CFG, raiz).arquivoCritico)), ['mcp/a.py']);
  });
  test('link (junção) entra pelo alvo, sem ser seguido', () => {
    const { raiz, critico } = projeto();
    const fora = fs.mkdtempSync(path.join(os.tmpdir(), 'fora-'));
    fs.writeFileSync(path.join(fora, 'stack.py'), 'x');
    fs.symlinkSync(fora, path.join(raiz, 'infra'), 'junction');
    const foto = tirarFoto(raiz, critico);
    assert.match(foto.infra, /^link:/);
    assert.equal(foto['infra/stack.py'], undefined);
  });
  test('o que não dá para ler entra como erro, sem derrubar a foto', () => {
    assert.equal(lerOuErro(() => 'ok', 'x'), 'ok');
    assert.equal(lerOuErro(fs.readFileSync, path.join(os.tmpdir(), 'nao-existe-mesmo')), 'erro:ENOENT');
    assert.equal(lerOuErro(() => { throw new Error('sem código'); }, 'x'), 'erro:sem código');
    assert.deepEqual(tirarFoto(path.join(os.tmpdir(), 'pasta-que-nao-existe'), () => null), { '/': 'erro:ENOENT' });
  });
  test('arquivo crítico que some antes de ser lido entra como erro', () => {
    const { raiz, critico } = projeto();
    // O classificador do teste tira o arquivo do lugar antes da leitura: a foto não pode quebrar.
    const sumir = (caminho) => {
      const item = critico(caminho);
      if (item) fs.unlinkSync(caminho);
      return item;
    };
    assert.equal(tirarFoto(raiz, sumir)['mcp/app.py'], 'erro:ENOENT');
  });
  test('mudou, nasceu e sumiu', () => {
    assert.deepEqual(diferenca({ a: '1', b: '2', c: '3' }, { a: '1', b: '9', d: '4' }), ['b', 'c', 'd']);
    assert.deepEqual(diferenca({ a: '1' }, { a: '1' }), []);
  });
});

describe('estado da sessão', () => {
  test('fora de um repositório git não há estado', () => {
    assert.equal(arquivoDoEstado(fs.mkdtempSync(path.join(os.tmpdir(), 'sem-git-')), SESSAO), null);
  });
  test('o nome da sessão não vira caminho', () => {
    const { raiz } = projeto();
    assert.equal(path.basename(arquivoDoEstado(raiz, '../../fora')), 'sem-sessao.json');
    assert.equal(path.basename(arquivoDoEstado(raiz, SESSAO)), `${SESSAO}.json`);
  });
  test('grava e lê; arquivo que não existe vira estado vazio', () => {
    const { raiz } = projeto();
    const arquivo = arquivoDoEstado(raiz, SESSAO);
    assert.deepEqual(lerEstado(arquivo), {});
    gravarEstado(arquivo, { base: { a: '1' }, revisoes: {} });
    assert.deepEqual(lerEstado(arquivo), { base: { a: '1' }, revisoes: {} });
  });
  test('o temporário não tem nome previsível: o que foi plantado no nome antigo fica intacto', () => {
    const { raiz } = projeto();
    const arquivo = arquivoDoEstado(raiz, SESSAO);
    fs.mkdirSync(path.dirname(arquivo), { recursive: true });
    const plantado = `${arquivo}.${process.pid}`;
    fs.writeFileSync(plantado, 'plantado');
    gravarEstado(arquivo, { base: null, revisoes: {} });
    assert.equal(fs.readFileSync(plantado, 'utf8'), 'plantado');
    assert.deepEqual(lerEstado(arquivo), { base: null, revisoes: {} });
    // Só o estado e o plantado: nenhum temporário sobra.
    assert.deepEqual(fs.readdirSync(path.dirname(arquivo)).sort(), [path.basename(arquivo), path.basename(plantado)].sort());
  });
});

describe('ehRevisao', () => {
  test('agente seguranca e skill security-audit; nada mais', () => {
    assert.equal(ehRevisao('Agent', { subagent_type: 'seguranca' }), true);
    assert.equal(ehRevisao('Skill', { skill: 'security-audit' }), true);
    assert.equal(ehRevisao('Agent', { subagent_type: 'revisor' }), false);
    assert.equal(ehRevisao('Skill', {}), false);
    assert.equal(ehRevisao('Bash'), false);
  });
});

describe('processar (o hook de foto)', () => {
  test('a primeira mensagem da sessão tira a foto da base', () => {
    const { raiz, critico } = projeto();
    processar(entrada(raiz, { hook_event_name: 'UserPromptSubmit' }), raiz, critico);
    assert.deepEqual(lerEstado(arquivoDoEstado(raiz, SESSAO)), { base: tirarFoto(raiz, critico), revisoes: {} });
  });
  test('as mensagens seguintes não trocam a base', () => {
    const { raiz, escrever, critico } = projeto();
    processar(entrada(raiz, { hook_event_name: 'UserPromptSubmit' }), undefined, critico);
    const base = lerEstado(arquivoDoEstado(raiz, SESSAO)).base;
    escrever('mcp/app.py', 'x = 2\n');
    processar(entrada(raiz, { hook_event_name: 'UserPromptSubmit' }), undefined, critico);
    assert.deepEqual(lerEstado(arquivoDoEstado(raiz, SESSAO)).base, base);
  });
  test('cada revisão guarda a sua foto; outra ferramenta não grava nada', () => {
    const { raiz, critico } = projeto();
    processar(entrada(raiz, { hook_event_name: 'PreToolUse', tool_name: 'Bash', tool_input: {} }), raiz, critico);
    assert.equal(fs.existsSync(arquivoDoEstado(raiz, SESSAO)), false);
    comecarRevisao(raiz, critico, 'r1');
    comecarRevisao(raiz, critico, 's1', 'Skill', { skill: 'security-audit' });
    const { base, revisoes } = lerEstado(arquivoDoEstado(raiz, SESSAO));
    assert.equal(base, null);
    assert.deepEqual(Object.keys(revisoes), ['r1', 's1']);
    assert.deepEqual(revisoes.r1.foto, tirarFoto(raiz, critico));
  });
  test('fora de um repositório git, não faz nada', () => {
    const raiz = fs.mkdtempSync(path.join(os.tmpdir(), 'sem-git-'));
    assert.equal(processar(JSON.stringify({ hook_event_name: 'UserPromptSubmit' }), raiz, () => null), undefined);
  });
});

describe('fim de resposta pela foto: qualquer jeito de escrever @seg:REV-01', () => {
  // A escrita é feita direto no disco: para a foto, não importa se foi Edit, perl, python, node ou um agente.
  function mudouSemAparecerNaConversa() {
    const { raiz, escrever, critico } = projeto();
    const estado = { base: tirarFoto(raiz, critico), revisoes: {} };
    escrever('mcp/app.py', 'x = 2\n');
    return { raiz, escrever, critico, estado };
  }
  const fotoAgora = (raiz, critico, estado) => ({ estado, atual: tirarFoto(raiz, critico) });

  test('arquivo crítico mudado por fora da conversa pede a revisão', () => {
    const { raiz, critico, estado } = mudouSemAparecerNaConversa();
    const fotos = fotoAgora(raiz, critico, estado);
    const saida = avaliar([usuario('faz'), ferramenta('1', 'Bash', { command: 'perl -pi -e s/1/2/ arquivo' })], CFG, raiz, fotos);
    assert.ok(pedeRevisao(saida));
    assert.match(saida.hookSpecificOutput.additionalContext, /mcp\/app\.py \(Servidor MCP público\)/);
    assert.deepEqual(fotos.mudancas, ['mcp/app.py']);
  });
  test('arquivo comum mudado não pede nada, nem trava ou hook (ADR-020)', () => {
    const { raiz, escrever, critico } = projeto();
    const estado = { base: tirarFoto(raiz, critico) };
    escrever('README.md', 'mudou\n');
    escrever('tools/travas/seguranca.py', 'mudou\n');
    escrever('.claude/hooks/fim-de-resposta.mjs', 'mudou\n');
    assert.equal(pedeRevisao(avaliar([usuario('faz')], CFG, raiz, fotoAgora(raiz, critico, estado))), false);
  });
  test('revisão que deu certo depois da mudança libera', () => {
    const { raiz, critico, estado } = mudouSemAparecerNaConversa();
    estado.revisoes = { r1: { foto: tirarFoto(raiz, critico), quando: 1 } };
    const fotos = fotoAgora(raiz, critico, estado);
    assert.equal(pedeRevisao(avaliar([usuario('faz'), ...revisaoDoAgente('r1')], CFG, raiz, fotos)), false);
    assert.deepEqual(fotos.mudancas, []);
  });
  test('revisão que falhou não libera', () => {
    const { raiz, critico, estado } = mudouSemAparecerNaConversa();
    estado.revisoes = { r1: { foto: tirarFoto(raiz, critico), quando: 1 } };
    const linhas = [usuario('faz'), ferramenta('r1', 'Agent', { subagent_type: 'seguranca' })];
    assert.ok(pedeRevisao(avaliar(linhas, CFG, raiz, fotoAgora(raiz, critico, estado))));
  });
  test('mudança depois da revisão pede outra', () => {
    const { raiz, escrever, critico, estado } = mudouSemAparecerNaConversa();
    estado.revisoes = { r1: { foto: tirarFoto(raiz, critico), quando: 1 } };
    escrever('.git/config', '[core]\nhooksPath = x\n');
    const saida = avaliar([usuario('faz'), ...revisaoDoAgente('r1')], CFG, raiz, fotoAgora(raiz, critico, estado));
    assert.ok(pedeRevisao(saida), 'a mudança no .git/config depois da revisão não pediu outra');
    assert.match(saida.hookSpecificOutput.additionalContext, /\.git\/config/);
  });
  test('a skill carregada dentro do agente seguranca não apaga a revisão do agente', () => {
    const { raiz, critico, estado } = mudouSemAparecerNaConversa();
    const arquivo = arquivoDoEstado(raiz, SESSAO);
    gravarEstado(arquivo, estado);
    comecarRevisao(raiz, critico, 'r1');
    // O id da skill só existe no transcript do subagente; nesta conversa ela nunca "dá certo".
    comecarRevisao(raiz, critico, 'skill-do-subagente', 'Skill', { skill: 'security-audit' });
    const saida = avaliar([usuario('faz'), ...revisaoDoAgente('r1')], CFG, raiz, fotoAgora(raiz, critico, lerEstado(arquivo)));
    assert.equal(pedeRevisao(saida), false, 'a revisão do agente seguranca não contou');
  });
  test('sem a foto da base (estado apagado ou corrompido), pede a revisão', () => {
    const { raiz, critico } = projeto();
    const saida = avaliar([usuario('faz')], CFG, raiz, fotoAgora(raiz, critico, {}));
    assert.ok(pedeRevisao(saida), 'o estado sumiu e a revisão não foi pedida');
    assert.match(saida.hookSpecificOutput.additionalContext, /a foto da base sumiu/);
  });
  test('arquivo crítico que não dá para ler pede a revisão', () => {
    const { raiz, critico } = projeto();
    const base = tirarFoto(raiz, critico);
    const atual = { ...base, 'mcp/app.py': 'erro:EACCES' };
    assert.ok(pedeRevisao(avaliar([usuario('faz')], CFG, raiz, { estado: { base }, atual })));
  });

  describe('o Stop de verdade, gravando o estado', () => {
    function sessao() {
      const p = mudouSemAparecerNaConversa();
      const transcript = path.join(p.raiz, 't.jsonl');
      const stop = (...linhas) => {
        fs.writeFileSync(transcript, [usuario('faz'), ...linhas].join('\n'));
        return fimDeResposta(entrada(p.raiz, { transcript_path: transcript }), p.raiz, CFG);
      };
      return { ...p, arquivo: arquivoDoEstado(p.raiz, SESSAO), stop };
    }

    test('sem revisão, a base não anda, nem com a mensagem seguinte', () => {
      const { raiz, critico, estado, arquivo, stop } = sessao();
      gravarEstado(arquivo, estado);
      assert.ok(pedeRevisao(stop()));
      processar(entrada(raiz, { hook_event_name: 'UserPromptSubmit' }), raiz, critico);
      assert.ok(pedeRevisao(stop()), 'a mensagem nova apagou a mudança sem revisão');
    });
    test('revisão que deu certo vira a base nova; as mais novas continuam guardadas', () => {
      const { raiz, critico, estado, arquivo, stop } = sessao();
      gravarEstado(arquivo, { ...estado, revisoes: { r1: { foto: tirarFoto(raiz, critico), quando: 1 }, r2: { foto: {}, quando: 2 } } });
      assert.equal(pedeRevisao(stop(...revisaoDoAgente('r1'))), false);
      const gravado = lerEstado(arquivo);
      assert.deepEqual(gravado.base, tirarFoto(raiz, critico));
      assert.deepEqual(Object.keys(gravado.revisoes), ['r2']);
      assert.equal(pedeRevisao(stop()), false, 'a base nova não ficou gravada');
    });
    test('estado apagado: pede a revisão e a mensagem seguinte não cria base nova', () => {
      const { raiz, critico, arquivo, stop } = sessao();
      assert.ok(pedeRevisao(stop()));
      processar(entrada(raiz, { hook_event_name: 'UserPromptSubmit' }), raiz, critico);
      assert.ok(pedeRevisao(stop()), 'a mensagem nova criou uma base e escondeu a mudança');
      assert.equal(lerEstado(arquivo).base, null);
    });
    test('estado trocado por null, lista ou campo errado: pede a revisão', () => {
      for (const lixo of ['null', '[]', '{"base":1,"revisoes":{}}', '{"base":{},"revisoes":null}']) {
        const { arquivo, stop } = sessao();
        fs.mkdirSync(path.dirname(arquivo), { recursive: true });
        fs.writeFileSync(arquivo, lixo);
        const saida = stop();
        assert.ok(pedeRevisao(saida), `o estado ${lixo} desligou a revisão`);
        assert.match(saida.hookSpecificOutput.additionalContext, /a foto da base sumiu/);
      }
    });
    test('estado trocado por uma pasta: o hook de verdade não quebra calado, pede a revisão', () => {
      const { raiz, arquivo } = sessao();
      fs.mkdirSync(path.join(arquivo, 'dentro'), { recursive: true });
      const transcript = path.join(raiz, 't.jsonl');
      fs.writeFileSync(transcript, usuario('faz'));
      const r = spawnSync(process.execPath, [FIM], {
        input: entrada(raiz, { transcript_path: transcript }),
        encoding: 'utf8',
        env: { ...process.env, CLAUDE_PROJECT_DIR: raiz },
      });
      assert.equal(r.status, 0);
      const saida = JSON.parse(r.stdout);
      assert.ok(pedeRevisao(saida), 'o hook quebrou sem pedir a revisão');
      assert.match(saida.hookSpecificOutput.additionalContext, /não consegui conferir as mudanças críticas/);
    });
    test('quebrou de novo na mesma resposta: só avisa, para não virar laço', () => {
      const erro = new Error('x');
      assert.deepEqual(falhou(JSON.stringify({ stop_hook_active: true }), erro), {
        systemMessage: '⚠ ATENÇÃO: não consegui conferir as mudanças críticas (x)',
      });
      assert.ok(pedeRevisao(falhou(JSON.stringify({ stop_hook_active: false }), erro)));
      assert.ok(pedeRevisao(falhou('{quebrada', erro)));
    });
    test('fora de um repositório git, fica só com a conversa', () => {
      const raiz = fs.mkdtempSync(path.join(os.tmpdir(), 'sem-git-'));
      const transcript = path.join(raiz, 't.jsonl');
      fs.writeFileSync(transcript, usuario('faz'));
      assert.equal(pedeRevisao(fimDeResposta(entrada(raiz, { transcript_path: transcript }), raiz, CFG)), false);
    });
  });
});

describe('o hook de foto rodando de verdade', () => {
  test('grava a base e sai com 0', () => {
    const { raiz } = projeto();
    const r = spawnSync(process.execPath, [HOOK], {
      input: entrada(raiz, { hook_event_name: 'UserPromptSubmit' }),
      encoding: 'utf8',
      env: { ...process.env, CLAUDE_PROJECT_DIR: raiz },
    });
    assert.equal(r.status, 0);
    assert.deepEqual(Object.keys(lerEstado(arquivoDoEstado(raiz, SESSAO)).base).sort(), ['.git/config', '.git/hooks/pre-commit', 'mcp/app.py']);
  });
  test('entrada quebrada: avisa e não trava (sai com 0)', () => {
    const r = spawnSync(process.execPath, [HOOK], { input: '{quebrada', encoding: 'utf8', env: { ...process.env, CLAUDE_PROJECT_DIR: '' } });
    assert.equal(r.status, 0);
    assert.match(r.stderr, /não consegui tirar a foto/);
  });
});
