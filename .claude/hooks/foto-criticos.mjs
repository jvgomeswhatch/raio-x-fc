// Tira a "foto" (hash SHA-256) de cada arquivo crítico do Raio-X FC, para o fim-de-resposta saber o que mudou
// conferindo o resultado, e não tentando adivinhar pelo texto dos comandos (que sempre tem outro jeito de escrever).
// Roda em dois momentos (hooks em .claude/settings.json):
// 1. UserPromptSubmit: na primeira mensagem da sessão, a foto da base. Depois disso a base só anda quando uma
//    revisão de segurança dá certo (o fim-de-resposta grava). A mensagem nova não troca a base: senão, o que um
//    agente em segundo plano mudou entre o fim de uma resposta e a mensagem seguinte nunca seria conferido.
// 2. PreToolUse do agente seguranca ou da skill security-audit: a foto do começo de cada revisão, guardada pelo id
//    da chamada. O que mudar depois dela precisa de outra revisão.
// O estado fica em .git/raio-x-fotos/<sessão>.json: fora do repositório e por sessão do Claude Code.
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

// Os dois arquivos se importam; funciona porque nenhum usa o outro ao carregar, só quando o hook roda.
import { classificador, lerConfiguracao } from './fim-de-resposta.mjs';

// Pastas geradas ou de terceiros: nunca são código do projeto, e andar nelas deixaria o hook lento.
const FORA = new Set(['.git', '.venv', 'node_modules', '__pycache__', 'cdk.out', 'coverage', 'htmlcov', '.pytest_cache', '.ruff_cache', 'test-results', 'playwright-report']);

const hash = (arquivo) => crypto.createHash('sha256').update(fs.readFileSync(arquivo)).digest('hex');

/** O valor de fn(caminho), ou "erro:<código>": o que não dá para ler entra na foto e aparece como mudança. */
export function lerOuErro(fn, caminho) {
  try {
    return fn(caminho);
  } catch (erro) {
    return `erro:${erro.code ?? erro.message}`;
  }
}

/** { 'caminho/relativo': sha256 } de todo arquivo crítico, mais todo link (pelo alvo, sem segui-lo). */
export function tirarFoto(projeto, arquivoCritico) {
  const foto = {};
  const rel = (caminho) => path.relative(projeto, caminho).replace(/\\/g, '/');
  const andar = (pasta) => {
    const itens = lerOuErro((p) => fs.readdirSync(p, { withFileTypes: true }), pasta);
    if (typeof itens === 'string') {
      foto[`${rel(pasta)}/`] = itens;
      return;
    }
    for (const item of itens) {
      if (FORA.has(item.name)) continue;
      const caminho = path.join(pasta, item.name);
      // Link (ou junção do Windows) não é seguido, porque pode apontar para fora; o git o segue, então ele aparece.
      if (item.isSymbolicLink()) foto[rel(caminho)] = `link:${lerOuErro(fs.readlinkSync, caminho)}`;
      else if (item.isDirectory()) andar(caminho);
      else if (item.isFile() && arquivoCritico(caminho)) foto[rel(caminho)] = lerOuErro(hash, caminho);
    }
  };
  andar(projeto);
  // Da pasta .git, só o que muda o comportamento do git: a configuração (onde fica o pre-commit) e os hooks dele.
  const git = path.join(projeto, '.git');
  if (fs.existsSync(path.join(git, 'config'))) foto['.git/config'] = lerOuErro(hash, path.join(git, 'config'));
  if (fs.existsSync(path.join(git, 'hooks'))) andar(path.join(git, 'hooks'));
  return foto;
}

/** Os caminhos que mudaram, nasceram ou sumiram entre as duas fotos, em ordem. */
export function diferenca(antes, depois) {
  return [...new Set([...Object.keys(antes), ...Object.keys(depois)])].filter((c) => antes[c] !== depois[c]).sort();
}

/** Onde fica o estado desta sessão, ou null se o projeto não é um repositório git. */
export function arquivoDoEstado(projeto, sessao) {
  if (!fs.existsSync(path.join(projeto, '.git'))) return null;
  const nome = /^[\w-]{1,100}$/.test(String(sessao)) ? sessao : 'sem-sessao';
  return path.join(projeto, '.git', 'raio-x-fotos', `${nome}.json`);
}

const ehObjeto = (valor) => typeof valor === 'object' && valor !== null && !Array.isArray(valor);

/**
 * O estado gravado, só se tiver o formato certo: { base: objeto ou null, revisoes: objeto }. Qualquer outra coisa
 * (não existe, não é JSON, null, lista, campo errado) vira {}: o fim-de-resposta fica sem base e pede a revisão.
 */
export function lerEstado(arquivo) {
  let estado;
  try {
    estado = JSON.parse(fs.readFileSync(arquivo, 'utf8'));
  } catch {
    return {};
  }
  const formatoCerto = ehObjeto(estado) && (estado.base === null || ehObjeto(estado.base)) && ehObjeto(estado.revisoes);
  return formatoCerto ? estado : {};
}

export function gravarEstado(arquivo, estado) {
  fs.mkdirSync(path.dirname(arquivo), { recursive: true });
  // Troca de uma vez: quem lê nunca pega o arquivo pela metade. O temporário tem nome imprevisível e é criado só se
  // não existir ('wx'), só para o dono (0o600): nada plantado antes no lugar dele é seguido nem sobrescrito.
  const temporario = `${arquivo}.${crypto.randomUUID()}`;
  fs.writeFileSync(temporario, JSON.stringify(estado), { flag: 'wx', mode: 0o600 });
  fs.renameSync(temporario, arquivo);
}

/** A chamada começa uma revisão de segurança? */
export function ehRevisao(ferramenta, entrada = {}) {
  return (ferramenta === 'Agent' && entrada.subagent_type === 'seguranca') || (ferramenta === 'Skill' && String(entrada.skill ?? '').includes('security-audit'));
}

/** O hook inteiro: grava a foto certa para o evento. Nunca bloqueia nada. */
export function processar(textoEntrada, projetoPadrao, arquivoCritico) {
  const entrada = JSON.parse(textoEntrada);
  const projeto = projetoPadrao || entrada.cwd || process.cwd();
  const arquivo = arquivoDoEstado(projeto, entrada.session_id);
  if (!arquivo) return;
  if (entrada.hook_event_name === 'UserPromptSubmit') {
    // Só quando a sessão ainda não tem estado. Estado apagado no meio da sessão não volta por aqui: o fim-de-resposta
    // grava o estado sem base e pede a revisão até uma dar certo.
    if (!fs.existsSync(arquivo)) gravarEstado(arquivo, { base: tirarFoto(projeto, arquivoCritico), revisoes: {} });
  } else if (entrada.hook_event_name === 'PreToolUse' && ehRevisao(entrada.tool_name, entrada.tool_input)) {
    // Uma entrada por revisão: a skill carregada dentro do agente seguranca não apaga a foto do próprio agente.
    const estado = lerEstado(arquivo);
    const revisao = { foto: tirarFoto(projeto, arquivoCritico), quando: Date.now() };
    // Sempre no formato completo: sem base ainda, ela fica null e passa a ser a foto desta revisão quando der certo.
    gravarEstado(arquivo, { base: estado.base ?? null, revisoes: { ...estado.revisoes, [entrada.tool_use_id]: revisao } });
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const projeto = process.env.CLAUDE_PROJECT_DIR;
  try {
    const textoEntrada = fs.readFileSync(0, 'utf8');
    const { cwd } = JSON.parse(textoEntrada);
    processar(textoEntrada, projeto, classificador(lerConfiguracao(), projeto || cwd || process.cwd()).arquivoCritico);
  } catch (erro) {
    // Não trava o trabalho; sem a base, o fim-de-resposta pede a revisão.
    process.stderr.write(`foto-criticos: não consegui tirar a foto (${erro.message}).\n`);
  }
  process.exit(0);
}
