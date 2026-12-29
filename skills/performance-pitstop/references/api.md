# API: itens 03, 04, 05, 12 e 16

- [03 · Chamadas duplicadas](#03--sem-chamadas-duplicadas-à-api) · [04 · Debounce](#04--debounce-na-busca-e-no-autocomplete) · [05 · Paginação](#05--paginação) · [12 · Tempo limite](#12--tempo-limite-em-apis-externas-com-alternativa) · [16 · Paralelo](#16--requisições-independentes-em-paralelo)

## 03 · Sem chamadas duplicadas à API

**Por que dói.** Cabeçalho, menu e perfil pedem o mesmo usuário ao mesmo tempo. São três consultas ao banco para um dado.

**Procure.** `api_duplicadas` no `navegador.js`, em **build de produção**: em desenvolvimento, o StrictMode do React dobra as chamadas de propósito. No código, `fetch` dentro de `useEffect` em vários componentes da mesma tela.

**Feito quando** abrir cada tela principal pede cada dado uma vez.

**Não se aplica** a telas sem chamadas. A mesma URL em telas diferentes não é problema.

**Meça.** Chamadas de API por tela.

**Aplique**
- React: TanStack Query ou SWR com a mesma chave. O `staleTime` padrão do TanStack Query é zero, então cada componente que monta busca de novo: defina, por exemplo, 30 s para dado que muda pouco.
- Next no servidor: `cache()` do React em volta da função de leitura. Junta na mesma requisição, inclusive consulta de ORM.
- Sem biblioteca: guarde a promessa em andamento.

```js
const emAndamento = new Map();
export function buscarUmaVez(url) {
  if (!emAndamento.has(url)) {
    emAndamento.set(url, fetch(url).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .finally(() => emAndamento.delete(url)));
  }
  return emAndamento.get(url);
}
```

- Ou suba a busca para o componente pai e passe o dado.

**Armadilhas.** Chave instável (objeto com data de agora) impede a junção. Não junte escritas: dois POSTs iguais podem ser intencionais, e a proteção ali é chave de idempotência. Limpe o cache ao trocar de usuário.

## 04 · Debounce na busca e no autocomplete

**Por que dói.** "Maria Silva" vira 11 consultas, e só a última interessa. Pior: a resposta de "Mar" pode chegar depois da de "Maria Silva" e mostrar o resultado errado.

**Procure.** Campo de busca com chamada no `onChange` ou `input`, sem atraso nem cancelamento. `useDeferredValue` adia o desenho, não a chamada.

**Feito quando** digitar uma palavra de 10 letras em ritmo normal gera 1 ou 2 chamadas **e** a resposta antiga é descartada.

**Não se aplica** a filtro feito no navegador sobre lista já carregada, ou a busca que só dispara no Enter.

**Meça.** `celular.mjs URL --espera "..." --digitar "#busca=ana souza"` dá o número de chamadas e a demora do resultado.

**Aplique.** 250 a 400 ms de espera, com cancelamento da anterior:

```js
let espera, controle;
campo.addEventListener('input', () => {
  clearTimeout(espera);
  espera = setTimeout(async () => {
    controle?.abort();
    controle = new AbortController();
    try { mostrar(await buscar(campo.value.trim(), controle.signal)); }
    catch (e) { if (e.name !== 'AbortError') mostrarErro(e); }
  }, 300);
});
```

- TanStack Query: ponha o **valor atrasado** na chave e repasse o `signal`. `placeholderData: keepPreviousData` evita que a lista pisque.
- Exija 2 ou 3 letras se a tabela for grande, e limite o resultado no servidor.

**Armadilhas.** No React, criar o debounce dentro do render gera um novo a cada tecla. Trate o campo vazio. Enter busca na hora. No Streamlit, `st.text_input` só envia no Enter: não há o que fazer.

## 05 · Paginação

**Por que dói.** Funciona com 50 registros e derruba a tela com 50 mil. É a falha que cresce sozinha com o sucesso do app.

**Procure.** Listagem sem `LIMIT`, `take` ou `range`; coluna `Linhas` alta no `medir`; `.all()`; filtro e ordenação feitos no navegador sobre a lista toda.

**Feito quando** o **servidor** impõe o limite, com teto (pedir `?limite=999999` não funciona), e a tela alcança o resto.

**Não se aplica** a conjunto pequeno por natureza: estados, categorias, planos.

**Meça.** KB, linhas e tempo da listagem, com volume realista.

**Aplique**

| Forma | Quando | Consulta |
| --- | --- | --- |
| Página numerada | tabela administrativa, até dezenas de milhares | `ORDER BY criado_em DESC, id DESC LIMIT 50 OFFSET 100` |
| Cursor | rolagem infinita, lista que recebe itens novos, tabela enorme | `WHERE (criado_em, id) < ($1, $2) ORDER BY criado_em DESC, id DESC LIMIT 50` |

- Prisma: `take` e `cursor`. Supabase: `.range(0, 49)`. Django: `Paginator`. TanStack Query: `useInfiniteQuery`.
- Totais e somas da tela passam a vir de uma consulta própria.

**Armadilhas.** O botão ou a rolagem que você criou também precisa ser rápido no celular: meça com `--clicar`, porque ele pode ficar preso atrás de imagens baixando. Paginar encolhe o N+1 (08) sem corrigi-lo. Busca, filtro, ordenação e totais que rodavam no navegador agora enxergam só uma página: **leve-os para o servidor junto**, ou a paginação cria um defeito silencioso. O Supabase corta em 1000 linhas por padrão sem avisar: sem paginação, a tela já pode estar escondendo dados. Ordem sem desempate (`id`) repete e pula linhas. `COUNT(*)` a cada página custa caro em tabela grande. Exportação completa vai para a fila (07).

## 12 · Tempo limite em APIs externas, com alternativa

**Por que dói.** O dia em que o serviço de frete travar, a sua página trava junto. As requisições se acumulam e o app inteiro cai por causa de um terceiro.

**Procure.** Padrões que esperam demais:

| Cliente | Padrão |
| --- | --- |
| `fetch` | sem limite prático |
| `axios` | sem limite (`timeout: 0`) |
| `requests` (Python) | sem limite |
| `httpx` | 5 s |
| SDKs de IA | da ordem de 10 minutos, com novas tentativas |

**Feito quando** toda chamada externa tem limite **e** existe um comportamento definido para quando ele estoura. Limite sem alternativa é `parcial`.

**Não se aplica** sem serviço externo.

**Meça.** Tempo da rota com o serviço externo travado. Suba um servidor local que aceita a conexão e nunca responde, e aponte a URL para ele: `node -e "require('http').createServer(()=>{}).listen(4999)"`. **Faça também pela tela:** `celular.mjs URL --espera "#lista li" --travar api/frete`. É comum o servidor estar bem e a tela não: se ela espera o frete antes de pedir a lista, o frete parado esconde tudo.

**Aplique**
- `fetch(url, { signal: AbortSignal.timeout(5000) })`, `axios.create({ timeout: 5000 })`, `requests.get(url, timeout=(3, 10))`, `new Anthropic({ timeout: 60_000, maxRetries: 1 })`.
- Alternativa, da melhor para a mínima: último valor em cache com aviso de "atualizado às"; seguir sem aquela parte; pôr na fila e avisar depois; erro claro com botão de tentar de novo.
- Nova tentativa só em leitura ou operação idempotente, no máximo 2, com espera crescente e um pouco aleatória.
- O limite fica abaixo do da hospedagem: se a função morre em 10 s, use 8 s.

**Armadilhas.** Pagamento que estourou o tempo **pode ter dado certo**: consulte o estado antes de repetir. Limite somado às tentativas multiplica a espera. Em streaming de IA, limite o tempo até a primeira palavra, não o total.

## 16 · Requisições independentes em paralelo

**Por que dói.** Três chamadas de 200 ms em fila levam 600 ms. Juntas, 200.

**Procure.** `await` seguidos em que o segundo não usa o primeiro; `api_em_fila` no `navegador.js`; componente filho que só busca depois que o pai terminou.

**Feito quando** o tempo da rota se aproxima do da chamada mais lenta, não da soma.

**Não se aplica** se cada chamada depende da anterior.

**Meça.** Tempo da rota ou `dados prontos` na tela.

**Aplique**

```js
const [frete, cambio] = await Promise.all([buscarFrete(), buscarCambio()]);
```

- Uma pode falhar sem derrubar a tela? `Promise.allSettled`, tratando cada resultado.
- Python: `asyncio.gather` ou `TaskGroup`. TanStack Query: `useQueries`. Next: inicie as buscas antes do primeiro `await`, ou separe em componentes com `<Suspense>` próprio.
- Duas consultas ao mesmo banco: às vezes um `JOIN` é melhor que duas em paralelo.
- Na tela, pinte cada bloco quando o dado dele chegar, sem esperar todos. Bloco secundário não pode segurar o principal, nem quando falha.

**Armadilhas.** Em rede lenta, tudo que sai junto divide a banda: soltar a lista e 28 MB de fotos ao mesmo tempo atrasa a lista. Resolva 02 e 15 antes, ou peça o dado principal primeiro, e confirme no `celular.mjs`, não em localhost. Dentro de uma transação a conexão é uma só: não paralelize. Mil chamadas de uma vez derrubam o pool ou o limite do fornecedor: use lotes (`p-limit`, `asyncio.Semaphore`). Confira se a ordem não importa: "criar pedido" e "criar itens" parecem independentes e não são. Checagem de permissão vem **antes** da leitura, nunca em paralelo com a entrega do dado.
