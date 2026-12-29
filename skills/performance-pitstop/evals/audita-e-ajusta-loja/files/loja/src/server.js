import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname } from 'node:path';
import { listarPedidos, buscarClientes, listarProdutos, usuarioAtual } from './banco.js';
import { PORTA_EXTERNA } from './externo.js';

const PORTA = Number(process.env.PORT ?? 4310);
const API_EXTERNA = process.env.API_EXTERNA ?? `http://127.0.0.1:${PORTA_EXTERNA}`;
const TIPOS = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png' };

const json = (res, corpo) => {
  res.setHeader('content-type', 'application/json; charset=utf-8');
  res.end(JSON.stringify(corpo));
};

async function resumo() {
  const frete = await fetch(`${API_EXTERNA}/frete`).then((r) => r.json());
  const cambio = await fetch(`${API_EXTERNA}/cambio`).then((r) => r.json());
  return { frete, cambio };
}

http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  try {
    if (url.pathname === '/healthz') return json(res, { ok: true });
    if (url.pathname === '/api/usuario') return json(res, usuarioAtual());
    if (url.pathname === '/api/pedidos') return json(res, listarPedidos());
    if (url.pathname === '/api/produtos') return json(res, listarProdutos());
    if (url.pathname === '/api/clientes') return json(res, buscarClientes(url.searchParams.get('q') ?? ''));
    if (url.pathname === '/api/resumo') return json(res, await resumo());

    const caminho = url.pathname === '/' ? '/index.html' : url.pathname;
    if (caminho.includes('..')) { res.statusCode = 400; return res.end(); }
    const arquivo = await readFile(new URL(`../public${caminho}`, import.meta.url));
    res.setHeader('content-type', TIPOS[extname(caminho)] ?? 'application/octet-stream');
    res.end(arquivo);
  } catch (erro) {
    res.statusCode = erro.code === 'ENOENT' ? 404 : 500;
    res.end(res.statusCode === 404 ? 'Não encontrado' : 'Erro interno');
  }
}).listen(PORTA, () => console.log(`http://localhost:${PORTA}`));
