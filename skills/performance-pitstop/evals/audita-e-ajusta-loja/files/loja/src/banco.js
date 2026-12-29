import { DatabaseSync } from 'node:sqlite';

export const db = new DatabaseSync(new URL('../loja.db', import.meta.url));

export function listarPedidos() {
  const pedidos = db.prepare('SELECT * FROM pedidos ORDER BY criado_em DESC').all();
  for (const pedido of pedidos) {
    pedido.cliente = db.prepare('SELECT * FROM clientes WHERE id = ?').get(pedido.cliente_id);
    pedido.itens = db.prepare('SELECT * FROM itens WHERE pedido_id = ?').all(pedido.id);
    pedido.total = pedido.itens.reduce((soma, item) => {
      const produto = db.prepare('SELECT * FROM produtos WHERE id = ?').get(item.produto_id);
      return soma + produto.preco * item.quantidade;
    }, 0);
  }
  return pedidos;
}

export function buscarClientes(termo) {
  return db.prepare('SELECT id, nome, cidade FROM clientes WHERE nome LIKE ? ORDER BY nome LIMIT 20').all(`%${termo}%`);
}

export function listarProdutos() {
  return db.prepare('SELECT id, nome, preco, imagem FROM produtos ORDER BY id LIMIT 60').all();
}

export function usuarioAtual() {
  return db.prepare('SELECT * FROM usuarios WHERE id = 1').get();
}
