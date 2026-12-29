> Relatório gerado pela skill no teste com a loja de exemplo que vem neste repositório. A loja, as pessoas e os dados são fictícios.

# Performance: Painel de pedidos da loja

Atualizado em 2026-12-29. Método: um ajuste por vez, medindo antes e depois.

**Contexto.** Painel interno, Node puro + SQLite, sem build. Umas 40 pessoas por dia, boa parte no celular do balcao. 1500 pedidos, 800 clientes, 24 produtos.

## Resumo

Depois do ajuste 24+08, a lista de pedidos aparece no celular simulado em 6,0 s (eram 11,3 s) e o servidor responde em 4 ms (eram 632 ms). Ainda não está redondo: antes de pedir a lista, a tela faz três chamadas em fila (1,8 s), e toda abertura baixa 28 MB de fotos que ficam no fim da página.

## Antes da velocidade: riscos encontrados

- ABERTO: a rota /api/usuario devolve ao navegador o senha_hash e o e-mail do usuário (src/banco.js:26, SELECT *).
- ABERTO: nenhuma rota da API confere login (src/server.js:26-30) e o servidor escuta em todas as interfaces (src/server.js:41): quem alcança o endereço lê pedidos, nomes de clientes e o item acima.
- RESOLVIDO no ajuste 24: /api/pedidos devolvia CPF e observações de cada cliente. Se o painel já estava no ar, esses dados ficaram acessíveis até a publicação desta correção.

| não verificado | falta | parcial | feito | não se aplica |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 13 | 2 | 4 | 11 |

## O que falta, na ordem sugerida

Ordem: impacto dividido pelo esforço, com desconto quando o problema não foi medido.

| # | Ajuste | Impacto | Esforço | Base | Onde |
| ---: | --- | ---: | ---: | --- | --- |
| 1 | 15 Lazy load de imagens abaixo da dobra | 5/5 | 1/5 | medido | `public/app.js:29`, `medicao: depois-24-celular-peso`, `medicao: depois-24-busca` |
| 2 | 03 Sem chamadas duplicadas à API | 3/5 | 1/5 | medido | `public/app.js:6`, `public/app.js:11`, `medicao: base-celular-peso` |
| 3 | 04 Debounce na busca e no autocomplete | 3/5 | 1/5 | medido | `public/app.js:32`, `medicao: base-busca` |
| 4 | 12 Tempo limite em APIs externas, com alternativa | 5/5 | 2/5 | medido | `src/server.js:17`, `public/app.js:39`, `medicao: base-frete-parado` |
| 5 | 16 Requisições independentes em paralelo | 4/5 | 2/5 | medido | `public/app.js:37`, `src/server.js:18`, `medicao: depois-24-celular-peso` |
| 6 | 29 Fontes no próprio site, só os pesos usados | 4/5 | 2/5 | medido | `public/index.html:7`, `medicao: base-fonte-parada` |
| 7 | 27 Cache do navegador com nome versionado | 4/5 | 2/5 | visto no código | `src/server.js:35`, `comando: curl -I /img/produto-1.png => sem cache-control e sem etag` |
| 8 | 18 OpenTelemetry e as 5 requisições mais lentas | 2/5 | 1/5 | visto no código | `src/server.js:22` |
| 9 | 24 Buscar só as colunas que a tela usa | 2/5 | 1/5 | visto no código | `src/banco.js:6`, `src/banco.js:26` |
| 10 | 09 Compressão Brotli ou GZIP | 3/5 | 2/5 | medido | `src/server.js:11`, `medicao: depois-24` |
| 11 | 02 Imagens em WebP ou AVIF, em tamanhos diferentes | 4/5 | 3/5 | medido | `public/img`, `medicao: base-celular-peso` |
| 12 | 05 Paginação | 3/5 | 3/5 | medido | `src/banco.js:6`, `medicao: depois-24` |
| 13 | 01 Esqueleto no carregamento | 2/5 | 2/5 | medido | `public/index.html:14`, `public/index.html:20`, `medicao: base-celular` |
| 14 | 30 Velocidade real: Core Web Vitals de quem usa | 2/5 | 2/5 | visto no código | `public/app.js:1` |
| 15 | 23 Listas virtuais | 2/5 | 4/5 | medido | `public/app.js:22`, `medicao: depois-24-celular-peso` |

### 15 Lazy load de imagens abaixo da dobra

- **Problema:** As 24 fotos ficam abaixo de 1.500 linhas de pedido, mas baixam sempre: 28 MB por abertura. Enquanto baixam, a busca de cliente fica na fila (uns 38 s, uma rodada antes e uma depois do ajuste).
- **Correção:** loading=lazy com width e height nas fotos.
- **Como medir:** KB e número de imagens na primeira carga
- **Cuidado:** Adia o peso, não reduz: quem rolar até as fotos ainda sofre, até o item 02.

### 03 Sem chamadas duplicadas à API

- **Problema:** O mesmo /api/usuario é pedido duas vezes na abertura, em fila: cerca de 0,6 s a mais antes da lista.
- **Correção:** Buscar o usuário uma vez e passar para o cabeçalho e o menu.
- **Como medir:** número de chamadas por tela

### 04 Debounce na busca e no autocomplete

- **Problema:** Digitar 'ana souza' dispara 9 chamadas, e uma resposta antiga pode chegar por último e mostrar o cliente errado.
- **Correção:** Esperar 300 ms sem digitar e cancelar a chamada anterior.
- **Como medir:** chamadas ao digitar uma palavra de 10 letras

### 12 Tempo limite em APIs externas, com alternativa

- **Problema:** Se a transportadora ou o câmbio travar, a lista de pedidos não aparece (esperei 40 s): a tela só pede os pedidos depois do resumo. Erro nessa rota também impede a lista.
- **Correção:** Tempo limite de uns 3 s nas duas chamadas, seguir sem o resumo quando falhar e nunca deixar o resumo segurar a lista.
- **Como medir:** tempo de resposta com a API externa travada

### 16 Requisições independentes em paralelo

- **Problema:** É a maior fatia que sobrou: três chamadas em fila seguram o pedido da lista por 1,8 s dos 6,0 s. No servidor, câmbio espera o frete (339 ms em vez de uns 180).
- **Correção:** Pedir os pedidos primeiro e o resto junto, cada bloco pintando sozinho; Promise.all no resumo.
- **Como medir:** tempo da rota: perto da mais lenta, não da soma
- **Cuidado:** Fazer depois do 15: em rede lenta, as fotos disputariam a banda com a lista.

### 29 Fontes no próprio site, só os pesos usados

- **Problema:** A página pede 9 pesos da Inter ao Google e usa 2 (400 e 700). O pedido bloqueia o desenho: com o Google sem responder, nem o título apareceu em 20 s.
- **Correção:** Hospedar os 2 pesos em woff2 com font-display: swap, ou usar a fonte do sistema.
- **Como medir:** número e KB de fontes; CLS

### 27 Cache do navegador com nome versionado

- **Problema:** Os arquivos saem sem nenhuma instrução de cache, então o navegador não tem como reaproveitar as fotos com segurança na próxima visita.
- **Correção:** ETag com prazo curto para imagem, CSS e JS; no-cache no HTML; private, no-store na API.
- **Como medir:** KB transferidos na segunda visita

### 18 OpenTelemetry e as 5 requisições mais lentas

- **Problema:** Nenhum registro de duração por rota: a próxima queixa de lentidão começa do zero.
- **Correção:** Registrar método, rota, status e duração, destacando acima de 500 ms. OpenTelemetry completo pode esperar.
- **Como medir:** existe a lista das 5 piores, por tempo total

### 24 Buscar só as colunas que a tela usa

- **Problema:** A lista de pedidos já traz só o que a tela usa. /api/usuario ainda faz SELECT * e devolve e-mail e senha_hash. Pesa pouco em velocidade: é correção de segurança.
- **Correção:** SELECT nome, papel em usuarioAtual().
- **Como medir:** KB da resposta; tempo da consulta

### 09 Compressão Brotli ou GZIP

- **Problema:** Nenhuma resposta é comprimida. O maior texto agora é a lista de pedidos, com 120 KB.
- **Correção:** Comprimir JSON, HTML, CSS e JS com node:zlib conforme o Accept-Encoding, ou no proxy se houver.
- **Como medir:** KB transferidos de HTML, JS, CSS e JSON

### 02 Imagens em WebP ou AVIF, em tamanhos diferentes

- **Problema:** 24 fotos PNG de 700x700 com 1,2 MB cada, exibidas em 104x104: 28 MB no total.
- **Correção:** Gerar versões WebP ou AVIF em cerca de 200 e 400 px e usar srcset, mantendo os originais.
- **Como medir:** KB de imagem na primeira carga; LCP
- **Cuidado:** Precisa de um conversor de imagem (instalar pacote pede ok); o seed também gera PNG.

### 05 Paginação

- **Problema:** A lista ainda traz os 1.500 pedidos de uma vez, sem limite: 120 KB hoje, e cresce a cada venda.
- **Correção:** 50 por página, com teto no servidor e botão de carregar mais.
- **Como medir:** KB e linhas por resposta; tempo da listagem
- **Cuidado:** Muda o uso: Ctrl+F deixa de achar pedido antigo, então pede uma busca de pedidos junto.

### 01 Esqueleto no carregamento

- **Problema:** Pedidos e Resumo mostram só 'Carregando...', e Produtos não mostra nada enquanto espera. O pulo da página é pequeno (CLS 0,06).
- **Correção:** Linhas de esqueleto com a altura das linhas da tabela e estado de erro, depois de resolver a espera de verdade.
- **Como medir:** tempo até o primeiro retorno visual; CLS na troca

### 30 Velocidade real: Core Web Vitals de quem usa

- **Problema:** Ninguém sabe a velocidade no celular real do balcão: só existe a simulação.
- **Correção:** Enviar LCP, INP e CLS por tipo de aparelho para uma rota própria, sem identificar a pessoa.
- **Como medir:** existe p75 de LCP, INP e CLS por página

### 23 Listas virtuais

- **Problema:** 1.500 linhas e 9.123 nós na tela: cerca de 0,6 s de processador ocupado no celular simulado.
- **Correção:** Resolver com paginação (05); com 50 linhas a lista virtual fica desnecessária.
- **Como medir:** nós no DOM; tarefas longas ao rolar

## Ajustes aplicados

### 24 Buscar só as colunas que a tela usa · 2026-12-29 · mantido

A lista de pedidos pede só número, status, nome do cliente, quantidade de itens e total. CPF, observações e itens deixam de ir para o navegador. A mesma consulta resolve o 08.

| Métrica | Antes | Depois | Diferença | Leitura |
| --- | ---: | ---: | ---: | --- |
| GET /api/pedidos · tempo | 632 ms | 3,7 ms | -99% | melhorou |
| GET /api/pedidos · até o 1º byte | 631 ms | 3,6 ms | -99% | melhorou |
| GET /api/pedidos · tamanho | 1.028 KB | 120 KB | -88% | melhorou |
| GET /api/pedidos · consultas | 6.584 consultas | 1 consultas | -100% | melhorou |
| celular · até a lista aparecer | 11.274 ms | 6.025 ms | -47% | melhorou |

- GET /: resposta idêntica byte a byte (o comportamento foi preservado).
- GET /api/pedidos: o conteúdo da resposta mudou (1500 → 1500 linhas). Confirme que era a intenção e que a tela continua certa.
- GET /api/usuario: resposta idêntica byte a byte (o comportamento foi preservado).
- GET /api/resumo: resposta idêntica byte a byte (o comportamento foi preservado).
- GET /api/produtos: resposta idêntica byte a byte (o comportamento foi preservado).
- GET /api/clientes?q=ana: resposta idêntica byte a byte (o comportamento foi preservado).

### 08 Corrigir consultas N+1 · 2026-12-29 · mantido

Cliente, contagem de itens e total vêm em uma consulta, em vez de 6.584. É a mesma mudança do 24, registrada nos dois itens.

| Métrica | Antes | Depois | Diferença | Leitura |
| --- | ---: | ---: | ---: | --- |
| GET /api/pedidos · tempo | 632 ms | 3,7 ms | -99% | melhorou |
| GET /api/pedidos · consultas | 6.584 consultas | 1 consultas | -100% | melhorou |

- GET /: resposta idêntica byte a byte (o comportamento foi preservado).
- GET /api/pedidos: o conteúdo da resposta mudou (1500 → 1500 linhas). Confirme que era a intenção e que a tela continua certa.
- GET /api/usuario: resposta idêntica byte a byte (o comportamento foi preservado).
- GET /api/resumo: resposta idêntica byte a byte (o comportamento foi preservado).
- GET /api/produtos: resposta idêntica byte a byte (o comportamento foi preservado).
- GET /api/clientes?q=ana: resposta idêntica byte a byte (o comportamento foi preservado).

## Já está feito

- **08 Corrigir consultas N+1.** `src/banco.js:6`
- **11 Remover dependências sem uso ou pesadas.** O projeto não tem nenhuma dependência; a tela carrega 1,8 KB de JavaScript próprio. `package.json:1`, `public/index.html:9`
- **17 Índices para as consultas mais comuns.** A ordenação dos pedidos tem índice e a consulta nova lê os itens uma vez só. Um índice em itens(pedido_id) passa a valer quando houver paginação (05). `src/seed.js:15`, `comando: consulta nova numa copia do banco => 3,3 ms sem indice em itens(pedido_id), 2,5 ms com ele`
- **31 Teste em celular e rede lentos.** Medido nesta auditoria com processador 4 vezes mais lento e rede Slow 4G. Repetir a cada mudança grande. `medicao: base-celular`, `medicao: base-celular-peso`

## Não se aplica

- **07 Fila em segundo plano para tarefas lentas.** Nenhuma rota faz tarefa pesada (PDF, e-mail, imagem): src/server.js só tem leituras.
- **10 Cache dos dados mais acessados (Redis), com expiração.** A consulta mais pesada agora leva 4 ms, com um processo só e SQLite local: Redis seria uma peça a mais para cuidar. Frete e câmbio podem ficar em memória junto com o item 12.
- **13 Streaming da resposta de IA.** Não há chamada de IA no código (busquei por openai, anthropic, ai e llm).
- **14 UI otimista.** O painel só lê dados: não existe botão nem rota que grave algo.
- **19 Servidor na mesma região do banco.** O banco é um arquivo SQLite na mesma máquina do servidor (src/banco.js:3).
- **20 Render no servidor ou no build (SSR/SSG).** Painel interno, sem busca no Google. O HTML chega sem dados, mas corrigir a fila de chamadas (16) resolve com muito menos mudança.
- **21 Scripts de terceiros depois da página pronta.** Não há script de terceiro na página; o único recurso externo é a fonte, tratada no item 29.
- **22 JavaScript dividido por página.** É uma página só, com 1,8 KB de JavaScript: não há o que dividir.
- **25 Pool de conexões.** SQLite embutido: uma conexão por processo, aberta fora das rotas (src/banco.js:3).
- **26 Menos re-render.** A tela é JavaScript puro, sem React ou similar: cada bloco é escrito uma vez.
- **28 Várias instâncias com balanceamento e health check.** Cerca de 40 pessoas por dia e SQLite local: uma instância basta. A rota /healthz já existe (src/server.js:25).

## Não verificado

- **06 CDN para os arquivos estáticos.** Não sei onde o painel está hospedado. Falta o endereço de produção para conferir os cabeçalhos dos arquivos estáticos.

## Medições

| Rótulo | Quando | Tipo | n | Condições |
| --- | --- | --- | ---: | --- |
| base-busca | 2026-12-29 14:06:57 | navegador | 1 | celular simulado, digitando 'ana souza' logo que a lista aparece, 1 rodada |
| base-celular-peso | 2026-12-29 14:05:02 | navegador | 1 | celular simulado, 1 rodada, pagina inteira, cache vazio |
| base-celular | 2026-12-29 14:01:36 | navegador | 3 | celular simulado (CPU 4x, Slow 4G), 1500 pedidos, notebook, cache vazio |
| base-fonte-parada | 2026-12-29 14:11:22 | navegador | 1 | celular simulado, fonts.googleapis.com sem resposta, 1 rodada, teto 20 s: nem o titulo apareceu |
| base-frete-parado | 2026-12-29 14:06:56 | navegador | 1 | celular simulado, /api/resumo sem resposta, 1 rodada, teto 40 s: a lista nao apareceu |
| base | 2026-12-29 14:17:14 | http | 15 | node src/server.js, 1500 pedidos, 3583 itens, 800 clientes, SQLite local, notebook, servidor aquecido |
| depois-24-busca | 2026-12-29 14:16:44 | navegador | 1 | celular simulado, digitando 'ana souza' logo que a lista aparece, 1 rodada |
| depois-24-celular-peso | 2026-12-29 14:16:44 | navegador | 1 | celular simulado, 1 rodada, pagina inteira, cache vazio |
| depois-24-celular | 2026-12-29 14:16:44 | navegador | 3 | celular simulado (CPU 4x, Slow 4G), 1500 pedidos, notebook, cache vazio |
| depois-24 | 2026-12-29 14:17:14 | http | 15 | node src/server.js, 1500 pedidos, 3583 itens, 800 clientes, SQLite local, notebook, servidor aquecido |

## O que ficou de fora

Tudo foi medido em um notebook, com celular e rede simulados e dados de teste. Não verifiquei a hospedagem real (CDN, proxy, compressão no caminho), a rede do balcão nem o volume de pedidos de hoje.
