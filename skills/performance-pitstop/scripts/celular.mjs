#!/usr/bin/env node
// Mede uma tela num celular simulado (CPU lenta e rede lenta), com o Chrome ou Edge já instalado.
// Não instala nada: usa o WebSocket do Node 22 ou mais novo. Abre um navegador à parte, com perfil
// temporário e sem login, e fecha no fim. A saída vai para "pitstop.py importar".
//
//   node celular.mjs http://localhost:3000/ --espera "#pedidos tr:nth-child(2)"
//
//   --espera SELETOR      para o relógio quando este elemento aparece (o que a pessoa veio ver)
//   --peso                só KB, chamadas e nós: tela de celular, sem lentidão, uma rodada (segundos)
//   --tudo                tempo e peso na mesma rodada, com lentidão: demora em página pesada
//   --digitar "SEL=texto" digita no campo e conta as chamadas (item 04)
//   --clicar SELETOR      clica e mede até as chamadas do clique terminarem
//   --travar TRECHO       deixa sem resposta as chamadas cuja URL contém o trecho (item 12)
//   --perfil P            celular (padrão), 3g ou computador
//   --rodadas N           padrão 3      --segundos N   teto por rodada, padrão 30
//   --saida PASTA         onde gravar os JSON      --captura      salva também uma imagem da tela
//   --alvo-autorizado     a pessoa confirmou que o endereço remoto é dela
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const dormir = (ms) => new Promise((r) => setTimeout(r, ms));
const sair = (msg) => { console.error(`ERRO: ${msg}`); process.exit(2); };

// Valores de limitação aplicada (não simulada) do próprio Lighthouse para "Slow 4G".
const PERFIS = {
  celular: { cpu: 4, latencia: 562.5, desce: 1474.56, sobe: 675, tela: [412, 823, 1.75, true] },
  '3g': { cpu: 6, latencia: 750, desce: 700, sobe: 300, tela: [360, 740, 2, true] },
  peso: { cpu: 1, latencia: 0, desce: 0, sobe: 0, tela: [412, 823, 1.75, true] },
  computador: { cpu: 1, latencia: 0, desce: 0, sobe: 0, tela: [1350, 940, 1, false] },
};

const op = { perfil: 'celular', rodadas: '3', segundos: '30' };
const args = process.argv.slice(2);
if (args.includes('--help') || args.includes('-h')) {
  console.log(readFileSync(new URL(import.meta.url), 'utf8').split('\n').slice(1).filter((l, i, t) => t.slice(0, i + 1).every((x) => x.startsWith('//'))).map((l) => l.slice(3)).join('\n'));
  process.exit(0);
}
for (let i = 0; i < args.length; i++) {
  if (!args[i].startsWith('--')) { op.url = args[i]; continue; }
  const k = args[i].slice(2);
  if (['tudo', 'peso', 'captura', 'alvo-autorizado'].includes(k)) op[k] = true;
  else if (['espera', 'digitar', 'clicar', 'travar', 'perfil', 'rodadas', 'segundos', 'saida'].includes(k)) op[k] = args[++i];
  else sair(`opção desconhecida: --${k}`);
}
// o Git Bash do Windows troca "/api/x" por "C:/Program Files/Git/api/x": desfaz
if (op.travar) op.travar = op.travar.replace(/^[A-Z]:[\\/](.*[\\/])?Git[\\/]/i, '/');
if (!op.url) sair('informe a URL. Ex.: node celular.mjs http://localhost:3000/ --espera "#lista li"');
if (op.peso) Object.assign(op, { perfil: 'peso', tudo: true, rodadas: '1' });
if (!PERFIS[op.perfil]) sair(`perfil desconhecido: ${op.perfil} (use ${Object.keys(PERFIS).join(', ')})`);
if (typeof WebSocket === 'undefined') sair('precisa do Node 22 ou mais novo. Alternativas: Lighthouse, ou navegador.js no console.');
const host = new URL(op.url).hostname;
if (!/^(localhost|127\.\d+\.\d+\.\d+|\[::1\]|.+\.(localhost|test))$/i.test(host) && !op['alvo-autorizado']) {
  sair(`${host} não é local. Só meça o que é da pessoa e com o ok dela; aí repita com --alvo-autorizado.`);
}

function acharNavegador() {
  const w = [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], process.env.LOCALAPPDATA].filter(Boolean);
  const lista = [
    process.env.CHROME_PATH,
    ...w.map((p) => join(p, 'Google/Chrome/Application/chrome.exe')), ...w.map((p) => join(p, 'Microsoft/Edge/Application/msedge.exe')),
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    ...['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge'].map((n) => `/usr/bin/${n}`),
  ];
  return lista.find((p) => p && existsSync(p)) ?? sair('não achei Chrome nem Edge. Defina CHROME_PATH com o caminho.');
}

const perfilDir = mkdtempSync(join(tmpdir(), 'pitstop-chrome-'));
const chrome = spawn(acharNavegador(), ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${perfilDir}`, '--no-first-run',
  '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
let ws;
async function fechar() {
  try { await cdp('Browser.close'); } catch { /* já fechou */ }
  chrome.kill();
  await dormir(400);
  try { rmSync(perfilDir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch { /* o sistema limpa depois */ }
}

const pendentes = new Map(); const ouvintes = new Set(); let seq = 0;
function cdp(method, params = {}, sessionId) {
  return new Promise((ok, erro) => {
    if (ws?.readyState !== 1) return erro(new Error('navegador fechado'));
    const id = ++seq;
    const t = setTimeout(() => { pendentes.delete(id); erro(new Error(`${method} não respondeu em 15 s`)); }, 15000);
    const fim = (f) => (x) => { clearTimeout(t); f(x); };
    pendentes.set(id, { ok: fim(ok), erro: fim(erro), method });
    ws.send(JSON.stringify({ id, method, params, sessionId }));
  });
}

async function conectar() {
  const endereco = await new Promise((ok, erro) => {
    let log = '';
    const t = setTimeout(() => erro(new Error('o navegador não abriu em 20 s')), 20000);
    chrome.stderr.on('data', (d) => { log += d; const m = log.match(/ws:\/\/\S+/); if (m) { clearTimeout(t); ok(m[0]); } });
    chrome.on('exit', () => { clearTimeout(t); erro(new Error('o navegador fechou ao abrir')); });
  });
  ws = new WebSocket(endereco);
  await new Promise((ok, erro) => { ws.onopen = ok; ws.onerror = () => erro(new Error('sem conexão com o navegador')); });
  ws.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.id) {
      const p = pendentes.get(m.id); pendentes.delete(m.id);
      if (m.error) p?.erro(new Error(`${p.method}: ${m.error.message}`)); else p?.ok(m.result);
    } else for (const f of ouvintes) f(m);
  };
}

const NAVEGADOR = readFileSync(new URL('./navegador.js', import.meta.url), 'utf8');
const INTRUSO = /kaspersky|\.kis\.|avast|avg\.com|bitdefender|eset\.com|mcafee|norton/i; // antivírus que injeta chamadas na página
const PARCIAIS = ['dados prontos', 'requisições', 'chamadas de API', 'nós no DOM', 'JavaScript', 'imagens', 'fontes', 'total transferido', 'página carregada'];

async function rodada(n, pasta) {
  const p = PERFIS[op.perfil];
  const teto = Date.now() + Number(op.segundos) * 1000;
  const { browserContextId } = await cdp('Target.createBrowserContext');
  const { targetId } = await cdp('Target.createTarget', { url: 'about:blank', browserContextId });
  const { sessionId } = await cdp('Target.attachToTarget', { targetId, flatten: true });
  const s = (m, x) => cdp(m, x, sessionId);
  const avaliar = async (expression) => {
    const r = await s('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, replMode: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text);
    return r.result.value;
  };
  const abertas = new Map(); let carregou = false; let ultimaAtividade = Date.now(); const travadas = []; let documento;
  const ouvir = (m) => {
    if (m.sessionId !== sessionId) return;
    if (m.method === 'Network.requestWillBeSent') { abertas.set(m.params.requestId, m.params.request.url); ultimaAtividade = Date.now(); }
    if (m.method === 'Network.responseReceived' && m.params.type === 'Document') documento ??= m.params.response.status;
    if (m.method === 'Network.loadingFinished' || m.method === 'Network.loadingFailed') { abertas.delete(m.params.requestId); ultimaAtividade = Date.now(); }
    if (m.method === 'Page.loadEventFired') carregou = true;
    if (m.method === 'Fetch.requestPaused') { travadas.push(m.params.request.url); abertas.delete(m.params.networkId); } // sem responder: fica pendurada
  };
  ouvintes.add(ouvir);
  try {
    await Promise.all([s('Page.enable'), s('Network.enable'), s('Runtime.enable')]);
    const [width, height, deviceScaleFactor, mobile] = p.tela;
    await s('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor, mobile });
    if (mobile) await s('Emulation.setTouchEmulationEnabled', { enabled: true });
    await s('Emulation.setCPUThrottlingRate', { rate: p.cpu });
    if (p.latencia) await s('Network.emulateNetworkConditions', { offline: false, latency: p.latencia, downloadThroughput: (p.desce * 1024) / 8, uploadThroughput: (p.sobe * 1024) / 8 });
    if (op.travar) await s('Fetch.enable', { patterns: [{ urlPattern: `*${op.travar}*` }] });
    if (op.espera) {
      await s('Page.addScriptToEvaluateOnNewDocument', { source: `(() => { const ver = () => { const e = document.querySelector(${JSON.stringify(op.espera)});
        if (e && e.getClientRects().length) window.__pitstopConteudo = performance.now(); else requestAnimationFrame(ver); }; ver(); })()` });
    }
    const nav = await s('Page.navigate', { url: op.url });
    if (nav.errorText) throw new Error(`a página não abriu: ${nav.errorText}`);

    let apareceu = !op.espera;
    while (Date.now() < teto) {
      if (!apareceu) apareceu = Boolean(await avaliar('window.__pitstopConteudo'));
      const quieta = carregou && !abertas.size && Date.now() - ultimaAtividade > 800;
      if (apareceu && (quieta || (op.espera && !op.tudo))) break;
      if (!apareceu && quieta && Date.now() - ultimaAtividade > 5000) break;
      await dormir(100);
    }
    const terminou = carregou && !abertas.size;
    const d = JSON.parse(await avaliar(NAVEGADOR));
    if (!terminou) for (const k of PARCIAIS) delete d.metricas[k];
    if (op.peso) for (const [k, [un]] of Object.entries(d.metricas)) if (un === 'ms') delete d.metricas[k];
    d.completa = terminou; d.perfil = op.perfil; d.status = documento;
    if (!apareceu) d.aviso = `"${op.espera}" não apareceu em ${op.segundos} s`;
    if (op.travar) d.travadas = travadas.length;

    const acao = op.digitar ? 'digitar' : op.clicar ? 'clicar' : null;
    if (acao) {
      const corte = op.digitar?.lastIndexOf('=');
      const alvo = acao === 'digitar' ? op.digitar.slice(0, corte) : op.clicar;
      if (!(await avaliar(`(() => { const e = document.querySelector(${JSON.stringify(alvo)}); if (!e) return false; e.scrollIntoView({ block: 'center' }); e.focus(); return true; })()`))) throw new Error(`não achei ${alvo}`);
      await dormir(600); // deixa sair o que a própria abertura ainda ia pedir
      const doApp = new Map(); let fim = null; const inicio = Date.now();
      const contar = (m) => {
        if (m.sessionId !== sessionId) return;
        if (m.method === 'Network.requestWillBeSent' && ['Fetch', 'XHR'].includes(m.params.type) && !INTRUSO.test(m.params.request.url)) doApp.set(m.params.requestId, true);
        if (['Network.loadingFinished', 'Network.loadingFailed'].includes(m.method) && doApp.has(m.params.requestId)) { doApp.set(m.params.requestId, false); fim = Date.now(); }
      };
      ouvintes.add(contar);
      if (acao === 'digitar') for (const c of op.digitar.slice(corte + 1)) { await s('Input.insertText', { text: c }); await dormir(120); }
      else await avaliar(`document.querySelector(${JSON.stringify(alvo)}).click()`);
      const ultimaTecla = Date.now(); const limite = ultimaTecla + Number(op.segundos) * 1000;
      while (Date.now() < limite && (Date.now() - ultimaTecla < 1500 || [...doApp.values()].some(Boolean) || (fim && Date.now() - fim < 500))) await dormir(50);
      ouvintes.delete(contar);
      const preso = [...doApp.values()].some(Boolean);
      d.metricas[`chamadas ao ${acao}`] = ['n', doApp.size];
      if (doApp.size) d.metricas[`resposta ao ${acao}`] = ['ms', (preso ? Date.now() : fim) - (acao === 'digitar' ? ultimaTecla : inicio)];
      if (preso) d.aviso = `a ação ainda não tinha terminado em ${op.segundos} s: o tempo real é maior`;
    }
    if (op.captura) {
      // página presa antes de pintar nunca devolve a imagem: segue sem ela
      await s('Page.captureScreenshot').then((r) => writeFileSync(join(pasta, `tela-${n}.png`), Buffer.from(r.data, 'base64')), () => console.log('  aviso: sem imagem, a página não chegou a pintar'));
    }
    const arq = join(pasta, `rodada-${n}.json`);
    writeFileSync(arq, JSON.stringify(d, null, 1));
    const v = d.metricas; const ver = (k, r = k) => (v[k]?.[1] != null ? `${r} ${v[k][1]}${v[k][0] && v[k][0] !== 'n' ? ` ${v[k][0]}` : ''}` : null);
    console.log(`rodada ${n}: ${[ver('conteúdo principal'), ver('LCP'), ver('tempo bloqueado'), ver('requisições'), ver('chamadas de API'), ver('nós no DOM'), ver('imagens'), ver('JavaScript'), ver('total transferido'), ver('chamadas ao digitar'), ver('resposta ao digitar'), ver('chamadas ao clicar'), ver('resposta ao clicar')].filter(Boolean).join(' · ')}`);
    if (d.api_duplicadas.length && terminou) console.log(`  repetidas: ${d.api_duplicadas.map((x) => `${x.url} ${x.vezes}x`).join(', ')}`);
    if (d.api_em_fila.length && terminou) console.log(`  em fila: ${d.api_em_fila.map((x) => x.url).join(' → ')}`);
    if (op.tudo && !terminou) console.log(`  aviso: a página não terminou em ${op.segundos} s, então o peso ficou de fora. Use --peso, ou aumente --segundos`);
    if (documento >= 400) console.log(`  aviso: a página respondeu ${documento}`);
    if (d.aviso) console.log(`  aviso: ${d.aviso}`);
    if (op.travar) console.log(travadas.length ? `  ${travadas.length} chamada(s) travada(s) de propósito` : `  aviso: nenhuma chamada contém "${op.travar}", então nada foi travado`);
    return arq;
  } finally {
    ouvintes.delete(ouvir);
    await cdp('Target.disposeBrowserContext', { browserContextId }).catch(() => {});
  }
}

const pasta = resolve(op.saida ?? mkdtempSync(join(tmpdir(), 'pitstop-celular-')));
mkdirSync(pasta, { recursive: true });
let codigo = 0;
try {
  await conectar();
  const arqs = [];
  for (let n = 1; n <= Number(op.rodadas); n++) arqs.push(await rodada(n, pasta));
  console.log(`\nGuarde com:\npython pitstop.py importar ${arqs.map((a) => `"${a}"`).join(' ')} --rotulo NOME --condicoes "perfil ${op.perfil}, ..."`);
} catch (e) { console.error(`ERRO: ${e.message}`); codigo = 1; } finally { await fechar(); }
process.exit(codigo);
