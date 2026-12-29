// Simula a transportadora e o serviço de câmbio em desenvolvimento.
import http from 'node:http';

export const PORTA_EXTERNA = Number(process.env.PORT ?? 4310) + 1;

http.createServer((req, res) => {
  const espera = req.url.startsWith('/frete') ? 180 : 140;
  setTimeout(() => {
    res.setHeader('content-type', 'application/json');
    res.end(JSON.stringify(req.url.startsWith('/frete') ? { base: 18.9, prazo: 3 } : { usd: 5.21 }));
  }, espera);
}).listen(PORTA_EXTERNA, '127.0.0.1');
