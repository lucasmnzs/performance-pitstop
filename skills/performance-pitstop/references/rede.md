# Rede: itens 06, 09, 11, 20, 21, 22 e 27

- [06 · CDN](#06--cdn-para-os-arquivos-estáticos) · [09 · Compressão](#09--compressão-brotli-ou-gzip) · [11 · Dependências](#11--remover-dependências-sem-uso-ou-pesadas) · [20 · SSR/SSG](#20--render-no-servidor-ou-no-build-ssrssg)
- [21 · Terceiros](#21--scripts-de-terceiros-depois-da-página-pronta) · [22 · JS por página](#22--javascript-dividido-por-página) · [27 · Cache do navegador](#27--cache-do-navegador-com-nome-versionado)

Quase tudo aqui se confere no cabeçalho da resposta em produção, não no código. Hospedagem moderna já faz 06, 09 e 27 sozinha: **confira antes de propor**.

```bash
curl -s -o /dev/null -D - -H "Accept-Encoding: br, gzip" https://app.exemplo/assets/index-abc123.js
```

## 06 · CDN para os arquivos estáticos

**Por que dói.** Cada ida e volta entre São Paulo e Virgínia custa mais de 100 ms, e abrir uma página exige várias.

**Procure.** Cabeçalhos `x-vercel-cache`, `cf-cache-status`, `x-cache`, `age`. No código, `assetPrefix`, CloudFront, Cloudflare.

**Feito quando** a segunda requisição ao mesmo arquivo volta com acerto de cache (`HIT`) de um ponto perto do usuário.

**Não se aplica** a sistema em rede interna ou app local. Vercel, Netlify e Cloudflare Pages já entregam: marque `feito` com o cabeçalho como evidência.

**Meça.** TTFB dos estáticos a partir da região do usuário. De localhost não dá para medir.

**Aplique.** Cloudflare na frente do domínio, ou CloudFront na frente do bucket. Depende de DNS e às vezes de conta paga: é decisão da pessoa.

**Armadilha, a mais grave desta skill.** Nunca deixe a CDN guardar resposta personalizada. Página com login, `Set-Cookie` ou `/api/me` com `public` ou `s-maxage` entrega a sessão ou o dado de uma pessoa a outra. Resposta de usuário leva `Cache-Control: private, no-store`. O `medir` avisa quando encontra essa combinação: trate antes de qualquer ajuste de velocidade.

## 09 · Compressão Brotli ou GZIP

**Por que dói.** Texto encolhe de 70% a 90%. É um dos maiores ganhos por linha alterada.

**Procure.** `content-encoding` ausente em HTML, JS, CSS, JSON e SVG acima de uns 1,4 KB.

**Feito quando** essas respostas voltam com `br`, `zstd` ou `gzip`, incluindo o **JSON da API**, que costuma ser esquecido porque a hospedagem só comprime os estáticos.

**Não se aplica** a imagem, vídeo e `woff2`: já são comprimidos.

**Meça.** KB transferidos e tempo da rota. Resposta pequena não ganha nada.

**Aplique**
- Atrás de proxy, comprima no proxy. nginx: `gzip on; gzip_types application/json text/css application/javascript image/svg+xml;` (Brotli exige módulo). Caddy: `encode zstd gzip`.
- Express: `app.use(compression())` antes das rotas. FastAPI: `app.add_middleware(GZipMiddleware, minimum_size=1000)`. Django: `GZipMiddleware` no topo da lista.
- Node puro: `node:zlib`, conferindo `Accept-Encoding` e enviando `Vary: Accept-Encoding`.
- Estáticos: comprima no build com Brotli 11. Resposta dinâmica: Brotli 4 ou 5; o nível 11 gasta mais CPU do que economiza.

**Armadilhas.** Compressão segura o streaming (13): exclua `text/event-stream`. Comprimir duas vezes (app e proxy) só gasta CPU. Página que devolve um segredo junto com texto vindo da URL, comprimida, abre o ataque BREACH: token de CSRF que muda a cada resposta resolve.

## 11 · Remover dependências sem uso ou pesadas

**Por que dói.** Todo KB de JavaScript é baixado, interpretado e executado, e isso pesa mais no celular barato.

**Procure.** `npx knip --dependencies` (Node; o depcheck foi arquivado em 2025 e recomenda o knip), `deptry .` (Python). Analise o pacote:

| Pilha | Comando |
| --- | --- |
| Next 16.1 ou mais novo | `npx next analyze` |
| Next com webpack | `@next/bundle-analyzer` com `ANALYZE=true` |
| Vite | `npx vite-bundle-visualizer` |

O Next 16 não mostra mais "First Load JS" ao fim do build: use o `analyze` ou o `navegador.js`.

**Feito quando** o knip sai limpo (ou com exceções explicadas) e nenhum pacote grande entra na primeira página sem motivo.

**Não se aplica** sem gerenciador de pacotes.

**Meça.** KB de JavaScript da página, antes e depois. Dependência só do servidor não muda a tela: ajuda no tamanho da imagem e no início a frio, então meça isso.

**Aplique**
- `moment` → `Intl.DateTimeFormat`, `dayjs` ou `date-fns`. `lodash` inteiro → função nativa ou `lodash-es`. `axios` para dois GETs → `fetch`.
- Pacote pesado que é necessário (editor, gráfico, mapa, PDF): não remova, carregue sob demanda (22).

**Armadilhas.** Ferramenta erra: pacote usado só em configuração, CLI, tipo ou `import()` dinâmico aparece como "sem uso". Remova **um por vez**, rode build e testes, e só então o próximo. Trocar biblioteca de data muda fuso e formato: compare a saída antes.

## 20 · Render no servidor ou no build (SSR/SSG)

**Por que dói.** Numa SPA a pessoa recebe HTML vazio, baixa o JavaScript, executa, chama a API e só então vê algo.

**Procure.** `texto_no_html` perto de zero no `medir`; `'use client'` no topo de página inteira; `force-dynamic` sem necessidade; `cookies()` no layout raiz, que torna todas as rotas dinâmicas.

**Feito quando** `curl` na página pública devolve o conteúdo principal em texto.

**Não se aplica, ou vale pouco,** em painel atrás de login, sem busca no Google e aberto o dia inteiro: a SPA serve bem.

**Meça.** Texto no HTML inicial, LCP e TTFB (que pode subir).

**Aplique**

| Conteúdo | Forma |
| --- | --- |
| Igual para todos e muda pouco (institucional, blog) | gerado no build (SSG) |
| Igual para todos e muda às vezes (catálogo) | gerado e renovado (ISR, `'use cache'` com `cacheLife` no Next 16 com `cacheComponents`) |
| Por pessoa | servidor, com a parte lenta em `<Suspense>` |

- No Next, `'use client'` desce para o botão ou formulário e a página volta a ser do servidor.
- Vite: para páginas públicas, um site Astro à parte ou pré-render costuma bastar.

**Armadilhas.** Migrar de Vite para Next é **projeto, não ajuste**: esforço 5, só com decisão da pessoa. SSR com banco lento troca tela branca por espera do servidor: resolva 08 e 17 antes. HTML personalizado nunca entra em cache público (06).

## 21 · Scripts de terceiros depois da página pronta

**Por que dói.** Chat, analytics, pixel e gravador de sessão disputam a CPU justo quando a página está montando.

**Procure.** `scripts_bloqueantes` e `terceiros` nas medições; `<script src="https://...">` sem `async` nem `defer`; `strategy="beforeInteractive"`; o contêiner do Tag Manager, que pode esconder dez outros.

**Feito quando** nenhum script de terceiro começa antes do conteúdo principal, fora os indispensáveis.

**Não se aplica** sem terceiros.

**Meça.** TBT e LCP com e sem os terceiros. Bloquear os domínios no DevTools mostra o teto do ganho antes de mexer no código.

**Aplique**
- Liste cada um com dono e utilidade. O que ninguém usa sai: é o maior ganho.
- Next: `<Script strategy="lazyOnload">` para chat, `afterInteractive` para analytics.
- Chat e vídeo: mostre uma imagem estática e carregue o de verdade no clique.

**Armadilhas.** O gerenciador de consentimento precisa vir **antes** dos rastreadores, e rastreador só entra depois do aceite (LGPD). Antifraude de pagamento pode exigir carregamento antecipado: leia a documentação antes de adiar. Adiar analytics perde quem sai rápido: avise quem usa o número.

## 22 · JavaScript dividido por página

**Por que dói.** Quem abre o login não precisa baixar o editor, o gráfico e o painel administrativo.

**Procure.** SPA com todas as páginas importadas no arquivo de rotas; um arquivo JS único e grande; gráfico, mapa, editor ou PDF na abertura.

**Feito quando** a primeira página baixa só o que usa. Referência prática: acima de uns 300 KB comprimidos de JavaScript na abertura, quase sempre há o que cortar.

**Não se aplica** a site sem JavaScript. O Next já divide por rota: ali o trabalho é achar o componente pesado.

**Meça.** KB de JavaScript na primeira página e TBT.

**Aplique**
- React com Vite: `const Painel = lazy(() => import('./paginas/Painel'))` por rota, dentro de `<Suspense>`.
- Next: `dynamic(() => import('./Grafico'), { loading: () => <GraficoEsqueleto /> })`.
- Biblioteca usada num clique: `const { jsPDF } = await import('jspdf')` dentro do clique.

**Armadilhas.** Dividir demais cria fila de downloads: divida por rota e por componente pesado, não por botão. O que aparece na primeira tela não deve ser lazy. Depois de um deploy, quem está com a aba aberta pede um arquivo que não existe mais: trate o erro recarregando uma vez (`vite:preloadError` no Vite).

## 27 · Cache do navegador com nome versionado

**Por que dói.** Quem volta todo dia baixa tudo de novo.

**Procure.** `cache-control` dos arquivos com código no nome (`index-4f3a9c1b.js`); `express.static` sem opções; service worker antigo.

**Feito quando** arquivo versionado volta com `public, max-age=31536000, immutable` e o HTML com `no-cache`.

**Não se aplica** a página aberta uma única vez por pessoa.

**Meça.** KB transferidos na **segunda** visita.

**Aplique**

| Arquivo | Cache-Control |
| --- | --- |
| Com código no nome (`/assets`, `/_next/static`) | `public, max-age=31536000, immutable` |
| HTML | `no-cache` (guarda, mas sempre pergunta) |
| Sem código no nome (`/logo.png`) | curto, com ETag: `public, max-age=3600` |
| API com dado de usuário | `private, no-store`, ou `private, no-cache` com ETag |

- Express: `app.use('/assets', express.static('dist/assets', { maxAge: '1y', immutable: true }))` e o HTML à parte, com `no-cache`.

**Armadilhas.** Cache de um ano em arquivo **sem** código no nome prende as pessoas na versão velha, e você não tem como limpar o navegador delas. O mesmo vale para HTML com cache longo. Na dúvida, prazo curto.
