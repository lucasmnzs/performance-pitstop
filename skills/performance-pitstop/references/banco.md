# Banco de dados: itens 08, 17, 24 e 25

- [08 · N+1](#08--corrigir-consultas-n1) · [17 · Índices](#17--índices-para-as-consultas-mais-comuns) · [24 · Colunas](#24--buscar-só-as-colunas-que-a-tela-usa) · [25 · Pool](#25--pool-de-conexões)

É onde costuma estar o maior ganho. Ordem que evita retrabalho: 08, 05, 17, 24, 25.

Mudança de estrutura (índice, migração) em produção só com o ok da pessoa. Prepare o arquivo de migração, teste num banco de teste e entregue o comando.

## 08 · Corrigir consultas N+1

**Por que dói.** Uma consulta traz 100 pedidos, e o código faz mais 100 para buscar o cliente de cada um. Com 10 registros ninguém nota.

**Procure.** Consulta dentro de `for`, `map` ou `forEach`; relação preguiçosa acessada em laço ou no template (Django, SQLAlchemy); resolver de GraphQL por campo. **Existe também na tela:** cada cartão da lista que faz a própria chamada é N+1 pela rede, e dói mais.

**Feito quando** o número de consultas **não muda** entre 10 e 100 linhas. É a prova mais honesta, porque independe da velocidade da máquina.

**Não se aplica** sem banco ou API em lista.

**Meça.** Consultas por requisição com 10 e com 100 linhas ([como contar](medir.md#qual-ferramenta-para-qual-pergunta)), e o tempo da rota.

**Aplique**

| Pilha | Correção |
| --- | --- |
| Prisma | `include` ou `select` da relação |
| Drizzle | `db.query.pedidos.findMany({ with: { cliente: true } })` |
| Supabase | `.select('id, total, cliente:clientes(nome)')` |
| SQLAlchemy | `selectinload` para listas, `joinedload` para um só |
| Django | `select_related` para um só, `prefetch_related` para listas |
| SQL puro | colete os ids e use `WHERE id = ANY($1)`, ou `JOIN` com agregação |
| GraphQL | DataLoader por requisição |
| Tela | uma rota que devolve a lista já com o que o cartão mostra |

**Armadilhas.** Trocar por um `include` de tudo cria uma consulta gigante: traga só o que a tela usa (24). `JOIN` com duas listas multiplica linhas e estraga somas. Compare a resposta antes e depois: o `comparar` diz se ficou idêntica.

## 17 · Índices para as consultas mais comuns

**Por que dói.** Sem índice, o banco lê a tabela inteira para achar 20 linhas.

**Procure.** Chave estrangeira sem índice (o Postgres e o SQLite não criam sozinhos; o MySQL cria); `WHERE`, `ORDER BY` e `JOIN` das telas mais usadas; as 5 piores do [item 18](medir.md#18--opentelemetry-e-as-5-requisições-mais-lentas).

**Feito quando** as consultas principais, com volume realista, não fazem leitura completa de tabela grande para devolver poucas linhas.

**Não se aplica** a tabela de poucas centenas de linhas: ali a leitura completa é a escolha certa do banco.

**Meça.** O plano antes e depois:

```sql
EXPLAIN (ANALYZE, BUFFERS) SELECT ...;
```

Olhe `Seq Scan` em tabela grande, `Rows Removed by Filter` alto, `loops` alto e a diferença entre linhas estimadas e reais (grande? rode `ANALYZE tabela`). `EXPLAIN ANALYZE` **executa** a consulta: para `UPDATE` ou `DELETE`, só dentro de `BEGIN` e `ROLLBACK`, em banco de teste. No SQLite, `EXPLAIN QUERY PLAN`: `SCAN` é leitura completa, `SEARCH` usa índice.

**Aplique**

```sql
CREATE INDEX CONCURRENTLY idx_pedidos_loja_criado ON pedidos (loja_id, criado_em DESC);
```

- Ordem das colunas: primeiro as de igualdade, depois a de ordenação ou intervalo.
- Condição fixa (`WHERE status = 'aberto'`): índice parcial.
- `ILIKE '%texto%'`: índice comum não serve. Use `pg_trgm` com GIN, ou busca textual.
- Função na coluna (`lower(email)`) pede índice na expressão.

**Supabase com RLS.** A política roda em toda leitura:
- índice na coluna que a política filtra;
- `(select auth.uid()) = user_id` em vez de `auth.uid() = user_id`, para avaliar uma vez e não por linha;
- `TO authenticated` na política;
- repita o filtro na consulta (`.eq('user_id', id)`).

Nunca desligue a RLS para ganhar velocidade.

**Armadilhas.** `CREATE INDEX` comum trava escritas em tabela grande; `CONCURRENTLY` não trava, mas não roda dentro de transação, e a ferramenta de migração pode exigir ajuste. Se falhar no meio, deixa um índice inválido para apagar. Cada índice custa em toda escrita: crie os que a medição pede. Antes de apagar um sem uso (`idx_scan = 0` em `pg_stat_user_indexes`), confirme que o período observado inclui o fechamento do mês.

## 24 · Buscar só as colunas que a tela usa

**Por que dói.** A lista mostra nome e preço, mas a consulta traz descrição, JSON de configuração e vetor de busca de cada linha.

**Procure.** `SELECT *`, `.select('*')`, `.select()` vazio, `findMany` sem `select`, `.objects.all()` serializado inteiro.

**Feito quando** as listagens pedem colunas nomeadas e a resposta não traz campo que a tela não usa.

**Não se aplica** a tabela estreita, ou a leitura de um registro que mostra tudo.

**Meça.** KB da resposta e tempo da rota.

**Aplique.** Supabase `.select('id, nome, preco')`; Prisma `select: { id: true, nome: true }`; Django `.values(...)` ou `.only(...)`; SQLAlchemy `load_only(...)`; SQL com as colunas escritas.

**Procure vazamento ao mesmo tempo.** `SELECT *` devolvido direto na API costuma expor `senha_hash`, CPF, custo ou anotação interna para o navegador. Se encontrar, **isso é incidente de segurança, não de velocidade**: vai para o topo do relatório.

**Armadilhas.** Verifique quem mais usa a mesma função antes de cortar coluna: exportação, e-mail e outra tela podem depender dela. Em ORM com carregamento preguiçoso, ler um campo que ficou de fora dispara uma consulta por linha e cria um N+1.

## 25 · Pool de conexões

**Por que dói.** Abrir conexão com Postgres custa várias idas e voltas e memória no banco. Em pico, aparece "too many connections" e o app cai.

**Procure.** `new Client()` ou `connect()` dentro da rota; mais de um `PrismaClient`; serverless usando a conexão direta (porta 5432); `client.release()` fora de `finally`.

**Feito quando** existe **um** pool por processo, criado fora da rota, e instâncias × tamanho do pool fica abaixo do limite do banco com folga.

**Não se aplica** ao `supabase-js` e outros clientes por HTTP (a plataforma cuida), nem ao SQLite.

**Meça.** Conexões sob uso: `select state, count(*) from pg_stat_activity group by state;`.

**Aplique**
- Node: `new Pool({ max: 10 })` num módulo só. Prisma no Next em desenvolvimento: guarde a instância em `globalThis`, senão cada recarga abre outra.
- Python: `create_engine(url, pool_size=5, max_overflow=5, pool_pre_ping=True)`; Django: `CONN_MAX_AGE`.
- **Serverless com Supabase:** pooler em modo transação, porta **6543**. Esse modo compartilhado não aceita *prepared statements*: `prepare: false` no Postgres.js e no Drizzle, `pgbouncer=true` no Prisma, `statement_cache_size=0` no asyncpg. Migrações continuam pela conexão direta ou pelo modo sessão, porta 5432.

**Armadilhas.** Pool maior não é mais rápido: comece com 5 a 10. Se falta conexão, procure antes a que não foi devolvida e a transação que espera uma API externa. Em modo transação, `SET`, `LISTEN` e trava de sessão não funcionam entre comandos; se o app usa `SET` para separar clientes, use `SET LOCAL` dentro da transação, senão um cliente vê o dado do outro.
