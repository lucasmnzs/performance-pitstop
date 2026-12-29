# Servidor: itens 07, 10, 19 e 28

- [07 · Fila](#07--fila-em-segundo-plano-para-tarefas-lentas) · [10 · Cache no Redis](#10--cache-dos-dados-mais-acessados-redis-com-expiração) · [19 · Região](#19--servidor-na-mesma-região-do-banco) · [28 · Várias instâncias](#28--várias-instâncias-com-balanceamento-e-health-check)

Três destes quatro acrescentam peças para alguém cuidar e pagar (fila, Redis, balanceador). Antes de propor, confirme que os itens de banco e de API não resolvem. O 19 é a exceção: costuma ser uma configuração.

## 07 · Fila em segundo plano para tarefas lentas

**Por que dói.** A pessoa clica em "gerar relatório" e fica olhando a tela enquanto o servidor monta o PDF e envia o e-mail. Se a conexão cai, o trabalho se perde.

**Procure.** Envio de e-mail, PDF, imagem, planilha, webhook ou chamada longa de IA dentro da rota, antes da resposta.

**Feito quando** a rota responde em menos de uns 500 ms, a tarefa sobrevive a um reinício do servidor, tenta de novo se falhar e a tela mostra o andamento.

**Não se aplica** se nada passa de 1 segundo, ou se a pessoa precisa do resultado na hora e ele é rápido.

**Meça.** Tempo de resposta da rota que dispara a tarefa.

**Aplique, conforme a pilha**

| Situação | Opção |
| --- | --- |
| Tarefa curta e que pode se perder (métrica, aviso) | `after()` no Next, `waitUntil` na Vercel, `BackgroundTasks` no FastAPI |
| Já tem Postgres | `pg-boss`, Supabase Queues (pgmq), Procrastinate |
| Já tem Redis | BullMQ, Celery, RQ |
| Serverless | Inngest, Trigger.dev, QStash |

A rota grava a tarefa, responde `202` com um identificador e a tela acompanha.

**Armadilhas.** Em serverless, disparar sem esperar (`enviarEmail()` sem `await`) **não funciona**: a função congela depois da resposta. Toda tarefa vai rodar duas vezes algum dia: torne-a idempotente, ou o cliente recebe dois e-mails. Defina o que acontece quando ela falha de vez, e quem fica sabendo.

## 10 · Cache dos dados mais acessados (Redis), com expiração

**Por que dói.** A mesma consulta pesada roda mil vezes por hora para devolver o mesmo resultado.

**Procure.** Leitura frequente, cara e que muda pouco: painel, catálogo, configuração, resultado de API externa.

**Feito quando** há expiração definida, a chave separa quem pode ver o quê, a escrita invalida, e existe um número de taxa de acerto.

**Não se aplica** se as consultas já são rápidas. **Corrija 08 e 17 antes**: cache em cima de N+1 esconde o defeito até a primeira expiração na hora de pico.

**Meça.** Tempo com acerto, tempo sem acerto e taxa de acerto. Abaixo de uns 50%, reveja a escolha do dado.

**Aplique, do mais simples ao mais caro**
1. Cache do próprio framework: `'use cache'` ou `unstable_cache` no Next, `st.cache_data(ttl=600)` no Streamlit, `cache_page` no Django.
2. Memória do processo (`lru-cache`, `cachetools`) se houver uma instância só.
3. Redis ou Valkey quando há várias instâncias ou o cache precisa sobreviver a deploy. Na **mesma região** do servidor.

```js
const chave = `loja:${lojaId}:resumo:v1`;           // quem é o dono do dado faz parte da chave
const guardado = await redis.get(chave);
if (guardado) return JSON.parse(guardado);
const dado = await calcularResumo(lojaId);
await redis.set(chave, JSON.stringify(dado), { EX: 300 + Math.floor(Math.random() * 60) });
return dado;
```

**Armadilhas.** Chave sem o usuário ou a empresa **vaza dado entre clientes**: é a falha mais séria deste item. Se o Redis cair, o app deve ir ao banco, não quebrar. Expiração igual para tudo derruba o banco no mesmo segundo: some um pouco de acaso. Saldo, estoque e permissão não devem vir de cache velho. No Streamlit, `st.cache_data` é compartilhado por todos os usuários: passe o usuário como argumento.

## 19 · Servidor na mesma região do banco

**Por que dói.** A distância é cobrada **por consulta**. Servidor na Virgínia e banco em São Paulo somam mais de 100 ms a cada ida e volta. Uma tela com 8 consultas em fila perde perto de 1 segundo sem que nenhuma consulta seja lenta.

**Procure.** `vercel.json` (`regions`), `fly.toml` (`primary_region`), `preferredRegion`, `runtime = 'edge'`. A região do banco está no painel ou no endereço (`sa-east-1`). Projeto novo na Vercel roda em `iad1`, Washington, se ninguém mudou: com Supabase em São Paulo, é o caso clássico. Não abra `.env` para descobrir; pergunte a região.

**Feito quando** um `SELECT 1` a partir do servidor em produção leva menos de uns 5 ms.

**Não se aplica** se app e banco estão na mesma máquina.

**Meça.** Uma rota temporária e protegida que roda `SELECT 1` 20 vezes e devolve a mediana. Remova depois. Acima de 20 ms, quase certo que estão longe.

**Aplique.** Mova o **servidor** até o banco, que é o lado fácil. Na Vercel: `{ "regions": ["gru1"] }` no `vercel.json` (São Paulo, a mesma `sa-east-1` da AWS), ou Functions nas configurações do projeto; vale a partir do próximo deploy.

**Armadilhas.** Mover o banco é migração, com parada e risco: esforço 5 e decisão da pessoa. Função na borda fica perto do usuário e longe do banco: para rota que consulta banco, costuma piorar. Confira também Redis e fila. Ao mudar de região, confirme preço e onde os dados pessoais passam a ser tratados.

## 28 · Várias instâncias com balanceamento e health check

**Por que dói.** Uma máquina só tem um teto, e quando ela cai o app cai.

**Procure.** `replicas`, `min_machines_running`, rota de saúde, `HEALTHCHECK`. E o que impede escalar: sessão em memória, arquivo salvo no disco local, `cron` dentro do servidor web, WebSocket sem canal compartilhado.

**Feito quando** derrubar uma instância sob carga não gera erro para quem está usando.

**Não se aplica** ao serverless (já é assim) nem a app interno com poucos usuários. **É o último item da lista**: se uma instância não passa de 60% de CPU no pico, o problema é outro.

**Meça.** p95 sob carga, com k6 ou autocannon, **só em ambiente local ou de teste da pessoa**.

**Aplique, nesta ordem**
1. Aproveite a máquina atual: `uvicorn --workers`, `pm2 -i max`.
2. Tire o estado de dentro do processo: sessão no banco ou no Redis, arquivos em armazenamento externo, agenda num processo só.
3. Duas rotas de saúde: "estou vivo" (não toca no banco) e "posso receber tráfego" (confere o banco, com tempo limite).
4. Encerramento limpo: no `SIGTERM`, pare de aceitar, termine o que está em andamento e saia.
5. Suba a segunda instância.

**Armadilhas.** Cada instância abre o próprio pool: 4 instâncias × 25 conexões estouram o limite de 100 do Postgres (25). Health check que consulta o banco sem limite derruba todas as instâncias juntas quando o banco fica lento.
