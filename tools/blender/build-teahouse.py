"""
Casa de chá de beira de estrada (chaya): o ponto de descanso dos viajantes. Casinha simples de
3 x 3 vãos sob um telhado só, de lascas de madeira em duas águas (cumeeira ao longo de x). Os dois
vãos do fundo são a parte fechada (barro com saia de tábuas; para a frente, uma porta de correr de
shoji e uma janela de treliça); o vão da frente é um alpendre ABERTO de chão de terra batida,
sustentado por quatro pilares, com o forro e os caibros aparentes.

No alpendre e na frente: três bancos-plataforma (shogi), um deles coberto com pano e com a bandeja
de chá, o fogareiro de barro com a chaleira de bronze sobre uma base de pedra, um barril d'água com
a concha, uma estante com potes, o noren índigo pendurado numa vara de bambu no vão do meio e uma
lanterna de papel alta num poste ao lado da entrada.

Jogo: a Nagi ENTRA andando no alpendre pelo vão do meio (ou pelos lados), passando por baixo do
noren, que não tem colisão. A parte fechada é um bloco só. Os bancos têm colisão (ela sobe pulando).
De fora, ela se pendura no beiral da frente ou no de trás (aba de colisão a ~2,8 m) e anda no
telhado até a cumeeira.

Rodar:  blender -b -P tools/blender/build-teahouse.py   (ou: npm run assets:build -- teahouse)
Gera:   assets-src/teahouse.blend, frontend/public/assets/models/teahouse.glb,
        docs/previews/teahouse.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import FASCIA, Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M
N = 3                               # vãos de frente e de fundo
X1 = Z1 = N * K / 2                 # meia largura e meia profundidade da planta
ZW = Z1 - K                         # parede da frente da parte fechada (o alpendre vai de ZW a Z1)
# Topo das paredes. Com o telhado de lascas, a aba de colisão fica a ~2,78 m (a Nagi alcança do chão,
# e também de cima dos bancos da frente) e a laje de colisão do telhado, que cobre a planta inteira,
# começa a ~2,33 m: ela anda no alpendre e ainda cabe em pé em cima do banco de dentro
PLATE = 2.85
TOP_BEAM = S.BEAM * 1.3             # altura da viga do topo que frame() desenha
FOOT = 0.2                          # base de pedra da parte fechada
SKIRT = 1.0                         # topo da saia de tábuas
RAIL = 2.25                         # travessa acima da porta
ROOF = dict(S.ROOF_SHINGLE)
BENCH_H = 0.4                       # altura dos bancos
RAFTER = 0.1                        # altura dos caibros sob o forro
RAFTER_XS = (-K, -K / 2, 0.0, K / 2, K)

# Bancos (x0, z0, x1, z1): um dentro do alpendre, sob a janela, e dois na frente, logo depois da linha
# do beiral (debaixo dele o pulo esbarra na laje do telhado; fora, o banco serve de degrau para o beiral)
BENCH_IN = (-2.55, 1.1, -0.75, 1.7)
BENCH_LEFT = (-2.85, 3.95, -1.05, 4.55)
BENCH_RIGHT = (0.95, 3.95, 2.75, 4.55)     # o do pano
STOVE = (1.38, 1.86, 2.14, 2.58)           # base de pedra do fogareiro
STOVE_H = 0.36
BARREL = (2.43, 2.22)                      # centro do barril, encostado na base do fogareiro
SHELF = (1.1, ZW + 0.08, 2.4, ZW + 0.4)    # estante de potes, na parede do vão direito
SHELF_H = 1.5
NOREN_Y = (1.75, 2.35)                     # de onde até onde o pano desce
LANTERN = (-0.88, 4.25)                    # poste da lanterna, na ponta do banco, fora do beiral


def lathe(b, mat, x, z, profile, sides=6, top=None, phase=0.5, around=False):
    """
    Sólido de revolução facetado em torno do eixo vertical em (x, z). `profile` = [(raio, y), ...],
    de baixo para cima. `top`: material da tampa no último anel. `phase` = 0 põe uma face virada
    para +z (com 6 lados); 0,5 põe uma quina. `around`: gira a textura para o veio dar a volta (aros).
    """
    def ring(r, y):
        return [(x + r * math.cos(2 * math.pi * (i + phase) / sides), y, z + r * math.sin(2 * math.pi * (i + phase) / sides))
                for i in range(sides)]

    rings = [ring(r, y) for r, y in profile]
    v = 0.0
    for (r0, y0), (r1, y1), lo, hi in zip(profile, profile[1:], rings, rings[1:]):
        slant = math.hypot(r1 - r0, y1 - y0)
        w = 2 * max(r0, r1) * math.sin(math.pi / sides) / T
        for i in range(sides):
            j = (i + 1) % sides
            mid = 2 * math.pi * (i + phase + 0.5) / sides
            out = (math.cos(mid) * (y1 - y0), r0 - r1, math.sin(mid) * (y1 - y0))
            uvs = [(i * w, v / T), ((i + 1) * w, v / T), ((i + 1) * w, (v + slant) / T), (i * w, (v + slant) / T)]
            if around:
                uvs = [(q, p) for p, q in uvs]
            b.quad(mat, [lo[i], lo[j], hi[j], hi[i]], uvs, out)
        v += slant
    if top:
        b.quad(top, rings[-1], [(p[0] / T, p[2] / T) for p in rings[-1]], (0, 1, 0))


def rafter(b, x, pts, cap, w=0.08, d=RAFTER):
    """
    Caibro encostado por baixo do telhado, passando pelos pontos (y, z) da face de baixo das lascas.
    Só o que se vê de baixo: fundo e dois lados em cada trecho, e o topo na ponta do beiral
    (`cap` = +1 ou -1: para que lado a ponta olha).
    """
    h = w / 2
    v = 0.0
    for (ya, za), (yb, zb) in zip(pts, pts[1:]):
        length = math.hypot(zb - za, yb - ya) / T
        b.quad(S.DARK, [(x - h, ya - d, za), (x + h, ya - d, za), (x + h, yb - d, zb), (x - h, yb - d, zb)],
               [(0, v), (w / T, v), (w / T, v + length), (0, v + length)], (0, -1, 0))
        for side in (-1, 1):
            xs = x + side * h
            b.quad(S.DARK, [(xs, ya - d, za), (xs, ya, za), (xs, yb, zb), (xs, yb - d, zb)],
                   [(0, v), (d / T, v), (d / T, v + length), (0, v + length)], (side, 0, 0))
        v += length
    (ya, za) = pts[0]
    b.quad(S.DARK, [(x - h, ya - d, za), (x + h, ya - d, za), (x + h, ya, za), (x - h, ya, za)],
           [(0, 0), (w / T, 0), (w / T, d / T), (0, d / T)], (0, 0, cap))


def earth_bay(b, a, c, window=False):
    """Vão fechado: saia de tábuas, barro e uma faixa de reboco em cima; a janela fica no meio do vão."""
    b.wall(a, c, FOOT, SKIRT, S.WOOD)
    b.wall(a, c, SKIRT, RAIL, S.EARTH)
    b.wall(a, c, RAIL, PLATE, S.PLASTER)
    if window:
        (ax, az), (cx, cz) = a, c
        k = 0.36 / math.hypot(cx - ax, cz - az)
        p = (ax + (cx - ax) * k, az + (cz - az) * k)
        q = (cx + (ax - cx) * k, cz + (az - cz) * k)
        b.panel(p, q, SKIRT + 0.2, RAIL - 0.2, 'lattice')


def open_bay(b, a, c, kind):
    """Vão com porta até a travessa e reboco em cima."""
    b.wall(a, c, FOOT, RAIL, kind)
    b.wall(a, c, RAIL, PLATE, S.PLASTER)


def closed_part(b):
    """Os dois vãos do fundo: base de pedra, estrutura, paredes e um bloco só de colisão."""
    rect = (-X1, -Z1, X1, ZW)
    b.center = (0.0, (ZW - Z1) / 2)
    b.base((-X1 - 0.12, -Z1 - 0.12, X1 + 0.12, ZW + 0.12), h=FOOT, col=False)
    bays = b.frame(rect, FOOT, PLATE, N, N - 1, rail=RAIL - FOOT, col=False)
    b.col_box((-X1 - 0.1, 0, -Z1 - 0.1), (X1 + 0.1, PLATE, ZW + 0.1))

    # Frente (para o alpendre): janela de treliça, porta de correr de shoji e o vão da estante
    front = bays['front']
    earth_bay(b, *front[0], window=True)
    open_bay(b, *front[1], 'shoji')
    earth_bay(b, *front[2])
    for i, (a, c) in enumerate(bays['right']):
        earth_bay(b, a, c, window=(i == 0))
    for a, c in bays['left']:
        earth_bay(b, a, c)
    for i, (a, c) in enumerate(bays['back']):
        if i == 0:
            open_bay(b, a, c, 'door')   # porta de serviço, de tábuas
        else:
            earth_bay(b, a, c, window=(i == 2))
    # Soleira de pedra na porta de trás
    (ax, _), (cx, _) = bays['back'][0]
    b.box(S.GRANITE, (min(ax, cx) + 0.2, 0, -Z1 - 0.5), (max(ax, cx) - 0.2, 0.1, -Z1 - 0.12), faces='xXzY')


def porch(b):
    """O vão da frente: chão de terra batida, quatro pilares sobre pedras e as vigas do topo."""
    # Chão de terra batida do alpendre até depois dos bancos da frente (3 cm: sem colisão)
    b.box(S.EARTH, (-X1 - 0.3, 0, ZW + 0.12), (X1 + 0.3, 0.03, Z1 + 2.0), faces='xXYZ')
    s, h = S.POST / 2, S.BEAM / 2
    for i in range(N + 1):
        x = -X1 + i * K
        b.box(S.GRANITE, (x - 0.17, 0, Z1 - 0.17), (x + 0.17, 0.08, Z1 + 0.17), faces='xXzZY')
        b.post(x, Z1, 0.08, PLATE)
    # Viga da frente (vista por fora e por dentro) e vigas laterais, da parte fechada aos pilares
    b.box(S.DARK, (-X1 - s, PLATE - TOP_BEAM, Z1 - h), (X1 + s, PLATE, Z1 + h), along='x', faces='zZy')
    for sign in (-1, 1):
        b.box(S.DARK, (sign * X1 - h, PLATE - TOP_BEAM, ZW + s), (sign * X1 + h, PLATE, Z1 - s), along='z', faces='xXy')


def roof_and_ceiling(b):
    """Telhado de lascas; por baixo, no alpendre, o forro, os caibros e o fecho da parede e das empenas."""
    roof = b.roof((-X1, -Z1, X1, Z1), PLATE, ROOF, axis='x', gable_mat=S.EARTH)
    ez = roof['half'][1]
    th, sag = ROOF['thickness'], ROOF['sag']
    rise = math.tan(ROOF['pitch']) * ez

    def under(z):
        """Altura da face de baixo das lascas em z (a mesma curva de roof())."""
        t = 1 - abs(z) / ez
        return roof['eave_y'] + rise * ((1 - sag) * t + sag * t * t) - th

    assert abs(under(Z1) - PLATE) < 1e-6
    zm = (ZW + Z1) / 2   # roof() quebra a curva de meio em meio vão: o forro acompanha as mesmas fiadas
    ym, yw = under(zm), under(ZW)
    # Forro do alpendre: a face de baixo das lascas (o kit só fecha os beirais)
    for (za, ya), (zb, yb) in (((Z1, PLATE), (zm, ym)), ((zm, ym), (ZW, yw))):
        b.quad(S.WOOD, [(-X1, ya, za), (X1, ya, za), (X1, yb, zb), (-X1, yb, zb)], out=(0, -1, 0))
    # Parede de tábuas acima da viga da parte fechada, até o forro
    b.quad(S.WOOD, [(-X1, PLATE, ZW), (X1, PLATE, ZW), (X1, yw, ZW), (-X1, yw, ZW)], out=(0, 0, 1))
    # Empena vista por dentro do alpendre (o kit só desenha a face de fora)
    for sign in (-1, 1):
        x = sign * (X1 - S.BEAM / 2)
        b.quad(S.EARTH, [(x, PLATE, Z1), (x, PLATE, ZW), (x, ym, zm)], out=(-sign, 0, 0))
        b.quad(S.EARTH, [(x, PLATE, ZW), (x, yw, ZW), (x, ym, zm)], out=(-sign, 0, 0))

    # Caibros do alpendre, da ponta do beiral da frente até a parede da parte fechada
    tip_z = ez - 0.07
    tip_y = under(tip_z)
    for x in RAFTER_XS:
        rafter(b, x, [(tip_y, tip_z), (PLATE, Z1), (yw, ZW)], 1)

    # Empenas: pendural e tirante escuros sobre o barro
    peak = under(0.0)
    for sign in (-1, 1):
        x0, x1 = sorted((sign * X1, sign * (X1 + 0.05)))
        out = 'X' if sign > 0 else 'x'
        b.box(S.DARK, (x0, PLATE, -0.08), (x1, peak - 0.05, 0.08), faces=out + 'zZ')
        yt = PLATE + 0.85
        half = (peak - yt) / (peak - PLATE) * Z1 - 0.12
        b.box(S.DARK, (x0, yt - 0.07, -half), (x1, yt + 0.07, half), along='z', faces=out + 'yY')
    return roof


def shogi(b, rect, cloth=False):
    """Banco-plataforma (shogi) de 1,8 x 0,6 m, com 0,4 m de altura; `cloth`: pano por cima, caindo dos lados."""
    x0, z0, x1, z1 = rect
    b.box(S.WOOD, (x0, BENCH_H - 0.06, z0), (x1, BENCH_H, z1), along='x', faces='xXzZY')
    for x in (x0 + 0.12, x1 - 0.12):
        for z in (z0 + 0.08, z1 - 0.08):
            b.box(S.DARK, (x - 0.035, 0, z - 0.035), (x + 0.035, BENCH_H - 0.06, z + 0.035), faces='xXzZ')
    if cloth:
        e, y = 0.012, BENCH_H + 0.012
        xa, xb = x0 + 0.22, x1 - 0.22
        b.quad(S.CLOTH, [(xa, y, z0 - e), (xb, y, z0 - e), (xb, y, z1 + e), (xa, y, z1 + e)], out=(0, 1, 0))
        for z, sign in ((z1 + e, 1), (z0 - e, -1)):
            b.quad(S.CLOTH, [(xa, BENCH_H - 0.2, z), (xb, BENCH_H - 0.2, z), (xb, y, z), (xa, y, z)], out=(0, 0, sign))
        # Bandeja com duas xícaras
        tx, tz = x1 - 0.45, (z0 + z1) / 2
        b.box(S.DARK, (tx - 0.17, y, tz - 0.12), (tx + 0.17, y + 0.025, tz + 0.12), along='x', faces='xXzZY')
        for cx, cz in ((tx - 0.07, tz + 0.03), (tx + 0.08, tz - 0.03)):
            b.box(S.PLASTER, (cx - 0.035, y + 0.025, cz - 0.035), (cx + 0.035, y + 0.09, cz + 0.035), faces='xXzZY')
    b.col_box((x0, 0, z0), (x1, BENCH_H, z1))


def stove_and_barrel(b):
    """Fogareiro de barro com a chaleira de bronze sobre a base de pedra, e o barril d'água ao lado."""
    x0, z0, x1, z1 = STOVE
    b.box(S.STONE, (x0, 0, z0), (x1, STOVE_H, z1), faces='xXzZY')
    x, z = (x0 + x1) / 2, (z0 + z1) / 2
    y = STOVE_H
    lathe(b, S.EARTH, x, z, [(0.23, y), (0.29, y + 0.1), (0.29, y + 0.26)], sides=6, top=S.DARK, phase=0)
    # Boca do fogo, virada para a frente, com a brasa acesa
    zf = z + 0.29 * math.cos(math.pi / 6)
    b.box(S.DARK, (x - 0.1, y + 0.1, zf), (x + 0.1, y + 0.21, zf + 0.006), faces='Z')
    b.box(S.LACQUER, (x - 0.07, y + 0.11, zf), (x + 0.07, y + 0.17, zf + 0.012), faces='Z')
    # Chaleira: corpo bojudo, tampa com pegador, bico e alça
    y += 0.26
    lathe(b, S.BRONZE, x, z, [(0.11, y), (0.18, y + 0.07), (0.18, y + 0.15), (0.08, y + 0.21)], sides=6, top=S.BRONZE)
    b.box(S.BRONZE, (x - 0.025, y + 0.21, z - 0.025), (x + 0.025, y + 0.25, z + 0.025), faces='xXzZY')
    b.beam(S.BRONZE, (x - 0.15, y + 0.12, z), (x - 0.28, y + 0.2, z), 0.04, 0.04)
    arch = [(y + 0.19, -0.13), (y + 0.34, -0.07), (y + 0.34, 0.07), (y + 0.19, 0.13)]
    for (ya, za), (yb, zb) in zip(arch, arch[1:]):
        b.beam(S.BRONZE, (x, ya, z + za), (x, yb, z + zb), 0.022, 0.022, ends=False)

    # Barril de aduelas com aros de bambu, tampa e a concha de bambu em cima
    bx, bz = BARREL
    body = [(0.24, 0.0), (0.285, 0.36), (0.25, 0.72)]
    lathe(b, S.WOOD, bx, bz, body, sides=8, top=S.WOOD)
    for ya, ra, rb in ((0.1, 0.2525, 0.26), (0.56, 0.2678, 0.262)):
        lathe(b, S.BAMBOO, bx, bz, [(ra + 0.012, ya), (rb + 0.012, ya + 0.06)], sides=8, around=True)
    b.beam(S.BAMBOO, (bx - 0.3, 0.745, bz + 0.2), (bx + 0.02, 0.745, bz - 0.02), 0.025, 0.025, bottom=False)
    b.box(S.BAMBOO, (bx - 0.03, 0.72, bz - 0.11), (bx + 0.09, 0.8, bz + 0.01), faces='xXzZY')
    # Um bloco só para os dois (ficam encostados)
    b.col_box((x0, 0, z0), (bx + 0.27, 0.75, z1))


def shelf(b):
    """Estante de três prateleiras encostada na parede, com potes, caixas e tigelas."""
    x0, z0, x1, z1 = SHELF
    for x in (x0, x1 - 0.04):
        b.box(S.DARK, (x, 0, z0), (x + 0.04, SHELF_H, z1), faces='xXZY')
    levels = (0.5, 1.0, SHELF_H - 0.04)
    for y in levels:
        b.box(S.WOOD, (x0 + 0.04, y - 0.04, z0), (x1 - 0.04, y, z1), along='x', faces='YZy' if y > 0.9 else 'YZ')
    zc = (z0 + z1) / 2 + 0.02

    def jar(mat, x, y, r, h):
        lathe(b, mat, x, zc, [(r * 0.62, y), (r, y + h * 0.5), (r * 0.55, y + h)], sides=5, top=S.DARK, phase=0.25)

    def crate(mat, x, y, w, h, d=0.2):
        b.box(mat, (x - w / 2, y, zc - d / 2), (x + w / 2, y + h, zc + d / 2), along='x', faces='xXzZY')

    jar(S.EARTH, x0 + 0.26, levels[0], 0.14, 0.34)
    jar(S.GRANITE, x0 + 0.62, levels[0], 0.12, 0.28)
    crate(S.WOOD, x1 - 0.32, levels[0], 0.36, 0.24)
    jar(S.BRONZE, x1 - 0.26, levels[1], 0.11, 0.26)
    crate(S.LACQUER, x0 + 0.28, levels[1], 0.26, 0.13)
    crate(S.PLASTER, x0 + 0.68, levels[1], 0.14, 0.1, d=0.14)   # pilha de tigelas
    crate(S.WOOD, x0 + 0.5, levels[2], 0.3, 0.16)
    b.col_box((x0, 0, z0), (x1, SHELF_H, z1))


def noren(b):
    """Noren índigo de quatro panos, com fendas, numa vara de bambu presa aos pilares do vão do meio."""
    y0, y1 = NOREN_Y
    zp = Z1 + 0.17
    half = K / 2
    b.beam(S.BAMBOO, (-half - 0.24, y1 + 0.01, zp), (half + 0.24, y1 + 0.01, zp), 0.045, 0.045)
    for sign in (-1, 1):  # ganchos de madeira nos pilares
        x = sign * half
        b.box(S.DARK, (x - 0.025, y1 - 0.06, Z1 + S.POST / 2), (x + 0.025, y1 - 0.012, zp + 0.05), along='z', faces='xXyZ')
    # Faixa inteira em cima e quatro panos soltos embaixo, cada um um pouco torto (dois lados)
    w, split = 2 * half - 0.12, y1 - 0.16
    xa = -w / 2

    def cloth(pts):
        b.quad(S.CLOTH, pts, out=(0, 0, 1))
        b.quad(S.CLOTH, [(px, py, pz - 0.008) for px, py, pz in pts], out=(0, 0, -1))

    cloth([(xa, split, zp), (xa + w, split, zp), (xa + w, y1, zp), (xa, y1, zp)])
    n, gap = 4, 0.025
    pw = (w - gap * (n - 1)) / n
    for i, sway in enumerate((0.03, -0.02, 0.025, -0.035)):
        xl = xa + i * (pw + gap)
        cloth([(xl, y0, zp + sway), (xl + pw, y0, zp + sway * 0.4), (xl + pw, split, zp), (xl, split, zp)])


def lantern(b):
    """Lanterna de papel alta, num poste ao lado da entrada, com um telhadinho de tábuas."""
    x, z = LANTERN
    b.post(x, z, 0, 1.82, size=0.1)
    b.box(S.DARK, (x - 0.2, 1.82, z - 0.2), (x + 0.2, 1.86, z + 0.2), along='x')
    r, ya, yb = 0.15, 1.86, 2.26
    corners = [(x - r, z + r), (x + r, z + r), (x + r, z - r), (x - r, z - r)]
    outs = [(0, 0, 1), (1, 0, 0), (0, 0, -1), (-1, 0, 0)]
    for (p, q), out in zip(zip(corners, corners[1:] + corners[:1]), outs):
        b.quad(S.PANELS, [(p[0], ya, p[1]), (q[0], ya, q[1]), (q[0], yb, q[1]), (p[0], yb, p[1])],
               [(0, 0), (1, 0), (1, 1), (0, 1)], out, rect=S.PANEL['shoji'])
    e, top = 0.3, (x, yb + 0.2, z)
    eave = [(x - e, yb, z + e), (x + e, yb, z + e), (x + e, yb, z - e), (x - e, yb, z - e)]
    for (p, q), out in zip(zip(eave, eave[1:] + eave[:1]), outs):
        b.quad(S.WOOD, [p, q, top], out=(out[0], 0.6, out[2]))
    b.quad(S.DARK, eave, out=(0, -1, 0))


def build():
    b = Building('teahouse')
    closed_part(b)
    porch(b)
    roof = roof_and_ceiling(b)
    shogi(b, BENCH_IN)
    shogi(b, BENCH_LEFT)
    shogi(b, BENCH_RIGHT, cloth=True)
    stove_and_barrel(b)
    shelf(b)
    noren(b)
    lantern(b)

    # Conferência das medidas de jogo (a Nagi entra andando no alpendre e alcança o beiral do chão)
    clear = roof['lip_y'] - FASCIA
    assert S.EAVE_GRAB[0] <= roof['lip_y'] <= S.EAVE_GRAB[1], f'aba de colisão fora do alcance: {roof["lip_y"]:.2f}'
    assert clear >= S.OPENING_MIN[1], f'altura livre sob a laje do telhado: {clear:.2f} m'
    assert K - S.POST >= S.OPENING_MIN[0]
    assert clear - BENCH_H >= 1.85, 'não cabe em pé em cima do banco, debaixo do beiral'
    print(f'TEAHOUSE passagem: vao_entre_pilares={K - S.POST:.2f} altura_livre_viga={PLATE - TOP_BEAM:.2f} '
          f'altura_livre_colisao={clear:.2f} noren={NOREN_Y[0]:.2f}-{NOREN_Y[1]:.2f} m')
    return b


finish(build(), budget=1200)
