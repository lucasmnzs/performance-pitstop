# Medir: itens 18, 30 e 31, e o protocolo de medição

Leia este arquivo antes de qualquer medição. Sem ele, o "ficou mais rápido" costuma ser cache quente, sorte ou modo de desenvolvimento.

- [Protocolo](#protocolo)
- [Qual ferramenta para qual pergunta](#qual-ferramenta-para-qual-pergunta)
- [Números de referência](#números-de-referência)
- [Erros que inventam ganho](#erros-que-inventam-ganho)
- [18 · OpenTelemetry e as 5 piores](#18--opentelemetry-e-as-5-requisições-mais-lentas)
- [30 · Velocidade real](#30--velocidade-real-core-web-vitals-de-quem-usa)
- [31 · Celular e rede lentos](#31--teste-em-celular-e-rede-lentos)

## Protocolo

1. **Escolha de 3 a 5 percursos** que a pessoa reconhece: abrir a página inicial, entrar e ver a tela principal, buscar, abrir a lista grande, salvar. Medir tudo é o mesmo que não medir nada.
2. **Rode a versão de produção.** `next build` e `next start`, `vite build` e `vite preview`, `DEBUG=False` no Django, `uvicorn` sem `--reload`. O modo de desenvolvimento é várias vezes mais lento, não comprime e o React em StrictMode dispara os efeitos duas vezes, o que cria "chamadas duplicadas" que não existem em produção.
3. **Use volume de dados realista.** Com 10 linhas no banco, N+1, falta de índice e falta de paginação são invisíveis. Pergunte quantos registros existem hoje e quantos se espera em um ano. Se o banco local estiver vazio, gere dados de teste num banco separado, nunca no da pessoa.
4. **Repita.** 15 vezes por HTTP, de 3 a 5 vezes no navegador. Compare medianas. O pior caso também interessa: é ele que gera reclamação.
5. **Anote as condições** em `--condicoes`: build, máquina, volume de dados, cache frio ou quente. O antes e o depois precisam ter as mesmas.
6. **Mude uma coisa só** entre o antes e o depois.
7. **Confira que a resposta continua certa.** Erro 500 é rápido. O `medir` compara o conteúdo da resposta; olhe esse aviso.

Se o app não roda na sua mão (faltam credenciais, banco ou serviço), diga isso, faça a parte estática e marque a confiança como `codigo` ou `suposicao`. Não estime um número e não o apresente como medição.

## Qual ferramenta para qual pergunta

| Pergunta | Ferramenta |
| --- | --- |
| Quanto tempo e quantos KB tem esta rota? Está comprimida? Tem cache? | `pitstop.py medir URL --rotulo X --condicoes "..."` |
| Em quanto tempo a pessoa vê o que veio ver, no celular e em rede ruim? | `scripts/celular.mjs URL --espera SELETOR` |
| O que a tela faz ao abrir: chamadas repetidas, em fila, imagens, nós no DOM | `celular.mjs --peso`, ou `scripts/navegador.js` se a tela tem login |
| Quantas consultas ao banco por requisição? | log de consultas do ORM (abaixo) |
| Por que esta consulta demora? | `EXPLAIN (ANALYZE, BUFFERS)` em [banco.md](banco.md#17--índices-para-as-consultas-mais-comuns) |
| Quem de verdade sofre, e onde? | Core Web Vitals de uso real (item 30) |

**celular.mjs.** Precisa de Node 22 ou mais novo e do Chrome ou Edge que já estiver na máquina. Abre um navegador à parte, sem login, limita CPU e rede e grava um JSON por rodada. No fim, imprime o comando de `importar`.

| Quero | Opções |
| --- | --- |
| Tempo até a lista aparecer, rápido de repetir | `--espera "#lista li"` |
| KB, chamadas repetidas ou em fila, imagens e nós | `--peso` (mesma tela, sem a lentidão: o peso não depende dela) |
| Chamadas ao digitar e demora do resultado (04) | `--espera "..." --digitar "#busca=ana souza"` |
| Demora de um botão, inclusive o que você acabou de criar | `--espera "..." --clicar "#mais"` |
| O que acontece se o serviço externo parar (12) | `--espera "..." --travar api/frete` |
| Rede pior ainda, ou computador | `--perfil 3g`, `--perfil computador` |

Escolha em `--espera` algo que só existe com o dado real, não o "Carregando" nem o esqueleto. Use o mesmo seletor no antes e no depois. O peso se mede uma vez, com `--peso`; o tempo se repete sem ele. `--tudo` junta os dois, mas página de 28 MB em rede lenta leva minutos: só vale se a disputa pela rede for a dúvida, com `--segundos` maior e em segundo plano. Se a rodada estourar `--segundos`, o aviso diz que o tempo real é maior: não anote o teto como se fosse a medida.

**navegador.js, para tela com login.** Na aba já autenticada, recarregue, espere terminar, rode o conteúdo do arquivo no console (ou pela ferramenta de JavaScript do navegador que você controla) e salve o texto devolvido em `rodada-1.json`. Repita de 3 a 5 vezes e junte: `pitstop.py importar rodada-1.json rodada-2.json rodada-3.json --rotulo base-tela --condicoes "..."`. A aba precisa estar visível: em segundo plano o navegador não registra FCP nem LCP.

Leia **`conteúdo principal`** ou **`dados prontos`** junto com o LCP. Em tela que busca dados depois de abrir, o LCP pode marcar o título e parecer ótimo enquanto a pessoa ainda espera a lista. `dados prontos` inclui a última chamada, mesmo que seja de algo lá embaixo.

Antivírus e extensões injetam chamadas na página. Os dois scripts descartam os conhecidos e contam quantos ignoraram; confira `api_por_host` se um número parecer alto demais.

**Quantas chamadas uma interação gera**, no console de uma tela com login:

```js
performance.clearResourceTimings();
// agora digite, filtre ou clique na tela; depois:
performance.getEntriesByType('resource').filter((r) => /fetch|xmlhttprequest/.test(r.initiatorType)).map((r) => r.name)
```

**Contar consultas ao banco.** Ligue o log só na sua máquina e conte as linhas de uma requisição:

| Pilha | Como |
| --- | --- |
| Prisma | `new PrismaClient({ log: ['query'] })` |
| Drizzle | `drizzle(client, { logger: true })` |
| SQLAlchemy | `create_engine(url, echo=True)` |
| Django | `len(connection.queries)` com `DEBUG=True`, ou `assertNumQueries` num teste |
| Driver puro | embrulhe o `query` com um contador |
| Supabase | cada chamada `.from()` é uma requisição: conte na aba de rede |

Guarde o número: `pitstop.py anotar --rotulo antes-08 --metrica "GET /pedidos · consultas" --unidade consultas --valores "301" --como "log do Prisma"`. Várias amostras vão separadas por espaço: `--valores "412 398 405"`. Dá para anotar no mesmo rótulo de um `medir`.

## Números de referência

Use como régua, não como meta absoluta. Os três primeiros são os Core Web Vitals, avaliados no percentil 75 das visitas reais, com celular e computador separados.

| Métrica | Bom | Ruim | O que a pessoa sente |
| --- | --- | --- | --- |
| LCP | até 2,5 s | acima de 4 s | "demora para aparecer" |
| INP | até 200 ms | acima de 500 ms | "cliquei e travou" |
| CLS | até 0,1 | acima de 0,25 | "o botão pulou e cliquei errado" |
| TTFB | até 0,8 s | acima de 1,8 s | tela branca |
| Retorno a um clique | até 100 ms | acima de 1 s sem sinal | "será que foi?" |

INP só existe com gente interagindo: Lighthouse e outras ferramentas de laboratório não medem. Lá, o TBT (tempo bloqueado) é o substituto aproximado.

## Erros que inventam ganho

- **Primeira contra décima execução.** A primeira paga conexão e cache frio. Compare aquecida com aquecida. Se a queixa for justamente a primeira abertura, meça só a primeira, várias vezes, reiniciando o servidor.
- **Ganho menor que a variação.** O `comparar` responde "dentro do ruído". Aceite: é um resultado válido, e a mudança que só complica o código deve sair.
- **Nota do Lighthouse.** Varia vários pontos entre rodadas iguais. Compare LCP, TBT e KB, e deixe a nota de lado.
- **Medir no computador do desenvolvedor.** Localhost esconde distância, rede e CPU fraca. Itens 06, 19 e 31 só aparecem fora dele.
- **Média.** Uma requisição de 10 s some na média de cem. Use a mediana e o pior caso.
- **Ganho que muda o produto.** A lista ficou rápida porque agora traz 20 linhas em vez de 1500. Ótimo, desde que a tela tenha como chegar às outras.

## 18 · OpenTelemetry e as 5 requisições mais lentas

**Por que dói.** Sem rastreamento, cada queixa de lentidão começa do zero. O objetivo do item é uma lista: as 5 requisições que mais custam, com o tempo de cada etapa.

**Procure.** `@opentelemetry/*`, `@vercel/otel`, `instrumentation.ts`, Sentry com `tracesSampleRate`, Datadog, New Relic; `pg_stat_statements` ligado; log com duração por rota.

**Feito quando** alguém consegue abrir a lista das 5 piores de ontem e ver em que etapa o tempo foi gasto. Biblioteca instalada e nunca consultada é `parcial`.

**Não se aplica** a site estático. App pequeno com um servidor só: a versão barata abaixo resolve e o OpenTelemetry completo pode esperar.

**Versão barata, para hoje:**

1. Um middleware que registra método, rota (o modelo `/pedidos/:id`, não a URL), status e duração, e destaca acima de 500 ms.
2. No Postgres, as consultas que mais custam no total:

```sql
select calls, round(mean_exec_time::numeric, 1) as media_ms,
       round(total_exec_time::numeric) as total_ms, left(query, 120) as consulta
from pg_stat_statements order by total_exec_time desc limit 5;
```

Ordene por **tempo total** (vezes × média). A consulta de 20 ms que roda 50 mil vezes por dia pesa mais que o relatório de 4 s que roda duas. No Supabase, isso está em Query Performance, no painel.

**Versão completa:**

- Node: `@opentelemetry/sdk-node` com `@opentelemetry/auto-instrumentations-node`, carregado **antes** do app.
- Next: `instrumentation.ts` com `registerOTel({ serviceName })` do `@vercel/otel`.
- Python: `opentelemetry-distro`, `opentelemetry-bootstrap -a install` e `opentelemetry-instrument python app.py`.
- Para olhar na própria máquina, o Jaeger em Docker basta.

**Armadilhas.** Não ponha dado pessoal, corpo de requisição nem SQL com valores nos atributos. Em produção, use amostragem. Confira se o próprio rastreamento não deixou a rota mais lenta.

## 30 · Velocidade real: Core Web Vitals de quem usa

**Por que dói.** O seu computador e a sua rede não são os do usuário. O laboratório diz o que pode estar ruim; o uso real diz o que está.

**Procure.** `web-vitals`, `@vercel/speed-insights`, `useReportWebVitals`, RUM do Sentry ou do Cloudflare. `onFID` indica biblioteca velha: FID deu lugar ao INP e não está mais na `web-vitals` atual.

**Feito quando** existe o p75 de LCP, INP e CLS **por página** e separado por tipo de aparelho.

**Não se aplica** a API sem tela.

**Aplique.** Se a hospedagem já oferece, ligue o dela. Senão:

```js
import { onCLS, onINP, onLCP } from 'web-vitals'; // 'web-vitals/attribution' mostra também o elemento culpado

const enviar = ({ name, value, rating, id }) =>
  navigator.sendBeacon('/api/vitals', JSON.stringify({
    name, value, rating, id,
    rota: rotaModelo(),                 // '/pedidos/:id', nunca a URL com dado
    aparelho: matchMedia('(pointer: coarse)').matches ? 'celular' : 'computador',
  }));

onCLS(enviar); onINP(enviar); onLCP(enviar);
```

No servidor: valide nome e valor, limite o tamanho e a frequência, guarde sem IP nem usuário. Consulte o p75 com `percentile_cont(0.75) within group (order by value)`.

**Armadilhas.** Em SPA, o LCP só vale para a primeira página aberta, não para a navegação interna. Com poucas visitas o p75 oscila: espere algumas centenas por página. Métrica de velocidade sem identificador é bem menos sensível que analytics, mas ainda assim deve constar na política de privacidade; envio a terceiro pode exigir consentimento.

## 31 · Teste em celular e rede lentos

**Por que dói.** Um celular de entrada processa JavaScript várias vezes mais devagar que um notebook. O que abre em 1 s na sua mesa pode levar 8 s no ônibus.

**Feito quando** o teste no perfil lento é hábito do projeto: há registro anterior, ou `lighthouse-ci` ou `size-limit` no CI. Medir uma vez nesta auditoria deixa o item `parcial`: falta repetir a cada mudança grande.

**Não se aplica** a API sem tela. Sistema interno usado só em computador: teste CPU lenta e troque a rede pela de quem usa.

**Aplique com `celular.mjs`**, que já vem com CPU 4 vezes mais lenta e a rede "Slow 4G", sem baixar nada. É o caminho padrão.

**Com Lighthouse**, quando a pessoa quer a nota ou a lista de oportunidades (precisa de Chrome e Node 22.19 ou mais novo; `npx` baixa o pacote, então peça o ok):

```bash
for i in 1 2 3; do
  npx lighthouse http://localhost:3000 --only-categories=performance \
    --output=json --output-path=./lh-$i.json --chrome-flags="--headless" --quiet
done
python <skill>/scripts/pitstop.py importar lh-*.json --rotulo base-celular --condicoes "build de produção, Lighthouse celular"
```

O padrão do Lighthouse já é celular: CPU 4 vezes mais lenta e rede "Slow 4G" (150 ms de ida e volta, cerca de 1,6 Mbps). Ele **simula** a lentidão por cálculo, e o `celular.mjs` a aplica de verdade: não compare o número de um com o do outro. Para computador, `--preset=desktop`. Página com login precisa de sessão: use `navegador.js` na aba já autenticada, em vez de passar cookie na linha de comando.

**À mão, no DevTools.** Aba Network: "3G" ou "Slow 4G". Aba Performance: CPU em 4x, ou calibre uma vez e use "Low-tier mobile". Grave ao clicar, digitar e rolar, não só ao abrir.

**Armadilhas.** PageSpeed Insights precisa de endereço público e envia a URL ao Google: só com o ok da pessoa. Extensões do navegador sujam a medida; use janela anônima ou headless.
