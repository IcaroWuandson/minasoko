"""
Oficina da vila (ferraria e carpintaria): galpão rústico de 4 x 3 vãos, ABERTO NA FRENTE. Paredes de
barro com saia de tábuas em três lados sobre um rodapé de pedra, frente só de pilares escuros, chão
de terra batida e telhado baixo e largo de tábuas em duas águas, com ripas e pedras em cima
segurando as tábuas. Por dentro aparecem o forro, os caibros, as terças e os tirantes.

Dentro: forja de pedra com coifa e chaminé saindo pela água de trás, tina de água ao lado,
bigorna de bronze sobre um toco, bancada de carpinteiro na parede direita e ferramentas penduradas
na parede do fundo. Por fora, tábuas encostadas na parede esquerda.

Jogo: é a exceção entre as construções, a Nagi ENTRA andando pela frente (vãos de 1,66 m entre os
pilares, 2,36 m livres até a laje de colisão do telhado). A colisão é própria: três paredes, os
pilares da frente e os móveis grandes. Do chão ela se pendura no beiral da frente ou no de trás
(aba a ~2,8 m) e anda no telhado até a cumeeira.

Rodar:  blender -b -P tools/blender/build-workshop.py   (ou: npm run assets:build -- workshop)
Gera:   assets-src/workshop.blend, frontend/public/assets/models/workshop.glb,
        docs/previews/workshop.png
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import FASCIA, Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M
NX, NZ = 4, 3                       # vãos de frente e de fundo
X1, Z1 = NX * K / 2, NZ * K / 2     # meia largura e meia profundidade das paredes
# Topo das paredes. Com o telhado abaixo, a aba de colisão fica a ~2,81 m (a Nagi alcança do chão) e a
# laje de colisão do telhado, que cobre a planta inteira, começa a ~2,36 m: dá para andar lá dentro
PLATE = 2.85
TOP_BEAM = S.BEAM * 1.3             # altura da viga do topo que frame() desenha
FOOT = 0.22                         # rodapé de pedra sob as paredes
SKIRT = 1.05                        # topo da saia de tábuas
INNER = 0.04                        # a face de dentro da parede fica este tanto para dentro do eixo
ROOF = dict(S.ROOF_BOARD, overhang=0.8, verge=0.55)
RAFTER = 0.09                       # altura dos caibros sob o forro

# Forja (canto esquerdo do fundo), tina, bigorna e bancada: (x0, z0, x1, z1)
FORGE = (-3.56, -2.65, -2.2, -1.55)
HEARTH_H, HOOD_Y0, HOOD_Y1 = 0.8, 1.7, 2.45
CHIMNEY = (-3.25, -2.62, -2.55, -2.02)
TUB = (-1.62, -2.2, 0.4, 0.62)      # x, z, raio, altura
ANVIL = (-2.15, -0.3)               # centro do toco
BENCH = (2.7, -2.0, 3.56, 0.4)
BENCH_H = 0.86
PLANKS_Z = (1.05, 2.45)             # tábuas encostadas por fora da parede esquerda


def cbox(b, mat, center, size, faces='xXyYzZ', along='y', col=False):
    """Caixa dada pelo centro da base (x, y0, z) e pelo tamanho (sx, sy, sz)."""
    (x, y, z), (sx, sy, sz) = center, size
    b.box(mat, (x - sx / 2, y, z - sz / 2), (x + sx / 2, y + sy, z + sz / 2), along=along, faces=faces, col=col)


def drum(b, mat, x, z, r, y0, y1, sides=8, top=None, inner=None):
    """
    Prisma de `sides` lados (toco, tina). `top`: material da tampa, em y1 - (`inner` ou 0). `inner`:
    desenha também a parede de dentro, da borda até essa profundidade (vasilha aberta).
    """
    ring = [(x + r * math.cos(2 * math.pi * (i + 0.5) / sides), z + r * math.sin(2 * math.pi * (i + 0.5) / sides))
            for i in range(sides)]
    for i, ((ax, az), (bx, bz)) in enumerate(zip(ring, ring[1:] + ring[:1])):
        w = math.hypot(bx - ax, bz - az) / T
        out = ((ax + bx) / 2 - x, 0, (az + bz) / 2 - z)
        uvs = [(i * w, y0 / T), ((i + 1) * w, y0 / T), ((i + 1) * w, y1 / T), (i * w, y1 / T)]
        b.quad(mat, [(ax, y0, az), (bx, y0, bz), (bx, y1, bz), (ax, y1, az)], uvs, out)
        if inner:
            b.quad(mat, [(ax, y1 - inner, az), (bx, y1 - inner, bz), (bx, y1, bz), (ax, y1, az)],
                   [(u, v) for u, v in uvs], tuple(-c for c in out))
    if top:
        y = y1 - (inner or 0.0)
        b.quad(top, [(px, y, pz) for px, pz in ring], [(px / T, pz / T) for px, pz in ring], (0, 1, 0))


def rafter(b, x, sign, eave, ridge, w=0.08, d=RAFTER):
    """
    Caibro sob o telhado, do beiral (ponto `eave` = (y, z) da face de baixo das tábuas) até a
    cumeeira (`ridge`). Só as faces que se veem de baixo: fundo, dois lados e o topo no beiral.
    """
    (ya, za), (yb, zb) = eave, ridge
    length = math.hypot(zb - za, yb - ya) / T
    h = w / 2
    b.quad(S.DARK, [(x - h, ya - d, za), (x + h, ya - d, za), (x + h, yb - d, zb), (x - h, yb - d, zb)],
           [(0, 0), (w / T, 0), (w / T, length), (0, length)], (0, -1, 0))
    for side in (-1, 1):
        xs = x + side * h
        b.quad(S.DARK, [(xs, ya - d, za), (xs, ya, za), (xs, yb, zb), (xs, yb - d, zb)],
               [(0, 0), (d / T, 0), (d / T, length), (0, length)], (side, 0, 0))
    b.quad(S.DARK, [(x - h, ya - d, za), (x + h, ya - d, za), (x + h, ya, za), (x - h, ya, za)],
           [(0, 0), (w / T, 0), (w / T, d / T), (0, d / T)], (0, 0, sign))


def rock(b, rng, x, z, roof_y):
    """Pedra sobre o telhado: tronco de pirâmide torto, com a base acompanhando a água."""
    rx, rz, h = rng.uniform(0.17, 0.25), rng.uniform(0.13, 0.19), rng.uniform(0.11, 0.16)
    yaw = rng.uniform(0, math.pi)
    c, s = math.cos(yaw), math.sin(yaw)
    ox, oz = rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03)

    def corner(sx, sz, k, dx=0.0, dz=0.0):
        px, pz = sx * rx * k + dx, sz * rz * k + dz
        return x + px * c - pz * s, z + px * s + pz * c

    signs = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    base = [(px, roof_y(pz) - 0.02, pz) for px, pz in (corner(sx, sz, 1.0) for sx, sz in signs)]
    top = [(px, roof_y(z) + h * rng.uniform(0.8, 1.0), pz)
           for px, pz in (corner(sx, sz, rng.uniform(0.5, 0.7), ox, oz) for sx, sz in signs)]
    for i in range(4):
        j = (i + 1) % 4
        mid = ((base[i][0] + base[j][0]) / 2 - x, 0.3, (base[i][2] + base[j][2]) / 2 - z)
        b.quad(S.STONE, [base[i], base[j], top[j], top[i]], out=mid)
    b.quad(S.STONE, top, [(p[0] / T, p[2] / T) for p in top], (0, 1, 0))


def walls(b):
    """Três paredes: por fora saia de tábuas e barro, por dentro barro; rodapé de pedra; colisão."""
    top = PLATE - TOP_BEAM
    sides = {
        'back': ((-X1, -Z1), (X1, -Z1), (0, 0, 1)),
        'left': ((-X1, -Z1), (-X1, Z1), (1, 0, 0)),
        'right': ((X1, -Z1), (X1, Z1), (-1, 0, 0)),
    }
    for a, c, inward in sides.values():
        b.center = (0.0, 0.0)
        b.wall(a, c, FOOT, SKIRT, S.WOOD)
        b.wall(a, c, SKIRT, top, S.EARTH)
        # Face de dentro: o kit só desenha a de fora, então viro o "centro" para o lado de fora
        b.center = (a[0] - inward[0] * 50, a[1] - inward[2] * 50)
        b.wall(a, c, 0, top, S.EARTH, offset=INNER)
    b.center = (0.0, 0.0)

    # Régua escura sobre a saia e rodapé de pedra (as laterais fecham os cantos)
    e, f = 0.12, 0.05
    b.box(S.DARK, (-X1, SKIRT - 0.03, -Z1 - f), (X1, SKIRT + 0.08, -Z1), along='x', faces='zyY')
    b.box(S.STONE, (-X1, 0, -Z1 - e), (X1, FOOT, -Z1), faces='zY')
    for sign, out in ((-1, 'x'), (1, 'X')):
        xa, xb = sorted((sign * X1, sign * (X1 + f)))
        b.box(S.DARK, (xa, SKIRT - 0.03, -Z1), (xb, SKIRT + 0.08, Z1), along='z', faces=out + 'yY')
        xa, xb = sorted((sign * X1, sign * (X1 + e)))
        b.box(S.STONE, (xa, 0, -Z1 - e), (xb, FOOT, Z1 + e), faces=out + 'zZY')

    # Face de dentro das vigas do topo (frame() só desenha a de fora) nos quatro lados
    h = S.BEAM / 2
    b.box(S.DARK, (-X1, top, -Z1), (X1, PLATE, -Z1 + h), along='x', faces='Z')
    b.box(S.DARK, (-X1, top, Z1 - h), (X1, PLATE, Z1), along='x', faces='z')
    b.box(S.DARK, (-X1, top, -Z1), (-X1 + h, PLATE, Z1), along='z', faces='X')
    b.box(S.DARK, (X1 - h, top, -Z1), (X1, PLATE, Z1), along='z', faces='x')

    # Janelas de treliça no vão do meio das laterais (por fora e por dentro)
    for x, z0, z1 in ((X1, -0.55, 0.55), (-X1, -0.55, 0.55)):
        b.center = (0.0, 0.0)
        b.panel((x, z0), (x, z1), 1.35, 2.15, 'lattice')
        b.center = (x * 50, 0.0)
        b.panel((x, z0), (x, z1), 1.35, 2.15, 'lattice', offset=INNER + 0.02)
    b.center = (0.0, 0.0)

    # Colisão: uma placa por parede (as laterais cobrem os pilares de canto) e os pilares da frente
    o, i = 0.1, 0.1
    b.col_box((-X1 - o, 0, -Z1 - o), (X1 + o, PLATE, -Z1 + i))
    b.col_box((-X1 - o, 0, -Z1 + i), (-X1 + i, PLATE, Z1 + o))
    b.col_box((X1 - i, 0, -Z1 + i), (X1 + o, PLATE, Z1 + o))
    s = S.POST / 2
    for n in range(1, NX):
        x = -X1 + n * K
        b.col_box((x - s, 0, Z1 - s), (x + s, PLATE, Z1 + s))


def roof_and_ceiling(b):
    """Telhado de tábuas com ripas e pedras; por baixo forro, caibros, terças, tirantes e pendurais."""
    roof = b.roof((-X1, -Z1, X1, Z1), PLATE, ROOF, gable_mat=S.WOOD)
    ex, ez = roof['half']
    th, tan = ROOF['thickness'], math.tan(ROOF['pitch'])
    peak = roof['ridge_y'] - ROOF['ridge'][1] - th   # face de baixo das tábuas na cumeeira

    def roof_y(z):
        return roof['eave_y'] + tan * (ez - abs(z))

    # Forro: a face de baixo das tábuas entre as paredes (o kit só fecha os beirais) e a empena por dentro
    for z in (-Z1, Z1):
        b.quad(S.WOOD, [(-X1, PLATE, z), (X1, PLATE, z), (X1, peak, 0), (-X1, peak, 0)], out=(0, -1, 0))
    for sign in (-1, 1):
        x = sign * (X1 - S.BEAM / 2)
        b.quad(S.WOOD, [(x, PLATE, -Z1), (x, PLATE, Z1), (x, peak, 0)], out=(-sign, 0, 0))
        # Respiro de treliça no alto da empena, por fora
        b.panel((sign * X1, -0.45), (sign * X1, 0.45), PLATE + 0.22, PLATE + 0.72, 'lattice')

    # Caibros do beiral à cumeeira, a cada meio vão (as pontas aparecem por fora, sob o beiral)
    for i in range(-3, 4):
        for sign in (-1, 1):
            rafter(b, i * K / 2, sign, (roof['eave_y'] - th, sign * (ez - 0.05)), (peak, 0.0))
    # Cumeeira e terças: passam pelas empenas e aparecem sob o beiral lateral
    xe = ex - 0.1
    b.box(S.DARK, (-xe, peak - 0.26, -0.08), (xe, peak - 0.07, 0.08), along='x', faces='xXyzZ')
    mid_y = (PLATE + peak) / 2 - RAFTER
    for z in (-Z1 / 2, Z1 / 2):
        b.box(S.DARK, (-xe, mid_y - 0.15, z - 0.07), (xe, mid_y, z + 0.07), along='x', faces='xXyzZ')
    for sign in (-1, 1):  # pontas das vigas do topo das paredes, sob o beiral lateral
        for z in (-Z1, Z1):
            xa, xb = sorted((sign * (X1 + S.POST / 2), sign * xe))
            b.box(S.DARK, (xa, PLATE - TOP_BEAM, z - 0.07), (xb, PLATE, z + 0.07), along='x',
                  faces=('X' if sign > 0 else 'x') + 'yzZ')
    # Tirantes de parede a parede e pendurais até a cumeeira
    for x in (-K, 0.0, K):
        b.box(S.DARK, (x - 0.08, PLATE - 0.2, -Z1 + 0.07), (x + 0.08, PLATE, Z1 - 0.07), along='z', faces='xXy')
        b.post(x, 0.0, PLATE, peak - 0.26, size=0.13, col=False)

    # Ripas ao comprido do telhado e pedras em cima, segurando as tábuas (enfeite: sem colisão)
    rng = random.Random(11)
    for sign in (-1, 1):
        for row, z in enumerate((0.75, 1.85, 2.95)):
            y = roof_y(z) + 0.035
            b.beam(S.DARK, (-ex + 0.12, y, sign * z), (ex - 0.12, y, sign * z), 0.1, 0.07, bottom=False)
            n = 3 if row == 1 else 4
            for k in range(n):
                x = (k + 0.5) / n * 2 * (ex - 0.6) - (ex - 0.6) + rng.uniform(-0.35, 0.35)
                if sign < 0 and CHIMNEY[0] - 0.4 < x < CHIMNEY[2] + 0.4 and z > 1.3:
                    x = CHIMNEY[2] + 0.6  # longe da chaminé
                rock(b, rng, x, sign * z + rng.uniform(-0.03, 0.03), roof_y)
    return roof, roof_y


def forge(b, roof_y):
    """Forja de pedra: fornalha, coifa sobre dois apoios e chaminé que sai pela água de trás."""
    x0, z0, x1, z1 = FORGE
    cx0, cz0, cx1, cz1 = CHIMNEY
    top = roof_y(cz1) + 0.75
    b.box(S.STONE, (x0, 0, z0), (x1, HEARTH_H, z1), faces='XZY')
    # Leito de carvão e brasas
    mx, mz = (x0 + x1) / 2, (z0 + z1) / 2 + 0.1
    cbox(b, S.DARK, (mx, HEARTH_H, mz), (0.8, 0.02, 0.55), faces='Y')
    cbox(b, S.LACQUER, (mx, HEARTH_H + 0.02, mz), (0.42, 0.01, 0.26), faces='Y')
    # Apoios da coifa, dos dois lados da boca
    b.box(S.STONE, (x0, HEARTH_H, z0), (x0 + 0.16, HOOD_Y0, z0 + 0.7), faces='XZ')
    b.box(S.STONE, (x1 - 0.16, HEARTH_H, z0), (x1, HOOD_Y0, z0 + 0.7), faces='xXZ')
    # Coifa: do contorno da fornalha até a chaminé, com a boca escura de fuligem por baixo
    lo = [(x0, HOOD_Y0, z1), (x1, HOOD_Y0, z1), (x1, HOOD_Y0, z0), (x0, HOOD_Y0, z0)]
    hi = [(cx0, HOOD_Y1, cz1), (cx1, HOOD_Y1, cz1), (cx1, HOOD_Y1, cz0), (cx0, HOOD_Y1, cz0)]
    for i, out in ((0, (0, 0.4, 1)), (1, (1, 0.4, 0)), (3, (-1, 0.4, 0))):
        j = (i + 1) % 4
        b.quad(S.STONE, [lo[i], lo[j], hi[j], hi[i]], out=out)
    b.quad(S.DARK, lo, out=(0, -1, 0))
    b.box(S.STONE, (x0, HOOD_Y0 - 0.12, z1 - 0.02), (x1, HOOD_Y0, z1 + 0.03), along='x', faces='xXyYZ')
    # Chaminé, com a boca escura e um colarinho de pedra
    b.box(S.STONE, (cx0, HOOD_Y1, cz0), (cx1, top, cz1), faces='xXzZ')
    b.box(S.DARK, (cx0, top - 0.02, cz0), (cx1, top, cz1), faces='Y')
    b.box(S.GRANITE, (cx0 - 0.06, top - 0.2, cz0 - 0.06), (cx1 + 0.06, top - 0.08, cz1 + 0.06), faces='xXzZyY')
    # Colisão: o bloco da forja até o forro e a chaminé acima do telhado
    b.col_box((x0, 0, z0), (x1, HOOD_Y1, z1))
    b.col_box((cx0, HOOD_Y1, cz0), (cx1, top, cz1))


def anvil(b):
    """Bigorna de bronze sobre um toco, com o chifre para a direita e uma marreta encostada."""
    x, z = ANVIL
    h = 0.5
    drum(b, S.WOOD, x, z, 0.27, 0, h, sides=6, top=S.WOOD)
    cbox(b, S.BRONZE, (x, h, z), (0.4, 0.08, 0.26), faces='xXzZY')
    cbox(b, S.BRONZE, (x, h + 0.08, z), (0.22, 0.13, 0.16), faces='xXzZ')
    y0, y1 = h + 0.21, h + 0.36
    b.box(S.BRONZE, (x - 0.25, y0, z - 0.1), (x + 0.2, y1, z + 0.1), along='x')
    tip = (x + 0.46, y1 - 0.03, z)
    ring = [(x + 0.2, y0 + 0.02, z - 0.1), (x + 0.2, y1, z - 0.1), (x + 0.2, y1, z + 0.1), (x + 0.2, y0 + 0.02, z + 0.1)]
    for i, out in enumerate(((0, 0, -1), (0, 1, 0), (0, 0, 1), (0, -1, 0))):
        b.quad(S.BRONZE, [ring[i], ring[(i + 1) % 4], tip], out=out)
    # Marreta encostada no toco
    b.beam(S.WOOD, (x - 0.5, 0.0, z + 0.3), (x - 0.3, 0.72, z + 0.12), 0.045, 0.045, ends=False)
    cbox(b, S.BRONZE, (x - 0.29, 0.66, z + 0.11), (0.14, 0.14, 0.26), along='z')
    b.col_box((x - 0.29, 0, z - 0.27), (x + 0.33, y1, z + 0.27))


def bench(b):
    """Bancada de carpinteiro na parede direita, com cavaletes, prateleira, caixa de ferramentas e um macete."""
    x0, z0, x1, z1 = BENCH
    b.box(S.WOOD, (x0, BENCH_H - 0.08, z0), (x1, BENCH_H, z1), along='z', faces='xyYzZ')
    for z in (z0 + 0.3, z1 - 0.3):
        b.box(S.DARK, (x0 + 0.08, 0, z - 0.06), (x1 - 0.06, BENCH_H - 0.08, z + 0.06), faces='xzZ')
    b.box(S.WOOD, (x0 + 0.1, 0.26, z0 + 0.36), (x1 - 0.06, 0.3, z1 - 0.36), along='z', faces='xY')
    # Caixa de ferramentas aberta, uma tábua aplainada e um macete de madeira
    b.box(S.DARK, (x0 + 0.3, BENCH_H, z0 + 0.15), (x1 - 0.08, BENCH_H + 0.2, z0 + 0.75), along='z', faces='xXzZ')
    b.box(S.WOOD, (x0 + 0.3, BENCH_H + 0.12, z0 + 0.15), (x1 - 0.08, BENCH_H + 0.13, z0 + 0.75), along='z', faces='Y')
    b.box(S.WOOD, (x0 + 0.08, BENCH_H, z0 + 1.0), (x0 + 0.34, BENCH_H + 0.05, z1 - 0.1), along='z', faces='xXzZY')
    cbox(b, S.WOOD, (x1 - 0.3, BENCH_H, z1 - 0.5), (0.13, 0.13, 0.24), along='z', faces='xXzZY')
    b.box(S.DARK, (x1 - 0.62, BENCH_H + 0.045, z1 - 0.52), (x1 - 0.3, BENCH_H + 0.085, z1 - 0.48), along='x', faces='xyYzZ')
    b.col_box((x0, 0, z0), (x1, BENCH_H, z1))


def tools(b):
    """Ferramentas penduradas na parede do fundo, numa régua com pinos (enfeite, sem colisão)."""
    zw = -Z1 + INNER          # face de dentro da parede
    y = 1.86                  # topo da régua
    b.box(S.DARK, (0.25, y - 0.09, zw), (2.45, y, zw + 0.045), along='x', faces='xXyYZ')
    z = zw + 0.02

    def flat(mat, pts):
        b.quad(mat, [(px, py, z) for px, py in pts], out=(0, 0, 1))

    # Serrote: cabo comprido e lâmina que alarga para a ponta
    cbox(b, S.WOOD, (0.5, y - 0.45, z), (0.04, 0.45, 0.03), faces='xXZ')
    flat(S.BRONZE, [(0.47, y - 0.45), (0.53, y - 0.45), (0.6, y - 1.0), (0.42, y - 1.0)])
    # Martelo de forja, pendurado pela cabeça
    cbox(b, S.WOOD, (0.95, y - 0.62, z), (0.04, 0.5, 0.03), faces='xXZ')
    cbox(b, S.BRONZE, (0.95, y - 0.16, z + 0.01), (0.22, 0.09, 0.07), faces='xXyYZ', along='x')
    # Tenaz: duas hastes cruzadas
    b.beam(S.BRONZE, (1.33, y - 0.1, z + 0.01), (1.47, y - 0.85, z + 0.01), 0.03, 0.03, ends=False)
    b.beam(S.BRONZE, (1.47, y - 0.1, z + 0.02), (1.33, y - 0.85, z + 0.02), 0.03, 0.03, ends=False)
    # Machado: cabo e lâmina em cunha
    cbox(b, S.WOOD, (1.85, y - 0.8, z), (0.045, 0.7, 0.03), faces='xXZ')
    flat(S.BRONZE, [(1.87, y - 0.3), (1.87, y - 0.12), (2.07, y - 0.06), (2.07, y - 0.36)])
    # Esquadro de carpinteiro (sashigane)
    flat(S.BRONZE, [(2.24, y - 0.7), (2.28, y - 0.7), (2.28, y - 0.1), (2.24, y - 0.1)])
    flat(S.BRONZE, [(2.28, y - 0.7), (2.28, y - 0.66), (2.4, y - 0.66), (2.4, y - 0.7)])


def planks(b):
    """Tábuas encostadas por fora na parede esquerda; a colisão é uma rampa íngreme (ela não sobe)."""
    xw = -X1 - 0.1
    z0, z1 = PLANKS_Z
    rng = random.Random(5)
    n = 4
    for i in range(n):
        z = z0 + 0.17 + (z1 - z0 - 0.34) * i / (n - 1)
        top = rng.uniform(1.85, 2.2)
        run = rng.uniform(0.55, 0.72)
        b.beam(S.WOOD, (xw - run, 0.0, z), (xw + 0.02 * i, top, z + rng.uniform(-0.04, 0.04)), 0.3, 0.045, bottom=False)
    b.col_ramp((xw, 2.0, (z0 + z1) / 2), '-x', z1 - z0, 0.68)


def build():
    b = Building('workshop')
    rect = (-X1, -Z1, X1, Z1)
    # Chão de terra batida, um pouco para fora da frente (3 cm: sem colisão)
    b.box(S.EARTH, (-X1, 0, -Z1), (X1, 0.03, Z1 + 0.45), faces='YZ')
    # Corpo aberto: a estrutura não fecha a colisão; paredes, pilares e móveis têm a sua
    b.frame(rect, 0, PLATE, NX, NZ, sill=False, col=False)
    walls(b)
    roof, roof_y = roof_and_ceiling(b)
    forge(b, roof_y)
    drum(b, S.WOOD, TUB[0], TUB[1], TUB[2], 0, TUB[3], sides=8, top=S.DARK, inner=0.1)
    b.col_box((TUB[0] - 0.37, 0, TUB[1] - 0.37), (TUB[0] + 0.37, TUB[3], TUB[1] + 0.37))
    anvil(b)
    bench(b)
    tools(b)
    planks(b)

    # Conferência das medidas de jogo (a Nagi entra andando e alcança o beiral do chão)
    under = roof['lip_y'] - FASCIA
    assert S.EAVE_GRAB[0] <= roof['lip_y'] <= S.EAVE_GRAB[1], f'aba de colisão fora do alcance: {roof["lip_y"]:.2f}'
    assert under >= S.OPENING_MIN[1], f'altura livre sob a laje do telhado: {under:.2f} m'
    assert K - S.POST >= S.OPENING_MIN[0]
    print(f'WORKSHOP passagem: vao_entre_pilares={K - S.POST:.2f} altura_livre_viga={PLATE - TOP_BEAM:.2f} '
          f'altura_livre_colisao={under:.2f} m')
    return b


finish(build(), budget=1200)
