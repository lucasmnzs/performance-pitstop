# Tela e percepção: itens 01, 02, 13, 14, 15, 23, 26 e 29

- [01 · Esqueleto](#01--esqueleto-no-carregamento) · [02 · Imagens](#02--imagens-em-webp-ou-avif-em-tamanhos-diferentes) · [13 · Streaming da IA](#13--streaming-da-resposta-de-ia) · [14 · UI otimista](#14--ui-otimista)
- [15 · Lazy load](#15--lazy-load-de-imagens-abaixo-da-dobra) · [23 · Listas virtuais](#23--listas-virtuais) · [26 · Menos re-render](#26--menos-re-render) · [29 · Fontes](#29--fontes-no-próprio-site-só-os-pesos-usados)

Os itens 01, 13 e 14 não deixam o sistema mais rápido: mudam o que a pessoa sente enquanto espera. Valem muito, mas não escondem uma consulta de 4 segundos. Quando a causa for lentidão de verdade, corrija a causa e só depois cuide da espera que sobrar.

## 01 · Esqueleto no carregamento

**Por que dói.** Tela branca ou um giro no meio não diz o que vem. O esqueleto com o formato do conteúdo reduz a sensação de espera e evita que a página pule.

**Procure.** `Carregando...`, `Loading`, `Spinner`, `return null` enquanto `isLoading`. No Next, rotas lentas sem `loading.tsx`.

**Feito quando** cada área que espera dado reserva o espaço final, com altura e número de linhas parecidos, e a troca não desloca nada (CLS perto de zero).

**Não se aplica** se o conteúdo já vem pronto no HTML ou aparece em menos de uns 300 ms.

**Meça.** Tempo até o primeiro sinal visual e CLS durante a troca.

**Aplique**
- Next: `loading.tsx` por rota, ou `<Suspense fallback={<ListaEsqueleto />}>` em volta só da parte lenta.
- TanStack Query: esqueleto em `isPending` (não há dado ainda). Em `isFetching` mantenha o dado antigo na tela, com um sinal discreto.
- CSS puro: blocos com altura fixa e `prefers-reduced-motion` respeitado. No contêiner, `aria-busy="true"`.
- Streamlit: `st.fragment` na parte lenta, com `st.empty()` guardando o lugar, em vez de um spinner na tela toda.

**Armadilhas.** Esqueleto que pisca por 80 ms irrita: atrase em cerca de 200 ms. Esqueleto com formato diferente do conteúdo piora o CLS. Trate também erro e lista vazia, senão o esqueleto fica para sempre. Botão que dispara uma ação curta pede indicador no próprio botão, não esqueleto.

## 02 · Imagens em WebP ou AVIF, em tamanhos diferentes

**Por que dói.** Imagem costuma ser o maior peso da página. Foto de 4000 px num espaço de 300 px no celular desperdiça quase tudo o que baixou.

**Procure.** Arquivos `.png` e `.jpg` acima de 100 KB; `<img>` sem `srcset`; `next/image` com `fill` e sem `sizes`; `unoptimized`; upload de usuário exibido no tamanho original. No `navegador.js`, `imagens_grandes_demais`: `sobra` 3 significa 3 vezes mais largura que o necessário, ou 9 vezes mais pixels.

**Feito quando** as imagens da primeira tela vêm em formato moderno e com largura próxima da exibida.

**Não se aplica** se a tela só tem ícones SVG.

**Meça.** KB de imagem na abertura e LCP.

**Aplique**
- Next: `next/image` com `sizes` correto. O padrão entrega WebP; para AVIF, `images: { formats: ['image/avif', 'image/webp'] }`. No Next 16, `images.qualities` aceita só `[75]` por padrão: declare as outras que usar.
- Vite, HTML e outros: gere versões com `sharp` e use `<picture>`:

```html
<picture>
  <source type="image/avif" srcset="/f-400.avif 400w, /f-800.avif 800w" sizes="(max-width: 600px) 100vw, 400px">
  <img src="/f-800.jpg" srcset="/f-400.jpg 400w, /f-800.jpg 800w" sizes="(max-width: 600px) 100vw, 400px"
       width="800" height="600" alt="...">
</picture>
```

- Upload de usuário: gere as versões no envio (em segundo plano, item 07) ou use a transformação do serviço de arquivos. No Supabase, a transformação de imagem depende do plano: confira antes de propor.

**Armadilhas.** Não apague os originais. Logo e ícone ficam melhores em SVG. AVIF demora a gerar: não faça durante a requisição. Qualidade 50 em AVIF não equivale a 50 em JPEG; compare com os olhos.

## 13 · Streaming da resposta de IA

**Por que dói.** Uma resposta de 12 segundos inteira parece travamento. A mesma resposta começando em menos de 1 segundo parece conversa.

**Procure.** `messages.create`, `chat.completions.create` ou `generateText` sem streaming em rota que a pessoa espera olhando.

**Feito quando** o texto aparece aos poucos no navegador, em produção, atrás do proxy real. Funcionar só em localhost não conta.

**Não se aplica** sem IA, ou quando a saída é consumida por código (classificação, JSON, tarefa em segundo plano).

**Meça.** Tempo até a primeira palavra, e o total para confirmar que não piorou.

**Aplique**
- SDK da Anthropic: `client.messages.stream(...)`. Vercel AI SDK: `streamText` e a resposta em stream. Streamlit: `st.write_stream(gerador)`.
- Rota própria: `text/event-stream`, `Cache-Control: no-cache, no-transform` e `X-Accel-Buffering: no` se houver nginx.
- Botão de parar que cancela **também no servidor**. Sem isso, a pessoa fecha a aba e os tokens continuam sendo cobrados.

**Armadilhas.** Compressão ou proxy pode segurar tudo e entregar de uma vez (item 09). Converter Markdown a cada palavra trava a tela em respostas longas: agrupe por quadro com `requestAnimationFrame`. Se a resposta precisa ser validada antes de aparecer, streaming não serve: mostre as etapas. Trate a queda no meio do texto.

## 14 · UI otimista

**Por que dói.** Curtir, marcar e renomear quase nunca falham. Esperar 400 ms para o ícone mudar faz o app parecer pesado.

**Procure.** Escritas frequentes que só mudam a tela depois da resposta, e `invalidate` ou `router.refresh()` como único retorno visual.

**Feito quando** a tela muda no clique e, com o servidor respondendo erro, **volta ao estado anterior e avisa**. Sem o caminho de volta, é `parcial`.

**Não se aplica** a pagamento, estoque, reserva, exclusão definitiva ou qualquer ação em que mostrar "deu certo" antes da hora engana. Ali, desabilite o botão e mostre progresso.

**Meça.** Tempo entre o clique e a mudança na tela (alvo: até 100 ms).

**Aplique**
- React 19: `useOptimistic` com a action. TanStack Query: em `onMutate`, cancele buscas em andamento, guarde o valor anterior e atualize; em `onError`, restaure; em `onSettled`, invalide.
- Teste forçando erro 500 e rede offline.

**Armadilhas.** Uma busca que já estava em andamento pode sobrescrever a tela com dado velho: por isso o cancelamento. Dois cliques rápidos geram duas escritas: use operação idempotente ("marcar como feito", não "inverter").

## 15 · Lazy load de imagens abaixo da dobra

**Por que dói.** A pessoa baixa 40 fotos para ver 4.

**Procure.** `<img>` sem `loading`, listas de cartões, `iframe` de vídeo ou mapa, imagens em `background-image`.

**Feito quando** só as imagens da primeira tela carregam na abertura e **a principal não é lazy**.

**Não se aplica** se todas as imagens cabem na primeira tela.

**Meça.** KB e número de imagens na abertura; LCP, para garantir que não piorou.

**Aplique**
- Abaixo da dobra: `<img loading="lazy" width="…" height="…">`. Vale também para `iframe`.
- Imagem principal: sem lazy, com `fetchpriority="high"`.
- Next: `next/image` já é lazy. Para a principal, no 16 use `loading="eager"` com `fetchPriority="high"`, ou `preload`; `priority` está obsoleto. Até o 15, é `priority`.
- `background-image` não aceita `loading`: use `IntersectionObserver` ou troque por `<img>`.

**Armadilhas.** Lazy adia o peso, não o reduz: se cada foto tem 1 MB, quem rola até elas trava do mesmo jeito, e os cliques feitos ali esperam na fila da rede. Faça junto com o 02. `loading="lazy"` em tudo atrasa a imagem principal e **piora** o LCP: é o erro mais comum deste item. Sem `width` e `height`, a página pula quando a imagem chega.

## 23 · Listas virtuais

**Por que dói.** Milhares de linhas no DOM pesam na abertura, na rolagem e em cada atualização.

**Procure.** No `navegador.js`, `nós no DOM` acima de uns 3 mil e `maior_lista` com centenas de filhos.

**Feito quando** o número de nós não cresce com o tamanho da lista e a rolagem não trava com a CPU 4 vezes mais lenta.

**Não se aplica** a listas que não passam de umas 100 linhas. E **resolva a paginação (05) primeiro**: com 50 linhas por página, a virtualização costuma ser desnecessária.

**Meça.** Nós no DOM e tarefas longas ao rolar.

**Aplique, do mais barato ao mais caro**
1. Paginar no servidor.
2. CSS: `content-visibility: auto; contain-intrinsic-size: auto 48px;` em cada bloco. Uma linha, sem biblioteca. Funciona bem em blocos e cartões, não em linhas de tabela.
3. `@tanstack/react-virtual` (`useVirtualizer` com `count`, `getScrollElement`, `estimateSize`, `overscan`). React Native: `FlatList` ou `FlashList`, nunca `ScrollView` com `map`.

**Armadilhas.** Linha fora da tela não existe: Ctrl+F, impressão, "selecionar tudo" e leitor de tela sofrem. Virtualizar não reduz o que veio pela rede: baixar 50 mil linhas e desenhar 20 continua lento.

## 26 · Menos re-render

**Por que dói.** Digitar num campo e redesenhar a página inteira faz a tecla atrasar.

**Procure, nesta ordem.** Queixa de digitação ou clique travando; estado de formulário no componente do topo; `value={{...}}` em Context; `key` aleatória ou por índice em lista que reordena; store lida inteira (`useStore()` sem seletor).

**Feito quando** a interação que incomodava redesenha só o que muda, confirmado no Profiler do React DevTools.

**Não se aplica** sem interface reativa. Sem sintoma e sem número, deixe como está: aqui é fácil complicar o código por nada.

**Meça.** Componentes redesenhados e duração da interação no Profiler; tarefas longas com CPU 4x.

**Aplique, do mais simples ao mais caro**
1. Desça o estado para perto de quem usa. Resolve a maioria.
2. Passe a parte pesada como `children` de quem tem o estado.
3. Context: separe valor e funções, e memorize o objeto.
4. Zustand e Redux: seletor por campo.
5. React Compiler: `reactCompiler: true` no Next 16, ou o plugin do Babel nos demais. Se já estiver ligado, `useMemo` e `useCallback` manuais quase não acrescentam.
6. `memo` pontual, onde o Profiler apontou.

Streamlit: cada interação roda o script todo. Use `st.fragment` na parte que muda, `st.form` para agrupar campos e `st.cache_data(ttl=...)` nas leituras.

**Armadilhas.** `memo` em componente que recebe objeto novo a cada render não faz nada. Re-render barato não é problema: só aja no que aparece no Profiler.

## 29 · Fontes no próprio site, só os pesos usados

**Por que dói.** A fonte de terceiro custa outra conexão antes do texto aparecer. Pedir nove pesos e usar três baixa arquivo à toa. A ideia de que "todo mundo já tem em cache" não vale mais: os navegadores separam o cache por site.

**Procure.** `fonts.googleapis.com`, `fonts.gstatic.com`, `use.typekit.net`; `@font-face` sem `font-display`; `.ttf` e `.otf` no projeto.

**Feito quando** as fontes vêm do próprio domínio, em `woff2`, com 2 a 4 arquivos no total.

**Não se aplica** com fonte do sistema (`system-ui`).

**Meça.** Número e KB de fontes; CLS quando a fonte troca.

**Aplique**
- Next: `next/font/google` baixa no build e serve do seu domínio. Declare `subsets: ['latin']` e os pesos.
- Outros: Fontsource, ou `woff2` próprio com `font-display: swap`.
- Usa muitos pesos? Um arquivo de fonte variável costuma sair mais barato.
- Pré-carregue no máximo uma ou duas, as da primeira tela.

**Armadilhas.** Confira a licença antes de hospedar fonte comercial. Procure os pesos usados no CSS **e** nas classes utilitárias (`font-semibold` é 600): tirar um peso em uso cria negrito falso. Ganho extra: o IP de quem visita deixa de ir para um terceiro.
