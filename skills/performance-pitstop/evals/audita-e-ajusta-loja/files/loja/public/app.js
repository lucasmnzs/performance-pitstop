const $ = (id) => document.getElementById(id);
const reais = (v) => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const buscar = (url) => fetch(url).then((r) => r.json());

async function cabecalho() {
  const usuario = await buscar('/api/usuario');
  $('saudacao').textContent = `Olá, ${usuario.nome}`;
}

async function menu() {
  const usuario = await fetch('/api/usuario').then((r) => r.json());
  $('menu').textContent = usuario.papel === 'gerente' ? 'Pedidos · Clientes · Relatórios' : 'Pedidos';
}

async function resumo() {
  const { frete, cambio } = await buscar('/api/resumo');
  $('resumo').textContent = `Frete base ${reais(frete.base)} em ${frete.prazo} dias · Dólar ${reais(cambio.usd)}`;
}

async function pedidos() {
  const lista = await buscar('/api/pedidos');
  $('pedidos').innerHTML = lista.map((p) => `
    <tr><td>#${p.id}</td><td>${p.cliente.nome}</td><td>${p.status}</td><td>${p.itens.length} itens</td><td>${reais(p.total)}</td></tr>`).join('');
}

async function produtos() {
  const lista = await buscar('/api/produtos');
  $('produtos').innerHTML = lista.map((p) => `
    <figure><img src="${p.imagem}" alt="${p.nome}"><figcaption>${p.nome}<br>${reais(p.preco)}</figcaption></figure>`).join('');
}

$('busca').addEventListener('input', async (e) => {
  const lista = await buscar(`/api/clientes?q=${encodeURIComponent(e.target.value)}`);
  $('clientes').innerHTML = lista.map((c) => `<li>${c.nome} (${c.cidade})</li>`).join('');
});

await cabecalho();
await menu();
await resumo();
await pedidos();
await produtos();
