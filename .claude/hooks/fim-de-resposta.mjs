// Roda no fim de cada resposta do Claude neste projeto (hook Stop, em .claude/settings.json). Veio do Casa Martelo.
// 1. Mostra ao usuário quais skills e agentes foram usados na resposta.
// 2. Se a resposta mexeu em algo crítico (lista em criticos.json), obriga o Claude a fazer a revisão de segurança
//    (agente seguranca ou skill security-audit) antes de terminar.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

import { arquivoDoEstado, diferenca, gravarEstado, lerEstado, tirarFoto } from './foto-criticos.mjs';

export const MARCA = '[revisao-obrigatoria]';
// Quantas vezes a mesma resposta é devolvida por falta de revisão. Depois disso ela termina com o aviso ao usuário,
// para o Claude não ficar preso para sempre se a revisão não puder rodar.
const MAX_AVISOS = 3;
const MAX_AVISOS_RESPOSTA = 9; // contando todas as mudanças críticas da mesma resposta

export function lerConfiguracao(arquivo = path.join(path.dirname(fileURLToPath(import.meta.url)), 'criticos.json')) {
  return JSON.parse(fs.readFileSync(arquivo, 'utf8'));
}

/** Devolve as funções que classificam arquivos e comandos para esta configuração e esta pasta de projeto. */
export function classificador(cfg, projeto) {
  // palavra -> categoria
  const categoria = new Map(Object.entries(cfg.arquivos).flatMap(([cat, ws]) => ws.map((w) => [w.toLowerCase(), cat])));

  // "caminho (categoria)" se o arquivo for crítico, senão null.
  function arquivoCritico(p) {
    if (!p) return null;
    // O Git Bash escreve C:\x como /c/x; sem isto o arquivo parece estar fora do projeto.
    const nativo = process.platform === 'win32' ? String(p).replace(/^\/([a-zA-Z])(?=\/)/, '$1:') : p;
    const abs = path.isAbsolute(nativo) ? nativo : path.join(projeto, nativo);
    const rel = path.relative(projeto, abs).replace(/\\/g, '/');
    if (!rel || rel.startsWith('..')) return null; // fora do projeto
    // separa camelCase (useAuth -> use-auth) antes de comparar
    const s = rel.replace(/([a-z0-9])([A-Z])/g, '$1-$2').toLowerCase();
    const gerado = /(^|\/)(node_modules|\.venv|__pycache__|cdk\.out)\/|^\.claude\/worktrees\//.test(s);
    const sempre = !gerado && cfg.sempre.find((w) => s.includes(w.toLowerCase()));
    if (sempre) return `${rel} (proteção do próprio projeto)`;
    // + '/' para a própria pasta ignorada (mcp/docs) também contar como ignorada
    if (cfg.ignorar.some((i) => `${s}/`.startsWith(i.toLowerCase()))) return null;
    for (const [w, cat] of categoria) {
      const ok = /^[a-z0-9]+$/.test(w) ? new RegExp(`(^|[^a-z0-9])${w}s?($|[^a-z0-9])`).test(s) : s.includes(w);
      if (ok) return `${rel} (${cat})`;
    }
    return null;
  }

  const ESCRITA = /(^|[^0-9&=\-])>|\bsed\s+-i|\b(cp|mv|rm|tee|touch|patch)\s|\bgit\s+(apply|checkout|restore)\b|Set-Content|Add-Content|Out-File|New-Item|Copy-Item|Move-Item|Remove-Item|writeFile|write_text|WriteAll(?:Text|Bytes|Lines)|\bopen\([^)]*['"][wax]|\.write\(/i;
  // Caminho (tem / ou \) ou arquivo com extensão conhecida. Assim ".split" de um script não conta.
  const EXTENSAO = /\.(py|[mc]?js|ts|json|md|ya?ml|toml|env|html|css|svg|sh|ps1|cfg|ini|txt)$/i;
  const pareceArquivo = (t) => /[/\\]/.test(t) || EXTENSAO.test(t);

  function comandoCritico(cmd) {
    const c = String(cmd || '');
    const op = cfg.comandos.find((x) => c.toLowerCase().includes(x.toLowerCase()));
    if (op) return [`comando "${op.trim()}"`];
    const semRuido = c
      .replace(/\d?>>?\s*(\/dev\/null|\$null)/g, '')
      .replace(/\d>&\d/g, '')
      .replace(/\\[nt]/g, ' '); // \n e \t dentro do texto de um script não são caminho
    if (!ESCRITA.test(semRuido)) return [];
    return semRuido.split(/[\s"'`;|&()<>]+/).filter(pareceArquivo).map(arquivoCritico).filter(Boolean);
  }

  return { arquivoCritico, comandoCritico };
}

// Aviso automático (um agente que terminou, por exemplo) chega como mensagem, mas não é o usuário.
const AUTOMATICO = /^\s*(?:<system-reminder[^>]*>\s*)?(?:\[SYSTEM NOTIFICATION|<task-notification>|<agent-message|Another Claude session)/;

/** O texto da mensagem do usuário que abriu uma resposta, ou null (resultado de ferramenta, aviso deste hook…). */
export function textoDoUsuario(e) {
  if (e.type !== 'user' || e.isMeta) return null;
  const c = e.message?.content;
  let t = null;
  if (typeof c === 'string') t = c;
  else if (Array.isArray(c) && !c.some((b) => b.type === 'tool_result')) t = c.filter((b) => b.type === 'text').map((b) => b.text).join('\n');
  if (t == null || t.includes(MARCA) || t.startsWith('Stop hook feedback') || AUTOMATICO.test(t)) return null;
  return t;
}

/**
 * Lê a conversa (linhas do transcript) e devolve a saída do hook: só o aviso, ou o pedido de revisão.
 * fotos = { estado, atual } (foto-criticos.mjs): o que mudou nos arquivos críticos, conferido pelo hash. Assim a
 * mudança é vista por qualquer caminho (comando, script, agente), sem adivinhar pelo texto. avaliar() devolve em
 * fotos.mudancas o que ficou sem revisão, para o estado da sessão.
 */
export function avaliar(linhas, cfg, projeto, fotos = null) {
  const { arquivoCritico, comandoCritico } = classificador(cfg, projeto);
  let eventos = [];
  let inicio = 0; // onde começa esta resposta dentro de eventos
  const deuCerto = new Set(); // chamadas que voltaram sem erro: uma revisão recusada não é revisão feita
  const lancados = new Set(); // agentes que começaram em segundo plano: começar não é terminar
  const encerrados = new Set(); // agentes em segundo plano que pararam, com ou sem sucesso
  const emAndamento = (e) => e.tipo === 'agente' && e.nome === 'seguranca' && lancados.has(e.id) && !encerrados.has(e.id);
  // O agente seguranca (.claude/agents/seguranca.md) roda a security-audit fora desta conversa.
  const ehRevisao = (e) =>
    deuCerto.has(e.id) && ((e.tipo === 'skill' && e.nome.includes('security-audit')) || (e.tipo === 'agente' && e.nome === 'seguranca'));

  function lerAvisos(texto) {
    for (const aviso of texto.split('</task-notification>')) {
      const id = /<tool-use-id>(\w+)</.exec(aviso)?.[1];
      const status = /<status>(\w+)</.exec(aviso)?.[1];
      if (!id || !status) continue;
      encerrados.add(id);
      if (status === 'completed') deuCerto.add(id);
    }
  }

  function lerResultados(e) {
    for (const b of Array.isArray(e.message?.content) ? e.message.content : []) {
      if (b.type !== 'tool_result' || b.is_error === true) continue;
      if (e.toolUseResult?.status === 'async_launched') lancados.add(b.tool_use_id);
      else deuCerto.add(b.tool_use_id);
    }
  }

  function lerFerramenta(b) {
    const inp = b.input || {};
    if (b.name === 'Skill') return [{ tipo: 'skill', nome: String(inp.skill || ''), id: b.id }];
    // O que um agente edita não aparece nesta conversa: quem vê é a foto dos arquivos críticos (foto-criticos.mjs).
    if (b.name === 'Agent') return [{ tipo: 'agente', nome: String(inp.subagent_type || 'general-purpose'), id: b.id }];
    if (['Edit', 'Write', 'MultiEdit', 'NotebookEdit'].includes(b.name)) {
      const item = arquivoCritico(inp.file_path || inp.notebook_path);
      return item ? [{ tipo: 'critico', item }] : [];
    }
    if (b.name === 'Bash' || b.name === 'PowerShell') return comandoCritico(inp.command).map((item) => ({ tipo: 'critico', item }));
    const f = cfg.ferramentas.find((x) => b.name.includes(x));
    return f ? [{ tipo: 'critico', item: `ação "${f}"` }] : [];
  }

  for (const linha of linhas) {
    if (!linha) continue;
    let e;
    try {
      e = JSON.parse(linha);
    } catch {
      continue; // linha cortada no meio da escrita: as outras bastam
    }
    if (textoDoUsuario(e) != null) {
      // A revisão foi adiada (um agente começou) e nenhuma deu certo depois da última mudança crítica: as mudanças
      // de antes continuam valendo na mensagem nova, com o agente rodando, interrompido ou com falha.
      const critica = eventos.findLastIndex((ev) => ev.tipo === 'critico');
      const depois = eventos.slice(critica + 1);
      const adiada = critica !== -1 && eventos.some((ev) => lancados.has(ev.id) && ev.nome === 'seguranca') && !depois.some(ehRevisao);
      if (!adiada) eventos = [];
      inicio = eventos.length;
    } else if (e.type === 'user') {
      lerResultados(e);
      if (typeof e.message?.content === 'string') lerAvisos(e.message.content);
      else for (const b of e.message?.content ?? []) if (b.type === 'text') lerAvisos(b.text);
    } else if (e.type === 'attachment') {
      if (e.attachment?.type === 'hook_additional_context' && String(e.attachment.content).includes(MARCA)) eventos.push({ tipo: 'aviso' });
      if (e.attachment?.type === 'queued_command') lerAvisos(String(e.attachment.prompt));
    } else if (e.type === 'assistant' && Array.isArray(e.message?.content)) {
      for (const b of e.message.content) if (b.type === 'tool_use') eventos.push(...lerFerramenta(b));
    }
  }

  if (fotos) {
    // Compara com a foto do começo da revisão mais recente que deu certo nesta conversa; sem ela, com a base. A
    // revisão de um subagente (a skill carregada dentro do agente seguranca) não está nesta conversa e não conta.
    const { estado, atual } = fotos;
    fotos.revisada = Object.entries(estado.revisoes ?? {})
      .filter(([id]) => deuCerto.has(id))
      .map(([, revisao]) => revisao)
      .sort((a, b) => b.quando - a.quando)[0];
    const base = fotos.revisada?.foto ?? estado.base;
    // Falha fechada: sem a base, a revisão é pedida.
    fotos.mudancas = base ? diferenca(base, atual) : ['a foto da base sumiu (estado da sessão apagado ou corrompido)'];
    // Entram antes dos avisos do fim: os avisos já dados continuam contando para o limite de MAX_AVISOS.
    const lugar = eventos.findLastIndex((e) => e.tipo !== 'aviso') + 1;
    eventos.splice(lugar, 0, ...fotos.mudancas.map((c) => ({ tipo: 'critico', item: arquivoCritico(c) ?? c })));
  }

  const unicos = (tipo, lista) => [...new Set(lista.filter((e) => e.tipo === tipo).map((e) => e.nome || e.item))];
  const skills = unicos('skill', eventos.slice(inicio));
  const agentes = unicos('agente', eventos.slice(inicio));
  const criticos = unicos('critico', eventos);
  const ultimaCritica = eventos.findLastIndex((e) => e.tipo === 'critico');
  const ultimaRevisao = eventos.findLastIndex(ehRevisao);
  const revisando = eventos.findLastIndex(emAndamento) > ultimaCritica;
  // Os avisos contam a partir da última mudança crítica: senão, os 3 gastos numa mudança liberariam a seguinte.
  const avisosDesde = (indice) => eventos.slice(Math.max(indice, inicio)).filter((e) => e.tipo === 'aviso').length;
  const avisos = avisosDesde(Math.max(ultimaRevisao, ultimaCritica) + 1);
  const podeAvisar = avisos < MAX_AVISOS && avisosDesde(ultimaRevisao + 1) < MAX_AVISOS_RESPOSTA;
  const lista = resumir(criticos);

  let msg = `Skills usadas: ${skills.join(', ') || 'nenhuma'}`;
  if (agentes.length) msg += ` | Agentes: ${agentes.join(', ')}`;

  const semRevisao = ultimaCritica !== -1 && ultimaRevisao < ultimaCritica;
  if (semRevisao && revisando) {
    msg += `\n⏳ Revisão de segurança em andamento, ainda NÃO feita: ${lista}`;
  } else if (semRevisao && podeAvisar) {
    return pedirRevisao(criticos);
  } else if (semRevisao) {
    msg += ultimaRevisao === -1
      ? `\n⚠ ATENÇÃO: mudanças críticas SEM revisão de segurança: ${lista}`
      : `\n⚠ ATENÇÃO: houve mudanças críticas depois da revisão de segurança: ${lista}`;
  } else if (criticos.length) {
    msg += `\nMudanças críticas: ${lista} → revisão de segurança feita ✓`;
  }
  return { systemMessage: msg };
}

const resumir = (criticos) => criticos.slice(0, 5).join('; ') + (criticos.length > 5 ? ` e mais ${criticos.length - 5}` : '');

/** A saída que obriga o Claude a fazer a revisão de segurança antes de terminar. */
export function pedirRevisao(criticos) {
  return {
    systemMessage: `🔒 Revisão de segurança obrigatória. Mudanças críticas: ${resumir(criticos)}`,
    hookSpecificOutput: {
      hookEventName: 'Stop',
      additionalContext:
        `${MARCA} Nesta resposta você mexeu em partes críticas do Raio-X FC:\n- ${criticos.join('\n- ')}\n` +
        'Antes de terminar: chame o agente seguranca (ou carregue a skill security-audit) para uma revisão focada só nessas mudanças, ' +
        'com a lista de sabotagens. Corrija o que for confirmado e diga ao usuário, em poucas linhas, o que encontrou.',
    },
  };
}

/**
 * Falha fechada: se o hook quebra, a revisão é pedida, com o motivo. Se ele já pediu nesta resposta
 * (stop_hook_active), só avisa o usuário: pedir de novo a cada volta prenderia a resposta num laço.
 */
export function falhou(textoEntrada, erro) {
  const motivo = `não consegui conferir as mudanças críticas (${erro.message})`;
  let jaPediu;
  try {
    jaPediu = JSON.parse(textoEntrada).stop_hook_active === true;
  } catch {
    jaPediu = false;
  }
  return jaPediu ? { systemMessage: `⚠ ATENÇÃO: ${motivo}` } : pedirRevisao([motivo]);
}

/** O hook inteiro: lê a entrada do Claude Code e o transcript, e devolve o que escrever. */
export function processar(textoEntrada, projetoPadrao, cfg = lerConfiguracao()) {
  const entrada = JSON.parse(textoEntrada);
  const projeto = projetoPadrao || entrada.cwd || process.cwd();
  let linhas;
  try {
    linhas = fs.readFileSync(entrada.transcript_path, 'utf8').split('\n');
  } catch {
    return null; // sem a conversa não há o que conferir, e travar a resposta seria pior
  }
  const arquivo = arquivoDoEstado(projeto, entrada.session_id);
  // Fora de um repositório git não há onde guardar a foto: fica só o que a conversa mostra.
  if (!arquivo) return avaliar(linhas, cfg, projeto);
  // Arquivo que não dá para ler não derruba a foto: entra nela como "erro:<código>" e aparece como mudança.
  const fotos = { estado: lerEstado(arquivo), atual: tirarFoto(projeto, classificador(cfg, projeto).arquivoCritico) };
  const saida = avaliar(linhas, cfg, projeto, fotos);
  // A base só anda quando uma revisão deu certo: vira a foto do começo dela. As revisões mais novas (uma ainda
  // rodando em segundo plano, por exemplo) continuam guardadas. Sem revisão, o estado é gravado como está, mesmo
  // sem base: assim a mensagem seguinte não cria uma base nova e a revisão continua sendo pedida.
  const { estado, revisada } = fotos;
  const pendentes = Object.fromEntries(Object.entries(estado.revisoes ?? {}).filter(([, r]) => !revisada || r.quando > revisada.quando));
  gravarEstado(arquivo, { ...estado, base: revisada?.foto ?? estado.base ?? null, revisoes: pendentes });
  return saida;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const textoEntrada = fs.readFileSync(0, 'utf8');
  let saida;
  try {
    saida = processar(textoEntrada, process.env.CLAUDE_PROJECT_DIR);
  } catch (erro) {
    saida = falhou(textoEntrada, erro);
  }
  if (saida) process.stdout.write(JSON.stringify(saida));
  process.exit(0);
}
