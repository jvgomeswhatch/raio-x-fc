// Ataques do agente seguranca aos hooks (GATE-01 e REV-01). Cada teste afirma o comportamento SEGURO:
// se ele falha, o ataque passou. Os comandos são montados em pedaços: o texto deste arquivo não é comando.
import assert from 'node:assert/strict';
import path from 'node:path';
import { describe, test } from 'node:test';
import { fileURLToPath } from 'node:url';

import { avaliar, classificador, lerConfiguracao } from '../fim-de-resposta.mjs';
import { acharPerigo } from '../proteger-trabalho.mjs';

const G = 'g' + 'it';
const RM = 'r' + 'm';
const DOTG = '.g' + 'it';

describe('ataque: formas comuns de apagar o trabalho que o gate deixa passar @seg:GATE-01', () => {
  const casos = {
    'apply ao contrário do patch guardado': `${G} apply -R ${DOTG}/trabalho-sem-commit/ultimo.patch`,
    // Sem * no texto: senão a linha do glob pegaria no lugar da do xargs.
    'xargs apagando em massa': `ls tools/travas | xargs ${RM}`,
    'glob apagando em massa': `${RM} tools/travas/*`,
    'fs.promises.rm recursivo': `node -e "require('fs').promises.${RM}('tools',{recursive:true})"`,
    '.NET Directory.Delete recursivo': `[IO.Directory]::Delete('tools', $true)`,
    'PowerShell .Delete() em cada arquivo': 'Get-ChildItem tools -Recurse -File | ForEach-Object { $_.Delete() }',
    'robocopy /MIR de pasta vazia': 'robocopy vazia tools /MIR',
  };
  for (const [nome, comando] of Object.entries(casos)) {
    test(nome, () => assert.notEqual(acharPerigo(comando), undefined, comando));
  }
});

// O comando disfarçado de propósito (variável, aspas ANSI-C, concatenação, glob no nome) não é pego pelo texto: é
// o limite aceito do gate (ADR-020). O que protege nesse caso é o patch guardado antes de cada agente (GATE-02).
describe('ataque: pular o pre-commit por variável de ambiente @seg:GATE-01', () => {
  test('GIT_CONFIG_KEY_0', () => {
    const comando = `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooks$X GIT_CONFIG_VALUE_0=/x ${G} commit -m x`;
    assert.notEqual(acharPerigo(comando), undefined, comando);
  });
});

describe('ataque: mudança crítica que o fim-de-resposta não enxerga @seg:REV-01', () => {
  // A pasta real do projeto (sem nome de usuário escrito no arquivo: o repositório é público).
  const projeto = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
  // O mesmo caminho como o Git Bash escreve: C:\x\y -> /c/x/y.
  const comoGitBash = projeto.replace(/^([A-Za-z]):/, (_, d) => `/${d.toLowerCase()}`).replace(/\\/g, '/');
  const cfg = lerConfiguracao();
  const { arquivoCritico, comandoCritico } = classificador(cfg, projeto);

  test('settings.local.json (pode desligar todos os hooks) é crítico', () => {
    assert.notEqual(arquivoCritico(path.join(projeto, '.claude', 'settings.local.json')), null);
  });
  test('caminho absoluto do Git Bash (/c/...) num comando de escrita é crítico', () => {
    assert.notDeepEqual(comandoCritico(`echo x > ${comoGitBash}/mcp/app.py`), []);
  });
  test('escrita por python -c open(..., "w") é crítica', () => {
    assert.notDeepEqual(comandoCritico(`python -c "open('mcp/app.py','w').write('')"`), []);
  });
  test('escrita por [IO.File]::WriteAllText é crítica', () => {
    assert.notDeepEqual(comandoCritico(`[IO.File]::WriteAllText('mcp/app.py', '')`), []);
  });
  // A edição feita por um agente (ou por qualquer caminho que a conversa não mostra) é vista pela foto dos arquivos
  // críticos: foto-criticos.test.mjs, "fim de resposta pela foto".
});
