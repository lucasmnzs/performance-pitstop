#!/usr/bin/env python3
"""Varredura estática dos 31 ajustes da skill performance-pitstop. Só biblioteca padrão.

Lê o código e aponta SINAIS com arquivo e linha. Sinal não é veredito: quem
decide se o ajuste está feito, falta ou não se aplica é quem abre o arquivo.

Só leitura. Não abre .env (só os modelos .env.example) e mascara credenciais
que apareçam nos trechos.

Uso: python varredura.py [raiz] [--json saida.json] [--max 6]
"""
import argparse
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
IGNORAR = {"node_modules", ".git", ".next", ".nuxt", ".svelte-kit", ".output", ".astro", "dist", "build", "out",
           "coverage", "vendor", "venv", ".venv", "env", "__pycache__", ".turbo", ".vercel", ".netlify", ".cache",
           ".idea", ".vscode", "target", ".pytest_cache", ".mypy_cache", "site-packages", ".claude", "bower_components"}
JS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".astro"}
PY = {".py"}
MARCACAO = {".html", ".htm", ".vue", ".svelte", ".astro", ".jsx", ".tsx", ".js", ".ts", ".ejs", ".hbs", ".njk",
            ".jinja", ".jinja2", ".j2", ".php", ".erb", ".twig"}
ESTILO = {".css", ".scss", ".sass", ".less"}
CONFIG = {".json", ".yml", ".yaml", ".toml", ".conf", ".cfg", ".ini", ".tf"}
OUTROS = {".sql", ".prisma", ".php", ".rb", ".go", ".java", ".kt", ".cs", ".graphql"}
LER = JS | PY | MARCACAO | ESTILO | CONFIG | OUTROS
SEM_EXT = {"Dockerfile", "Procfile", "Caddyfile", "nginx.conf", "_headers", ".htaccess", "requirements.txt", ".env.example",
           ".env.sample"}
TRAVAS = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "composer.lock", "poetry.lock", "uv.lock", "bun.lock"}
TESTE = re.compile(r"(^|/)(tests?|__tests__|e2e|cypress|playwright|fixtures|mocks?|__mocks__|stories|seeds?)(/|$)"
                   r"|\.(test|spec|stories|cy)\.|(^|/)(test_|seed)[^/]*\.|_test\.", re.I)
SO_TESTE = re.compile(r"(^|/)(tests?|__tests__|e2e|fixtures|mocks?|__mocks__)(/|$)|\.(test|spec|stories|cy)\.", re.I)
FERRAMENTA = re.compile(r"^(@types/|@eslint|eslint|prettier|typescript$|tailwindcss|@tailwindcss/|postcss|autoprefixer|vite$|@vitejs/"
                        r"|webpack|babel|@babel/|jest|vitest|husky|lint-staged|nodemon|ts-node|tsx$|concurrently|turbo$|react-dom$"
                        r"|next$|sharp$|prisma$|cross-env|rimraf|@playwright|playwright$|sass$|less$|tslib$|server-only$|client-only$)")
PESADAS = {
    "moment": "traz todos os idiomas; troque por Intl, dayjs ou date-fns",
    "lodash": "importado inteiro não é cortado no build; use lodash-es, import por função ou o nativo",
    "aws-sdk": "v2 inteira; a v3 é modular (@aws-sdk/client-*)",
    "jquery": "confirme se ainda é necessário",
    "faker": "dados falsos não vão para produção", "@faker-js/faker": "dados falsos não vão para produção",
    "xlsx": "carregue só ao exportar (22)", "pdfjs-dist": "carregue só ao abrir o PDF (22)",
    "jspdf": "carregue só ao gerar o PDF (22)", "html2canvas": "carregue só ao usar (22)",
    "monaco-editor": "carregue só na tela do editor (22)", "@monaco-editor/react": "carregue só na tela do editor (22)",
    "three": "carregue só na tela 3D (22)", "mapbox-gl": "carregue só na tela do mapa (22)",
    "leaflet": "carregue só na tela do mapa (22)", "echarts": "importe por módulo e sob demanda (22)",
    "plotly.js": "vários MB; use a versão parcial e sob demanda (22)", "react-plotly.js": "vários MB; sob demanda (22)",
    "highlight.js": "registre só as linguagens usadas", "react-syntax-highlighter": "use a versão light",
    "@mui/icons-material": "importe ícone por caminho, não do índice", "core-js": "confirme se os navegadores-alvo precisam",
}


def mascarar(txt):
    txt = re.sub(r"://[^:/\s'\"`@]+:[^@\s'\"`]+@", "://***:***@", txt)
    txt = re.sub(r"\beyJ[\w-]{10,}\.[\w-]+(\.[\w-]+)?", "***jwt***", txt)
    txt = re.sub(r"\b(sk|pk|rk|ghp|gho|xox[abp]|AKIA|AIza)[-_]?[\w-]{12,}", r"\1***", txt)
    return re.sub(r"((?:senha|password|secret|token|api_?key)\s*[:=]\s*['\"])[^'\"]{4,}", r"\1***", txt, flags=re.I)


class Projeto:
    def __init__(self, raiz):
        self.raiz = Path(raiz).resolve()
        self.arqs, self.imagens, self.fontes = {}, [], []
        self.nomes = set()
        for pasta, dirs, nomes in os.walk(self.raiz):
            dirs[:] = [d for d in dirs if d not in IGNORAR]
            for n in nomes:
                p = Path(pasta) / n
                rel = p.relative_to(self.raiz).as_posix()
                ext = p.suffix.lower()
                try:
                    tam = p.stat().st_size
                except OSError:
                    continue
                if n.startswith(".env") and n not in SEM_EXT:
                    continue
                self.nomes.add(rel)
                if ext in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".bmp"}:
                    self.imagens.append((tam, rel, ext))
                    continue
                if ext in {".woff2", ".woff", ".ttf", ".otf", ".eot"}:
                    self.fontes.append((tam, rel, ext))
                    continue
                if n in TRAVAS or n.endswith((".min.js", ".min.css", ".map")) or tam > 1_000_000:
                    continue
                if ext in LER or n in SEM_EXT or n.startswith("Dockerfile"):
                    try:
                        self.arqs[rel] = p.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        continue

    def de(self, exts, com_testes=False):
        for rel, txt in self.arqs.items():
            if (exts is None or Path(rel).suffix.lower() in exts) and (com_testes or not TESTE.search(rel)):
                yield rel, txt

    @staticmethod
    def linha(txt, pos):
        return txt.count("\n", 0, pos) + 1

    @staticmethod
    def trecho(txt, pos):
        ini = txt.rfind("\n", 0, pos) + 1
        fim = txt.find("\n", pos)
        t = mascarar(txt[ini:fim if fim >= 0 else len(txt)].strip())
        return t if len(t) <= 140 else t[:137] + "..."

    @staticmethod
    def comentario(rel, txt, pos):
        ini = txt.rfind("\n", 0, pos) + 1
        ant = txt[ini:pos].lstrip()
        ext = Path(rel).suffix.lower()
        if ext in PY | {".yml", ".yaml", ".toml", ".rb"} or Path(rel).name in SEM_EXT:
            return ant.startswith("#")
        if ext == ".sql":
            return ant.startswith("--")
        return ant.startswith(("//", "/*", "* ", "<!--", "{/*"))

    def achar(self, padrao, exts=None, flags=0, com_testes=False):
        rx = re.compile(padrao, flags)
        for rel, txt in self.de(exts, com_testes):
            for m in rx.finditer(txt):
                if not self.comentario(rel, txt, m.start()):
                    yield rel, txt, m


def par(txt, pos, limite=6000):
    """Conteúdo entre o ( ou { em pos e o fechamento correspondente, pulando strings simples."""
    abre = txt[pos]
    fecha = {"(": ")", "{": "}", "[": "]"}[abre]
    nivel, i, aspas = 0, pos, None
    fim = min(len(txt), pos + limite)
    while i < fim:
        c = txt[i]
        if aspas:
            if c == "\\":
                i += 1
            elif c == aspas or (c == "\n" and aspas != "`"):
                aspas = None
        elif c in "'\"`":
            aspas = c
        elif c == abre:
            nivel += 1
        elif c == fecha:
            nivel -= 1
            if nivel == 0:
                return txt[pos + 1:i], i + 1
        i += 1
    return txt[pos + 1:fim], fim


def instrucao(txt, pos, limite=900):
    """Do pos até o fim da instrução: ; ou quebra de linha, a menos que a próxima linha continue com ponto."""
    i, fim = pos, min(len(txt), pos + limite)
    while i < fim:
        c = txt[i]
        if c in "([{":
            _, i = par(txt, i)
            continue
        if c in ";)]}" or (c == "\n" and not re.match(r"\s*\??\.", txt[i:i + 80])):
            break
        i += 1
    return txt[pos:min(i, len(txt))]


class Varredura:
    def __init__(self, projeto):
        self.p = projeto
        self.sinais = defaultdict(lambda: {"a_favor": [], "suspeito": [], "notas": []})
        self.pacotes = {}
        for rel, txt in projeto.arqs.items():
            if Path(rel).name == "package.json":
                try:
                    self.pacotes[rel] = json.loads(txt)
                except ValueError:
                    self.sinais["11"]["notas"].append(f"{rel} não é JSON válido")
        self.deps = set()
        for d in self.pacotes.values():
            for k in ("dependencies", "devDependencies"):
                self.deps |= set(d.get(k) or {})
        self.py = " ".join(t.lower() for r, t in projeto.arqs.items()
                           if Path(r).name in ("requirements.txt", "pyproject.toml", "Pipfile"))
        self.py_import = set()
        for _, _, m in projeto.achar(r"^\s*(?:from|import)\s+([a-zA-Z_]\w*)", PY, re.M):
            self.py_import.add(m.group(1).lower())

    # ---- registro de sinais
    def add(self, item, tipo, rel, txt, pos, msg):
        lst = self.sinais[item][tipo]
        reg = {"onde": f"{rel}:{self.p.linha(txt, pos)}", "msg": msg, "trecho": self.p.trecho(txt, pos)}
        if not any(r["onde"] == reg["onde"] and r["msg"] == msg for r in lst):
            lst.append(reg)

    def nota(self, item, msg):
        if msg not in self.sinais[item]["notas"]:
            self.sinais[item]["notas"].append(msg)

    def regra(self, item, tipo, padrao, exts, msg, flags=0):
        for rel, txt, m in self.p.achar(padrao, exts, flags):
            self.add(item, tipo, rel, txt, m.start(), msg)

    def tem(self, *nomes):
        return sorted(d for d in self.deps if any(d == n or (n.endswith("*") and d.startswith(n[:-1])) for n in nomes))

    def tem_py(self, *nomes):
        return sorted(n for n in nomes if n.lower() in self.py_import or re.search(rf"\b{re.escape(n.lower())}\b", self.py))

    def pacote(self, item, nomes, msg, py=()):
        achou = self.tem(*nomes) + self.tem_py(*py)
        if achou:
            self.nota(item, f"{msg}: {', '.join(achou)}")
        return achou

    # ---- pilha
    def pilha(self):
        s = []
        mapa = [("Next.js", ["next"]), ("React", ["react"]), ("Vite", ["vite"]), ("Vue", ["vue"]), ("Nuxt", ["nuxt"]),
                ("Svelte", ["svelte"]), ("Astro", ["astro"]), ("Angular", ["@angular/core"]), ("Remix/React Router", ["@remix-run/react", "react-router"]),
                ("Express", ["express"]), ("Fastify", ["fastify"]), ("NestJS", ["@nestjs/core"]), ("Hono", ["hono"]),
                ("Prisma", ["@prisma/client", "prisma"]), ("Drizzle", ["drizzle-orm"]), ("Supabase", ["@supabase/supabase-js", "@supabase/ssr"]),
                ("Mongoose", ["mongoose"]), ("Firebase", ["firebase", "firebase-admin"]), ("React Native/Expo", ["react-native", "expo"]),
                ("Electron", ["electron"]), ("IA (JS)", ["ai", "openai", "@anthropic-ai/sdk", "@google/genai", "langchain"])]
        s += [nome for nome, ds in mapa if self.tem(*ds)]
        s += [n for n, k in (("Django", "django"), ("FastAPI", "fastapi"), ("Flask", "flask"), ("Streamlit", "streamlit"),
                             ("SQLAlchemy", "sqlalchemy"), ("IA (Python)", "anthropic"), ("IA (Python)", "openai")) if self.tem_py(k)]
        for nome, arq in (("Vercel", "vercel.json"), ("Netlify", "netlify.toml"), ("Fly.io", "fly.toml"), ("Render", "render.yaml"),
                          ("Docker Compose", "docker-compose.yml"), ("Docker Compose", "compose.yaml"), ("Cloudflare", "wrangler.toml")):
            if any(Path(n).name == arq for n in self.p.nomes):
                s.append(nome)
        if any(Path(n).name.startswith("Dockerfile") for n in self.p.nomes):
            s.append("Docker")
        return list(dict.fromkeys(s))

    # ---- itens
    def percepcao(self):
        self.regra("01", "a_favor", r"\bSkeleton\b|animate-pulse|skeleton(?=[-_\s\"'])", MARCACAO | ESTILO, "esqueleto de carregamento")
        for n in self.p.nomes:
            if re.search(r"(^|/)loading\.(tsx|jsx|js)$", n):
                self.sinais["01"]["a_favor"].append({"onde": n, "msg": "loading.* do Next", "trecho": ""})
        self.regra("01", "suspeito", r">\s*(Carregando|Loading|Aguarde)\b[^<]{0,20}<|<(Spinner|Loader2?|CircularProgress)\b|['\"](Carregando|Loading)\.{0,3}['\"]",
                   MARCACAO, "espera com texto ou spinner")
        ia = r"\.messages\.create\(|\.chat\.completions\.create\(|\.responses\.create\(|\bgenerateText\(|\bgenerateObject\("
        for rel, txt, m in self.p.achar(ia, JS | PY):
            args, _ = par(txt, m.end() - 1)
            if re.search(r"\bstream\s*[:=]\s*(true|True)", args):
                self.add("13", "a_favor", rel, txt, m.start(), "chamada de IA com streaming")
            else:
                self.add("13", "suspeito", rel, txt, m.start(), "chamada de IA sem streaming (só importa se a pessoa espera a resposta na tela)")
        self.regra("13", "a_favor", r"\bstreamText\(|\.messages\.stream\(|write_stream\(|StreamingResponse\(|text/event-stream", JS | PY, "streaming")
        self.regra("14", "a_favor", r"\buseOptimistic\(|\bonMutate\b|optimisticData|optimisticUpdate", JS, "atualização otimista")
        n = sum(1 for _ in self.p.achar(r"\buseMutation\(|method:\s*['\"](POST|PUT|PATCH|DELETE)['\"]", JS))
        if n:
            self.nota("14", f"{n} ponto(s) de escrita no front: veja quais são frequentes, reversíveis e com espera visível")

    def imagens(self):
        pesadas = sorted((i for i in self.p.imagens if i[2] in {".png", ".jpg", ".jpeg", ".gif", ".bmp"} and i[0] > 100_000), reverse=True)
        for tam, rel, _ in pesadas:
            self.sinais["02"]["suspeito"].append({"onde": rel, "msg": f"{tam / 1024:.0f} KB em formato antigo", "trecho": ""})
        if pesadas:
            self.nota("02", f"{len(pesadas)} imagem(ns) antiga(s) acima de 100 KB, somando {sum(i[0] for i in pesadas) / 1048576:.1f} MB")
        modernas = [i for i in self.p.imagens if i[2] in {".webp", ".avif"}]
        if modernas:
            self.nota("02", f"{len(modernas)} arquivo(s) em WebP/AVIF")
        self.regra("02", "a_favor", r"from\s+['\"]next/image['\"]|srcset=|srcSet=|<picture\b|image/avif|vite-imagetools", None, "imagem adaptável")
        for rel, txt, m in self.p.achar(r"<img\b", MARCACAO, re.I):
            tag = txt[m.start():m.start() + 700]
            tag = tag[:(tag.find(">") + 1) or None] if "=>" not in tag[:tag.find(">") + 1] else tag[:400]
            if not re.search(r"loading\s*=|fetchpriority", tag, re.I):
                self.add("15", "suspeito", rel, txt, m.start(), "<img> sem loading (certo se for a imagem principal da primeira tela)")
            elif re.search(r"loading\s*=\s*\{?['\"]lazy", tag, re.I):
                self.add("15", "a_favor", rel, txt, m.start(), "loading=lazy")
            if not re.search(r"\bwidth\s*=", tag, re.I) and "aspect" not in tag:
                self.nota("15", f"<img> sem largura/altura declarada em {rel}:{self.p.linha(txt, m.start())} (risco de pulo de layout)")
        self.regra("15", "a_favor", r"IntersectionObserver", JS, "carregamento por visibilidade")

    def tela(self):
        self.pacote("23", ["@tanstack/react-virtual", "@tanstack/vue-virtual", "react-window", "react-virtuoso", "react-virtualized", "@shopify/flash-list"],
                    "biblioteca de lista virtual instalada")
        self.regra("23", "a_favor", r"content-visibility|useVirtualizer\(", JS | ESTILO, "renderização só do visível")
        self.regra("26", "suspeito", r"\.Provider\s+value=\{\{", JS, "Context recria o objeto a cada render")
        self.regra("26", "suspeito", r"key=\{(Math\.random\(\)|crypto\.randomUUID\(\)|uuid\w*\(\))\}", JS, "key nova a cada render remonta o item")
        self.regra("26", "a_favor", r"reactCompiler\s*:\s*(true|\{)|babel-plugin-react-compiler", None, "React Compiler ligado")
        if self.tem("babel-plugin-react-compiler"):
            self.nota("26", "babel-plugin-react-compiler instalado: confirme se está ligado na configuração")
        self.regra("26", "a_favor", r"@st\.fragment|st\.form\(", PY, "Streamlit rerodando só uma parte")
        for rel, txt, m in self.p.achar(r"(?:https?:)?//(fonts\.(?:googleapis|gstatic)\.com|use\.typekit\.net)[^'\"\s)>]*", None):
            pesos = sum(len(x.split(";")) for x in re.findall(r"wght@([\d;,.]+)", m.group(0)))
            if m.group(1) != "fonts.gstatic.com" or "font" in m.group(0)[24:]:
                self.add("29", "suspeito", rel, txt, m.start(), "fonte vinda de terceiro" + (f", {pesos} pesos pedidos" if pesos > 1 else ""))
        self.regra("29", "a_favor", r"next/font/|@fontsource", None, "fonte no próprio site")
        antigas = [f for f in self.p.fontes if f[2] in {".ttf", ".otf", ".eot"}]
        if self.p.fontes:
            self.nota("29", f"{len(self.p.fontes)} arquivo(s) de fonte no projeto, {sum(f[0] for f in self.p.fontes) / 1024:.0f} KB"
                            + (f"; {len(antigas)} em ttf/otf (converta para woff2)" if antigas else ""))
        for rel, txt, m in self.p.achar(r"@font-face\s*\{", ESTILO | MARCACAO):
            corpo, _ = par(txt, m.end() - 1)
            if "font-display" not in corpo:
                self.add("29", "suspeito", rel, txt, m.start(), "@font-face sem font-display")

    def rede(self):
        for n in self.p.nomes:
            if Path(n).name in ("vercel.json", "netlify.toml", "wrangler.toml", "wrangler.jsonc", "firebase.json"):
                self.nota("06", f"{n}: a plataforma costuma ter CDN própria; confirme no cabeçalho em produção")
        self.regra("06", "a_favor", r"cloudfront|cdn\.jsdelivr|assetPrefix|CDN_URL|b-cdn\.net", None, "uso de CDN", re.I)
        self.regra("09", "a_favor", r"\bcompression\(|@fastify/compress|GZipMiddleware|BrotliMiddleware|CompressMiddleware|^\s*(gzip|brotli)\s+on|encode\s+(gzip|zstd|br)|vite-plugin-compression",
                   None, "compressão configurada", re.M)
        self.regra("09", "suspeito", r"compress\s*:\s*false", JS, "compressão do Next desligada")
        self.nota("09", "a resposta certa vem do cabeçalho content-encoding (pitstop.py medir)")
        self.regra("27", "a_favor", r"max-age=31536000|immutable|maxAge:\s*['\"]?(1y|365d|31536000)", None, "cache longo de estáticos")
        for rel, txt, m in self.p.achar(r"express\.static\(", JS):
            if not re.search(r"maxAge|setHeaders", par(txt, m.end() - 1)[0]):
                self.add("27", "suspeito", rel, txt, m.start(), "express.static sem maxAge")
        self.dependencias()
        paginas = [(r, t) for r, t in self.p.de(JS) if re.search(r"(^|/)(app|pages)/(.*/)?(page|layout|index)\.(tsx|jsx|js)$", r)]
        for rel, txt in paginas:
            m = re.match(r"\s*['\"]use client['\"]", txt)
            if m:
                self.add("20", "suspeito", rel, txt, m.end() - 5, "página inteira no cliente ('use client')")
        self.regra("20", "suspeito", r"dynamic\s*=\s*['\"]force-dynamic['\"]", JS, "rota forçada a dinâmica")
        self.regra("20", "a_favor", r"generateStaticParams|getStaticProps|getServerSideProps|['\"]use cache['\"]|export\s+const\s+revalidate", JS, "render no servidor ou no build")
        if self.tem("vite") and self.tem("react", "vue", "svelte") and not self.tem("next", "nuxt", "astro", "@remix-run/react", "@sveltejs/kit"):
            self.nota("20", "SPA: o HTML chega vazio. Importa em página pública; em painel com login costuma ser aceitável")
        for rel, txt, m in self.p.achar(r"<script\b[^>]*\bsrc\s*=\s*['\"](https?:)?//[^'\"]+['\"][^>]*>", MARCACAO):
            if re.search(r"\b(async|defer)\b|type\s*=\s*['\"]module", m.group(0), re.I):
                self.add("21", "a_favor", rel, txt, m.start(), "script de terceiro com async/defer")
            else:
                self.add("21", "suspeito", rel, txt, m.start(), "script de terceiro que bloqueia a página")
        self.regra("21", "suspeito", r"strategy=\{?['\"]beforeInteractive", JS, "next/script antes da página")
        self.regra("21", "a_favor", r"strategy=\{?['\"](lazyOnload|afterInteractive|worker)", JS, "next/script depois da página")
        self.regra("22", "a_favor", r"\blazy\(\s*(async\s*)?\(\)\s*=>\s*import\(|next/dynamic|defineAsyncComponent\(|loadable\(", JS, "carregamento sob demanda")
        for rel, txt in self.p.de(JS):
            m = re.search(r"<Route\b|createBrowserRouter\(|createRoutesFromElements\(|createRouter\(", txt)
            if m and not re.search(r"\blazy\(|import\(", txt):
                n = len(re.findall(r"^import\s+.*from\s+['\"][^'\"]*(pages?|views?|screens?|routes?)/", txt, re.M))
                if n >= 3:
                    self.add("22", "suspeito", rel, txt, m.start(), f"rotas com {n} páginas importadas de uma vez")
        if self.tem("next"):
            self.nota("22", "o Next já divide por rota: procure componente pesado carregado na abertura")

    def dependencias(self):
        for rel, dados in self.pacotes.items():
            pasta = Path(rel).parent.as_posix()
            pasta = "" if pasta == "." else pasta + "/"
            usados, config = set(), json.dumps(dados.get("scripts") or {})
            for r, t in self.p.de(JS | ESTILO | MARCACAO, com_testes=True):
                if not r.startswith(pasta):
                    continue
                for m in re.finditer(r"(?:from|import|require\(|import\(|@import|@plugin)\s*['\"]([^'\"./][^'\"]*)['\"]", t):
                    partes = m.group(1).split("/")
                    usados.add("/".join(partes[:2]) if partes[0].startswith("@") else partes[0])
                if re.search(r"\.config\.|\.rc", r):
                    config += t
            for dep in sorted(dados.get("dependencies") or {}):
                pos = max(self.p.arqs[rel].find(f'"{dep}"'), 0)
                if dep not in usados and dep not in config and not FERRAMENTA.search(dep):
                    self.add("11", "suspeito", rel, self.p.arqs[rel], pos, f"{dep}: sem import no código (confirme com knip antes de remover)")
                elif dep in PESADAS:
                    self.add("11", "suspeito", rel, self.p.arqs[rel], pos, f"{dep} é pesada: {PESADAS[dep]}")
        self.regra("11", "suspeito", r"import\s+(?:_|\{[^}]*\}|\w+)\s+from\s+['\"]lodash['\"]", JS, "lodash inteiro no pacote")

    def api(self):
        self.pacote("03", ["@tanstack/react-query", "@tanstack/vue-query", "swr", "@apollo/client", "@trpc/react-query", "@reduxjs/toolkit"],
                    "biblioteca que junta chamadas iguais")
        chamadas = defaultdict(list)
        for rel, txt, m in self.p.achar(r"(?:\bfetch|axios(?:\.get)?|api\.get|\$fetch|ky\.get)\(\s*['\"`]([^'\"`?]+)", JS | {".html"}):
            if not re.search(r"method:\s*['\"](POST|PUT|PATCH|DELETE)", par(txt, txt.index("(", m.start()))[0]):
                chamadas[re.sub(r"\$\{[^}]*\}", "{}", m.group(1))].append((rel, txt, m.start()))
        for rel, txt, m in self.p.achar(r"([\w.$]+)\(\s*['\"`](/(?:api|trpc|graphql|rest|v\d+)/[^'\"`?]*)", JS | {".html"}):
            if re.search(r"^(app|router|server|fastify|api|route[rs]?)\.|fetch$|axios|\.(startsWith|includes|test|match|push|replace)$|^(it|describe|test)$", m.group(1)):
                continue
            chamadas[re.sub(r"\$\{[^}]*\}", "{}", m.group(2))].append((rel, txt, m.start()))
        for url, locais in chamadas.items():
            if len(locais) > 1:
                for rel, txt, pos in locais:
                    self.add("03", "suspeito", rel, txt, pos, f"{url} é buscado em {len(locais)} lugares (problema só se for na mesma tela)")
        self.regra("04", "a_favor", r"debounce", JS | {".html"}, "debounce", re.I)
        for rel, txt in self.p.de(MARCACAO):
            if re.search(r"debounce|clearTimeout", txt, re.I) or not re.search(r"busca|search|filtro|autocomplete|pesquis", txt, re.I):
                continue
            if re.search(r"fetch\(|axios|supabase|useQuery|router\.(push|replace)|setSearchParams", txt):
                m = re.search(r"onChange=|onInput=|oninput=|onkeyup=|addEventListener\(\s*['\"](input|keyup)|v-model|bind:value", txt)
                if m:
                    self.add("04", "suspeito", rel, txt, m.start(), "campo de busca que dispara chamada sem debounce no arquivo")
        for rel, txt, m in self.p.achar(r"\.findMany\(|\.find\(\s*(\{\s*\})?\s*\)|\.findAll\(", JS):
            args = par(txt, txt.index("(", m.start()))[0]
            enc = instrucao(txt, m.start())
            if not re.search(r"\btake\b|\blimit\b|\bfirst\b", args) and ".limit(" not in enc:
                self.add("05", "suspeito", rel, txt, m.start(), "listagem sem limite")
        for rel, txt, m in self.p.achar(r"\.from\(\s*['\"`]\w+['\"`]\s*\)\s*\.select\(", JS | PY):
            enc = instrucao(txt, m.start())
            if not re.search(r"\.(limit|range|single|maybeSingle|maybe_single)\(|head:\s*true", enc):
                self.add("05", "suspeito", rel, txt, m.start(), "consulta Supabase sem limit/range (o padrão corta em 1000 linhas sem avisar)")
        self.regra("05", "suspeito", r"\.objects\.all\(\)(?!\s*\[)|\.query\([^)]*\)\.all\(\)", PY, "busca a tabela inteira")
        for rel, txt, m in self.p.achar(r"\bSELECT\b(?=[\s\S]{1,600}?\bFROM\b)", JS | PY | {".php", ".rb", ".go", ".java", ".cs"}):
            fim = re.search(r"['\"`;]", txt[m.start():m.start() + 1500])
            sql = txt[m.start():m.start() + (fim.start() if fim else 1500)]
            if re.match(r"SELECT\s+(\w+\.)?\*", sql):
                self.add("24", "suspeito", rel, txt, m.start(), "SELECT *")
            if not re.search(r"\bLIMIT\b|\bCOUNT\(|\bSUM\(|\bWHERE\s+(\w+\.)?id\s*=|\bFETCH\s+FIRST|\bTOP\b", sql, re.I):
                self.add("05", "suspeito", rel, txt, m.start(), "SELECT sem LIMIT")
        self.regra("05", "a_favor", r"\btake:\s*\w+|\.range\(|\.limit\(|\bLIMIT\s+[\$?:%\d]|useInfiniteQuery|Paginator\(|LimitOffsetPagination|cursor:\s*\{", JS | PY, "paginação ou limite")
        self.prazos()
        self.paralelo()

    def prazos(self):
        for rel, txt, m in self.p.achar(r"\brequests\.(get|post|put|patch|delete|request)\(", PY):
            ok = "timeout" in par(txt, m.end() - 1)[0]
            self.add("12", "a_favor" if ok else "suspeito", rel, txt, m.start(),
                     "requests com timeout" if ok else "requests sem timeout (espera para sempre)")
        for rel, txt, m in self.p.achar(r"\bfetch\(\s*(['\"`]https?://|`?\$?\{?\s*(process\.env|[A-Z_]{4,}))", JS):
            args = par(txt, txt.index("(", m.start()))[0]
            if "localhost" in args[:60]:
                continue
            ok = "signal" in args
            self.add("12", "a_favor" if ok else "suspeito", rel, txt, m.start(),
                     "fetch externo com signal" if ok else "fetch externo sem tempo limite")
        for rel, txt, m in self.p.achar(r"\baxios\.create\(", JS):
            ok = "timeout" in par(txt, m.end() - 1)[0]
            self.add("12", "a_favor" if ok else "suspeito", rel, txt, m.start(), "axios.create com timeout" if ok else "axios sem timeout (o padrão é esperar sempre)")
        for rel, txt, m in self.p.achar(r"\bnew\s+(OpenAI|Anthropic|GoogleGenAI)\(|\b(OpenAI|Anthropic)\(", JS | PY):
            if "timeout" not in par(txt, m.end() - 1)[0]:
                self.add("12", "suspeito", rel, txt, m.start(), "cliente de IA sem timeout (o padrão dos SDKs é de minutos)")
        self.regra("12", "a_favor", r"AbortSignal\.timeout\(|httpx\.Timeout\(", JS | PY, "tempo limite")

    def paralelo(self):
        rx = re.compile(r"^[ \t]*(?:(?:const|let|var)\s+)?(\{[^}=]*\}|\[[^\]=]*\]|\w+)(?:\s*:\s*[^=\n]+)?\s*=\s*await\s+", re.M)
        barato = re.compile(r"^((\w+\.)?(json|text|formData|cookies|headers|auth|getServerSession|createClient|connect|getUser)\(|(props\.)?(params|searchParams)\b|import\()")
        for rel, txt in self.p.de(JS | PY):
            ant = None
            for m in rx.finditer(txt):
                if self.p.comentario(rel, txt, m.end()):
                    continue
                corpo = instrucao(txt, m.end())
                fim = m.end() + len(corpo)
                nomes = re.findall(r"\w+", m.group(1))
                if barato.search(corpo.strip()):
                    ant = None
                    continue
                if ant and m.start() >= ant[0] and re.fullmatch(r"[\s;]*(//[^\n]*\s*)*", txt[ant[0]:m.start()]) \
                        and not any(re.search(rf"\b{re.escape(n)}\b", corpo) for n in ant[1]):
                    self.add("16", "suspeito", rel, txt, m.end(), "espera a linha anterior sem usar o resultado dela")
                    nomes = nomes + ant[1]
                ant = (fim, nomes)
        for rel, txt, m in self.p.achar(r"(?:^[ \t]*await\s+[\w.]+\([^;\n]*\);?[ \t]*\n){3,}", JS | PY, re.M):
            n = m.group(0).count("await ")
            self.add("16", "suspeito", rel, txt, m.start() + len(m.group(0)) - len(m.group(0).lstrip()), f"{n} esperas seguidas sem usar o resultado (confirme se a ordem importa)")
        self.regra("16", "a_favor", r"Promise\.all(Settled)?\(|asyncio\.(gather|TaskGroup)\(|useQueries\(", JS | PY, "chamadas em paralelo")

    def servidor(self):
        filas = self.pacote("07", ["bullmq", "bull", "bee-queue", "pg-boss", "inngest", "@trigger.dev/sdk", "@upstash/qstash", "agenda", "graphile-worker"],
                            "fila instalada", py=["celery", "rq", "dramatiq", "arq", "huey"])
        self.regra("07", "a_favor", r"\bwaitUntil\(|\bafter\(\s*(async\s*)?\(|BackgroundTasks\b|\.delay\(|pgmq", JS | PY, "trabalho depois da resposta")
        lentas = r"sendMail\(|resend\.emails\.send\(|sgMail\.send\(|puppeteer\.launch\(|chromium\.launch\(|new\s+PDFDocument\(|jsPDF\(|\bsharp\(|smtplib\.|weasyprint|pdfkit|ffmpeg|reportlab"
        for rel, txt, m in self.p.achar(lentas, JS | PY):
            if re.search(r"job|worker|queue|fila|task|script", rel, re.I):
                self.add("07", "a_favor", rel, txt, m.start(), "tarefa lenta fora da rota")
            else:
                self.add("07", "suspeito", rel, txt, m.start(), "tarefa lenta: veja se roda dentro da requisição" + ("" if not filas else " mesmo havendo fila"))
        self.pacote("10", ["redis", "ioredis", "@upstash/redis", "@vercel/kv", "lru-cache", "node-cache", "keyv"], "cache instalado", py=["redis", "cachetools", "aiocache"])
        self.regra("10", "a_favor", r"unstable_cache\(|['\"]use cache['\"]|@st\.cache_(data|resource)|@lru_cache|@cache_page|cache\.(get|set)\(|setex\(", JS | PY, "cache no servidor")
        self.regra("10", "suspeito", r"@st\.cache_data\s*$|@st\.cache_data\(\s*\)", PY, "st.cache_data sem ttl: o dado nunca vence", re.M)
        for rel, txt, m in self.p.achar(r"['\"]?(regions?|primary_region)['\"]?\s*[:=]\s*(\[[^\]]*\]|['\"][\w-]+['\"]|[a-z]{2,}-?[\w-]*)", CONFIG | JS):
            if Path(rel).name in ("vercel.json", "fly.toml", "render.yaml", "serverless.yml", "netlify.toml") or "preferredRegion" in txt[max(0, m.start() - 12):m.end()]:
                self.add("19", "a_favor", rel, txt, m.start(), "região do servidor declarada (compare com a do banco)")
        self.regra("19", "suspeito", r"preferredRegion|runtime\s*=\s*['\"]edge['\"]", JS, "roda na borda: perto do usuário, talvez longe do banco")
        if any(Path(n).name == "vercel.json" for n in self.p.nomes) or self.tem("next"):
            if not self.sinais["19"]["a_favor"]:
                self.nota("19", "sem região declarada: projeto novo na Vercel roda em iad1 (Washington). Confirme onde está o banco")
        self.regra("28", "a_favor", r"['\"`/](healthz?|readyz?|livez?|health-?check)['\"`/]|livenessProbe|readinessProbe|HEALTHCHECK|replicas:\s*[2-9]|min_machines_running", None, "health check ou réplicas", re.I)
        self.regra("28", "suspeito", r"multer\(\s*\{\s*dest:|diskStorage\(|MemoryStore|cron\.schedule\(", JS, "estado ou agenda presos a uma instância (impede escalar)")

    def banco(self):
        consulta_js = re.compile(r"(?:prisma|db|tx)\.\w+\.(?:find|count|aggregate)\w*\(|\.(?:query|execute|\$queryRaw)\w*\(|\.find(?:One|Unique|First|Many|ById|ByPk|All)\w*\("
                                 r"|\.from\(\s*['\"`]|\.prepare\(|\.(?:get|all)\(\s*\w+\.(?:id|\w*_id|\w+Id)\b|\bfetch\(|\baxios\b")
        for rel, txt, m in self.p.achar(r"\bfor\s*(?:await\s*)?\(|\bwhile\s*\(|\.(?:map|forEach|flatMap|reduce)\(\s*(?:async\s*)?(?:function\s*)?\(?[\w\s,{}\[\]:]*\)?\s*(?:=>)?\s*(?=\{|await\b)", JS):
            if m.group(0).lstrip().startswith(("for", "while")):
                pos = txt.index("(", m.start())
                _, i = par(txt, pos)
            else:
                i = m.end()
            while i < len(txt) and txt[i] in " \t\r\n":
                i += 1
            corpo = par(txt, i)[0] if i < len(txt) and txt[i] == "{" else txt[i:txt.find("\n", i)]
            ini = txt.find(corpo, i)
            for c in consulta_js.finditer(corpo):
                self.add("08", "suspeito", rel, txt, ini + c.start(), f"consulta dentro de laço (laço na linha {self.p.linha(txt, m.start())})")
        consulta_py = re.compile(r"\.execute\(|\.objects\.(get|filter|all|count)|session\.(query|get|scalar|scalars|exec)\(|requests\.(get|post)|\.table\(|\.from_\(|read_sql")
        for rel, txt, m in self.p.achar(r"^([ \t]*)(?:async\s+)?for\s+[^\n]+:\s*$", PY, re.M):
            recuo = len(m.group(1).expandtabs(4))
            corpo = []
            for ln in txt[m.end():m.end() + 4000].split("\n")[1:]:
                if ln.strip() and len(ln.expandtabs(4)) - len(ln.expandtabs(4).lstrip()) <= recuo:
                    break
                corpo.append(ln)
            c = consulta_py.search("\n".join(corpo))
            if c:
                self.add("08", "suspeito", rel, txt, txt.find(c.group(0), m.end()), f"consulta dentro de laço (laço na linha {self.p.linha(txt, m.start())})")
        self.regra("08", "a_favor", r"\binclude:\s*\{|selectinload\(|joinedload\(|select_related\(|prefetch_related\(|new\s+DataLoader\(|=\s*ANY\(", JS | PY, "consulta em lote ou relação carregada junto")
        self.regra("24", "suspeito", r"\.select\(\s*(['\"`]\*['\"`])?\s*\)", JS | PY, "select de todas as colunas")
        self.regra("24", "a_favor", r"\.only\(|\.values(_list)?\(|load_only\(|\bselect:\s*\{", JS | PY, "colunas escolhidas")
        self.conexoes()
        self.indices()

    def conexoes(self):
        self.regra("25", "a_favor", r"new\s+Pool\(|createPool\(|create_engine\(|ConnectionPool\(|create_pool\(|CONN_MAX_AGE|globalForPrisma|pgbouncer=true|:6543\b", None, "conexões reaproveitadas")
        self.regra("25", "suspeito", r"new\s+Client\(\s*(\{|process|['\"`]postgres)|mysql2?\.createConnection\(|psycopg2?\.connect\(|pymysql\.connect\(", JS | PY, "conexão avulsa: veja se abre uma por requisição")
        prismas = list(self.p.achar(r"new\s+PrismaClient\(", JS))
        if len(prismas) > 1:
            for rel, txt, m in prismas:
                self.add("25", "suspeito", rel, txt, m.start(), f"{len(prismas)} PrismaClient no projeto: cada um abre o próprio pool")
        if self.tem("@supabase/supabase-js") and not self.tem("pg", "postgres", "@prisma/client", "drizzle-orm"):
            self.nota("25", "supabase-js fala por HTTP e o pool é da plataforma: em geral não se aplica")

    def indices(self):
        fks, idx = {}, set()
        limpa = lambda s: s.strip().strip('"`[]').split(".")[-1].strip('"`[]').lower()
        for rel, txt in self.p.de({".sql", ".js", ".ts", ".py", ".mjs", ".php", ".rb"}, com_testes=True):
            if SO_TESTE.search(rel) or not re.search(r"CREATE\s+TABLE|CREATE\s+(UNIQUE\s+)?INDEX|FOREIGN\s+KEY", txt, re.I):
                continue
            for m in re.finditer(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"`\[\]]+)\s*\(", txt, re.I):
                tab, corpo = limpa(m.group(1)), par(txt, m.end() - 1, 20000)[0]
                for c in re.finditer(r"(?:^|,)\s*[\"`\[]?(\w+)[\"`\]]?\s+\w+[^,]*?\bREFERENCES\b", corpo, re.I):
                    if c.group(1).upper() not in ("CONSTRAINT", "FOREIGN"):
                        fks.setdefault((tab, c.group(1).lower()), (rel, txt, m.end() + c.start(1)))
                for c in re.finditer(r"FOREIGN\s+KEY\s*\(\s*[\"`\[]?(\w+)", corpo, re.I):
                    fks.setdefault((tab, c.group(1).lower()), (rel, txt, m.end() + c.start()))
                for c in re.finditer(r"(?:PRIMARY\s+KEY|UNIQUE)\s*\(\s*[\"`\[]?(\w+)", corpo, re.I):
                    idx.add((tab, c.group(1).lower()))
                for c in re.finditer(r"(?:^|,)\s*[\"`\[]?(\w+)[\"`\]]?\s+\w+[^,]*?\b(?:PRIMARY\s+KEY|UNIQUE)\b", corpo, re.I):
                    idx.add((tab, c.group(1).lower()))
            for m in re.finditer(r"ALTER\s+TABLE\s+(?:ONLY\s+)?([\w.\"`]+)[^;]*?FOREIGN\s+KEY\s*\(\s*[\"`]?(\w+)", txt, re.I):
                fks.setdefault((limpa(m.group(1)), m.group(2).lower()), (rel, txt, m.start()))
            for m in re.finditer(r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+[^;(]*?\bON\s+(?:ONLY\s+)?([\w.\"`]+)\s*(?:USING\s+\w+\s*)?\(\s*[\"`(]*(\w+)", txt, re.I):
                idx.add((limpa(m.group(1)), m.group(2).lower()))
                self.add("17", "a_favor", rel, txt, m.start(), "índice criado")
        for (tab, col), (rel, txt, pos) in fks.items():
            if (tab, col) not in idx:
                self.add("17", "suspeito", rel, txt, pos, f"chave estrangeira {tab}.{col} sem índice (Postgres e SQLite não criam sozinhos; MySQL cria)")
        for rel, txt in self.p.de({".prisma"}):
            for m in re.finditer(r"^model\s+(\w+)\s*\{", txt, re.M):
                corpo = par(txt, m.end() - 1, 20000)[0]
                com = {c.group(1) for c in re.finditer(r"@@(?:index|unique|id)\(\s*(?:fields:\s*)?\[\s*(\w+)", corpo)}
                com |= {c.group(1) for c in re.finditer(r"^\s*(\w+)\s+\S+[^\n]*@(?:unique|id)\b", corpo, re.M)}
                for c in re.finditer(r"@relation\([^)]*fields:\s*\[\s*(\w+)", corpo):
                    if c.group(1) not in com:
                        self.add("17", "suspeito", rel, txt, m.end() + c.start(), f"relação {m.group(1)}.{c.group(1)} sem @@index")
        self.regra("17", "suspeito", r"\bilike\b\s*\(?|ILIKE\s+['\"$:]|LIKE\s+['\"]%|__icontains|['\"`]%\$?\{[^}]+\}%", JS | PY | {".sql"}, "busca por trecho: índice comum não atende (use pg_trgm ou busca textual)")
        for rel, txt, m in self.p.achar(r"CREATE\s+POLICY[\s\S]*?;", {".sql"}, re.I):
            if re.search(r"(?<!select )\bauth\.(uid|jwt)\(\)", m.group(0), re.I):
                self.add("17", "suspeito", rel, txt, m.start(), "política RLS chama auth.uid() por linha: use (select auth.uid())")

    def medir(self):
        self.pacote("18", ["@opentelemetry/*", "@vercel/otel", "@sentry/*", "dd-trace", "newrelic", "elastic-apm-node"], "rastreamento instalado",
                    py=["opentelemetry-distro", "opentelemetry-api", "sentry-sdk", "ddtrace", "newrelic"])
        self.regra("18", "a_favor", r"registerOTel\(|NodeSDK\(|tracesSampleRate|log_min_duration_statement|pg_stat_statements", None, "rastreamento ou log de lentidão")
        self.pacote("30", ["web-vitals", "@vercel/speed-insights", "@vercel/analytics", "@sentry/react", "@sentry/nextjs"], "medição de uso real instalada")
        self.regra("30", "a_favor", r"\bon(LCP|INP|CLS)\(|useReportWebVitals|<SpeedInsights", JS | {".html"}, "Core Web Vitals coletado")
        self.regra("30", "suspeito", r"\bonFID\(|\bgetFID\(", JS, "FID foi substituído por INP e saiu da biblioteca web-vitals")
        for n in self.p.nomes:
            if re.search(r"lighthouserc|\.size-limit|(^|/)budget\.json$|bundlesize", n):
                self.sinais["31"]["a_favor"].append({"onde": n, "msg": "limite de performance no CI", "trecho": ""})
        self.nota("31", "não se vê no código: rode celular.mjs (references/medir.md)")

    def rodar(self):
        for f in (self.percepcao, self.imagens, self.tela, self.rede, self.api, self.servidor, self.banco, self.medir):
            f()
        return self


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Varredura estática dos 31 ajustes. Só leitura.")
    ap.add_argument("raiz", nargs="?", default=".")
    ap.add_argument("--json", help="grava o resultado completo neste arquivo")
    ap.add_argument("--max", type=int, default=6, help="sinais mostrados por tipo em cada item (padrão 6)")
    a = ap.parse_args()
    if not Path(a.raiz).is_dir():
        raise SystemExit(f"ERRO: pasta não encontrada: {a.raiz}")
    cat = json.loads((AQUI.parent / "assets" / "catalogo.json").read_text(encoding="utf-8"))
    p = Projeto(a.raiz)
    v = Varredura(p).rodar()
    pilha = v.pilha()
    print(f"# Varredura: {p.raiz.name}\n\nArquivos lidos: {len(p.arqs)} · Imagens: {len(p.imagens)} · Pilha: {', '.join(pilha) or 'não identificada'}")
    print("\nSinais, não vereditos: abra cada arquivo antes de concluir.\n")
    vazios = []
    for i in cat["itens"]:
        s = v.sinais[i["id"]]
        if not (s["a_favor"] or s["suspeito"] or s["notas"]):
            vazios.append(f"{i['id']} {i['nome']}")
            continue
        print(f"## {i['id']} · {i['nome']}")
        for tipo, rot in (("suspeito", "Suspeito"), ("a_favor", "A favor")):
            for r in s[tipo][:a.max]:
                print(f"- {rot}: {r['onde']} · {r['msg']}" + (f" · `{r['trecho']}`" if r["trecho"] else ""))
            if len(s[tipo]) > a.max:
                print(f"- {rot}: mais {len(s[tipo]) - a.max} (veja com --json ou --max)")
        for n in s["notas"][:a.max]:
            print(f"- Nota: {n}")
        print()
    if vazios:
        print("## Sem nenhum sinal\nNão significa que está certo nem que falta: verifique à mão.")
        for n in vazios:
            print(f"- {n}")
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps({"raiz": str(p.raiz), "pilha": pilha, "sinais": v.sinais}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nCompleto em {a.json}")


if __name__ == "__main__":
    main()
