"""Desenha a pixel art do README. Precisa de Pillow: python docs/desenhar.py

Cada figura é pintada numa grade pequena e vira SVG com retângulos: fica nítida em
qualquer tamanho e pesa poucos KB. A imagem social sai em PNG, que é o que o GitHub aceita.
"""
from pathlib import Path

from PIL import Image, ImageDraw

AQUI = Path(__file__).parent

COR = dict(
    ceu="#a9dcea", ceu2="#c4e8ee", ceu3="#e0f3ef", nuvem="#ffffff", nuvem2="#dcf0f3",
    morro="#6bb286", morro2="#539a72", faixa="#1f2740", faixa2="#2c3657", creme="#fff3d6", creme2="#e2cfa6",
    parede="#f1e2c2", parede2="#d8c49c", vermelho="#d9463c", vermelho2="#a8322c", amarelo="#ffc62e", amarelo2="#d99a12",
    boxe="#2a3049", boxe2="#1b2034", boxe3="#3b4363", asfalto="#5a6072", asfalto2="#4c5264", asfalto3="#6a7084",
    preto="#14172a", cinza="#9aa1b5", cinza2="#c9cedb", verde="#3fcf72", verde2="#25994f", azul="#2f73d6", azul2="#2255a4",
    branco="#ffffff", pele="#e8b088", led="#ff5a4a", ledv="#4be37f", apagado="#2b1f2c",
)

F5 = {k: v.split("/") for k, v in {
    "A": "01110/10001/10001/11111/10001/10001/10001", "B": "11110/10001/10001/11110/10001/10001/11110",
    "C": "01111/10000/10000/10000/10000/10000/01111", "D": "11110/10001/10001/10001/10001/10001/11110",
    "E": "11111/10000/10000/11110/10000/10000/11111", "F": "11111/10000/10000/11110/10000/10000/10000",
    "G": "01111/10000/10000/10011/10001/10001/01111", "H": "10001/10001/10001/11111/10001/10001/10001",
    "I": "111/010/010/010/010/010/111", "J": "00111/00010/00010/00010/10010/10010/01100",
    "L": "10000/10000/10000/10000/10000/10000/11111", "M": "10001/11011/10101/10101/10001/10001/10001",
    "N": "10001/11001/10101/10011/10001/10001/10001", "O": "01110/10001/10001/10001/10001/10001/01110",
    "P": "11110/10001/10001/11110/10000/10000/10000", "Q": "01110/10001/10001/10001/10101/10010/01101",
    "R": "11110/10001/10001/11110/10100/10010/10001", "S": "01111/10000/10000/01110/00001/00001/11110",
    "T": "11111/00100/00100/00100/00100/00100/00100", "U": "10001/10001/10001/10001/10001/10001/01110",
    "V": "10001/10001/10001/10001/10001/01010/00100", "X": "10001/10001/01010/00100/01010/10001/10001",
    "Z": "11111/00001/00010/00100/01000/10000/11111", "Ç": "01111/10000/10000/10000/10000/10000/01111/00100/01100",
    "0": "01110/10001/10011/10101/11001/10001/01110", "1": "010/110/010/010/010/010/111",
    "2": "01110/10001/00001/00110/01000/10000/11111", "3": "11110/00001/00001/01110/00001/00001/11110",
    "4": "00010/00110/01010/10010/11111/00010/00010", "5": "11111/10000/11110/00001/00001/10001/01110",
    "6": "01110/10000/10000/11110/10001/10001/01110", "7": "11111/00001/00010/00100/01000/01000/01000",
    "8": "01110/10001/10001/01110/10001/10001/01110", "9": "01110/10001/10001/01111/00001/00001/01110",
    ",": "00/00/00/00/00/11/01/10", ".": "0/0/0/0/0/0/1", " ": "000/000/000/000/000/000/000", ":": "0/0/1/0/1/0/0",
    "s": "0000/0000/0111/1000/0110/0001/1110",
}.items()}
F3 = {k: v.split("/") for k, v in {
    "A": "010/101/111/101/101", "B": "110/101/110/101/110", "C": "011/100/100/100/011", "D": "110/101/101/101/110",
    "E": "111/100/110/100/111", "I": "1/1/1/1/1", "M": "10001/11011/10101/10001/10001", "N": "1001/1101/1011/1001/1001",
    "O": "111/101/101/101/111", "P": "110/101/110/100/100", "R": "110/101/110/101/101", "S": "011/100/010/001/110",
    "T": "111/010/010/010/010", "V": "101/101/101/101/010", "L": "100/100/100/100/111", "0": "111/101/101/101/111",
    "1": "01/11/01/01/01", "3": "111/001/011/001/111", "4": "101/101/111/001/001", "8": "111/101/111/101/111",
    "9": "111/101/111/001/111", "7": "111/001/010/010/010", "2": "111/001/111/100/111", "5": "111/100/111/001/111",
    "6": "111/100/111/101/111", " ": "00/00/00/00/00", ",": "0/0/0/1/1", "F": "111/100/110/100/100", "U": "101/101/101/101/111",
    "s": "00/11/10/01/11", "G": "011/100/101/101/011", "Ç": "011/100/100/011/010",
}.items()}


def tela(l, a, fundo=None):
    im = Image.new("RGBA", (l, a), COR.get(fundo, (0, 0, 0, 0)))
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    return im, d


def ret(d, x, y, l, a, cor):
    d.rectangle([x, y, x + l - 1, y + a - 1], fill=COR[cor])


def largura(txt, fonte=F5, n=1):
    return sum((len(fonte[c][0]) + 1) * n for c in txt) - n


def escrever(d, x, y, txt, cor, fonte=F5, n=1):
    for c in txt:
        g = fonte[c]
        for j, linha in enumerate(g):
            for i, p in enumerate(linha):
                if p == "1":
                    ret(d, x + i * n, y + j * n, n, n, cor)
        x += (len(g[0]) + 1) * n
    return x


def disco(d, cx, cy, r, cor):
    """Círculo simétrico na grade, com centro entre pixels (diâmetro par)."""
    for y in range(-r, r):
        for x in range(-r, r):
            if (x + .5) ** 2 + (y + .5) ** 2 <= (r - .1) ** 2:
                d.point((cx + x, cy + y), COR[cor])


def caminhos(im):
    """Junta pixels vizinhos da mesma cor em retângulos e devolve um <path> por cor."""
    l, a = im.size
    px = im.load()
    visto = set()
    por_cor = {}
    for y in range(a):
        for x in range(l):
            c = px[x, y]
            if c[3] == 0 or (x, y) in visto:
                continue
            w = 1
            while x + w < l and px[x + w, y] == c and (x + w, y) not in visto:
                w += 1
            h = 1
            while y + h < a and all(px[i, y + h] == c and (i, y + h) not in visto for i in range(x, x + w)):
                h += 1
            visto.update((i, j) for i in range(x, x + w) for j in range(y, y + h))
            por_cor.setdefault(c, []).append(f"M{x} {y}h{w}v{h}h-{w}z")
    return "".join('<path fill="#%02x%02x%02x" d="%s"/>' % (*c[:3], "".join(p)) for c, p in por_cor.items())


def g(im, classe="", x=0, y=0):
    corpo = caminhos(im)
    if classe:
        corpo = f'<g class="{classe}">{corpo}</g>'
    return f'<g transform="translate({x} {y})">{corpo}</g>' if x or y else corpo


def salvar(nome, l, a, corpo, titulo, css=""):
    estilo = f"<style>{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>" if css else ""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {l} {a}" width="{l * 4}" height="{a * 4}" '
           f'shape-rendering="crispEdges" role="img" aria-label="{titulo}"><title>{titulo}</title>{estilo}{corpo}</svg>\n')
    (AQUI / nome).write_text(svg, encoding="utf-8", newline="\n")
    print(f"{nome}: {len(svg) / 1024:.1f} KB")


# ---------- peças ----------

def roda(faixa="amarelo", quadro=0):
    im, d = tela(16, 16)
    disco(d, 8, 8, 8, "preto")
    disco(d, 8, 8, 6, faixa)
    disco(d, 8, 8, 5, "preto")
    disco(d, 8, 8, 4, "cinza")
    if quadro == 0:
        ret(d, 7, 4, 2, 8, "boxe"); ret(d, 4, 7, 8, 2, "boxe")
    else:
        for i in range(-3, 3):
            d.point((8 + i, 8 + i), COR["boxe"]); d.point((7 - i, 8 + i), COR["boxe"])
            d.point((8 + i, 7 + i), COR["boxe"]); d.point((8 - i, 8 + i), COR["boxe"])
    ret(d, 7, 7, 2, 2, "creme")
    return im


def carro():
    """Monoposto de perfil, virado para a direita, sem as rodas. 92 x 26."""
    im, d = tela(92, 26)
    p = lambda pts, c: d.polygon(pts, fill=COR[c])
    ret(d, 14, 21, 62, 2, "preto")                                   # assoalho
    p([(9, 20), (12, 13), (24, 6), (30, 4), (36, 4), (38, 10), (58, 11), (74, 15), (86, 20), (86, 21), (9, 21)], "amarelo")
    p([(16, 21), (22, 15), (56, 15), (70, 19), (72, 21)], "amarelo2")  # lateral
    p([(35, 16), (50, 16), (48, 19), (33, 19)], "preto")             # entrada de ar
    ret(d, 32, 4, 5, 4, "preto")                                     # tomada de ar
    ret(d, 2, 3, 11, 2, "vermelho"); ret(d, 2, 5, 11, 1, "vermelho2")  # aerofólio
    ret(d, 1, 2, 3, 11, "faixa"); ret(d, 9, 6, 2, 9, "faixa")
    disco(d, 44, 8, 4, "branco"); ret(d, 44, 7, 4, 2, "azul"); ret(d, 41, 5, 5, 1, "vermelho")  # capacete
    d.line([(38, 5), (42, 3), (47, 3), (52, 10)], fill=COR["faixa"])  # halo
    ret(d, 38, 10, 14, 1, "faixa")
    ret(d, 82, 20, 9, 2, "vermelho"); ret(d, 88, 16, 3, 6, "faixa")  # asa dianteira
    ret(d, 52, 12, 9, 8, "creme"); ret(d, 51, 13, 11, 6, "creme"); escrever(d, 53, 14, "31", "faixa", F3)
    ret(d, 14, 14, 20, 1, "vermelho"); ret(d, 24, 9, 12, 1, "vermelho")
    return im


def mecanico(pose="em_pe", cor="azul"):
    """Equipe do box. 14 x 22."""
    esc = {"azul": "azul2", "vermelho": "vermelho2"}[cor]
    im, d = tela(14, 22)
    y = 5 if pose == "agachado" else 0
    disco(d, 7, y + 4, 4, "branco"); ret(d, 7, y + 3, 4, 2, "preto"); ret(d, 4, y, 6, 1, cor)
    ret(d, 4, y + 8, 6, 7, cor); ret(d, 4, y + 8, 2, 7, esc)
    ret(d, 4, y + 12, 6, 1, "creme")
    if pose == "agachado":
        ret(d, 3, 19, 8, 2, esc); ret(d, 2, 20, 4, 2, "preto"); ret(d, 9, 20, 4, 2, "preto")
        ret(d, 9, y + 9, 5, 2, cor); ret(d, 12, y + 9, 2, 2, "preto")
    else:
        ret(d, 4, 15, 2, 5, esc); ret(d, 8, 15, 2, 5, cor)
        ret(d, 3, 20, 3, 2, "preto"); ret(d, 8, 20, 3, 2, "preto")
        ret(d, 9, 9, 4, 2, cor); ret(d, 12, 9, 2, 2, "preto")
    return im


def placa(cor, txt):
    im, d = tela(21, 32)
    ret(d, 9, 11, 2, 21, "cinza2"); ret(d, 0, 0, 21, 11, "preto"); ret(d, 1, 1, 19, 9, cor)
    escrever(d, (21 - largura(txt, F3)) // 2, 3, txt, "branco", F3)
    return im


def painel(txt, cor):
    im, d = tela(56, 21)
    ret(d, 0, 0, 56, 21, "preto"); ret(d, 1, 1, 54, 19, "faixa2"); ret(d, 2, 2, 52, 17, "apagado")
    escrever(d, 4, 4, "VOLTA", "creme2", F3)
    escrever(d, 53 - largura(txt), 10, txt, cor)
    return im


# ---------- cenário ----------

BOXES = ["TELA", "REDE", "API", "SERVIDOR", "BANCO", "MEDIR"]


def icone_area(d, x, y, nome):
    """Ícone de 14 x 12 dentro de cada box."""
    if nome == "TELA":
        ret(d, x, y, 14, 9, "cinza2"); ret(d, x + 1, y + 1, 12, 7, "azul"); ret(d, x + 2, y + 2, 5, 1, "branco")
        ret(d, x + 2, y + 4, 8, 1, "branco"); ret(d, x + 5, y + 9, 4, 1, "cinza"); ret(d, x + 3, y + 10, 8, 1, "cinza2")
    elif nome == "REDE":
        for i, h in enumerate((3, 5, 8, 11)):
            ret(d, x + 1 + i * 3, y + 11 - h, 2, h, "verde" if i < 3 else "cinza")
    elif nome == "API":
        ret(d, x, y + 3, 5, 6, "amarelo"); ret(d, x + 5, y + 4, 2, 1, "cinza2"); ret(d, x + 5, y + 7, 2, 1, "cinza2")
        ret(d, x + 9, y + 3, 5, 6, "vermelho"); ret(d, x + 8, y + 4, 1, 1, "preto"); ret(d, x + 8, y + 7, 1, 1, "preto")
    elif nome == "SERVIDOR":
        for i in range(3):
            ret(d, x, y + i * 4, 14, 3, "cinza2"); ret(d, x + 1, y + 1 + i * 4, 6, 1, "cinza")
            ret(d, x + 11, y + 1 + i * 4, 2, 1, "verde" if i != 1 else "amarelo")
    elif nome == "BANCO":
        for i in range(3):
            ret(d, x + 1, y + i * 4, 12, 3, "azul"); ret(d, x + 2, y + i * 4, 10, 1, "ceu"); ret(d, x + 1, y + 2 + i * 4, 12, 1, "azul2")
    else:
        disco(d, x + 7, y + 6, 5, "creme"); ret(d, x + 6, y - 1, 2, 2, "cinza2")
        ret(d, x + 7, y + 3, 1, 4, "vermelho"); ret(d, x + 7, y + 6, 3, 1, "vermelho")


def cenario(l=276, a=132, faixa_y=28, vaga=86):
    im, d = tela(l, a, "ceu")
    ret(d, 0, 9, l, 8, "ceu2"); ret(d, 0, 17, l, 14, "ceu3")
    for x, y in ((18, 6), (96, 3), (168, 9)):
        ret(d, x + 4, y, 10, 3, "nuvem"); ret(d, x, y + 3, 20, 3, "nuvem"); ret(d, x + 2, y + 6, 15, 1, "nuvem2")
    for cx, r, c in ((30, 26, "morro"), (150, 30, "morro2"), (90, 24, "morro2"), (208, 26, "morro"), (l, 24, "morro2")):
        d.ellipse([cx - r * 2, faixa_y - r // 3, cx + r * 2, faixa_y + r], fill=COR[c])
    f = faixa_y
    ret(d, 0, f, l, 24, "faixa"); ret(d, 0, f, l, 1, "faixa2"); ret(d, 0, f + 21, l, 1, "creme"); ret(d, 0, f + 22, l, 2, "vermelho")
    t1, t2 = "PERFORMANCE ", "PITSTOP"
    x = (l - largura(t1 + t2, n=2)) // 2
    for dx, dy, c1, c2 in ((1, 1, "preto", "preto"), (0, 0, "creme", "amarelo")):
        fim = escrever(d, x + dx, f + 4 + dy, t1, c1, n=2)
        escrever(d, fim + dx - dx, f + 4 + dy, t2, c2, n=2)
    ret(d, 0, f + 24, l, 40, "parede"); ret(d, 0, f + 24, l, 2, "parede2")
    passo = l // 6
    for i, nome in enumerate(BOXES):
        x = i * passo + 3
        w = passo - 6
        ret(d, x, f + 27, w, 9, "faixa"); escrever(d, x + (w - largura(nome, F3)) // 2, f + 29, nome, "creme", F3)
        ret(d, x, f + 37, w, 27, "boxe"); ret(d, x, f + 37, w, 2, "boxe2"); ret(d, x, f + 58, w, 6, "boxe3")
        for k in range(3):
            ret(d, x + 2, f + 40 + k, w - 4, 1, "boxe2" if k % 2 else "boxe")
        icone_area(d, x + (w - 14) // 2, f + 43, nome)
    for i in range(7):
        ret(d, min(i * passo - 1, l - 2) if i else 0, f + 26, 2, 38, "vermelho")
    y = f + 64
    ret(d, 0, y, l, a - y, "asfalto"); ret(d, 0, y, l, 2, "asfalto2"); ret(d, 0, y + 4, l, 1, "amarelo")
    for k in range(70):
        ret(d, (k * 73) % l, y + 7 + (k * 29) % 26, 2 if k % 3 else 1, 1, "asfalto2" if k % 2 else "asfalto3")
    d.line([(vaga, y + 10), (vaga + 102, y + 10)], fill=COR["creme2"])
    for x in (vaga, vaga + 102):
        ret(d, x, y + 10, 1, 22, "creme2")
    for x in range(0, l, 12):
        ret(d, x, a - 5, 6, 5, "vermelho"); ret(d, x + 6, a - 5, 6, 5, "branco")
    ret(d, 0, a - 6, l, 1, "asfalto2"); ret(d, 0, a - 1, l, 1, "faixa")
    return im


def bandeira(quadro):
    im, d = tela(19, 20)
    ret(d, 0, 0, 1, 20, "cinza2")
    for j in range(4):
        for i in range(6):
            dy = (1 if (i + quadro * 2) % 4 < 2 else 0)
            ret(d, 1 + i * 3, 1 + j * 3 + dy, 3, 3, "preto" if (i + j) % 2 else "branco")
    return im


def sombra(w):
    im, d = tela(w, 3)
    ret(d, 2, 0, w - 4, 3, "asfalto2"); ret(d, 0, 1, w, 1, "asfalto2")
    return im


CARRO_X, CARRO_Y = 92, 95        # canto do carro parado no box
RODA_T, RODA_D = (14, 11), (62, 11)  # rodas, relativas ao carro


def capa():
    l, a = 276, 132
    s = g(cenario())
    s += g(bandeira(0), "q0", 8, 9) + g(bandeira(1), "q1", 8, 9)
    s += g(painel("11,3s", "led"), "antes", 212, 4) + g(painel("6,0s", "ledv"), "depois", 212, 4)
    # quem fica do lado de lá do carro vem antes na pilha
    s += g(mecanico("em_pe"), "", 70, 94)
    s += g(placa("vermelho", "PARE"), "pare", 194, 86) + g(placa("verde2", "VAI"), "vai", 194, 86)
    s += g(mecanico("em_pe", "vermelho"), "", 192, 97)
    # carro
    faixas, d = tela(26, 14)
    ret(d, 4, 1, 20, 1, "creme"); ret(d, 0, 6, 24, 1, "creme"); ret(d, 8, 11, 16, 1, "creme")
    movel = g(sombra(80), "", 6, 25) + g(faixas, "vento", -30, 6)
    chassi = g(carro()) + g(roda(), "", *RODA_T) + f'<g transform="translate({RODA_T[0]} {RODA_T[1]})"><g class="gira"><g class="q1">{caminhos(roda(quadro=1))}</g></g></g>'
    dianteira = (g(roda("vermelho"), "velha", *RODA_D) + g(roda("verde"), "nova", *RODA_D)
                 + f'<g transform="translate({RODA_D[0]} {RODA_D[1]})"><g class="gira verde"><g class="q1">{caminhos(roda("verde", 1))}</g></g></g>'
                 + f'<g transform="translate({RODA_D[0]} {RODA_D[1]})"><g class="gira vermelha"><g class="q1">{caminhos(roda("vermelho", 1))}</g></g></g>')
    s += f'<g transform="translate({CARRO_X} {CARRO_Y})"><g class="carro">{movel}<g class="macaco">{chassi}{dianteira}</g></g></g>'
    # equipe
    faisca, d = tela(16, 16)
    for x, y in ((8, 0), (14, 3), (15, 9), (12, 14), (3, 13), (0, 7), (2, 2)):
        ret(d, x, y, 1, 2, "amarelo"); ret(d, max(x - 1, 0), y + 1, 1, 1, "branco")
    s += g(faisca, "faisca", CARRO_X + RODA_D[0], CARRO_Y + RODA_D[1])
    s += g(mecanico("agachado", "vermelho"), "tira", 134, 105)
    T = "10s"
    css = (
        f".carro{{animation:carro {T} infinite}}"
        "@keyframes carro{0%{transform:translateX(-200px);animation-timing-function:cubic-bezier(.15,.7,.3,1)}15%,54%{transform:none;"
        "animation-timing-function:cubic-bezier(.6,0,.9,.5)}66%,100%{transform:translateX(200px)}}"
        f".macaco{{animation:macaco {T} infinite step-end}}@keyframes macaco{{0%,19%{{transform:none}}20%,48%{{transform:translateY(-2px)}}49%,100%{{transform:none}}}}"
        f".velha{{animation:velha {T} infinite}}@keyframes velha{{0%,25%{{transform:none}}28%{{transform:translateY(8px)}}35%{{transform:translate(-26px,8px);opacity:1}}36%,100%{{transform:translate(-26px,8px);opacity:0}}}}"
        f".nova{{animation:nova {T} infinite}}@keyframes nova{{0%,34%{{transform:translate(30px,8px);opacity:0}}35%{{transform:translate(30px,8px);opacity:1}}41%{{transform:translateY(8px)}}44%,100%{{transform:none;opacity:1}}}}"
        f".tira{{transform:translateX(-10px);animation:tira {T} infinite}}@keyframes tira{{0%,18%{{transform:translate(-10px,0)}}23%,49%{{transform:none}}54%,100%{{transform:translate(-10px,0)}}}}"
        f".faisca{{opacity:0;animation:faisca {T} infinite step-end}}@keyframes faisca{{0%{{opacity:0}}23%{{opacity:1}}24%{{opacity:0}}25%{{opacity:1}}26%{{opacity:0}}45%{{opacity:1}}46%{{opacity:0}}47%{{opacity:1}}48%{{opacity:0}}}}"
        f".vento{{opacity:0;animation:vento {T} infinite step-end}}@keyframes vento{{0%{{opacity:1}}8%{{opacity:0}}57%{{opacity:1}}}}"
        f".gira{{opacity:0;animation:gira {T} infinite step-end}}@keyframes gira{{0%{{opacity:1}}14%{{opacity:0}}54.5%{{opacity:1}}}}"
        ".vermelha{animation-name:girav}@keyframes girav{0%{opacity:1}14%{opacity:0}}"
        ".verde{animation-name:girag}@keyframes girag{0%{opacity:0}54.5%{opacity:1}}"
        f".antes{{animation:antes {T} infinite step-end}}@keyframes antes{{0%{{opacity:1}}68%{{opacity:0}}}}"
        f".depois{{opacity:0;animation:depois {T} infinite step-end}}@keyframes depois{{0%{{opacity:0}}68%{{opacity:1}}72%{{opacity:0}}74%{{opacity:1}}78%{{opacity:0}}80%{{opacity:1}}}}"
        f".pare{{animation:pare {T} infinite step-end}}@keyframes pare{{0%{{opacity:1}}51%{{opacity:0}}}}"
        f".vai{{opacity:0;animation:vai {T} infinite step-end}}@keyframes vai{{0%{{opacity:0}}51%{{opacity:1}}}}"
        ".q0{animation:q0 .5s infinite step-end}.q1{opacity:0;animation:q1 .5s infinite step-end}"
        "@keyframes q0{0%{opacity:1}50%{opacity:0}}@keyframes q1{0%{opacity:0}50%{opacity:1}}.gira .q1{animation-duration:.14s}"
    )
    salvar("capa.svg", l, a, s, "Um carro para no box, a equipe troca uma roda e o painel da volta cai de 11,3 para 6,0 segundos", css)


# ---------- corrida em tempo real ----------

def carrinho(cor, esc):
    im, d = tela(26, 11)
    ret(d, 1, 0, 5, 2, "faixa"); ret(d, 3, 2, 2, 3, "faixa")
    d.polygon([(2, 8), (6, 3), (10, 2), (12, 4), (18, 5), (24, 8)], fill=COR[cor]); ret(d, 5, 7, 14, 2, esc)
    disco(d, 13, 3, 2, "branco"); ret(d, 13, 2, 2, 1, "preto"); ret(d, 23, 7, 3, 2, "faixa")
    for x in (6, 20):
        disco(d, x, 8, 3, "preto"); ret(d, x - 1, 7, 2, 2, "cinza2")
    return im


def corrida():
    l, a, x0, x1 = 276, 92, 62, 214
    im, d = tela(l, a, "faixa")
    ret(d, 0, 0, l, 1, "faixa2")
    escrever(d, 8, 7, "ATÉ A LISTA APARECER".replace("É", "E"), "creme")
    ret(d, 24, 4, 1, 1, "creme"); ret(d, 23, 5, 1, 1, "creme")
    for i, (nome, y) in enumerate((("ANTES", 22), ("DEPOIS", 54))):
        ret(d, 0, y, l, 28, "asfalto"); ret(d, 0, y, l, 1, "asfalto3"); ret(d, 0, y + 27, l, 1, "asfalto2")
        for x in range(x0, x1 - 4, 10):
            ret(d, x, y + 22, 5, 1, "asfalto3")
        escrever(d, 8, y + 10, nome, "creme")
        for j in range(7):
            for k in range(2):
                ret(d, x1 + k * 4, y + j * 4, 4, 4, "branco" if (j + k) % 2 else "preto")
    s = g(im)
    for cor, esc, y, cls in (("vermelho", "vermelho2", 22, "lento"), ("verde", "verde2", 54, "rapido")):
        s += g(carrinho(cor, esc), cls, x1 - 26, y + 8)
    for txt, cor, y, cls in (("11,3s", "led", 22, "chega1"), ("6,0s", "ledv", 54, "chega2")):
        t, d = tela(38, 15)
        ret(d, 0, 0, 38, 15, "preto"); escrever(d, (38 - largura(txt)) // 2, 4, txt, cor)
        s += g(t, cls, 230, y + 6)
    # cronômetro: um dígito por segundo, numa janela que só mostra uma linha
    rolo, d = tela(16, 14 * 12)
    for n in range(12):
        t = str(n)
        escrever(d, 14 - largura(t), n * 14 + 2, t, "amarelo")
    caixa, d = tela(26, 13)
    ret(d, 0, 0, 26, 13, "preto"); escrever(d, 19, 3, "s", "amarelo")
    s += g(caixa, "", 242, 4) + f'<svg x="243" y="5" width="16" height="11" viewBox="0 0 16 11"><g class="rolo">{caminhos(rolo)}</g></svg>'
    T, curso = 15, x1 - 26 - x0
    pc = lambda t: f"{t / T * 100:.2f}%"
    passos = "".join(f"{pc(n)}{{transform:translateY(-{n * 14}px)}}" for n in range(12))
    css = (
        f".lento{{transform:translateX(-{curso * (1 - 6 / 11.3):.1f}px);animation:lento {T}s infinite linear}}.rapido{{animation:rapido {T}s infinite linear}}"
        f"@keyframes lento{{0%{{transform:translateX(-{curso}px)}}{pc(11.3)},100%{{transform:none}}}}"
        f"@keyframes rapido{{0%{{transform:translateX(-{curso}px)}}{pc(6)},100%{{transform:none}}}}"
        f".chega1{{animation:c1 {T}s infinite step-end}}.chega2{{animation:c2 {T}s infinite step-end}}"
        f"@keyframes c1{{0%{{opacity:0}}{pc(11.3)}{{opacity:1}}}}@keyframes c2{{0%{{opacity:0}}{pc(6)}{{opacity:1}}}}"
        f".rolo{{transform:translateY(-84px);animation:rolo {T}s infinite step-end}}@keyframes rolo{{{passos}}}"
    )
    salvar("corrida.svg", l, a, s, "Corrida em tempo real: antes do ajuste a lista leva 11,3 segundos para aparecer, depois leva 6,0", css)


# ---------- os quatro passos e os ícones das áreas ----------

def base_passo(n, cor):
    im, d = tela(48, 48)
    ret(d, 2, 0, 44, 48, "faixa"); ret(d, 0, 2, 48, 44, "faixa"); ret(d, 1, 1, 46, 46, "faixa")
    ret(d, 2, 44, 44, 2, cor)
    ret(d, 3, 3, 9, 9, cor); escrever(d, 6, 5, str(n), "faixa" if cor == "amarelo" else "branco", F3)
    return im, d


def relogio(d, cor):
    disco(d, 25, 25, 15, "cinza2"); disco(d, 25, 25, 13, "creme"); ret(d, 23, 6, 4, 4, "cinza2"); ret(d, 35, 11, 3, 3, "cinza2")
    for x, y in ((24, 13), (24, 35), (13, 24), (35, 24)):
        ret(d, x, y, 2, 2, "cinza")
    d.pieslice([14, 14, 35, 35], -90, 150 if cor == "vermelho" else 0, fill=COR[cor])
    ret(d, 24, 15, 2, 11, "faixa"); ret(d, 23, 23, 4, 4, "faixa")


def passos():
    im, d = base_passo(1, "vermelho"); relogio(d, "vermelho")
    salvar("passo-1.svg", 48, 48, g(im), "Cronômetro com a volta longa")
    im, d = base_passo(2, "azul")
    ret(d, 13, 9, 25, 32, "parede2"); ret(d, 15, 12, 21, 27, "branco"); ret(d, 20, 6, 11, 6, "cinza2"); ret(d, 24, 7, 3, 2, "faixa")
    for i, c in enumerate(("verde2", "vermelho", "verde2", "cinza")):
        y = 15 + i * 6
        ret(d, 17, y, 4, 4, c); ret(d, 23, y + 1, 11 - i % 2 * 3, 2, "cinza2")
    salvar("passo-2.svg", 48, 48, g(im), "Prancheta com a lista de ajustes conferida")
    im, d = base_passo(3, "amarelo")
    im.alpha_composite(roda("verde").resize((32, 32), Image.NEAREST), (10, 9))
    salvar("passo-3.svg", 48, 48, g(im), "Uma roda nova: uma peça trocada por vez")
    im, d = base_passo(4, "verde"); relogio(d, "verde")
    salvar("passo-4.svg", 48, 48, g(im), "Cronômetro com a volta curta")


def areas():
    for nome in BOXES:
        im, d = tela(22, 20)
        ret(d, 1, 0, 20, 20, "faixa"); ret(d, 0, 1, 22, 18, "faixa")
        icone_area(d, 4, 5 if nome in ("TELA", "MEDIR") else 4, nome)
        salvar(f"area-{nome.lower()}.svg", 22, 20, g(im), f"Ícone da área: {nome.lower()}")


# ---------- ícone do plugin e imagem de compartilhamento ----------

def icone():
    im, d = tela(48, 48, "faixa")
    im.alpha_composite(roda("verde").resize((32, 32), Image.NEAREST), (8, 6))
    ret(d, 0, 42, 48, 6, "creme")
    for x in range(0, 48, 12):
        ret(d, x, 42, 6, 6, "vermelho")
    im.resize((528, 528), Image.NEAREST).convert("RGB").quantize(32).save(AQUI.parent / ".claude-plugin/icon.png", optimize=True)


def social():
    l, a = 320, 160
    im = cenario(l, a, 30, 110)
    d = ImageDraw.Draw(im)
    im.alpha_composite(bandeira(0), (10, 11)); im.alpha_composite(painel("6,0s", "ledv"), (254, 4))
    x, y = 116, 106
    im.alpha_composite(sombra(80), (x + 6, y + 25)); im.alpha_composite(carro(), (x, y))
    im.alpha_composite(roda(), (x + RODA_T[0], y + RODA_T[1])); im.alpha_composite(roda("verde"), (x + RODA_D[0], y + RODA_D[1]))
    im.alpha_composite(mecanico(), (90, 106)); im.alpha_composite(placa("verde2", "VAI"), (222, 99)); im.alpha_composite(mecanico("em_pe", "vermelho"), (220, 110))
    ret(d, 0, 137, l, 23, "faixa"); ret(d, 0, 137, l, 1, "creme")
    t = "31 AJUSTES. UM POR VEZ. MEDIDOS."
    escrever(d, (l - largura(t)) // 2, 145, t, "creme")
    im.resize((l * 4, a * 4), Image.NEAREST).convert("RGB").quantize(64).save(AQUI / "social.png", optimize=True)
    print(f"social.png: {(AQUI / 'social.png').stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    capa(); corrida(); passos(); areas(); icone(); social()
