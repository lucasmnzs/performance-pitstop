import { DatabaseSync } from 'node:sqlite';
import { rmSync, mkdirSync, writeFileSync } from 'node:fs';
import { deflateSync, crc32 } from 'node:zlib';

const raiz = new URL('..', import.meta.url);
rmSync(new URL('loja.db', raiz), { force: true });
const db = new DatabaseSync(new URL('loja.db', raiz));

db.exec(`
CREATE TABLE usuarios (id INTEGER PRIMARY KEY, nome TEXT, email TEXT, senha_hash TEXT, papel TEXT);
CREATE TABLE clientes (id INTEGER PRIMARY KEY, nome TEXT, cidade TEXT, cpf TEXT, observacoes TEXT);
CREATE TABLE produtos (id INTEGER PRIMARY KEY, nome TEXT, preco REAL, imagem TEXT, ficha_tecnica TEXT);
CREATE TABLE pedidos (id INTEGER PRIMARY KEY, cliente_id INTEGER REFERENCES clientes(id), status TEXT, criado_em TEXT);
CREATE TABLE itens (id INTEGER PRIMARY KEY, pedido_id INTEGER REFERENCES pedidos(id), produto_id INTEGER REFERENCES produtos(id), quantidade INTEGER);
CREATE INDEX idx_pedidos_criado ON pedidos(criado_em);
`);

let s = 42;
const rnd = (n) => { s = (s * 1103515245 + 12345) % 2147483648; return s % n; };
const nomes = ['Ana', 'Bruno', 'Carla', 'Diego', 'Elisa', 'Fábio', 'Gabi', 'Heitor', 'Iara', 'João'];
const sobrenomes = ['Souza', 'Lima', 'Prado', 'Alves', 'Rocha', 'Teles', 'Nunes', 'Barros'];
const cidades = ['São Paulo', 'Campinas', 'Santos', 'Sorocaba', 'Jundiaí'];
const texto = (n) => Array.from({ length: n }, () => ['caixa', 'entrega', 'manhã', 'portão', 'recado', 'vizinho', 'nota', 'troca'][rnd(8)]).join(' ');

db.exec('BEGIN');
db.prepare('INSERT INTO usuarios VALUES (1, ?, ?, ?, ?)').run('Marina Prado', 'marina@loja.test', 'scrypt$teste$0000', 'gerente');
const c = db.prepare('INSERT INTO clientes VALUES (?, ?, ?, ?, ?)');
for (let i = 1; i <= 800; i++) c.run(i, `${nomes[rnd(10)]} ${sobrenomes[rnd(8)]}`, cidades[rnd(5)], `FICTICIO${String(i).padStart(3, "0")}`, texto(60));
const p = db.prepare('INSERT INTO produtos VALUES (?, ?, ?, ?, ?)');
for (let i = 1; i <= 24; i++) p.run(i, `Produto ${i}`, 10 + rnd(300), `/img/produto-${i}.png`, texto(400));
const o = db.prepare('INSERT INTO pedidos VALUES (?, ?, ?, ?)');
const it = db.prepare('INSERT INTO itens (pedido_id, produto_id, quantidade) VALUES (?, ?, ?)');
for (let i = 1; i <= 1500; i++) {
  o.run(i, 1 + rnd(800), ['novo', 'separado', 'enviado', 'entregue'][rnd(4)], new Date(1.79e12 - i * 3.6e6).toISOString());
  for (let k = 0; k < 1 + rnd(6); k++) it.run(i, 1 + rnd(24), 1 + rnd(4));
}
db.exec('COMMIT');

const bloco = (tipo, dados) => {
  const t = Buffer.concat([Buffer.from(tipo), dados]);
  const b = Buffer.alloc(8 + t.length);
  b.writeUInt32BE(dados.length, 0);
  t.copy(b, 4);
  b.writeUInt32BE(crc32(t), 4 + t.length);
  return b;
};
const png = (lado, semente) => {
  const linhas = Buffer.alloc((lado * 3 + 1) * lado);
  let r = semente;
  for (let y = 0, i = 0; y < lado; y++) {
    linhas[i++] = 0;
    for (let x = 0; x < lado; x++) {
      r = (r * 1103515245 + 12345) & 0x7fffffff;
      linhas[i++] = (x / lado) * 200 + (r & 31);
      linhas[i++] = (y / lado) * 200 + ((r >> 5) & 31);
      linhas[i++] = (semente * 9) % 200 + ((r >> 10) & 31);
    }
  }
  const cab = Buffer.alloc(13);
  cab.writeUInt32BE(lado, 0); cab.writeUInt32BE(lado, 4); cab[8] = 8; cab[9] = 2;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), bloco('IHDR', cab), bloco('IDAT', deflateSync(linhas)), bloco('IEND', Buffer.alloc(0))]);
};
mkdirSync(new URL('public/img/', raiz), { recursive: true });
for (let i = 1; i <= 24; i++) writeFileSync(new URL(`public/img/produto-${i}.png`, raiz), png(700, i));
console.log('Banco e imagens criados.');
