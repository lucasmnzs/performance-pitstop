#!/usr/bin/env python3
"""Medição, comparação e registro da skill performance-pitstop. Só biblioteca padrão.

  iniciar     cria o registro com os 31 ajustes em "não verificado"
  medir       mede URLs por HTTP (tempo, KB, compressão, cache, arquivos da página)
  importar    lê JSON do Lighthouse ou do navegador.js e guarda como medição
  anotar      guarda uma medida feita à mão (EXPLAIN, número de consultas...)
  comparar    antes x depois, separando ganho de ruído
  lote        grava os achados da auditoria a partir de um JSON
  ajuste      registra um ajuste aplicado, com a medição de antes e a de depois
  situacao    mostra onde o registro está
  relatorio   escreve RELATORIO.md

Rode na raiz do projeto, ou informe --raiz. Tudo fica em docs/performance (--dir).
"""
import argparse
import gzip
import hashlib
import http.client
import json
import re
import ssl
import statistics as st
import sys
import time
import zlib
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit

AQUI = Path(__file__).resolve().parent
STATUS = {"nao_verificado": "não verificado", "falta": "falta", "parcial": "parcial", "feito": "feito", "nao_se_aplica": "não se aplica"}
CONFIANCA = {"medido": 1.0, "codigo": 0.8, "suposicao": 0.5}
ROT_CONF = {"medido": "medido", "codigo": "visto no código", "suposicao": "suposição"}
PREFIXOS = ("url:", "comando:", "manual:", "medicao:")
SEGREDO = re.compile(r"token|key|secret|senha|pass|auth|sig|cpf|email|code|session", re.I)
LOCAL = re.compile(r"^(localhost|127\.\d+\.\d+\.\d+|\[?::1\]?|.*\.(localhost|test))$", re.I)


def sair(msg):
    print(f"ERRO: {msg}", file=sys.stderr)
    raise SystemExit(2)


def num(x):
    if x is None:
        return "–"
    if abs(x) >= 100 or float(x).is_integer():
        return f"{x:,.0f}".replace(",", ".")
    return f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",") if abs(x) < 1 else f"{x:.1f}".replace(".", ",")


def catalogo():
    return json.loads((AQUI.parent / "assets" / "catalogo.json").read_text(encoding="utf-8"))


class Registro:
    def __init__(self, a):
        self.raiz = Path(a.raiz).resolve()
        self.dir = Path(a.dir) if Path(a.dir).is_absolute() else self.raiz / a.dir
        self.arq, self.med = self.dir / "pitstop.json", self.dir / "medicoes"
        self.cat = {i["id"]: i for i in catalogo()["itens"]}

    def ler(self):
        if not self.arq.exists():
            sair(f"registro não encontrado em {self.arq}. Rode 'iniciar' primeiro.")
        return json.loads(self.arq.read_text(encoding="utf-8"))

    def gravar(self, d):
        d["atualizado"] = date.today().isoformat()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.arq.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def caminho_medicao(self, rotulo):
        if not re.fullmatch(r"[\w.-]+", rotulo):
            sair("rótulo só pode ter letras, números, ponto, hífen e sublinhado.")
        return self.med / f"{rotulo}.json"

    def ler_medicao(self, rotulo):
        p = self.caminho_medicao(rotulo)
        if not p.exists():
            tem = ", ".join(sorted(x.stem for x in self.med.glob("*.json"))) or "nenhuma"
            sair(f"medição '{rotulo}' não existe. Disponíveis: {tem}")
        return json.loads(p.read_text(encoding="utf-8"))

    def gravar_medicao(self, rotulo, dados, substituir=False):
        p = self.caminho_medicao(rotulo)
        if p.exists() and not substituir:
            sair(f"medição '{rotulo}' já existe. Use outro rótulo, ou --substituir se a anterior não vale mais.")
        self.med.mkdir(parents=True, exist_ok=True)
        dados = {"rotulo": rotulo, "quando": datetime.now().isoformat(timespec="seconds"), **dados}
        p.write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return p


# ------------------------------------------------------------------ medir

class Pagina(HTMLParser):
    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.recursos, self.avisos = base, [], []
        self.imgs = self.img_lazy = self.img_sem_dim = self.nos = 0
        self.bloqueantes, self.texto, self._pula, self._head = [], 0, 0, False

    def _add(self, tipo, url):
        if url and not url.startswith(("data:", "blob:", "javascript:", "#")):
            self.recursos.append((tipo, urljoin(self.base, url.strip())))

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        self.nos += 1
        if tag == "head":
            self._head = True
        elif tag == "body":
            self._head = False
        if tag in ("script", "style", "noscript", "template"):
            self._pula += 1
        if tag == "script" and a.get("src"):
            self._add("js", a["src"])
            if self._head and not ({"async", "defer"} & a.keys()) and a.get("type") != "module":
                self.bloqueantes.append(urljoin(self.base, a["src"]))
        elif tag == "link":
            rel = a.get("rel", "").lower()
            if "stylesheet" in rel:
                self._add("css", a.get("href"))
            elif "modulepreload" in rel or ("preload" in rel and a.get("as") == "script"):
                self._add("js", a.get("href"))
            elif "preload" in rel and a.get("as") == "font":
                self._add("fonte", a.get("href"))
        elif tag == "img":
            self.imgs += 1
            lazy = a.get("loading", "").lower() == "lazy"
            self.img_lazy += lazy
            self.img_sem_dim += not (a.get("width") and a.get("height"))
            self._add("img_lazy" if lazy else "img", a.get("src"))

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "template"):
            self._pula = max(0, self._pula - 1)

    def handle_data(self, data):
        if not self._pula and not self._head:
            self.texto += len(data.strip())


class Cliente:
    def __init__(self, cabecalhos, timeout):
        self.cab, self.timeout, self.con, self.host = cabecalhos, timeout, None, None

    def _abrir(self, u):
        if self.con and self.host == (u.scheme, u.netloc):
            return 0.0
        self.fechar()
        t = time.perf_counter()
        if u.scheme == "https":
            self.con = http.client.HTTPSConnection(u.netloc, timeout=self.timeout, context=ssl.create_default_context())
        else:
            self.con = http.client.HTTPConnection(u.netloc, timeout=self.timeout)
        self.con.connect()
        self.host = (u.scheme, u.netloc)
        return (time.perf_counter() - t) * 1000

    def fechar(self):
        if self.con:
            self.con.close()
        self.con = self.host = None

    def get(self, url, codificacao="br, gzip", com_cab=True):
        u = urlsplit(url)
        alvo = (u.path or "/") + (f"?{u.query}" if u.query else "")
        cab = {"Accept-Encoding": codificacao, "User-Agent": "performance-pitstop", "Accept": "*/*", **(self.cab if com_cab else {})}
        for tentativa in (1, 2):
            conexao = self._abrir(u)
            try:
                t = time.perf_counter()
                self.con.request("GET", alvo, headers=cab)
                r = self.con.getresponse()
                ttfb = (time.perf_counter() - t) * 1000
                corpo = r.read()
                total = (time.perf_counter() - t) * 1000
                h = {k.lower(): v for k, v in r.getheaders()}
                if r.will_close:
                    self.fechar()
                return {"status": r.status, "ttfb": ttfb, "total": total, "conexao": conexao, "bytes": len(corpo), "corpo": corpo, "h": h}
            except (http.client.RemoteDisconnected, http.client.BadStatusLine, ConnectionResetError, BrokenPipeError):
                self.fechar()
                if tentativa == 2:
                    raise


def abrir_corpo(r):
    enc = r["h"].get("content-encoding", "").lower()
    if enc == "gzip":
        return gzip.decompress(r["corpo"])
    if enc == "deflate":
        return zlib.decompress(r["corpo"])
    return None if enc else r["corpo"]


def chave_url(url):
    u = urlsplit(url)
    q = [(k, "***" if SEGREDO.search(k) else v) for k, v in parse_qsl(u.query, keep_blank_values=True)]
    return (u.path or "/") + (f"?{urlencode(q, safe='*')}" if q else "")


def tipo_de(ct, url):
    ct = ct.lower()
    for t, ks in (("js", ("javascript", "ecmascript")), ("css", ("text/css",)), ("img", ("image/",)), ("fonte", ("font",)), ("html", ("text/html",)), ("json", ("json",))):
        if any(k in ct for k in ks):
            return t
    return "fonte" if re.search(r"\.(woff2?|ttf|otf)(\?|$)", url) else "outro"


def campos(x, base="", nivel=0):
    """Nomes dos campos de um JSON, sem os valores: serve para dizer o que mudou sem guardar dado de ninguém."""
    if nivel > 4:
        return set()
    if isinstance(x, list):
        return set().union(*(campos(v, base + "[]", nivel + 1) for v in x[:50])) if x else set()
    if isinstance(x, dict):
        if len(x) > 60:
            return {base + ".*"}
        return set().union(*({f"{base}.{k}".lstrip(".")} | campos(v, f"{base}.{k}".lstrip("."), nivel + 1) for k, v in x.items())) if x else set()
    return set()


def avisos_cabecalho(r, url, autenticado):
    h, av = r["h"], []
    cc = h.get("cache-control", "").lower()
    ct = h.get("content-type", "").lower()
    texto = re.search(r"text/|json|javascript|xml|svg", ct)
    if texto and r["bytes"] > 1400 and not h.get("content-encoding") and "event-stream" not in ct:
        av.append(("09", f"{r['bytes'] / 1024:.0f} KB de {ct.split(';')[0]} sem compressão"))
    compartilhado = ("public" in cc or "s-maxage" in cc) and "private" not in cc
    if compartilhado and "set-cookie" in h:
        av.append(("06", "RISCO: resposta com Set-Cookie e cache compartilhado. Uma CDN pode entregar a sessão de uma pessoa a outra"))
    if compartilhado and autenticado:
        av.append(("06", "RISCO: resposta de pedido autenticado marcada como cache público"))
    com_hash = re.search(r"[-._][A-Za-z0-9_-]{8,}\.(js|css|woff2|png|jpe?g|webp|avif|svg)(\?|$)", url)
    m = re.search(r"max-age=(\d+)", cc)
    if com_hash and (not m or int(m.group(1)) < 2_592_000):
        av.append(("27", f"arquivo versionado com cache curto ou ausente (cache-control: {cc or 'nenhum'})"))
    if "text/html" in ct and m and int(m.group(1)) > 3600:
        av.append(("27", f"HTML com cache longo ({cc}): a pessoa pode ficar presa numa versão antiga"))
    return av


def cmd_medir(a):
    reg = Registro(a)
    if reg.caminho_medicao(a.rotulo).exists() and not a.substituir:
        sair(f"medição '{a.rotulo}' já existe. Use outro rótulo, ou --substituir se a anterior não vale mais.")
    cab = {}
    for c in a.cabecalho or []:
        if ":" not in c:
            sair("--cabecalho precisa ser 'Nome: valor'.")
        k, v = c.split(":", 1)
        cab[k.strip()] = v.strip()
    remoto = [u for u in a.urls if not LOCAL.match(urlsplit(u).hostname or "")]
    for u in a.urls:
        if urlsplit(u).scheme not in ("http", "https"):
            sair(f"URL precisa começar com http:// ou https://: {u}")
    if remoto and not a.alvo_autorizado:
        sair("alvo fora da máquina local: " + ", ".join(sorted({urlsplit(u).netloc for u in remoto}))
             + ". Só meça o que é da pessoa e com o ok dela; aí repita com --alvo-autorizado.")
    n = min(a.n, 20 if remoto else 200)
    if n < a.n:
        print(f"Aviso: limitado a {n} repetições. Isto mede velocidade, não faz teste de carga.")
    metricas, detalhes = {}, {}
    cli = Cliente(cab, a.timeout)
    linhas = []
    for url in a.urls:
        base = f"GET {chave_url(url)}"
        try:
            r0 = cli.get(url)
            saltos = 0
            while r0["status"] in (301, 302, 303, 307, 308) and saltos < 5 and r0["h"].get("location"):
                novo = urljoin(url, r0["h"]["location"])
                if urlsplit(novo).netloc != urlsplit(url).netloc:
                    break
                url, saltos = novo, saltos + 1
                r0 = cli.get(url)
            ref = [cli.get(url, "identity"), cli.get(url, "identity")]
            am = []
            limite = time.monotonic() + a.max_segundos / len(a.urls)
            for _ in range(n):
                if len(am) >= 5 and time.monotonic() > limite:
                    print(f"Aviso: {base} é lento; parei em {len(am)} repetições para não passar de {a.max_segundos:.0f} s no total.")
                    break
                if remoto:
                    time.sleep(0.3)
                am.append(cli.get(url))
        except (OSError, http.client.HTTPException) as e:
            sair(f"não consegui medir {base}: {type(e).__name__}: {e}")
        status = sorted({r["status"] for r in am})
        hashes = {hashlib.sha256(r["corpo"]).hexdigest()[:16] for r in ref}
        det = {"status": status, "repeticoes": len(am), "redirecionamentos": saltos, "primeira_ms": round(r0["total"], 1), "conexao_ms": round(r0["conexao"], 1),
               "corpo_hash": hashes.pop() if len(hashes) == 1 else "variavel", "kb_sem_compressao": round(ref[0]["bytes"] / 1024, 1),
               "cabecalhos": {k: r0["h"][k] for k in ("content-type", "content-encoding", "cache-control", "etag", "vary", "age", "x-cache", "cf-cache-status",
                                                     "x-vercel-cache", "x-vercel-id", "server-timing") if k in r0["h"]}}
        try:
            j = json.loads(ref[0]["corpo"])
            det["campos"] = sorted(campos(j))[:200]
            lista = j if isinstance(j, list) else max((v for v in j.values() if isinstance(v, list)), key=len, default=None)
            if lista is not None:
                det["linhas_json"] = len(lista)
        except (ValueError, AttributeError):
            pass
        avisos = avisos_cabecalho(r0, url, bool(cab))
        metricas[f"{base} · tempo"] = {"unidade": "ms", "amostras": [round(r["total"], 2) for r in am]}
        metricas[f"{base} · até o 1º byte"] = {"unidade": "ms", "amostras": [round(r["ttfb"], 2) for r in am]}
        metricas[f"{base} · tamanho"] = {"unidade": "KB", "amostras": [round(am[-1]["bytes"] / 1024, 2)]}
        if any(s >= 400 for s in status):
            avisos.append(("--", f"status {status}: o número acima mede um erro, não a tela"))
        if "text/html" in r0["h"].get("content-type", "") and not a.sem_arquivos:
            pg = Pagina(url)
            pg.feed(ref[0]["corpo"].decode("utf-8", "replace"))
            soma, conta, terceiros, vistos = {}, {}, {}, set()
            for tipo, ru in pg.recursos:
                if ru in vistos or len(vistos) >= 80:
                    continue
                vistos.add(ru)
                if urlsplit(ru).netloc != urlsplit(url).netloc:
                    terceiros.setdefault(urlsplit(ru).netloc, []).append(tipo)
                    continue
                try:
                    x = cli.get(ru, com_cab=False)
                except (OSError, http.client.HTTPException):
                    avisos.append(("--", f"{chave_url(ru)} não respondeu"))
                    continue
                if x["status"] >= 400:
                    avisos.append(("--", f"{chave_url(ru)} respondeu {x['status']}"))
                    continue
                t = "img_lazy" if tipo == "img_lazy" else tipo_de(x["h"].get("content-type", ""), ru)
                soma[t] = soma.get(t, 0) + x["bytes"]
                conta[t] = conta.get(t, 0) + 1
                avisos += [(i, f"{chave_url(ru)}: {m}") for i, m in avisos_cabecalho(x, ru, False)]
                if t in ("img", "img_lazy") and x["bytes"] > 150_000:
                    avisos.append(("02", f"{chave_url(ru)}: {x['bytes'] / 1024:.0f} KB ({x['h'].get('content-type', '?')})"))
            for t, rot in (("js", "JavaScript"), ("css", "CSS"), ("img", "imagens na abertura"), ("fonte", "fontes")):
                metricas[f"{base} · {rot}"] = {"unidade": "KB", "amostras": [round(soma.get(t, 0) / 1024, 1)]}
            det["pagina"] = {"arquivos": conta, "terceiros": {k: sorted(set(v)) for k, v in terceiros.items()}, "imagens": pg.imgs, "imagens_lazy": pg.img_lazy,
                             "imagens_sem_dimensao": pg.img_sem_dim, "scripts_bloqueantes": [chave_url(b) if urlsplit(b).netloc == urlsplit(url).netloc else b.split("?")[0] for b in pg.bloqueantes],
                             "nos_no_html": pg.nos, "texto_no_html": pg.texto}
            if pg.texto < 200 and conta.get("js"):
                avisos.append(("20", f"o HTML chega com {pg.texto} caracteres de texto: a tela é montada só no navegador"))
            if pg.bloqueantes:
                avisos.append(("21", f"{len(pg.bloqueantes)} script(s) no <head> bloqueando a página: " + ", ".join(det["pagina"]["scripts_bloqueantes"][:4])))
            if any("fonts.g" in k or "typekit" in k for k in terceiros):
                avisos.append(("29", "fonte vem de servidor de terceiro"))
            if pg.imgs > 6 and not pg.img_lazy:
                avisos.append(("15", f"{pg.imgs} imagens e nenhuma com loading=lazy"))
            if pg.img_sem_dim:
                avisos.append(("15", f"{pg.img_sem_dim} imagem(ns) sem largura/altura (pulo de layout)"))
        det["avisos"] = [list(x) for x in dict.fromkeys(avisos)]
        detalhes[base] = det
        t = sorted(r["total"] for r in am)
        linhas.append((base, det, st.median(t), t[-1], am[-1]["bytes"] / 1024))
    cli.fechar()
    p = reg.gravar_medicao(a.rotulo, {"tipo": "http", "condicoes": a.condicoes or "", "n": n, "metricas": metricas, "detalhes": detalhes}, a.substituir)
    print(f"# Medição '{a.rotulo}'\n\n| Pedido | Status | n | Mediana | Pior | KB | Compressão | Linhas |\n| --- | --- | ---: | ---: | ---: | ---: | --- | ---: |")
    for base, d, med, pior, kb in linhas:
        print(f"| {base} | {', '.join(map(str, d['status']))} | {d['repeticoes']} | {num(med)} ms | {num(pior)} ms | {num(kb)} | {d['cabecalhos'].get('content-encoding', 'nenhuma')} | {d.get('linhas_json', '–')} |")
    for base, d, *_ in linhas:
        if d.get("pagina"):
            g = d["pagina"]
            print(f"\n**{base}**: arquivos {g['arquivos']} · terceiros {list(g['terceiros']) or 'nenhum'} · {g['imagens']} imagens ({g['imagens_lazy']} lazy)")
        for item, m in d["avisos"][:12]:
            print(f"- [{item}] {m}")
        if len(d["avisos"]) > 12:
            print(f"- mais {len(d['avisos']) - 12} aviso(s) no arquivo")
    if not a.condicoes:
        print("\nAviso: sem --condicoes. Anote build, máquina e volume de dados, senão o antes e depois não se compara.")
    print(f"\nGravado em {p}")


# ------------------------------------------------------------------ importar / anotar

def cmd_importar(a):
    reg, metricas, detalhes, tipo = Registro(a), {}, {}, None

    def soma(nome, un, v):
        if isinstance(v, (int, float)):
            metricas.setdefault(nome, {"unidade": un, "amostras": []})["amostras"].append(round(v, 3))

    for arq in a.arquivos:
        try:
            d = json.loads(Path(arq).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            sair(f"não consegui ler {arq}: {e}")
        if isinstance(d, str):
            d = json.loads(d)
        if "lighthouseVersion" in d:
            tipo, au = "lighthouse", d.get("audits", {})
            alvo = chave_url(d.get("finalDisplayedUrl") or d.get("finalUrl") or "/")
            if d.get("runtimeError"):
                sair(f"{arq}: o Lighthouse falhou ({d['runtimeError'].get('code')}).")
            for k, nome, un in (("first-contentful-paint", "FCP", "ms"), ("largest-contentful-paint", "LCP", "ms"), ("total-blocking-time", "TBT", "ms"),
                                ("cumulative-layout-shift", "CLS", ""), ("speed-index", "Speed Index", "ms"), ("server-response-time", "resposta do servidor", "ms")):
                soma(f"{alvo} · {nome}", un, (au.get(k) or {}).get("numericValue"))
            soma(f"{alvo} · peso total", "KB", ((au.get("total-byte-weight") or {}).get("numericValue") or 0) / 1024)
            nota = ((d.get("categories") or {}).get("performance") or {}).get("score")
            if nota is not None:
                soma(f"{alvo} · nota", "pontos", nota * 100)
                metricas[f"{alvo} · nota"]["melhor"] = "maior"
            cs = d.get("configSettings", {})
            detalhes[alvo] = {"versao": d["lighthouseVersion"], "perfil": cs.get("formFactor"), "limitacao": cs.get("throttlingMethod"),
                              "oportunidades": sorted(({"id": k, "ms": round((v.get("metricSavings") or {}).get("LCP", 0) + (v.get("metricSavings") or {}).get("TBT", 0))}
                                                       for k, v in au.items() if any((v.get("metricSavings") or {}).values())), key=lambda x: -x["ms"])[:10]}
        elif d.get("pitstop") == "navegador":
            tipo = "navegador"
            alvo = chave_url(d["url"])
            for nome, (un, v) in d["metricas"].items():
                soma(f"{alvo} · {nome}", un, v)
            detalhes[alvo] = {k: v for k, v in d.items() if k not in ("metricas", "pitstop")}
        else:
            sair(f"{arq} não é JSON do Lighthouse nem do navegador.js.")
    p = reg.gravar_medicao(a.rotulo, {"tipo": tipo, "condicoes": a.condicoes or "", "n": len(a.arquivos), "metricas": metricas, "detalhes": detalhes}, a.substituir)
    print(f"# '{a.rotulo}' · {len(a.arquivos)} rodada(s) de {tipo}\n\n| Métrica | Mediana | Menor | Maior |\n| --- | ---: | ---: | ---: |")
    for k, m in metricas.items():
        s = m["amostras"]
        print(f"| {k} | {num(st.median(s))} {m['unidade']} | {num(min(s))} | {num(max(s))} |")
    if len(a.arquivos) < 3:
        print("\nAviso: menos de 3 rodadas. Tempo de navegador varia muito; rode 3 a 5 antes de comparar.")
    print(f"\nGravado em {p}")


def cmd_anotar(a):
    reg = Registro(a)
    try:
        vals = [float(v.replace(",", ".")) for v in a.valores.split()]
    except ValueError:
        sair("--valores são números separados por espaço, com vírgula só para decimal. Ex.: --valores \"8796 8858 8791,5\"")
    m = {"unidade": a.unidade, "amostras": vals}
    if a.maior_melhor:
        m["melhor"] = "maior"
    p = reg.caminho_medicao(a.rotulo)
    d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"tipo": "manual", "condicoes": "", "n": len(vals), "metricas": {}, "detalhes": {}}
    if a.metrica in d["metricas"] and not a.substituir:
        sair(f"'{a.metrica}' já existe em '{a.rotulo}'. Use --substituir se a anterior não vale mais.")
    d["metricas"][a.metrica] = m
    d["condicoes"] = a.condicoes or d["condicoes"]
    d.setdefault("detalhes", {})[a.metrica] = {"como": a.como}
    reg.gravar_medicao(a.rotulo, {k: v for k, v in d.items() if k not in ("rotulo", "quando")}, True)
    print(f"Anotado em '{a.rotulo}': {a.metrica} = {num(st.median(vals))} {a.unidade} (n={len(vals)})")


# ------------------------------------------------------------------ comparar

def dispersao(s):
    if len(s) < 4:
        return max(s) - min(s)
    q = st.quantiles(s, n=4)
    return q[2] - q[0]


def avaliar(x, y):
    a, d = x["amostras"], y["amostras"]
    ma, md = st.median(a), st.median(d)
    dif = md - ma
    rel = dif / ma if ma else (0 if not dif else float("inf"))
    if not dif:
        v = "igual"
    else:
        melhorou = (dif < 0) == (x.get("melhor", "menor") == "menor")
        if x["unidade"] == "ms":
            if min(len(a), len(d)) < 3:
                v = "poucas amostras"
            elif abs(dif) <= max(dispersao(a), dispersao(d)) or abs(rel) < 0.05 or abs(dif) < 1:
                v = "dentro do ruído"
            else:
                v = "melhorou" if melhorou else "piorou"
        elif abs(rel) < 0.02 or (x["unidade"] == "KB" and abs(dif) < 1):
            v = "igual"
        else:
            v = "melhorou" if melhorou else "piorou"
    return {"antes": ma, "depois": md, "rel": rel, "veredito": v, "unidade": x["unidade"]}


MUDOU = ". Confirme que era a intenção e que a tela continua certa."


def comparar(A, D):
    comum = [k for k in A["metricas"] if k in D["metricas"]]
    linhas = {k: avaliar(A["metricas"][k], D["metricas"][k]) for k in comum}
    alertas = []
    for k in A.get("detalhes", {}):
        x, y = A["detalhes"][k], D.get("detalhes", {}).get(k)
        if not isinstance(y, dict) or "status" not in x or "status" not in y:
            continue
        if x["status"] != y["status"]:
            alertas.append(f"{k}: o status mudou de {x['status']} para {y['status']}. Resposta de erro é rápida e não é ganho.")
        if "corpo_hash" not in x or "corpo_hash" not in y:
            continue
        if "variavel" in (x["corpo_hash"], y["corpo_hash"]):
            alertas.append(f"{k}: a resposta muda a cada pedido, então a igualdade do conteúdo precisa ser conferida à mão.")
        elif x["corpo_hash"] == y["corpo_hash"]:
            alertas.append(f"{k}: resposta idêntica byte a byte (o comportamento foi preservado).")
        else:
            partes = [f"{x.get('linhas_json')} → {y.get('linhas_json')} linhas"] if "linhas_json" in x else []
            saiu, entrou = (sorted(set(p.get("campos", [])) - set(q.get("campos", []))) for p, q in ((x, y), (y, x)))
            partes += [f"{r}: {', '.join(c[:8])}{f' e mais {len(c) - 8}' if len(c) > 8 else ''}" for r, c in (("saiu", saiu), ("entrou", entrou)) if c]
            alertas.append(f"{k}: o conteúdo da resposta mudou" + (f" ({'; '.join(partes)})" if partes else "") + MUDOU)
    if A.get("condicoes") != D.get("condicoes"):
        alertas.append(f"condições diferentes: antes \"{A.get('condicoes')}\", depois \"{D.get('condicoes')}\". Só compare se a diferença for o próprio ajuste.")
    so = [k for k in list(A["metricas"]) + list(D["metricas"]) if (k in A["metricas"]) != (k in D["metricas"])]
    return linhas, alertas, so


def fmt_rel(l):
    return "–" if l["rel"] in (0, float("inf")) else f"{l['rel'] * 100:+.0f}%"


def tabela(linhas):
    out = ["| Métrica | Antes | Depois | Diferença | Leitura |", "| --- | ---: | ---: | ---: | --- |"]
    for k, l in linhas.items():
        out.append(f"| {k} | {num(l['antes'])} {l['unidade']} | {num(l['depois'])} {l['unidade']} | {fmt_rel(l)} | {l['veredito']} |")
    return "\n".join(out)


def cmd_comparar(a):
    reg = Registro(a)
    linhas, alertas, so = comparar(reg.ler_medicao(a.antes), reg.ler_medicao(a.depois))
    if not linhas:
        sair("as duas medições não têm nenhuma métrica em comum. Meça as mesmas URLs antes e depois.")
    print(f"# {a.antes} → {a.depois}\n\n{tabela(linhas)}")
    if alertas:
        print("\n" + "\n".join(f"- {x}" for x in alertas))
    if so:
        print("\nSó em uma das medições: " + "; ".join(so))


# ------------------------------------------------------------------ registro

def checar_evidencia(reg, e):
    if e.startswith(PREFIXOS):
        if e.startswith("medicao:"):
            r = e.split(":", 1)[1].strip()
            return None if reg.caminho_medicao(r).exists() else f"medição '{r}' não existe"
        return None if len(e.split(":", 1)[1].strip()) >= 8 else f"evidência vaga: {e!r}"
    m = re.match(r"^(.*?)(?::(\d+)(?:-\d+)?)?$", e.strip())
    p = reg.raiz / m.group(1)
    if not p.exists():
        return f"arquivo não existe: {m.group(1)}"
    if m.group(2) and p.is_file():
        total = p.read_text(encoding="utf-8", errors="replace").count("\n") + 1
        if int(m.group(2)) > total:
            return f"{m.group(1)} tem {total} linhas, não {m.group(2)}"
    return None


def validar(reg, x):
    e, i = [], x.get("item")
    if i not in reg.cat:
        return [f"item inválido: {i!r} (use 01 a 31, com dois dígitos)"]
    s = x.get("status")
    if s not in STATUS:
        return [f"{i}: status inválido {s!r} (use {', '.join(STATUS)})"]
    ev = x.get("evidencia") or []
    if isinstance(ev, str):
        e.append(f"{i}: evidencia precisa ser uma lista")
        ev = []
    if s in ("feito", "parcial") and not ev:
        e.append(f"{i}: '{s}' exige evidencia")
    if s in ("falta", "parcial"):
        for c in ("problema", "correcao"):
            if len(str(x.get(c) or "").strip()) < 10:
                e.append(f"{i}: '{s}' exige {c}")
        for c in ("impacto", "esforco"):
            if x.get(c) not in (1, 2, 3, 4, 5):
                e.append(f"{i}: {c} precisa ser um número de 1 a 5")
        if x.get("confianca") not in CONFIANCA:
            e.append(f"{i}: confianca precisa ser {', '.join(CONFIANCA)}")
        if x.get("confianca") == "medido" and not any(v.startswith(("medicao:", "comando:")) for v in ev):
            e.append(f"{i}: confianca 'medido' exige evidência 'medicao: rótulo' ou 'comando: x => resultado'")
    if s in ("nao_se_aplica", "nao_verificado") and len(str(x.get("justificativa") or "").strip()) < 20:
        e.append(f"{i}: '{s}' exige justificativa concreta")
    for v in ev:
        prob = checar_evidencia(reg, v)
        if prob:
            e.append(f"{i}: {prob}")
    return e


def nota(x):
    return x["impacto"] * CONFIANCA[x["confianca"]] / x["esforco"]


def fila(d):
    return sorted(((i, x) for i, x in d["itens"].items() if x["status"] in ("falta", "parcial")), key=lambda t: (-nota(t[1]), -t[1]["impacto"], t[0]))


def cmd_iniciar(a):
    reg = Registro(a)
    if reg.arq.exists():
        print(f"Registro já existe em {reg.arq}; nada foi alterado.")
        return
    reg.gravar({"projeto": a.projeto or reg.raiz.name, "criado": date.today().isoformat(), "contexto": a.contexto or "",
                "itens": {i: {"status": "nao_verificado"} for i in reg.cat}, "ajustes": []})
    print(f"Registro criado em {reg.arq} com 31 itens não verificados.")


def cmd_lote(a):
    reg = Registro(a)
    d = reg.ler()
    try:
        ent = json.loads(Path(a.arquivo).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        sair(f"não consegui ler {a.arquivo}: {e}")
    itens = ent if isinstance(ent, list) else ent.get("itens", [])
    erros = [e for x in itens for e in validar(reg, x)]
    rep = {x.get("item") for x in itens if [y.get("item") for y in itens].count(x.get("item")) > 1}
    if rep:
        erros.append(f"itens repetidos: {', '.join(sorted(map(str, rep)))}")
    if erros:
        print("Nada foi gravado. Corrija:\n" + "\n".join(f"- {e}" for e in erros), file=sys.stderr)
        raise SystemExit(1)
    for x in itens:
        d["itens"][x["item"]] = {**{k: v for k, v in x.items() if k != "item"}, "em": date.today().isoformat()}
    if isinstance(ent, dict):
        for k in ("contexto", "resumo", "limites", "riscos"):
            if k in ent:
                d[k] = [ent[k]] if k == "riscos" and isinstance(ent[k], str) else ent[k]
    reg.gravar(d)
    print(f"{len(itens)} item(ns) gravado(s).")
    resumo(reg, d)


def cmd_ajuste(a):
    reg = Registro(a)
    d = reg.ler()
    if any(i not in reg.cat for i in a.itens):
        sair("item inválido: use 01 a 31, com dois dígitos.")
    if a.sem_medida:
        if len(a.sem_medida) < 20:
            sair("--sem-medida exige o motivo concreto.")
        linhas, alertas = {}, [f"sem medição: {a.sem_medida}"]
    elif a.antes and a.depois:
        if len(a.antes) != len(a.depois):
            sair("--antes e --depois precisam ter a mesma quantidade de rótulos, na mesma ordem.")
        linhas, alertas = {}, []
        for x, y in zip(a.antes, a.depois):
            l, al, _ = comparar(reg.ler_medicao(x), reg.ler_medicao(y))
            if not l:
                sair(f"'{x}' e '{y}' não têm métrica em comum.")
            linhas.update(l)
            alertas += [z for z in al if z not in alertas]
        if a.metrica:
            linhas = {k: v for k, v in linhas.items() if any(m.lower() in k.lower() for m in a.metrica)}
            if not linhas:
                sair("nenhuma métrica bate com --metrica.")
            alertas = [x for x in alertas if not x.startswith("GET ") or any(k.startswith(x.split(": ")[0] + " ") for k in linhas)]
        if a.conferi:
            alertas = [x.replace(MUDOU, f". Conferido: {a.conferi}") for x in alertas]
    else:
        sair("informe --antes e --depois (rótulos de medição), ou --sem-medida \"motivo\".")
    probs = [p for p in (checar_evidencia(reg, e) for e in a.evidencia or []) if p]
    if a.decisao == "manter" and not a.evidencia:
        probs.append("--evidencia é obrigatória para manter (arquivo:linha do que mudou)")
    if probs:
        sair("; ".join(probs))
    d["ajustes"].append({"itens": a.itens, "em": date.today().isoformat(), "decisao": a.decisao, "o_que": a.o_que, "antes": a.antes, "depois": a.depois,
                         "linhas": {k: {**v, "rel": None if v["rel"] == float("inf") else round(v["rel"], 4)} for k, v in linhas.items()}, "alertas": alertas, "evidencia": a.evidencia or []})
    if a.decisao == "manter":
        novo = "parcial" if a.ainda_falta else "feito"
        for item in a.itens:
            ant = d["itens"][item]
            d["itens"][item] = {**ant, "status": novo, "evidencia": a.evidencia, "em": date.today().isoformat()}
            if not a.ainda_falta:
                continue
            d["itens"][item].update(problema=a.ainda_falta, correcao=ant.get("correcao") or a.ainda_falta,
                                    impacto=ant.get("impacto", 2), esforco=ant.get("esforco", 2), confianca="codigo")
    reg.gravar(d)
    if linhas:
        print(tabela(linhas))
    for x in alertas:
        print(f"- {x}")
    if a.decisao == "manter" and linhas and not any(v["veredito"] == "melhorou" for v in linhas.values()):
        print("\nAtenção: mantido sem nenhuma métrica que tenha melhorado. Diga isso à pessoa ou desfaça.")
    print(f"\nAjuste {' e '.join(a.itens)} registrado ({a.decisao}).")
    if a.decisao == "manter":
        velhos = [i for i, x in fila(d) if i not in a.itens and any(re.match(r"[^:]+:\d+", e) and not e.startswith(PREFIXOS) and checar_evidencia(reg, e) for e in x.get("evidencia") or [])]
        print("Reveja os itens que dependiam disso: nota, linhas citadas e o resumo podem ter mudado." + (f" Evidência que não existe mais: {', '.join(velhos)}." if velhos else ""))


def resumo(reg, d):
    c = {s: [i for i, x in d["itens"].items() if x["status"] == s] for s in STATUS}
    print(f"\n{d['projeto']}: " + " · ".join(f"{len(v)} {STATUS[s]}" for s, v in c.items() if v))
    f = fila(d)
    if f:
        print("\nPróximos, por impacto dividido pelo esforço:")
        for i, x in f[:5]:
            print(f"- {i} {reg.cat[i]['nome']} · impacto {x['impacto']}, esforço {x['esforco']}, {ROT_CONF[x['confianca']]}")
    vazio = [i for i in c["nao_verificado"] if not d["itens"][i].get("justificativa")]
    if vazio:
        print(f"\nAinda sem avaliação: {', '.join(vazio)}")
    return vazio


def cmd_situacao(a):
    reg = Registro(a)
    vazio = resumo(reg, reg.ler())
    if a.completo and vazio:
        raise SystemExit(1)


def cmd_relatorio(a):
    reg = Registro(a)
    d = reg.ler()
    nome = lambda i: f"{i} {reg.cat[i]['nome']}"
    cel = lambda s: str(s or "").replace("|", "\\|").replace("\n", " ")
    ev = lambda x: ", ".join(f"`{e}`" for e in x.get("evidencia") or [])
    o = [f"# Performance: {d['projeto']}", "", f"Atualizado em {d['atualizado']}. Método: um ajuste por vez, medindo antes e depois.", ""]
    if d.get("contexto"):
        o += [f"**Contexto.** {d['contexto']}", ""]
    if d.get("resumo"):
        o += ["## Resumo", "", d["resumo"], ""]
    if d.get("riscos"):
        o += ["## Antes da velocidade: riscos encontrados", ""] + [f"- {x}" for x in d["riscos"]] + [""]
    cont = {s: sum(x["status"] == s for x in d["itens"].values()) for s in STATUS}
    o += ["| " + " | ".join(STATUS.values()) + " |", "|" + " ---: |" * len(STATUS), "| " + " | ".join(str(v) for v in cont.values()) + " |", ""]
    f = fila(d)
    if f:
        o += ["## O que falta, na ordem sugerida", "", "Ordem: impacto dividido pelo esforço, com desconto quando o problema não foi medido.", "",
              "| # | Ajuste | Impacto | Esforço | Base | Onde |", "| ---: | --- | ---: | ---: | --- | --- |"]
        o += [f"| {n} | {nome(i)} | {x['impacto']}/5 | {x['esforco']}/5 | {ROT_CONF[x['confianca']]} | {cel(ev(x))} |" for n, (i, x) in enumerate(f, 1)]
        o.append("")
        for i, x in f:
            o += [f"### {nome(i)}", "", f"- **Problema:** {x['problema']}", f"- **Correção:** {x['correcao']}", f"- **Como medir:** {reg.cat[i]['metrica']}"]
            if x.get("risco"):
                o.append(f"- **Cuidado:** {x['risco']}")
            o.append("")
    if d["ajustes"]:
        o += ["## Ajustes aplicados", ""]
        for x in d["ajustes"]:
            o += [f"### {' + '.join(nome(i) for i in x['itens'])} · {x['em']} · {'mantido' if x['decisao'] == 'manter' else 'desfeito'}", "", x["o_que"], ""]
            if x["linhas"]:
                o += [tabela({k: {**v, "rel": float("inf") if v["rel"] is None else v["rel"]} for k, v in x["linhas"].items()}), ""]
            o += [f"- {y}" for y in x["alertas"]] + [""]
    for s, tit in (("feito", "Já está feito"), ("nao_se_aplica", "Não se aplica"), ("nao_verificado", "Não verificado")):
        it = [(i, x) for i, x in d["itens"].items() if x["status"] == s]
        if it:
            o += [f"## {tit}", ""]
            o += [f"- **{nome(i)}.** " + " ".join(y for y in (x.get("justificativa", "" if s == "feito" else "ainda não avaliado"), ev(x)) if y) for i, x in it] + [""]
    meds = sorted(reg.med.glob("*.json")) if reg.med.exists() else []
    if meds:
        o += ["## Medições", "", "| Rótulo | Quando | Tipo | n | Condições |", "| --- | --- | --- | ---: | --- |"]
        for p in meds:
            m = json.loads(p.read_text(encoding="utf-8"))
            o.append(f"| {m['rotulo']} | {m['quando'].replace('T', ' ')} | {m['tipo']} | {m['n']} | {cel(m['condicoes']) or 'não anotadas'} |")
        o.append("")
    if d.get("limites"):
        o += ["## O que ficou de fora", "", d["limites"], ""]
    p = reg.dir / "RELATORIO.md"
    p.write_text("\n".join(o).rstrip() + "\n", encoding="utf-8")
    print(f"Relatório em {p}")


def main():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    com = argparse.ArgumentParser(add_help=False)
    com.add_argument("--raiz", default=".")
    com.add_argument("--dir", default="docs/performance", help="pasta do registro (relativa à raiz, ou caminho absoluto)")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("iniciar", parents=[com])
    p.add_argument("--projeto")
    p.add_argument("--contexto", help="o que o app faz, para quem e com que volume")
    p.set_defaults(f=cmd_iniciar)

    p = sub.add_parser("medir", parents=[com])
    p.add_argument("urls", nargs="+")
    p.add_argument("--rotulo", required=True)
    p.add_argument("-n", type=int, default=15)
    p.add_argument("--condicoes", help="build, máquina e volume de dados")
    p.add_argument("--cabecalho", action="append", help="'Nome: valor'; enviado só à URL medida e nunca gravado")
    p.add_argument("--timeout", type=float, default=30)
    p.add_argument("--max-segundos", type=float, default=45, help="teto de tempo somando todas as URLs; cada uma faz ao menos 5 repetições")
    p.add_argument("--sem-arquivos", action="store_true", help="não baixa os arquivos citados no HTML")
    p.add_argument("--alvo-autorizado", action="store_true", help="a pessoa confirmou que o endereço remoto é dela")
    p.add_argument("--substituir", action="store_true")
    p.set_defaults(f=cmd_medir)

    p = sub.add_parser("importar", parents=[com])
    p.add_argument("arquivos", nargs="+")
    p.add_argument("--rotulo", required=True)
    p.add_argument("--condicoes")
    p.add_argument("--substituir", action="store_true")
    p.set_defaults(f=cmd_importar)

    p = sub.add_parser("anotar", parents=[com])
    p.add_argument("--rotulo", required=True)
    p.add_argument("--metrica", required=True)
    p.add_argument("--unidade", required=True)
    p.add_argument("--valores", required=True)
    p.add_argument("--como", required=True, help="comando ou passo que gerou o número")
    p.add_argument("--condicoes")
    p.add_argument("--maior-melhor", action="store_true")
    p.add_argument("--substituir", action="store_true")
    p.set_defaults(f=cmd_anotar)

    p = sub.add_parser("comparar", parents=[com])
    p.add_argument("antes")
    p.add_argument("depois")
    p.set_defaults(f=cmd_comparar)

    p = sub.add_parser("lote", parents=[com])
    p.add_argument("arquivo")
    p.set_defaults(f=cmd_lote)

    p = sub.add_parser("ajuste", parents=[com])
    p.add_argument("itens", nargs="+", help="um item, ou mais de um se a mesma mudança resolveu todos")
    p.add_argument("--o-que", required=True, dest="o_que", help="o que mudou, em uma ou duas frases")
    p.add_argument("--antes", nargs="+", help="um ou mais rótulos")
    p.add_argument("--depois", nargs="+", help="os rótulos correspondentes, na mesma ordem")
    p.add_argument("--metrica", action="append", help="guarda só as métricas que contêm este texto")
    p.add_argument("--evidencia", action="append")
    p.add_argument("--decisao", choices=["manter", "desfazer"], required=True)
    p.add_argument("--ainda-falta", help="o que sobrou do mesmo ajuste (o item fica parcial)")
    p.add_argument("--conferi", help="como você confirmou que a mudança na resposta era só a esperada")
    p.add_argument("--sem-medida", help="motivo de não haver número")
    p.set_defaults(f=cmd_ajuste)

    p = sub.add_parser("situacao", parents=[com])
    p.add_argument("--completo", action="store_true", help="sai com erro se houver item sem avaliação")
    p.set_defaults(f=cmd_situacao)

    p = sub.add_parser("relatorio", parents=[com])
    p.set_defaults(f=cmd_relatorio)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
