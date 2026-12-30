<p align="center">
  <img src="docs/capa.svg" width="100%" alt="Pixel art de um box de corrida: o carro para, a equipe troca uma roda só e o painel da volta cai de 11,3 para 6,0 segundos">
</p>

<h1 align="center">Performance Pitstop</h1>

<p align="center">
  <b>Uma skill para o Claude Code que descobre por que o seu app está lento, conserta uma coisa por vez e prova com antes e depois.</b>
</p>

<p align="center">
  <a href="https://github.com/lucasmnzs/performance-pitstop/actions/workflows/testes.yml"><img src="https://img.shields.io/github/actions/workflow/status/lucasmnzs/performance-pitstop/testes.yml?branch=main&style=for-the-badge&label=testes" alt="Situação dos testes automáticos"></a>
  <img src="https://img.shields.io/badge/skill-Claude%20Code-D97757?style=for-the-badge&logo=claude&logoColor=white" alt="Skill para o Claude Code">
  <a href="#os-31-ajustes"><img src="https://img.shields.io/badge/ajustes-31-FFC62E?style=for-the-badge" alt="31 ajustes"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licen%C3%A7a-MIT-2F73D6?style=for-the-badge" alt="Licença MIT"></a>
</p>

<p align="center">
  <a href="#instalar">Instalar</a> ·
  <a href="#como-usar">Como usar</a> ·
  <a href="#o-que-ela-entrega">O que ela entrega</a> ·
  <a href="#os-31-ajustes">Os 31 ajustes</a> ·
  <a href="#segurança">Segurança</a> ·
  <a href="#o-que-o-teste-mostrou">Testes e limites</a>
</p>

## Por que ela existe

Peça para uma IA "deixar o app mais rápido" e ela costuma mexer em dez coisas de uma vez. Algumas não fazem diferença no seu app, outras pioram, e no fim ninguém sabe o que funcionou.

No box de corrida é diferente: a equipe mede a volta, troca **uma** peça e mede de novo. A skill ensina o Claude a trabalhar assim, com 31 ajustes de velocidade que vão da tela ao banco de dados.

<table>
  <tr>
    <td align="center" valign="top" width="25%"><img src="docs/passo-1.svg" width="96" alt="Cronômetro"><br><b>Mede</b><br>O app rodando, até num celular lento simulado</td>
    <td align="center" valign="top" width="25%"><img src="docs/passo-2.svg" width="96" alt="Prancheta"><br><b>Confere os 31</b><br>O que está feito, o que falta e o que não se aplica</td>
    <td align="center" valign="top" width="25%"><img src="docs/passo-3.svg" width="96" alt="Roda nova"><br><b>Troca uma peça</b><br>A que mais pesa no que você sente, e só depois do seu ok</td>
    <td align="center" valign="top" width="25%"><img src="docs/passo-4.svg" width="96" alt="Cronômetro"><br><b>Mede de novo</b><br>Se não ganhou nada, ela diz e recomenda desfazer</td>
  </tr>
</table>

## Instalar

**No terminal do Claude Code**, rode um comando por vez:

```text
/plugin marketplace add lucasmnzs/performance-pitstop
/plugin install performance-pitstop@pitstop
```

**Copiando a pasta**, que também serve para o Claude Code no aplicativo de computador:

<details open>
<summary><b>Windows</b> (PowerShell)</summary>

```powershell
git clone https://github.com/lucasmnzs/performance-pitstop.git
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null
Copy-Item -Recurse performance-pitstop\skills\performance-pitstop "$env:USERPROFILE\.claude\skills\"
```

</details>

<details>
<summary><b>Mac e Linux</b></summary>

```bash
git clone https://github.com/lucasmnzs/performance-pitstop.git
mkdir -p ~/.claude/skills
cp -r performance-pitstop/skills/performance-pitstop ~/.claude/skills/
```

</details>

Sem Git? Clique em **Code**, depois em **Download ZIP**, e copie a pasta `skills/performance-pitstop` para dentro de `.claude/skills`, na sua pasta de usuário.

| Precisa de | Para quê | Obrigatório? |
|---|---|---|
| [Claude Code](https://code.claude.com/docs/en/overview) | Rodar a skill | Sim |
| [Python 3.12 ou mais novo](https://www.python.org/downloads/) | Medir, comparar e escrever o relatório | Recomendado. Sem ele, a conferência é feita à mão |
| [Node 22 ou mais novo](https://nodejs.org/) e Chrome ou Edge | Simular o celular lento | Só para medir telas |

Nenhuma biblioteca extra é instalada. Os scripts usam só o que já vem no Python e no Node.

## Como usar

Abra a pasta do seu projeto no Claude Code e fale do seu jeito:

| Você diz | O que acontece |
|---|---|
| "esse app está lento, dá uma geral" | Confere os 31 ajustes e mostra os que mais valem |
| "a busca trava quando eu digito" | Vai direto à causa desse sintoma |
| "audita e já corrige o pior" | Confere tudo, aplica **um** ajuste e para |
| "aplica o 08" | Só esse, com antes e depois |
| "continua de onde parou" | Lê o registro do projeto e segue a fila |

Também dá para chamar pelo nome: `/performance-pitstop` se você copiou a pasta, ou `/performance-pitstop:performance-pitstop` se instalou como plugin.

> [!TIP]
> Conte quem usa o app, em que aparelho e com quantos registros. "Umas 40 pessoas, pelo celular do balcão, 1.500 pedidos" muda a ordem do que vale a pena.

## O que ela entrega

Uma resposta curta no chat e um relatório em `docs/performance/RELATORIO.md`, dentro do seu projeto. Este trecho saiu de um [relatório de verdade](exemplos/relatorio-da-loja.md), feito numa loja de exemplo:

| # | Ajuste | Impacto | Esforço | Base | Onde |
|---:|---|---:|---:|---|---|
| 1 | 15 Lazy load de imagens abaixo da dobra | 5/5 | 1/5 | medido | `public/app.js:29` |
| 2 | 03 Sem chamadas duplicadas à API | 3/5 | 1/5 | medido | `public/app.js:6` |
| 3 | 04 Debounce na busca e no autocomplete | 3/5 | 1/5 | medido | `public/app.js:32` |
| 4 | 12 Tempo limite em APIs externas | 5/5 | 2/5 | medido | `src/server.js:17` |

Cada achado diz de onde veio: **medido**, **visto no código** ou **suposição**. Número inventado não entra.

### Como cada ajuste é decidido

```mermaid
flowchart TD
    A[Troca uma peça] --> B[Mede de novo,<br>igual à primeira vez]
    B --> C{Resposta certa<br>e ganho acima<br>do ruído?}
    C -- Sim --> D[Mantém, registra<br>e mostra o próximo]
    C -- Não --> E[Recomenda desfazer<br>e explica]
```

"Ruído" é a variação normal entre duas medições iguais. Um ganho menor que ela pode ser só sorte.

## Os 31 ajustes

Abra uma área para ver a lista. Cada número leva ao guia daquele ajuste: por que dói, o que procurar, quando não se aplica, como medir, como aplicar e as armadilhas.

<details>
<summary><img src="docs/area-tela.svg" width="26" alt=""> <b>Tela</b> · 8 ajustes · o que a pessoa vê e toca</summary>

| Nº | Ajuste | Nível | O que você mede |
|---:|---|---|---|
| [01](skills/performance-pitstop/references/tela.md#01--esqueleto-no-carregamento) | Esqueleto no carregamento | base | tempo até o primeiro retorno visual; CLS na troca |
| [02](skills/performance-pitstop/references/tela.md#02--imagens-em-webp-ou-avif-em-tamanhos-diferentes) | Imagens em WebP ou AVIF, em tamanhos diferentes | base | KB de imagem na primeira carga; LCP |
| [13](skills/performance-pitstop/references/tela.md#13--streaming-da-resposta-de-ia) | Streaming da resposta de IA | contexto | tempo até a primeira palavra |
| [14](skills/performance-pitstop/references/tela.md#14--ui-otimista) | UI otimista | contexto | tempo entre o clique e a mudança na tela |
| [15](skills/performance-pitstop/references/tela.md#15--lazy-load-de-imagens-abaixo-da-dobra) | Lazy load de imagens abaixo da dobra | base | KB e número de imagens na primeira carga |
| [23](skills/performance-pitstop/references/tela.md#23--listas-virtuais) | Listas virtuais | contexto | nós no DOM; tarefas longas ao rolar |
| [26](skills/performance-pitstop/references/tela.md#26--menos-re-render) | Menos re-render | contexto | componentes redesenhados por interação; tarefas longas |
| [29](skills/performance-pitstop/references/tela.md#29--fontes-no-próprio-site-só-os-pesos-usados) | Fontes no próprio site, só os pesos usados | base | número e KB de fontes; CLS |

</details>

<details>
<summary><img src="docs/area-rede.svg" width="26" alt=""> <b>Rede</b> · 7 ajustes · o que o navegador precisa baixar</summary>

| Nº | Ajuste | Nível | O que você mede |
|---:|---|---|---|
| [06](skills/performance-pitstop/references/rede.md#06--cdn-para-os-arquivos-estáticos) | CDN para os arquivos estáticos | crescimento | TTFB dos estáticos a partir de onde o usuário está |
| [09](skills/performance-pitstop/references/rede.md#09--compressão-brotli-ou-gzip) | Compressão Brotli ou GZIP | crescimento | KB transferidos de HTML, JS, CSS e JSON |
| [11](skills/performance-pitstop/references/rede.md#11--remover-dependências-sem-uso-ou-pesadas) | Remover dependências sem uso ou pesadas | base | KB de JavaScript da página |
| [20](skills/performance-pitstop/references/rede.md#20--render-no-servidor-ou-no-build-ssrssg) | Render no servidor ou no build (SSR/SSG) | contexto | texto presente no HTML inicial; LCP |
| [21](skills/performance-pitstop/references/rede.md#21--scripts-de-terceiros-depois-da-página-pronta) | Scripts de terceiros depois da página pronta | base | TBT; scripts de terceiros antes do LCP |
| [22](skills/performance-pitstop/references/rede.md#22--javascript-dividido-por-página) | JavaScript dividido por página | contexto | KB de JavaScript na primeira página |
| [27](skills/performance-pitstop/references/rede.md#27--cache-do-navegador-com-nome-versionado) | Cache do navegador com nome versionado | crescimento | KB transferidos na segunda visita |

</details>

<details>
<summary><img src="docs/area-api.svg" width="26" alt=""> <b>API</b> · 5 ajustes · a conversa entre a tela e o servidor</summary>

| Nº | Ajuste | Nível | O que você mede |
|---:|---|---|---|
| [03](skills/performance-pitstop/references/api.md#03--sem-chamadas-duplicadas-à-api) | Sem chamadas duplicadas à API | base | número de chamadas por tela |
| [04](skills/performance-pitstop/references/api.md#04--debounce-na-busca-e-no-autocomplete) | Debounce na busca e no autocomplete | base | chamadas ao digitar uma palavra de 10 letras |
| [05](skills/performance-pitstop/references/api.md#05--paginação) | Paginação | base | KB e linhas por resposta; tempo da listagem |
| [12](skills/performance-pitstop/references/api.md#12--tempo-limite-em-apis-externas-com-alternativa) | Tempo limite em APIs externas, com alternativa | base | tempo de resposta com a API externa travada |
| [16](skills/performance-pitstop/references/api.md#16--requisições-independentes-em-paralelo) | Requisições independentes em paralelo | base | tempo da rota: perto da mais lenta, não da soma |

</details>

<details>
<summary><img src="docs/area-servidor.svg" width="26" alt=""> <b>Servidor</b> · 4 ajustes · onde o trabalho pesado acontece</summary>

| Nº | Ajuste | Nível | O que você mede |
|---:|---|---|---|
| [07](skills/performance-pitstop/references/servidor.md#07--fila-em-segundo-plano-para-tarefas-lentas) | Fila em segundo plano para tarefas lentas | crescimento | tempo de resposta da rota que dispara a tarefa |
| [10](skills/performance-pitstop/references/servidor.md#10--cache-dos-dados-mais-acessados-redis-com-expiração) | Cache dos dados mais acessados (Redis), com expiração | crescimento | taxa de acerto; tempo com acerto e sem acerto |
| [19](skills/performance-pitstop/references/servidor.md#19--servidor-na-mesma-região-do-banco) | Servidor na mesma região do banco | crescimento | tempo de um SELECT 1 a partir do servidor |
| [28](skills/performance-pitstop/references/servidor.md#28--várias-instâncias-com-balanceamento-e-health-check) | Várias instâncias com balanceamento e health check | escala | p95 sob carga; falhas ao derrubar uma instância |

</details>

<details>
<summary><img src="docs/area-banco.svg" width="26" alt=""> <b>Banco de dados</b> · 4 ajustes · como os dados são buscados</summary>

| Nº | Ajuste | Nível | O que você mede |
|---:|---|---|---|
| [08](skills/performance-pitstop/references/banco.md#08--corrigir-consultas-n1) | Corrigir consultas N+1 | base | número de consultas por requisição, com 10 e com 100 linhas |
| [17](skills/performance-pitstop/references/banco.md#17--índices-para-as-consultas-mais-comuns) | Índices para as consultas mais comuns | crescimento | tempo e linhas lidas no EXPLAIN ANALYZE |
| [24](skills/performance-pitstop/references/banco.md#24--buscar-só-as-colunas-que-a-tela-usa) | Buscar só as colunas que a tela usa | base | KB da resposta; tempo da consulta |
| [25](skills/performance-pitstop/references/banco.md#25--pool-de-conexões) | Pool de conexões | crescimento | conexões abertas sob uso; tempo para obter conexão |

</details>

<details>
<summary><img src="docs/area-medir.svg" width="26" alt=""> <b>Medir</b> · 3 ajustes · sem isso, é chute</summary>

| Nº | Ajuste | Nível | O que você mede |
|---:|---|---|---|
| [18](skills/performance-pitstop/references/medir.md#18--opentelemetry-e-as-5-requisições-mais-lentas) | OpenTelemetry e as 5 requisições mais lentas | escala | existe a lista das 5 piores, por tempo total |
| [30](skills/performance-pitstop/references/medir.md#30--velocidade-real-core-web-vitals-de-quem-usa) | Velocidade real: Core Web Vitals de quem usa | base | existe p75 de LCP, INP e CLS por página |
| [31](skills/performance-pitstop/references/medir.md#31--teste-em-celular-e-rede-lentos) | Teste em celular e rede lentos | base | tempo até o conteúdo principal com CPU 4x mais lenta e 4G lento ou 3G |

</details>

**Níveis:** *base* vale desde a primeira versão; *contexto* depende do app ou de um sintoma; *crescimento* entra quando o uso aumenta; *escala*, só com tráfego de verdade. É um ponto de partida: a medição manda.

**Siglas:** *LCP* é o tempo até o conteúdo principal aparecer; *CLS*, o quanto a página pula enquanto carrega; *INP*, a demora para reagir a um toque; *TBT*, o tempo em que a página fica travada; *TTFB*, a espera até o primeiro byte chegar; *DOM*, os elementos da página; *p75*, o valor que atende 75% das visitas; *p95*, 95%.

## Segurança

> [!IMPORTANT]
> A auditoria não altera o seu código. Ela só cria a pasta `docs/performance/`.

- **Pede o seu ok antes de** instalar pacote, mexer no banco ou na configuração de produção, contratar serviço e medir um endereço público.
- **Não abre o `.env`** e esconde senhas e chaves que aparecerem na varredura.
- **Não faz teste de carga em produção.**
- **Vazamento vem antes de velocidade.** Se ela achar senha ou CPF saindo pela API, isso abre a resposta.

Leia o relatório antes de publicar o seu repositório: ele cita arquivos, rotas e falhas do seu app.

## O que o teste mostrou

A loja de exemplo tem problemas plantados de propósito e dados fictícios. O pedido foi: "dá uma geral na performance e já corrige o pior problema".

![Corrida em tempo real: antes, a lista de pedidos leva 11,3 segundos para aparecer; depois, 6,0 segundos](docs/corrida.svg)

A corrida acima roda em **tempo real**. É o tempo até a lista aparecer num celular simulado, com processador 4 vezes mais lento e rede 4G ruim.

| Lista de pedidos | Antes | Depois |
|---|---:|---:|
| Aparece no celular simulado | 11,3 s | **6,0 s** |
| Servidor responde | 632 ms | **3,7 ms** |
| Consultas ao banco | 6.584 | **1** |
| Tamanho da resposta | 1.028 KB | **120 KB** |

Os 1.500 pedidos continuaram iguais, e o CPF dos clientes deixou de ir para o navegador.

### Faz diferença usar a skill?

O mesmo pedido foi feito ao Claude com e sem ela, uma vez cada:

| | Sem a skill | Com a skill |
|---|---|---|
| Corrigiu o pior problema | Sim | Sim, com um conserto parecido |
| Alerta de senha exposta | No fim da resposta | Logo no começo |
| Conferiu os 31 pontos, um a um | Não | Sim |
| Deixou registro para continuar depois | Não | Sim |
| Tokens usados | 105 mil | 184 mil |

**Para um conserto só, o Claude já se vira bem.** A skill compensa quando você quer a conferência completa, a prova de cada ganho e um registro para retomar.

### Limites

- Foi uma rodada de cada, em um app pequeno. Depois dela, corrigi defeitos dos scripts e testei cada correção, mas não repeti a auditoria inteira.
- Celular e rede são simulados no computador. O aparelho de verdade pode ser diferente.
- A medição de telas foi testada no Windows 11. No Mac e no Linux, os testes automáticos cobrem os outros scripts.
- Os guias citam várias tecnologias, como React, Next.js, Django, Supabase e React Native. Só o app em Node com SQLite passou pelo teste completo.

## Experimente na loja de exemplo

Ela vem no repositório e não precisa de `npm install`, só do Node 22.13 ou mais novo:

```bash
cd performance-pitstop/skills/performance-pitstop/evals/audita-e-ajusta-loja/files/loja
npm run seed
npm start
```

Abra essa pasta no Claude Code e peça uma geral. Para medir sem IA nenhuma, deixe a loja ligada e, em outro terminal, na pasta onde você baixou o repositório, rode:

```bash
node performance-pitstop/skills/performance-pitstop/scripts/celular.mjs http://localhost:4310/ --peso
```

```text
rodada 1: requisições 33 · chamadas de API 5 · nós no DOM 9123 · imagens 28643.9 KB · JavaScript 1.8 KB · total transferido 29680.8 KB
  repetidas: /api/usuario 2x
  em fila: /api/usuario → /api/resumo → /api/pedidos → /api/produtos
```

São 28 MB de fotos numa tela só, uma chamada repetida e quatro em fila. Troque o endereço pelo do seu app em `localhost`.

## Por dentro

```text
skills/performance-pitstop/
├── SKILL.md            o método, em uma página: o Claude lê primeiro
├── references/         o guia de cada ajuste, por área: lido só quando precisa
├── scripts/
│   ├── varredura.py    procura sinais no código, com arquivo e linha
│   ├── pitstop.py      mede rotas, compara, registra e escreve o relatório
│   ├── celular.mjs     simula o celular lento no Chrome ou Edge
│   └── navegador.js    mede uma tela com login, colado no console
├── assets/             o catálogo dos 31 ajustes
└── evals/              a loja de exemplo e os critérios do teste
```

<details>
<summary><b>In English</b></summary>

<br>

**Performance Pitstop** is a Claude Code skill that audits a web app against 31 speed fixes (UI, network, API, server, database and measurement), measures it on a simulated slow phone, and applies one fix at a time with before and after numbers. The files are in Portuguese, but Claude answers in your language: just ask "make my app faster". Install it with the commands [above](#instalar).

</details>

## Participe

Usou no seu app? [Conte como foi](https://github.com/lucasmnzs/performance-pitstop/issues/new/choose), mesmo que o resultado tenha sido ruim. Para propor mudanças, veja [como contribuir](CONTRIBUTING.md).

## Créditos

A lista dos 31 ajustes e o método de aplicar um por vez, medindo, vêm de um vídeo de **euluccapolizeli** no Instagram, "31 ajustes de velocidade pra pedir pro Claude" (29/12/2026). Os guias, os scripts e os testes foram feitos para esta skill. Onze ajustes não tinham prioridade clara no material de origem e foram classificados aqui.

Feito por [Lucas Menezes](https://github.com/lucasmnzs). Licença [MIT](LICENSE).
