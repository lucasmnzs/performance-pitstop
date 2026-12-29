#!/usr/bin/env python3
"""Testes dos scripts. Rode: python -m unittest test_pitstop (dentro de scripts/)."""
import gzip
import json
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import pitstop  # noqa: E402
from varredura import Projeto, Varredura, mascarar  # noqa: E402


def varrer(arqs):
    with tempfile.TemporaryDirectory() as d:
        for nome, txt in arqs.items():
            p = Path(d) / nome
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(txt, encoding="utf-8")
        return Varredura(Projeto(d)).rodar()


def onde(v, item, tipo="suspeito"):
    return [s["onde"] for s in v.sinais[item][tipo]]


class TesteVarredura(unittest.TestCase):
    def test_n_mais_1_js(self):
        v = varrer({"a.ts": "const ps = await prisma.pedido.findMany({ take: 10 })\nfor (const p of ps) {\n  p.c = await prisma.cliente.findUnique({ where: { id: p.clienteId } })\n}\n"
                            "const x = await Promise.all(ps.map(async (p) => {\n  return db.query('select 1', [p.id])\n}))\nconst nomes = ps.map((p) => p.nome)\n"})
        self.assertEqual(onde(v, "08"), ["a.ts:3", "a.ts:6"])

    def test_n_mais_1_py(self):
        v = varrer({"a.py": "for p in pedidos:\n    c = session.get(Cliente, p.cliente_id)\nfor p in pedidos:\n    total += p.valor\nsession.get(Loja, 1)\n"})
        self.assertEqual(onde(v, "08"), ["a.py:2"])

    def test_n_mais_1_mostra_todas_as_linhas(self):
        v = varrer({"a.js": "for (const p of ps) {\n  p.c = db.prepare('SELECT nome FROM c WHERE id = ?').get(p.cid);\n  p.i = db.prepare('SELECT id FROM i WHERE pid = ?').all(p.id);\n}\n"})
        self.assertEqual(sorted(set(onde(v, "08"))), ["a.js:2", "a.js:3"])

    def test_em_fila(self):
        v = varrer({"a.ts": "async function f() {\n  const a = await getA()\n  const b = await getB()\n  const c = await getC(b)\n}\n"
                            "async function g(req) {\n  const corpo = await req.json()\n  const u = await getU()\n}\n"})
        self.assertEqual(onde(v, "16"), ["a.ts:3"])

    def test_em_fila_ignora_o_que_esta_dentro(self):
        v = varrer({"a.ts": "const x = await Promise.all(ps.map(async (p) => {\n  const c = await getC(p)\n  return c\n}))\n"})
        self.assertEqual(onde(v, "16"), [])

    def test_script_de_terceiro(self):
        v = varrer({"a.html": "<script src=\"https://x.com/a.js\"></script>\n<script defer src=\"https://x.com/b.js\"></script>\n", "b.tsx": "<Script src=\"https://x.com/w.js\" strategy=\"lazyOnload\" />"})
        self.assertEqual(onde(v, "21"), ["a.html:1"])
        self.assertEqual(sorted(onde(v, "21", "a_favor")), ["a.html:2", "b.tsx:1"])

    def test_supabase(self):
        v = varrer({"a.ts": "const { data } = await supabase.from('pedidos').select('*').eq('loja', 1)\nconst r = await supabase.from('pedidos').select('id, nome').range(0, 49)\n"})
        self.assertEqual(onde(v, "05"), ["a.ts:1"])
        self.assertEqual(onde(v, "24"), ["a.ts:1"])

    def test_indices_sql(self):
        v = varrer({"m.sql": "create table public.pedidos (\n  id uuid primary key,\n  cliente_id uuid references clientes(id),\n  loja_id uuid not null references lojas(id)\n);\n"
                             "create index pedidos_loja on public.pedidos using btree (loja_id, criado_em);\ncreate policy p on pedidos for select using (auth.uid() = dono);\n"
                             "create policy q on pedidos for select using ((select auth.uid()) = dono);\n"})
        msgs = [s["msg"] for s in v.sinais["17"]["suspeito"]]
        self.assertTrue(any("pedidos.cliente_id" in m for m in msgs))
        self.assertFalse(any("pedidos.loja_id" in m for m in msgs))
        self.assertEqual(sum("RLS" in m for m in msgs), 1)

    def test_indices_prisma(self):
        v = varrer({"schema.prisma": "model Pedido {\n  id Int @id\n  clienteId Int\n  lojaId Int\n  cliente Cliente @relation(fields: [clienteId], references: [id])\n"
                                     "  loja Loja @relation(fields: [lojaId], references: [id])\n  @@index([lojaId, criadoEm])\n}\n"})
        self.assertEqual([s["msg"] for s in v.sinais["17"]["suspeito"]], ["relação Pedido.clienteId sem @@index"])

    def test_tempo_limite(self):
        v = varrer({"a.py": "requests.get(url)\nrequests.get(url, timeout=5)\n", "b.ts": "await fetch('https://api.x.com/a')\nawait fetch('https://api.x.com/b', { signal: AbortSignal.timeout(5000) })\nawait fetch('/api/interna')\n"})
        self.assertEqual(sorted(onde(v, "12")), ["a.py:1", "b.ts:1"])

    def test_debounce(self):
        tela = "export function Busca() { const buscar = (q) => fetch('/api/busca?q=' + q)\n return <input placeholder=\"Buscar\" onChange={(e) => %s} /> }"
        self.assertEqual(len(onde(varrer({"a.tsx": tela % "buscar(e.target.value)"}), "04")), 1)
        self.assertEqual(len(onde(varrer({"a.tsx": tela % "debounce(buscar)(e.target.value)"}), "04")), 0)

    def test_dependencias(self):
        v = varrer({"package.json": '{"dependencies": {\n"moment": "2",\n"react": "19",\n"left-pad": "1"\n}}', "a.tsx": "import React from 'react'\nimport moment from 'moment'\n"})
        msgs = {s["onde"]: s["msg"] for s in v.sinais["11"]["suspeito"]}
        self.assertIn("moment é pesada", msgs["package.json:2"])
        self.assertIn("left-pad: sem import", msgs["package.json:4"])
        self.assertNotIn("package.json:3", msgs)

    def test_ignora_comentario_teste_e_env(self):
        v = varrer({"a.ts": "// const x = await supabase.from('a').select('*')\n", "a.test.ts": "supabase.from('a').select('*')\n", ".env": "URL=postgres://u:segredo@h/db\n", "node_modules/x/i.js": "db.query('SELECT * FROM a')"})
        self.assertEqual(onde(v, "24"), [])
        self.assertFalse(any(".env" in r for r in v.p.arqs))

    def test_mascara(self):
        t = mascarar("new Client('postgres://ana:s3nh4@host/db') key='sk-ant-abcdefghijklmnop' senha: 'minhasenha'")
        for s in ("s3nh4", "abcdefghijklmnop", "minhasenha"):
            self.assertNotIn(s, t)

    def test_projeto_vazio(self):
        self.assertEqual(varrer({"a.txt": ""}).pilha(), [])


class Servidor(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        corpo, ct, extra = b"x", "text/plain", {}
        if self.path == "/":
            corpo, ct = b"<html><head><script src='/a.js'></script></head><body><div id=root></div><img src='/i.png'></body></html>", "text/html"
        elif self.path == "/a.js":
            corpo, ct = b"//" + b"a" * 5000, "text/javascript"
        elif self.path == "/lista":
            corpo, ct = json.dumps([{"id": i, "nome": "x" * 50} for i in range(100)]).encode(), "application/json"
            if "gzip" in self.headers.get("Accept-Encoding", ""):
                corpo, extra = gzip.compress(corpo), {"Content-Encoding": "gzip"}
        elif self.path == "/eu":
            extra = {"Set-Cookie": "s=1", "Cache-Control": "public, max-age=60"}
        self.send_response(500 if self.path == "/erro" else 200)
        for k, v in {"Content-Type": ct, "Content-Length": str(len(corpo)), **extra}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)


class TesteCli(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Servidor)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        (self.raiz / "app.js").write_text("a\nb\nc\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args, ok=True):
        r = subprocess.run([sys.executable, str(AQUI / "pitstop.py"), *args, "--raiz", str(self.raiz)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def lote(self, itens, ok=True):
        p = self.raiz / "l.json"
        p.write_text(json.dumps(itens), encoding="utf-8")
        return self.cli("lote", str(p), ok=ok)

    def test_medir_avisos(self):
        s = self.cli("medir", f"{self.url}/", f"{self.url}/lista", f"{self.url}/eu", f"{self.url}/erro", "--rotulo", "a", "-n", "3")
        for t in ("[20]", "[21]", "[09] /a.js", "RISCO: resposta com Set-Cookie", "mede um erro", "gzip"):
            self.assertIn(t, s)
        d = json.loads((self.raiz / "docs/performance/medicoes/a.json").read_text(encoding="utf-8"))
        self.assertEqual(d["detalhes"]["GET /lista"]["linhas_json"], 100)

    def test_medir_recusa_remoto_e_nao_grava_segredo(self):
        self.assertIn("--alvo-autorizado", self.cli("medir", "https://exemplo.com/", "--rotulo", "r", ok=False))
        self.cli("medir", f"{self.url}/lista?token=abc123", "--rotulo", "s", "-n", "2", "--cabecalho", "Authorization: Bearer xyz789")
        t = (self.raiz / "docs/performance/medicoes/s.json").read_text(encoding="utf-8")
        self.assertNotIn("abc123", t)
        self.assertNotIn("xyz789", t)

    def test_ciclo(self):
        self.cli("iniciar", "--projeto", "T")
        self.cli("anotar", "--rotulo", "antes", "--metrica", "consultas", "--unidade", "consultas", "--valores", "301", "--como", "log")
        self.cli("anotar", "--rotulo", "depois", "--metrica", "consultas", "--unidade", "consultas", "--valores", "3", "--como", "log")
        self.lote({"riscos": ["a API devolve senha_hash"], "itens": []})
        self.lote([{"item": "08", "status": "falta", "impacto": 5, "esforco": 2, "confianca": "medido", "evidencia": ["app.js:2", "medicao: antes"], "problema": "uma consulta por linha", "correcao": "buscar em lote"},
                   {"item": "02", "status": "falta", "impacto": 5, "esforco": 1, "confianca": "suposicao", "evidencia": ["app.js"], "problema": "imagens pesadas", "correcao": "converter para webp"},
                   {"item": "13", "status": "nao_se_aplica", "justificativa": "não há chamada de IA no código"}])
        self.cli("situacao", "--completo", ok=False)
        s = self.cli("ajuste", "08", "--antes", "antes", "--depois", "depois", "--decisao", "manter", "--o-que", "em lote", "--evidencia", "app.js:2")
        self.assertIn("melhorou", s)
        self.cli("relatorio")
        t = (self.raiz / "docs/performance/RELATORIO.md").read_text(encoding="utf-8")
        self.assertIn("Ajustes aplicados", t)
        self.assertLess(t.index("devolve senha_hash"), t.index("O que falta"))
        self.assertRegex(t, r"\| 301 consultas \| 3 consultas \| -99% \| melhorou \|")
        self.assertTrue(all(re.search(rf"\b{n:02d} ", t) for n in range(1, 32)))

    def test_ajuste_de_dois_itens_com_celular(self):
        self.cli("iniciar")
        for r, v, campo in (("a", 9000, "cpf"), ("b", 3000, "nome")):
            (self.raiz / f"{r}.json").write_text(json.dumps({"pitstop": "navegador", "url": "http://localhost/", "status": 200, "metricas": {"conteúdo principal": ["ms", v], "LCP": ["ms", None]}}), encoding="utf-8")
            self.cli("importar", *[str(self.raiz / f"{r}.json")] * 3, "--rotulo", f"cel-{r}")
            med = {"metricas": {"GET /l · tamanho": {"unidade": "KB", "amostras": [v / 10]}, "GET /o · tamanho": {"unidade": "KB", "amostras": [5]}}, "condicoes": "", "tipo": "http", "n": 1, "rotulo": r, "quando": "2026-01-01T00:00:00",
                   "detalhes": {"GET /l": {"status": [200], "corpo_hash": r, "linhas_json": 9, "campos": ["[].id", f"[].{campo}"]}, "GET /o": {"status": [200], "corpo_hash": "z"}}}
            (self.raiz / f"docs/performance/medicoes/{r}.json").write_text(json.dumps(med), encoding="utf-8")
        self.assertIn("saiu: [].cpf; entrou: [].nome", self.cli("comparar", "a", "b"))
        s = self.cli("ajuste", "08", "24", "--antes", "a", "cel-a", "--depois", "b", "cel-b", "--metrica", "/l", "--metrica", "principal", "--conferi", "9 linhas iguais",
                     "--decisao", "manter", "--o-que", "consulta única", "--evidencia", "app.js:1")
        self.assertIn("| / · conteúdo principal | 9.000 ms | 3.000 ms | -67% | melhorou |", s)
        self.assertIn("Conferido: 9 linhas iguais", s)
        self.assertNotIn("GET /o", s)
        d = json.loads((self.raiz / "docs/performance/pitstop.json").read_text(encoding="utf-8"))
        self.assertEqual((d["itens"]["08"]["status"], d["itens"]["24"]["status"], len(d["ajustes"])), ("feito", "feito", 1))
        self.cli("relatorio")

    def test_lote_recusa(self):
        self.cli("iniciar")
        for x in ({"item": "8", "status": "feito"}, {"item": "08", "status": "feito"}, {"item": "08", "status": "feito", "evidencia": ["nada.js:1"]},
                  {"item": "08", "status": "feito", "evidencia": ["app.js:99"]}, {"item": "13", "status": "nao_se_aplica", "justificativa": "não"},
                  {"item": "08", "status": "falta", "impacto": 5, "esforco": 1, "confianca": "medido", "evidencia": ["app.js:1"], "problema": "x" * 12, "correcao": "y" * 12}):
            self.assertIn("Nada foi gravado", self.lote([x], ok=False))

    def test_importar_lighthouse(self):
        for n, v in enumerate((2000, 2200, 2100)):
            (self.raiz / f"lh{n}.json").write_text(json.dumps({"lighthouseVersion": "13", "finalDisplayedUrl": "http://localhost/x", "categories": {"performance": {"score": 0.5}},
                                                               "audits": {"largest-contentful-paint": {"numericValue": v}}}), encoding="utf-8")
        s = self.cli("importar", *(str(self.raiz / f"lh{n}.json") for n in range(3)), "--rotulo", "lh")
        self.assertIn("| /x · LCP | 2.100 ms |", s)


class TesteComparar(unittest.TestCase):
    def av(self, a, d, un="ms", **k):
        return pitstop.avaliar({"unidade": un, "amostras": a, **k}, {"unidade": un, "amostras": d})["veredito"]

    def test_veredito(self):
        self.assertEqual(self.av([100, 101, 99, 100, 102], [50, 51, 49, 50, 52]), "melhorou")
        self.assertEqual(self.av([50, 51, 49, 50, 52], [100, 101, 99, 100, 102]), "piorou")
        self.assertEqual(self.av([100, 140, 70, 120, 90], [90, 130, 65, 115, 85]), "dentro do ruído")
        self.assertEqual(self.av([100, 100, 100], [98, 98, 98]), "dentro do ruído")
        self.assertEqual(self.av([100], [50]), "poucas amostras")
        self.assertEqual(self.av([0], [0], "n"), "igual")
        self.assertEqual(self.av([0.9], [0.98], "KB"), "igual")
        self.assertEqual(self.av([50], [90], "pontos", melhor="maior"), "melhorou")

    def test_alerta_de_erro(self):
        def m(status, h):
            return {"metricas": {"t": {"unidade": "ms", "amostras": [1, 1, 1]}}, "detalhes": {"GET /": {"status": [status], "corpo_hash": h}}, "condicoes": "x"}
        self.assertIn("status mudou", " ".join(pitstop.comparar(m(200, "a"), m(500, "b"))[1]))
        self.assertIn("idêntica", " ".join(pitstop.comparar(m(200, "a"), m(200, "a"))[1]))


if __name__ == "__main__":
    unittest.main()
