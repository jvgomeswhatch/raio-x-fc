// Roda antes de cada comando de terminal e de cada chamada de agente (hook PreToolUse, em .claude/settings.json).
// Veio do Casa Martelo, onde em 30/11/2026 um `git reset --hard` de um agente apagou o trabalho sem commit. Por isso:
// 1. Comando com algo perigoso no texto é recusado, venha do Claude ou de um agente.
// 2. Antes de cada agente, tudo que não tem commit é guardado num patch em .git/trabalho-sem-commit/. O revisor lê o
//    ultimo.patch para ver o que mudou; e, se algo apagar o trabalho, ele volta dali (`git apply`).
// A trava não tenta entender o comando: se o perigo está escrito, em qualquer lugar, recusa, mesmo que o texto só
// cite. Recusar à toa é barato; deixar passar, não. A lista, com o motivo de cada um, está em .claude/rules/comandos.md.
// É uma trava contra acidente, não uma barreira: um script em arquivo passa. O que garante mesmo é o patch guardado.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const TEM_GIT = /\bgit(?:\.exe)?\b/i;
// Sem exceção: a palavra em qualquer lugar (até dentro de um caminho) e a opção com qualquer sinal colado.
const palavra = (texto) => new RegExp(String.raw`\b(?:${texto})\b`, 'i');
const opcao = (texto) => new RegExp(String.raw`(?<![\w-])(?:${texto})`);
const APAGADOR = /\b(?:rm|rmdir|rd|ri|del|erase|remove-item)\b/i;
const CDK_MUDA = /\bcdk\b.*\b(?:deploy|destroy)\b/i;

// Cada linha: o nome e tudo que precisa aparecer no texto, em qualquer ordem e em qualquer lugar.
export const PERIGOS = [
  ['git reset --hard', TEM_GIT, palavra('reset'), /--[hmk]/],
  ['git clean', TEM_GIT, palavra('clean')],
  ['git checkout (para trocar de branch, use git switch)', TEM_GIT, palavra('checkout')],
  ['git restore', TEM_GIT, palavra('restore')],
  ['git stash', TEM_GIT, palavra('stash')],
  ['git rm', TEM_GIT, palavra('rm')],
  ['git read-tree ou filter-branch', TEM_GIT, palavra('read-tree|filter-branch|filter-repo')],
  ['limpeza do histórico do Git', TEM_GIT, palavra('gc|prune|update-ref')],
  ['limpeza do histórico do Git', TEM_GIT, palavra('reflog'), /expire|delete/],
  ['git switch forçado', TEM_GIT, palavra('switch'), opcao('-[a-zA-Z]*[fC]|--[fd]')],
  ['git branch que apaga ou reescreve', TEM_GIT, palavra('branch'), opcao('-[a-zA-Z]*[DMCf]|--f')],
  ['git worktree remove forçado', TEM_GIT, palavra('worktree'), palavra('remove'), opcao('-[a-zA-Z]*f|--f')],
  ['git push que apaga ou reescreve', TEM_GIT, palavra('push'), opcao(String.raw`-[a-zA-Z]*[fd]|--[fdmp]|[+:]\S`)],
  ['git --abort', TEM_GIT, opcao(String.raw`--ab|--a(?![\w-])`)],
  ['pular o pre-commit', TEM_GIT, /--no-v|hooksPath/i],
  ['pular o pre-commit', TEM_GIT, palavra('commit'), opcao('-[a-zA-Z]*n')],
  ['pular o pre-commit', /GIT_CONFIG_(?:COUNT|KEY|PARAMETERS)/i],
  ['git apply ao contrário (desfaz o trabalho)', TEM_GIT, palavra('apply'), opcao('-[a-zA-Z]*R|--reverse')],
  ['apagar em massa', palavra('xargs'), APAGADOR],
  ['apagar em massa', APAGADOR, /\*/],
  ['robocopy espelhando (apaga o que não está na origem)', palavra('robocopy'), /\/(?:MIR|PURGE)\b/i],
  ['apagar a pasta .git', APAGADOR, /\.git(?!\w)/i],
  ['apagar pasta com tudo dentro', APAGADOR, opcao(String.raw`-\w*[rR]\w*|--recursive|\/[sS]\b`)],
  ['find que apaga', palavra('find'), /-delete\b/],
  ['find que apaga', palavra('find'), /-exec/, APAGADOR],
  ['apagar por código', /\b(?:rmSync|rmdirSync|unlinkSync|rmtree)\b|\b(?:promises|fs)\.rm\b|(?:\.|::)Delete\(/],
  [
    'baixar da internet e executar',
    palavra('curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod'),
    palavra('sh|bash|zsh|dash|ksh|pwsh|powershell|cmd|node|python3?|perl|ruby|eval|source|iex|invoke-expression'),
  ],
  ['cdk deploy ou destroy (recurso pago na AWS: quem roda é o usuário)', CDK_MUDA],
];

// O único jeito de apagar pasta com tudo dentro: o comando inteiro é este, e só com pastas geradas.
const GERADA = String.raw`(?:[\w-]+\/)*(?:coverage|htmlcov|test-results|playwright-report|cdk\.out|\.pytest_cache|\.ruff_cache|dist|out)\/?`;
const SO_PASTAS_GERADAS = new RegExp(String.raw`^\s*rm -rf?(?: ${GERADA})+\s*$`);

/** O perigo escrito no comando, ou undefined. Lê o texto como está e também sem 2>&1, aspas, barras e escapes. */
export function acharPerigo(comando) {
  if (SO_PASTAS_GERADAS.test(comando)) return undefined;
  const junto = comando.replace(/[\\`^]\r?\n/g, ' ');
  const textos = [junto, junto.replace(/\d?>&\d/g, ' ')].flatMap((texto) => [
    texto,
    texto.replace(/["'\\`^]/g, ''),
    texto.replace(/["'\\`^]/g, ' '),
  ]);
  return PERIGOS.find(([, ...sinais]) => textos.some((texto) => sinais.every((sinal) => sinal.test(texto))))?.[0];
}

// Menos que o limite do hook em settings.json (15 s): estourou, sai com 2 e o agente não é chamado.
const LIMITE_MS = 10_000;
// A árvore vazia do Git: a base do diff enquanto o repositório não tem nenhum commit.
const ARVORE_VAZIA = '4b825dc642cb6eb9a060e54bf8d69288fbee4904';

/** Guarda o que não tem commit, com os arquivos novos, sem mexer na pasta, no índice nem na branch. */
export function guardarTrabalho(projeto, agora = new Date()) {
  // Dentro de um commit, o Git exporta variáveis GIT_* que apontariam para outro repositório.
  const env = Object.fromEntries(Object.entries(process.env).filter(([nome]) => !nome.startsWith('GIT_')));
  const fim = Date.now() + LIMITE_MS;
  const git = (args, extra) =>
    execFileSync('git', ['-C', projeto, ...args], {
      env: { ...env, ...extra },
      maxBuffer: 256 * 1024 * 1024,
      stdio: ['ignore', 'pipe', 'ignore'],
      timeout: Math.max(1, fim - Date.now()),
    });
  const doGit = (nome) => path.resolve(projeto, String(git(['rev-parse', ...nome])).trim());

  const pasta = path.join(doGit(['--git-common-dir']), 'trabalho-sem-commit');
  fs.mkdirSync(pasta, { recursive: true });
  const nome = `${agora.toISOString().replace(/[:.]/g, '-')}-${process.pid}`;
  // Um índice só para isto: o de verdade (o que o usuário vê no Source Control) não muda.
  const indice = path.join(pasta, `${nome}.indice`);
  const indiceReal = doGit(['--git-path', 'index']);
  // Repositório sem nenhum `git add` ainda não tem índice: o temporário nasce vazio.
  if (fs.existsSync(indiceReal)) fs.copyFileSync(indiceReal, indice);
  let base = ARVORE_VAZIA;
  try {
    base = String(git(['rev-parse', '--verify', '--quiet', 'HEAD'])).trim();
  } catch {
    // Sem nenhum commit, HEAD não existe: compara com a árvore vazia (tudo é novo).
  }
  try {
    const comIndice = { GIT_INDEX_FILE: indice };
    git(['add', '-A'], comIndice);
    // As opções valem mais que a configuração do Git do usuário, que poderia gerar um patch que não aplica.
    const opcoes = ['--cached', '--binary', '--no-color', '--no-ext-diff', '--no-textconv', '--no-renames', '-U3', '--src-prefix=a/', '--dst-prefix=b/'];
    const patch = git(['diff', ...opcoes, base], comIndice);
    if (patch.length > 0) fs.writeFileSync(path.join(pasta, `${nome}.patch`), patch);
    // Troca de uma vez: quem lê nunca pega o arquivo pela metade.
    fs.writeFileSync(path.join(pasta, `${nome}.copia`), patch);
    fs.renameSync(path.join(pasta, `${nome}.copia`), path.join(pasta, 'ultimo.patch'));
    return patch.length;
  } finally {
    fs.rmSync(indice, { force: true });
  }
}

const negar = (motivo) => ({
  stdout: JSON.stringify({
    hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: 'deny', permissionDecisionReason: motivo },
  }),
  codigo: 0,
});

/** Decide o que fazer com uma chamada de ferramenta. Devolve o que escrever e o código de saída. */
export function processar(textoEntrada, projetoPadrao) {
  try {
    const { tool_name: ferramenta, tool_input: entrada = {}, cwd } = JSON.parse(textoEntrada);
    if (ferramenta === 'Agent' || ferramenta === 'Workflow') {
      guardarTrabalho(projetoPadrao || cwd);
      return { codigo: 0 };
    }
    const perigo = acharPerigo(String(entrada.command ?? entrada.code ?? ''));
    if (perigo) {
      return negar(`Comando recusado, porque tem algo perigoso no texto: ${perigo}. Se for preciso, peça ao usuário para rodar.`);
    }
    return { codigo: 0 };
  } catch (erro) {
    // Sem conseguir conferir, recusa: sair com 2 bloqueia a ferramenta.
    return { stderr: `proteger-trabalho: não consegui conferir (${erro.message}).`, codigo: 2 };
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { stdout, stderr, codigo } = processar(fs.readFileSync(0, 'utf8'), process.env.CLAUDE_PROJECT_DIR);
  if (stdout) process.stdout.write(stdout);
  if (stderr) process.stderr.write(stderr);
  process.exit(codigo);
}
