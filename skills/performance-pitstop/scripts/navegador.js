// Medição dentro do navegador, da skill performance-pitstop.
// Cole no console da página, ou rode por uma ferramenta de JavaScript, DEPOIS que a tela terminou de carregar.
// Só lê: não altera a página nem envia nada. Devolve um texto JSON; salve num arquivo e use "pitstop.py importar".
// Recarregue a página antes de cada rodada. A aba precisa estar visível, senão FCP e LCP não existem.
await (async () => {
  const observar = (type, extra = {}) => new Promise((ok) => {
    const lista = [];
    try {
      const po = new PerformanceObserver((l) => lista.push(...l.getEntries()));
      po.observe({ type, buffered: true, ...extra });
      setTimeout(() => { lista.push(...po.takeRecords()); po.disconnect(); ok(lista); }, 400);
    } catch { ok(lista); }
  });
  const [lcps, shifts, longas] = await Promise.all([
    observar('largest-contentful-paint'), observar('layout-shift'), observar('longtask'),
  ]);
  const nav = performance.getEntriesByType('navigation')[0] || {};
  // antivírus e extensões injetam chamadas na página: não são do app
  const INTRUSO = /kaspersky|\.kis\.|avast|avg\.com|bitdefender|eset\.com|mcafee|norton/i;
  const todos = performance.getEntriesByType('resource');
  const rec = todos.filter((r) => /^https?:/.test(r.name) && !INTRUSO.test(new URL(r.name).hostname));
  const fcp = performance.getEntriesByName('first-contentful-paint')[0]?.startTime ?? null;
  const lcp = lcps.at(-1) ?? null;

  // CLS: maior janela de até 5 s, com pausas menores que 1 s
  let cls = 0, janela = 0, inicio = 0, ultimo = 0;
  for (const s of shifts.filter((x) => !x.hadRecentInput)) {
    if (janela && s.startTime - ultimo < 1000 && s.startTime - inicio < 5000) janela += s.value;
    else { janela = s.value; inicio = s.startTime; }
    ultimo = s.startTime;
    cls = Math.max(cls, janela);
  }
  const bloqueio = longas.filter((t) => t.startTime >= (fcp ?? 0)).reduce((n, t) => n + Math.max(0, t.duration - 50), 0);

  const limpa = (u) => {
    const x = new URL(u, location.href);
    const q = [...x.searchParams].map(([k, v]) => `${k}=${/token|key|secret|senha|pass|auth|sig|cpf|email|code|session/i.test(k) ? '***' : v.slice(0, 40)}`);
    return (x.origin === location.origin ? '' : x.origin) + x.pathname + (q.length ? `?${q.join('&')}` : '');
  };
  const tipo = (r) => {
    const p = r.name.split('?')[0];
    if (/\.(woff2?|ttf|otf)$/i.test(p)) return 'fonte';
    if (r.initiatorType === 'img' || r.initiatorType === 'image' || /\.(png|jpe?g|gif|webp|avif|svg|ico)$/i.test(p) || /\/_next\/image/.test(p)) return 'imagem';
    if (r.initiatorType === 'fetch' || r.initiatorType === 'xmlhttprequest') return 'api';
    if (r.initiatorType === 'script' || /\.m?js$/i.test(p)) return 'js';
    if (/\.css$/i.test(p)) return 'css';
    return 'outro';
  };
  const kb = (n) => Math.round(n / 102.4) / 10;
  const porTipo = {};
  for (const r of rec) {
    const t = (porTipo[tipo(r)] ??= { n: 0, bytes: 0 });
    t.n++; t.bytes += r.transferSize || 0;
  }

  // 03: mesma URL pedida mais de uma vez. 16: chamada que só começa quando a anterior termina.
  const api = rec.filter((r) => tipo(r) === 'api').sort((a, b) => a.startTime - b.startTime);
  const conta = {};
  for (const r of api) conta[r.name] = (conta[r.name] || 0) + 1;
  const duplicadas = Object.entries(conta).filter(([, n]) => n > 1).map(([u, n]) => ({ url: limpa(u), vezes: n }));
  const fila = [];
  for (let i = 1; i < api.length; i++) {
    const fim = Math.max(...api.slice(0, i).map((r) => r.responseEnd));
    const espera = api[i].startTime - fim;
    if (espera >= 0 && espera < 100) fila.push({ url: limpa(api[i].name), depois_de: limpa(api[i - 1].name), inicio: Math.round(api[i].startTime), ms: Math.round(api[i].duration) });
  }

  const dpr = devicePixelRatio || 1;
  const imagens = [...document.images].map((im) => {
    const b = im.getBoundingClientRect();
    return {
      url: limpa(im.currentSrc || im.src || '#'), exibida: `${Math.round(b.width)}x${Math.round(b.height)}`, real: `${im.naturalWidth}x${im.naturalHeight}`,
      sobra: b.width ? Math.round((im.naturalWidth / (b.width * dpr)) * 10) / 10 : null, lazy: im.loading === 'lazy',
      abaixo_da_dobra: b.top + scrollY > innerHeight, sem_dimensao: !(im.getAttribute('width') && im.getAttribute('height')), svg: /\.svg|data:/.test(im.currentSrc),
    };
  });
  const lista = [...document.querySelectorAll('body *')].reduce((m, e) => (e.children.length > (m?.children.length ?? 0) ? e : m), null);
  const terceiros = [...new Set(rec.map((r) => new URL(r.name).origin).filter((o) => o !== location.origin))];
  const lentas = [...rec].sort((a, b) => b.duration - a.duration).slice(0, 8).map((r) => ({ url: limpa(r.name), ms: Math.round(r.duration), kb: kb(r.transferSize || 0) }));
  const el = lcp?.element;

  return JSON.stringify({
    pitstop: 'navegador', url: location.href.split('#')[0].split('?')[0], quando: new Date().toISOString(),
    tela: `${innerWidth}x${innerHeight}@${dpr}`, aba_visivel: document.visibilityState === 'visible',
    metricas: {
      ...(window.__pitstopConteudo ? { 'conteúdo principal': ['ms', Math.round(window.__pitstopConteudo)] } : {}),
      'até o 1º byte': ['ms', nav.responseStart != null ? Math.round(nav.responseStart) : null],
      FCP: ['ms', fcp && Math.round(fcp)], LCP: ['ms', lcp && Math.round(lcp.startTime)], CLS: ['', Math.round(cls * 1000) / 1000],
      'tempo bloqueado': ['ms', Math.round(bloqueio)], 'página carregada': ['ms', nav.loadEventEnd ? Math.round(nav.loadEventEnd) : null],
      'dados prontos': ['ms', api.length ? Math.round(Math.max(...api.map((r) => r.responseEnd))) : null],
      requisições: ['n', rec.length], 'chamadas de API': ['n', api.length], 'nós no DOM': ['n', document.querySelectorAll('*').length],
      JavaScript: ['KB', kb(porTipo.js?.bytes || 0)], imagens: ['KB', kb(porTipo.imagem?.bytes || 0)], fontes: ['KB', kb(porTipo.fonte?.bytes || 0)],
      'total transferido': ['KB', kb(rec.reduce((n, r) => n + (r.transferSize || 0), nav.transferSize || 0))],
    },
    lcp_elemento: el ? { tag: el.tagName.toLowerCase(), url: lcp.url ? limpa(lcp.url) : null, lazy: el.loading === 'lazy' } : null,
    arquivos: Object.fromEntries(Object.entries(porTipo).map(([k, v]) => [k, { n: v.n, kb: kb(v.bytes) }])),
    api_duplicadas: duplicadas, api_em_fila: fila.slice(0, 10), mais_lentos: lentas,
    imagens_grandes_demais: imagens.filter((i) => !i.svg && i.sobra > 1.5).slice(0, 10),
    imagens_abaixo_sem_lazy: imagens.filter((i) => i.abaixo_da_dobra && !i.lazy).length, imagens_sem_dimensao: imagens.filter((i) => i.sem_dimensao).length, imagens_total: imagens.length,
    maior_lista: lista ? { seletor: lista.tagName.toLowerCase() + (lista.id ? `#${lista.id}` : ''), filhos: lista.children.length } : null,
    api_por_host: Object.entries(api.reduce((m, r) => { const h = new URL(r.name).host; m[h] = (m[h] || 0) + 1; return m; }, {})), ignoradas_de_antivirus_ou_extensao: todos.length - rec.length,
    terceiros, terceiros_sem_tamanho: rec.filter((r) => !r.transferSize && !r.decodedBodySize && new URL(r.name).origin !== location.origin).length,
    do_cache: rec.filter((r) => r.transferSize === 0 && r.decodedBodySize > 0).length, fontes_carregadas: [...(document.fonts || [])].filter((f) => f.status === 'loaded').length,
  });
})();
