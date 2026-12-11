"""
Canto dos pescadores na praia da vila. Quatro peças no mesmo .glb, cada uma com a origem no centro
da própria base:

  fishing-hut  cabana tosca de 2 x 2 vãos, de tábuas verticais desencontradas, com porta de tábuas,
               janela de tampa levantada (apoiada numa vara) e telhado de tábuas de duas águas preso
               por ripas e pedras. Na lateral direita, um telheirinho sobre a bancada de limpar peixe
               (com lulas secando); na esquerda, remos, uma vara de bambu e cestos; na frente, um barril.
  pier         passarela de tábuas de 1,8 x 10 m ao longo de z: a ponta de TERRA em -z (rampa curta),
               a ponta do MAR em +z (dois postes de amarração com corda). As estacas descem 3 m
               abaixo de y = 0 (o fundo do mar desce): por isso a peça é `sunk`.
  boat         barco de pesca de fundo chato (5,1 m de casco), proa levantada para +z, popa reta, três
               travessas, um remo comprido (ro) e uma vara deitados, rede amontoada na proa; pousado
               em dois dormentes na areia.
  net-rack     varal de secar redes: dois pares de varas de bambu cruzadas, travessa a ~2,1 m e uma
               rede (atlas de painéis, 'lattice') dobrada por cima dela.

Jogo: na cabana a Nagi não entra; pendura no beiral da frente ou no de trás e sobe no telhado, ou
sobe primeiro no telheirinho. No píer sobe andando pela rampa e corre até a ponta do mar. No barco
sobe pulando a borda (0,7 m) e anda dentro, passando por cima das travessas. O varal só bloqueia.

Rodar:  blender -b -P tools/blender/build-fishing-hut.py   (ou: npm run assets:build -- fishing-hut)
Gera:   assets-src/fishing-hut.blend, frontend/public/assets/models/fishing-hut.glb,
        docs/previews/fishing-hut.png
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Vector  # noqa: E402

from lib import arch_style as S  # noqa: E402
from lib.architecture import FASCIA, Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M
BUDGET = {'fishing-hut': 900, 'pier': 350, 'boat': 350, 'net-rack': 200}
LATTICE = S.PANEL['lattice']


# =================== auxiliares (não existem no kit) ===================
def cbox(b, mat, center, size, faces='xXyYzZ', along='y', col=False):
    """Caixa dada pelo centro da base (x, y0, z) e pelo tamanho (sx, sy, sz)."""
    (x, y, z), (sx, sy, sz) = center, size
    b.box(mat, (x - sx / 2, y, z - sz / 2), (x + sx / 2, y + sy, z + sz / 2), along=along, faces=faces, col=col)


def drum(b, mat, x, z, r0, r1, y0, y1, sides=8, top=None, inner=None, vscale=1.0):
    """
    Prisma redondo em pé, de raio r0 em baixo e r1 em cima (estaca, barril, cesto, tina).
    `top`: material da tampa, em y1 - (`inner` ou 0). `inner`: desenha também a parede de dentro até
    essa profundidade (vasilha aberta). `vscale`: aperta a textura na vertical (voltas de corda).
    """
    def ring(r, y):
        return [(x + r * math.cos(2 * math.pi * (i + 0.5) / sides), y, z + r * math.sin(2 * math.pi * (i + 0.5) / sides))
                for i in range(sides)]

    lo, hi = ring(r0, y0), ring(r1, y1)
    w = 2 * max(r0, r1) * math.sin(math.pi / sides) / T
    for i in range(sides):
        j = (i + 1) % sides
        out = ((hi[i][0] + hi[j][0]) / 2 - x, 0, (hi[i][2] + hi[j][2]) / 2 - z)
        uvs = [(i * w, y0 * vscale / T), ((i + 1) * w, y0 * vscale / T), ((i + 1) * w, y1 * vscale / T), (i * w, y1 * vscale / T)]
        b.quad(mat, [lo[i], lo[j], hi[j], hi[i]], uvs, out)
        if inner:
            k = (y1 - inner - y0) / (y1 - y0)
            a = tuple(lo[i][n] + (hi[i][n] - lo[i][n]) * k for n in range(3))
            c = tuple(lo[j][n] + (hi[j][n] - lo[j][n]) * k for n in range(3))
            b.quad(mat, [a, c, hi[j], hi[i]], uvs, tuple(-v for v in out))
    if top:
        k = (y1 - (inner or 0.0) - y0) / (y1 - y0)
        pts = [tuple(lo[i][n] + (hi[i][n] - lo[i][n]) * k for n in range(3)) for i in range(sides)]
        b.quad(top, pts, [(p[0] / T, p[2] / T) for p in pts], (0, 1, 0))


def bamboo(b, a, c, size=0.07, stalk=0, col=False, ends=True):
    """
    Vara de bambu de `a` até `c`: viga quadrada do kit (com a colisão dele, se `col`), com a textura
    remapeada para cada face mostrar uma vara inteira da textura (16 varas por repetição).
    """
    mb = b.mb(S.BAMBOO)
    first = len(mb.faces)
    b.beam(S.BAMBOO, a, c, size, size, ends=ends, col=col)
    for n in range(4):
        k = (stalk + 3 * n) % 16
        mb.uvs[first + n] = [((k + (0.96 if u > 1e-6 else 0.04)) / 16, v + 0.13 * stalk) for u, v in mb.uvs[first + n]]


def rock(b, rng, x, z, roof_y, slope_x=False):
    """Pedra sobre o telhado: tronco de pirâmide torto, com a base acompanhando a água."""
    rx, rz, h = rng.uniform(0.15, 0.22), rng.uniform(0.12, 0.17), rng.uniform(0.1, 0.15)
    yaw = rng.uniform(0, math.pi)
    c, s = math.cos(yaw), math.sin(yaw)
    ox, oz = rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03)

    def corner(sx, sz, k, dx=0.0, dz=0.0):
        px, pz = sx * rx * k + dx, sz * rz * k + dz
        return x + px * c - pz * s, z + px * s + pz * c

    def y_at(px, pz):
        return roof_y(px if slope_x else pz)

    signs = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    base = [(px, y_at(px, pz) - 0.02, pz) for px, pz in (corner(sx, sz, 1.0) for sx, sz in signs)]
    top = [(px, y_at(x, z) + h * rng.uniform(0.8, 1.0), pz)
           for px, pz in (corner(sx, sz, rng.uniform(0.5, 0.7), ox, oz) for sx, sz in signs)]
    for i in range(4):
        j = (i + 1) % 4
        mid = ((base[i][0] + base[j][0]) / 2 - x, 0.3, (base[i][2] + base[j][2]) / 2 - z)
        b.quad(S.STONE, [base[i], base[j], top[j], top[i]], out=mid)
    b.quad(S.STONE, top, [(p[0] / T, p[2] / T) for p in top], (0, 1, 0))


def net_quad(b, pts, out, u=(0.0, 1.0), v=(0.0, 1.0)):
    """Pano de rede: um pedaço do miolo da treliça do atlas (sem a moldura). pts: baixo-esq, baixo-dir, cima-dir, cima-esq."""
    m = 0.07
    (u0, u1), (v0, v1) = [(m + (1 - 2 * m) * a, m + (1 - 2 * m) * c) for a, c in (u, v)]
    b.quad(S.PANELS, pts, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)][:len(pts)], out, rect=LATTICE)


# =================== cabana ===================
X1 = Z1 = K                         # meia largura e meia profundidade (2 x 2 vãos)
PLATE = 2.45                        # topo das paredes: a aba de colisão do beiral fica a ~2,5 m
TOP_BEAM = S.BEAM * 1.3
ROOF = dict(S.ROOF_BOARD, overhang=0.6, verge=0.45)
# Telheirinho da bancada, na lateral direita (+x)
SHED_WALL = X1 + 0.07               # encosta na face da viga do topo
SHED_RUN = 1.3
SHED_Z = (-1.35, 1.35)
SHED_TOP, SHED_LOW, SHED_TH = 2.34, 2.02, 0.07
SHED_POST_X = X1 + 1.2
BENCH = (X1 + 0.1, -0.95, X1 + 0.72, 0.75)   # x0, z0, x1, z1
BENCH_H = 0.78
BARREL = (0.02, Z1 + 0.44)
BASKETS = (-X1 - 0.42, 1.05)

OUT = {'front': (0, 0, 1), 'back': (0, 0, -1), 'right': (1, 0, 0), 'left': (-1, 0, 0)}


def wall_point(side, u, y, d=0.0):
    """Ponto sobre uma parede da cabana: `u` ao longo dela (x na frente/fundo, z nas laterais), `d` para fora."""
    return {'front': (u, y, Z1 + d), 'back': (u, y, -Z1 - d), 'right': (X1 + d, y, u), 'left': (-X1 - d, y, u)}[side]


def plank(b, side, cell, y0, y1, lean=0.0, proud=0.035, tex=0):
    """
    Tábua pregada por cima da parede, ocupando a faixa `cell` de 25 cm (a mesma grade da textura),
    de y0 a y1, um pouco torta (`lean`). Mostra uma tábua inteira da textura (`tex` = qual das 8).
    """
    ua, ub = cell * 0.25 + 0.012, (cell + 1) * 0.25 - 0.012

    def P(u, y, d):
        return wall_point(side, u + lean * (y - y0), y, d)

    us = ((tex + 0.1) / 8, (tex + 0.9) / 8)
    b.quad(S.WOOD, [P(ua, y0, proud), P(ub, y0, proud), P(ub, y1, proud), P(ua, y1, proud)],
           [(us[0], y0 / T), (us[1], y0 / T), (us[1], y1 / T), (us[0], y1 / T)], OUT[side])
    along = (1, 0, 0) if side in ('front', 'back') else (0, 0, 1)
    for u, sign in ((ua, -1), (ub, 1)):
        b.quad(S.DARK, [P(u, y0, 0), P(u, y0, proud), P(u, y1, proud), P(u, y1, 0)], out=tuple(sign * c for c in along))


def shed_roof(b):
    """
    Telheirinho de uma água (não existe no kit): tábuas descendo da parede direita, numa travessa
    sobre dois esteios. Colisão como a de `roof`: laje plana no beiral (onde a Nagi se pendura) e
    uma rampa daí até a parede. Entra em `b.roofs` para sair no relatório.
    """
    s0, s1 = SHED_Z
    w, run, th = SHED_WALL, SHED_RUN, SHED_TH
    tan = (SHED_TOP - SHED_LOW) / run
    arc = math.hypot(run, SHED_TOP - SHED_LOW)
    uvs = [(s0 / T, arc / T), (s1 / T, arc / T), (s1 / T, 0), (s0 / T, 0)]
    b.quad(S.WOOD, [(w, SHED_TOP, s0), (w, SHED_TOP, s1), (w + run, SHED_LOW, s1), (w + run, SHED_LOW, s0)], uvs, (0, 1, 0))
    b.quad(S.DARK, [(w, SHED_TOP - th, s0), (w, SHED_TOP - th, s1), (w + run, SHED_LOW - th, s1), (w + run, SHED_LOW - th, s0)],
           uvs, (0, -1, 0))
    b.quad(S.WOOD, [(w + run, SHED_LOW, s0), (w + run, SHED_LOW, s1), (w + run, SHED_LOW - th, s1), (w + run, SHED_LOW - th, s0)],
           [(s0 / T, th / T), (s1 / T, th / T), (s1 / T, 0), (s0 / T, 0)], (1, 0, 0))
    for s, sign in ((s0, -1), (s1, 1)):
        b.quad(S.DARK, [(w, SHED_TOP, s), (w + run, SHED_LOW, s), (w + run, SHED_LOW - th, s), (w, SHED_TOP - th, s)],
               [(0, 0), (0, arc / T), (th / T, arc / T), (th / T, 0)], (0, 0, sign))

    def top_y(x):
        return SHED_TOP - tan * (x - w)

    # Travessa sobre dois esteios finos
    under = top_y(SHED_POST_X) - th
    b.box(S.DARK, (SHED_POST_X - 0.05, under - 0.1, s0 + 0.05), (SHED_POST_X + 0.05, under, s1 - 0.05), along='z', faces='xXyzZ')
    for z in (s0 + 0.15, s1 - 0.15):
        b.post(SHED_POST_X, z, 0, under - 0.1, size=0.1)
    # Uma ripa e duas pedras segurando as tábuas
    xr = w + run - 0.35
    b.beam(S.DARK, (xr, top_y(xr) + 0.03, s0 + 0.08), (xr, top_y(xr) + 0.03, s1 - 0.08), 0.09, 0.06, bottom=False)
    rng = random.Random(4)
    for z in (-0.75, 0.6):
        rock(b, rng, xr - 0.02, z, top_y, slope_x=True)
    # Lulas secando, penduradas na travessa (duas faces cada)
    for i, z in enumerate((-0.9, -0.55, -0.2, 0.3, 0.62)):
        x = SHED_POST_X + 0.052
        y = under - 0.1 - 0.02 * (i % 2)
        pts = [(x, y - 0.34, z), (x, y - 0.1, z + 0.075), (x, y, z), (x, y - 0.1, z - 0.075)]
        b.quad(S.PLASTER, pts, out=(1, 0, 0))
        b.quad(S.PLASTER, [(px - 0.004, py, pz) for px, py, pz in pts], out=(-1, 0, 0))

    lip = min(0.9, run * 0.6)
    lip_y = SHED_LOW + tan * lip / 2
    b.col_box((w, lip_y - FASCIA, s0), (w + run, lip_y, s1))
    b.col_ramp((w, SHED_TOP, (s0 + s1) / 2), '+x', s1 - s0, run - lip, bottom_y=lip_y)
    info = dict(eave_y=SHED_LOW, lip_y=lip_y, ridge_y=SHED_TOP, plate_y=under)
    b.roofs.append(info)
    return info


def fish_bench(b):
    """Bancada de limpar peixe sob o telheirinho: tábua de corte, dois peixes, faca e uma tina de água."""
    x0, z0, x1, z1 = BENCH
    b.box(S.WOOD, (x0, BENCH_H - 0.06, z0), (x1, BENCH_H, z1), along='z', faces='XyYzZ')
    for z in (z0 + 0.22, z1 - 0.22):
        b.box(S.DARK, (x0 + 0.04, 0, z - 0.05), (x1 - 0.05, BENCH_H - 0.06, z + 0.05), faces='XzZ')
    # Tábua de corte com dois peixes (cinza-azulado da telha) e a faca
    bx0, bz0, bx1, bz1 = x0 + 0.12, -0.5, x1 - 0.08, 0.2
    yb = BENCH_H + 0.035
    b.box(S.DARK, (bx0, BENCH_H, bz0), (bx1, yb, bz1), along='z', faces='xXzZY')
    for fx, fz, sign in ((bx0 + 0.12, -0.42, 1), (bx0 + 0.27, -0.2, 1)):
        y = yb + 0.012
        body = [(fx, y, fz), (fx + 0.055, y, fz + 0.13), (fx, y, fz + 0.34), (fx - 0.055, y, fz + 0.13)]
        b.quad(S.KAWARA, body, [(0.3, 0.3), (0.34, 0.36), (0.3, 0.46), (0.26, 0.36)], (0, 1, 0))
        b.quad(S.KAWARA, [(fx, y, fz + 0.32), (fx + 0.05, y, fz + 0.42), (fx - 0.05, y, fz + 0.42)],
               [(0.3, 0.46), (0.33, 0.5), (0.27, 0.5)], (0, 1, 0))
    y = BENCH_H + 0.01
    b.quad(S.BRONZE, [(x0 + 0.2, y, 0.38), (x0 + 0.26, y, 0.38), (x0 + 0.25, y, 0.6), (x0 + 0.2, y, 0.62)], out=(0, 1, 0))
    b.quad(S.DARK, [(x0 + 0.2, y, 0.27), (x0 + 0.235, y, 0.27), (x0 + 0.235, y, 0.38), (x0 + 0.2, y, 0.38)], out=(0, 1, 0))
    b.col_box((x0, 0, z0), (x1, BENCH_H, z1))
    # Tina de água no chão, na ponta da bancada
    drum(b, S.WOOD, x0 + 0.34, z1 + 0.32, 0.22, 0.25, 0, 0.34, sides=6, top=S.KAWARA, inner=0.07)


def oar(b, z, foot, top_y, tilt):
    """Remo encostado por fora na parede esquerda, com a pá para cima."""
    xw = -X1 - 0.1
    a, c = Vector((xw - foot, 0.0, z)), Vector((xw, top_y, z + tilt))
    mid = a.lerp(c, 0.62)
    b.beam(S.DARK, a, mid, 0.045, 0.045, ends=False, bottom=False)
    b.beam(S.WOOD, mid, c, 0.13, 0.028, bottom=False)


def build_hut():
    b = Building('fishing-hut')
    rect = (-X1, -Z1, X1, Z1)
    bays = b.frame(rect, 0, PLATE, 2, 2, sill=False)
    for side in ('front', 'back', 'left', 'right'):
        for a, c in bays[side]:
            b.wall(a, c, 0, PLATE, S.WOOD)

    # Tábuas desencontradas pregadas por cima: (faixa de 25 cm, y0, y1, torta)
    top = PLATE - TOP_BEAM
    boards = {
        'back': [(-6, 0, 1.75, 0.0), (-4, 0.55, top, 0.01), (-2, 0, 2.05, -0.012), (1, 0, top, 0.0), (3, 0.3, 1.5, 0.015),
                 (5, 0.9, top, 0.0), (6, 0, 1.3, -0.01)],
        'left': [(-6, 0, 2.0, 0.01), (-3, 0.7, top, 0.0), (-2, 0, 1.45, -0.012), (2, 0, top, 0.0), (5, 0.45, top, 0.012)],
        'right': [(-7, 0, top, 0.0), (6, 0, 1.9, -0.01)],
        'front': [(-7, 0, top, 0.008), (1, 0, 1.0, 0.0), (6, 0, 2.0, -0.01)],
    }
    for side, rows in boards.items():
        for n, (cell, y0, y1, lean) in enumerate(rows):
            plank(b, side, cell, y0, y1, lean, proud=0.03 + 0.012 * (n % 2), tex=(cell * 3 + n) % 8)

    # Porta de tábuas (1,92 m), verga e uma laje de pedra na soleira
    dx0, dx1 = -1.385, -0.435
    b.panel((dx0, Z1), (dx1, Z1), 0.04, 1.96, 'door')
    b.box(S.DARK, (dx0 - 0.08, 1.96, Z1), (dx1 + 0.08, 2.07, Z1 + 0.06), along='x', faces='xXyYZ')
    b.box(S.GRANITE, (dx0 - 0.05, 0, Z1 + 0.05), (dx1 + 0.05, 0.07, Z1 + 0.6), faces='xXZY')

    # Janela com a tampa de madeira levantada, apoiada numa vara
    wx0, wx1, wy0, wy1 = 0.46, 1.36, 1.08, 1.74
    b.panel((wx0, Z1), (wx1, Z1), wy0, wy1, 'lattice')
    b.box(S.DARK, (wx0 - 0.05, wy0 - 0.06, Z1), (wx1 + 0.05, wy0, Z1 + 0.07), along='x', faces='xXyYZ')
    hinge = Vector(((wx0 + wx1) / 2, wy1 + 0.05, Z1 + 0.05))
    ang = math.radians(72)
    edge = hinge + Vector((0, -math.cos(ang), math.sin(ang))) * 0.72
    b.beam(S.WOOD, hinge, edge, wx1 - wx0 + 0.1, 0.03)
    b.beam(S.DARK, (wx0 + 0.14, wy0, Z1 + 0.05), (wx0 + 0.14, edge.y - 0.01, edge.z - 0.06), 0.035, 0.035, ends=False)

    # Telhado de tábuas de duas águas, com ripas e pedras
    roof = b.roof(rect, PLATE, ROOF, gable_mat=S.WOOD)
    ex, ez = roof['half']
    tan = math.tan(ROOF['pitch'])

    def roof_y(z):
        return roof['eave_y'] + tan * (ez - abs(z))

    rng = random.Random(23)
    for sign in (-1, 1):
        for row, z in enumerate((0.8, 1.8)):
            y = roof_y(z) + 0.035
            b.beam(S.DARK, (-ex + 0.1, y, sign * z), (ex - 0.1, y, sign * z), 0.1, 0.07, bottom=False)
            n = 2 if row == 0 else 3
            for k in range(n):
                x = ((k + 0.5) / n * 2 - 1) * (ex - 0.5) + rng.uniform(-0.3, 0.3)
                rock(b, rng, x, sign * z + rng.uniform(-0.03, 0.03), roof_y)

    shed = shed_roof(b)
    fish_bench(b)

    # Lateral esquerda: dois remos e uma vara de bambu encostados, dois cestos de palha
    oar(b, -0.95, 0.5, 2.25, 0.06)
    oar(b, -0.62, 0.62, 2.12, -0.04)
    bamboo(b, (-X1 - 1.0, 0, 0.2), (-X1 - 0.07, 3.0, 0.05), size=0.05, stalk=5, ends=False)
    bx, bz = BASKETS
    drum(b, S.THATCH, bx, bz, 0.2, 0.28, 0, 0.44, sides=6, top=S.DARK, inner=0.1, vscale=3.0)
    drum(b, S.THATCH, bx + 0.08, bz + 0.6, 0.3, 0.33, 0, 0.2, sides=6, top=S.THATCH, vscale=3.0)
    b.col_box((bx - 0.3, 0, bz - 0.28), (bx + 0.38, 0.4, bz + 0.9))

    # Barril na frente, entre a porta e a janela, com dois aros de bambu
    x, z = BARREL
    drum(b, S.WOOD, x, z, 0.27, 0.31, 0, 0.8, sides=8, top=S.DARK, inner=0.05)
    for y in (0.14, 0.58):
        r = 0.27 + 0.04 * y / 0.8 + 0.012
        drum(b, S.BAMBOO, x, z, r, r + 0.003, y, y + 0.07, sides=8, vscale=0.2)
    b.col_box((x - 0.29, 0, z - 0.29), (x + 0.29, 0.8, z + 0.29))

    assert S.EAVE_GRAB[0] <= roof['lip_y'] <= S.EAVE_GRAB[1], f'aba do beiral fora do alcance: {roof["lip_y"]:.2f}'
    assert S.LEDGE_STEP[0] <= shed['lip_y'] <= S.LEDGE_STEP[1]
    return b


# =================== píer ===================
PIER_W = 0.9                        # meia largura do tabuleiro
PIER_Z = (-5.0, -4.0, 5.0)          # pé da rampa (terra), começo do tabuleiro, ponta do mar
DECK = 0.35                         # topo do tabuleiro
DEPTH = -3.0                        # até onde as estacas descem
PAIRS = (-3.7, -1.3, 1.1, 3.5)      # z dos pares de estacas
MOOR = (0.7, 4.7, 1.45)             # postes de amarração: x, z, topo


def build_pier():
    b = Building('pier')
    z_foot, z0, z1 = PIER_Z
    w = PIER_W
    # Tabuleiro: tábuas atravessadas (a textura tem uma tábua a cada 25 cm), algumas mais compridas
    b.box(S.WOOD, (-w, DECK - 0.06, z0), (w, DECK, z1), along='x', faces='xXyYZ')
    for cell, sign, extra in ((-11, 1, 0.09), (-7, -1, 0.07), (-2, 1, 0.06), (1, -1, 0.1), (8, 1, 0.08), (11, -1, 0.06), (16, -1, 0.09)):
        za, zb = cell * 0.25 + 0.01, (cell + 1) * 0.25 - 0.01
        xa, xb = sorted((sign * w, sign * (w + extra)))
        b.box(S.WOOD, (xa, DECK - 0.06, za), (xb, DECK, zb), along='x', faces=('X' if sign > 0 else 'x') + 'YzZ')
    # Longarinas sob as tábuas e travessas ligando cada par de estacas
    for x in (-0.45, 0.45):
        b.box(S.DARK, (x - 0.06, 0.15, z0), (x + 0.06, DECK - 0.06, z1), along='z', faces='xXyZ')
    for z in PAIRS + (MOOR[1],):
        b.box(S.DARK, (-w, 0.02, z - 0.06), (w, 0.15, z + 0.06), along='x', faces='zZy')
    # Estacas quadradas dos dois lados, de alturas um pouco diferentes
    tops = (0.5, 0.44, 0.47, 0.53, 0.45, 0.5, 0.52, 0.46)
    for i, z in enumerate(PAIRS):
        for j, sign in enumerate((-1, 1)):
            x = sign * (w + 0.085)
            b.box(S.DARK, (x - 0.09, DEPTH, z - 0.09), (x + 0.09, tops[i * 2 + j], z + 0.09), faces='xXzZY')
    # Travessas em X entre as estacas dos pares do lado do mar (dentro d'água)
    for z, y_top, y_low in ((PAIRS[2], -0.1, -1.7), (PAIRS[3], -0.1, -2.0)):
        for n, sign in enumerate((-1, 1)):
            zb = z + 0.115 + 0.045 * n
            b.beam(S.DARK, (sign * (w + 0.085), y_top, zb), (-sign * (w + 0.085), y_low, zb), 0.04, 0.12, ends=False, bottom=False)
    # Postes de amarração na ponta do mar, atravessando o tabuleiro, com corda enrolada
    mx, mz, mtop = MOOR
    for sign in (-1, 1):
        x = sign * mx
        drum(b, S.DARK, x, mz, 0.11, 0.1, DEPTH, mtop, sides=6, top=S.DARK)
        drum(b, S.THATCH, x, mz, 0.145, 0.15, 0.95, 1.17, sides=6, vscale=7.0)
        drum(b, S.THATCH, x, mz, 0.15, 0.1, 1.17, 1.2, sides=6, vscale=7.0)
        b.col_box((x - 0.11, DECK, mz - 0.11), (x + 0.11, mtop, mz + 0.11))
    # Rampa de tábuas na ponta de terra, com ripas para não escorregar
    ramp_w = 1.5
    b.beam(S.WOOD, (0, 0.03, z_foot), (0, DECK - 0.024, z0 + 0.01), ramp_w, 0.05, bottom=False)
    for z in (-4.75, -4.45, -4.15):
        y = 0.055 + (z - z_foot) * (DECK - 0.055) / (z0 - z_foot)
        b.box(S.DARK, (-ramp_w / 2 + 0.05, y - 0.01, z - 0.03), (ramp_w / 2 - 0.05, y + 0.03, z + 0.03), along='x', faces='zZY')

    # Colisão: o tabuleiro (uma caixa só, sem emendas), a rampa e os dois postes (acima)
    b.col_box((-w, 0.05, z0), (w, DECK, z1))
    b.col_ramp((0, DECK, z0), '-z', ramp_w, z0 - z_foot, bottom_y=0.0)
    return b


# =================== barco ===================
LIFT = 0.1                          # altura dos dormentes em que o casco pousa
PLANK = 0.04                        # espessura do costado
# Seções do casco, da popa à proa: z, e (meia largura, altura) do fundo, da quina e da borda
STATIONS = [
    (-2.40, (0.36, 0.07), (0.52, 0.30), (0.58, 0.62)),
    (-1.20, (0.44, 0.01), (0.60, 0.25), (0.65, 0.58)),
    (0.30, (0.44, 0.00), (0.61, 0.25), (0.66, 0.58)),
    (1.40, (0.31, 0.05), (0.48, 0.31), (0.55, 0.64)),
    (2.15, (0.11, 0.27), (0.23, 0.50), (0.29, 0.78)),
]
STEM = ((0.55, 2.48), (0.73, 2.57), (1.0, 2.72))   # (altura, z) do fundo, da quina e da borda no bico da proa
THWARTS = (-1.7, -0.35, 0.95)
THWART_Y = LIFT + 0.03 + 0.3        # topo das travessas: degrau de 0,30 m sobre o fundo


def hull_half(z, level):
    """Meia largura do casco em z, no fundo (0), na quina (1) ou na borda (2)."""
    for a, c in zip(STATIONS, STATIONS[1:]):
        if a[0] <= z <= c[0]:
            k = (z - a[0]) / (c[0] - a[0])
            return a[1 + level][0] + (c[1 + level][0] - a[1 + level][0]) * k
    raise ValueError(z)


def build_boat():
    b = Building('boat')
    # Pontos de cada seção (lado direito): por fora e por dentro, do fundo à borda
    outer, inner = [], []
    for z, *levels in STATIONS:
        outer.append([Vector((x, y + LIFT, z)) for x, y in levels])
        inner.append([Vector((max(x - PLANK, 0.0), y + LIFT + (0.03 if n == 0 else 0.0), z)) for n, (x, y) in enumerate(levels)])
    tip = [Vector((0.0, y + LIFT, z)) for y, z in STEM]
    outer.append(tip)
    inner.append(tip)

    def m(p, sign):
        return Vector((p.x * sign, p.y, p.z))

    def strake(pa, pb, pc, pd, out, row):
        """Um pano do costado: a textura mostra uma tábua só, correndo ao comprido do barco."""
        u0, u1 = (row + 0.1) / 8, (row + 0.9) / 8
        b.quad(S.WOOD, [pa, pb, pc, pd], [(u0, pa.z / T), (u0, pb.z / T), (u1, pc.z / T), (u1, pd.z / T)], out)

    for i in range(len(outer) - 1):
        o0, o1, i0, i1 = outer[i], outer[i + 1], inner[i], inner[i + 1]
        for s in (1, -1):
            strake(m(o0[0], s), m(o1[0], s), m(o1[1], s), m(o0[1], s), (s, -0.6, 0), 2)   # costado de baixo
            strake(m(o0[1], s), m(o1[1], s), m(o1[2], s), m(o0[2], s), (s, 0.1, 0), 5)    # costado de cima
            strake(m(i0[0], s), m(i1[0], s), m(i1[1], s), m(i0[1], s), (-s, 0.6, 0), 4)
            strake(m(i0[1], s), m(i1[1], s), m(i1[2], s), m(i0[2], s), (-s, 0.1, 0), 7)
            rim0, rim1 = o0[2] + Vector((0.025 if o0[2].x else 0, 0, 0)), o1[2] + Vector((0.025 if o1[2].x else 0, 0, 0))
            b.quad(S.DARK, [m(rim0, s), m(rim1, s), m(i1[2], s), m(i0[2], s)], out=(0, 1, 0))            # borda
        b.quad(S.WOOD, [m(i0[0], -1), i0[0], i1[0], m(i1[0], -1)], out=(0, 1, 0))                      # fundo por dentro
        b.quad(S.DARK, [m(o0[0], -1), o0[0], o1[0], m(o1[0], -1)], out=(0, -1, 0))                     # fundo por fora
    # Popa reta (espelho): por fora, por dentro e a borda
    o, i_ = outer[0], inner[0]
    zt = STATIONS[0][0]
    b.quad(S.WOOD, [m(o[0], -1), o[0], o[1], o[2], m(o[2], -1), m(o[1], -1)], out=(0, 0, -1))
    back = [Vector((p.x, p.y, zt + 0.05)) for p in i_]
    b.quad(S.WOOD, [m(back[0], -1), back[0], back[1], back[2], m(back[2], -1), m(back[1], -1)], out=(0, 0, 1))
    b.quad(S.DARK, [m(i_[2], -1), i_[2], back[2], m(back[2], -1)], out=(0, 1, 0))
    # Talha-mar: a peça grossa da proa, passando da borda
    b.beam(S.DARK, tip[0] + Vector((0, -0.05, -0.03)), tip[2] + Vector((0, 0.12, 0.07)), 0.07, 0.13)

    # Travessas (bancos) atravessando o costado, com as pontas para fora
    for z in THWARTS:
        frac = (THWART_Y - LIFT - 0.27) / 0.33
        half = hull_half(z, 1) + (hull_half(z, 2) - hull_half(z, 1)) * frac + 0.07
        b.box(S.DARK, (-half, THWART_Y - 0.05, z - 0.11), (half, THWART_Y, z + 0.11), along='x', faces='xXYzZ')
    # Dormentes na areia
    for z in (-1.5, 0.55):
        b.box(S.DARK, (-0.78, 0, z - 0.06), (0.78, LIFT, z + 0.06), along='x', faces='xXzZY')

    # Remo comprido (ro): cabo e pá em dois pedaços com uma quebra, apoiado na travessa e na popa
    b.beam(S.DARK, (0.40, THWART_Y + 0.035, 0.98), (0.42, 0.57, -0.5), 0.055, 0.055, bottom=False)
    b.beam(S.WOOD, (0.42, 0.55, -0.38), (0.44, 0.765, -2.62), 0.12, 0.03)
    b.box(S.THATCH, (0.375, 0.53, -0.52), (0.465, 0.6, -0.36), faces='xXYzZ')          # amarração das duas partes
    # Vara de bambu de empurrar o barco, do outro lado
    bamboo(b, (-0.40, THWART_Y + 0.03, 1.02), (-0.435, 0.775, -2.7), size=0.05, stalk=9)

    # Rede amontoada na proa, com duas boias de madeira
    floor = LIFT + 0.1
    base = [(-0.3, 1.2), (0.3, 1.2), (0.36, 1.55), (0.16, 2.0), (-0.16, 2.0), (-0.36, 1.55)]
    crest = [(-0.14, 1.36, 0.27), (0.12, 1.33, 0.32), (0.2, 1.6, 0.36), (0.07, 1.82, 0.4), (-0.08, 1.8, 0.36), (-0.2, 1.58, 0.3)]
    lo = [(x, floor - 0.08 + max(0.0, z - 1.4) * 0.3, z) for x, z in base]
    hi = [(x, floor + h + max(0.0, z - 1.4) * 0.3, z) for x, z, h in crest]
    for i in range(6):
        j = (i + 1) % 6
        mid = ((lo[i][0] + lo[j][0]) / 2, 0.5, (lo[i][2] + lo[j][2]) / 2 - 1.6)
        net_quad(b, [lo[i], lo[j], hi[j], hi[i]], mid, u=(i / 3 % 1, i / 3 % 1 + 1 / 3), v=(0.0, 0.5))
    b.quad(S.PANELS, hi, [((0.15 + 0.7 * (p[0] + 0.25) / 0.5) * 0.5, (0.15 + 0.7 * (p[2] - 1.3) / 0.55) * 0.5) for p in hi], (0, 1, 0))
    cbox(b, S.WOOD, (0.02, floor + 0.37, 1.5), (0.2, 0.07, 0.08), faces='xXzZY', along='x')
    cbox(b, S.WOOD, (-0.1, floor + 0.35, 1.72), (0.08, 0.07, 0.2), faces='xXzZY', along='z')

    # Colisão: fundo, costados em dois trechos por lado, espelho da popa, bico da proa e travessas
    deck = LIFT + 0.03
    b.col_prism([(-0.52, -2.4), (0.52, -2.4), (0.62, 0.3), (0.3, 1.95), (-0.3, 1.95), (-0.62, 0.3)], 0, deck)
    for s in (1, -1):
        b.col_prism([(s * 0.58, -2.4), (s * 0.66, 0.3), (s * 0.56, 0.3), (s * 0.48, -2.4)][::s], 0, LIFT + 0.6)
        b.col_prism([(s * 0.66, 0.3), (s * 0.36, 1.92), (s * 0.26, 1.92), (s * 0.56, 0.3)][::s], 0, LIFT + 0.66)
    b.col_box((-0.58, 0, -2.4), (0.58, LIFT + 0.62, -2.3))
    b.col_prism([(-0.36, 1.92), (0.36, 1.92), (0.04, 2.72), (-0.04, 2.72)], 0, LIFT + 0.76)
    for z in THWARTS:
        b.col_box((-0.52, deck, z - 0.11), (0.52, THWART_Y, z + 0.11))
    return b


# =================== varal de redes ===================
RACK_X = 1.9                        # eixo de cada par de varas cruzadas
RACK_FOOT = 0.5                     # afastamento dos pés
RACK_CROSS = 2.0                    # altura em que as varas se cruzam
RACK_BAR = 2.1                      # eixo da travessa
NET_X = 1.62                        # a rede vai de -NET_X a +NET_X


def build_net_rack():
    b = Building('net-rack')
    top = 2.42
    for n, sx in enumerate((-1, 1)):
        for k, sz in enumerate((1, -1)):
            x = sx * RACK_X + (0.036 if k else -0.036)
            z_top = -sz * RACK_FOOT * (top - RACK_CROSS) / RACK_CROSS
            bamboo(b, (x, 0, sz * RACK_FOOT), (x, top - 0.06 * k, z_top), size=0.07, stalk=2 + 5 * n + 3 * k, col=True)
        # Amarração de corda no cruzamento
        cbox(b, S.THATCH, (sx * RACK_X, RACK_CROSS - 0.05, 0), (0.2, 0.2, 0.14), faces='xXzZY')
    bamboo(b, (-RACK_X - 0.4, RACK_BAR, 0), (RACK_X + 0.4, RACK_BAR + 0.02, 0), size=0.065, stalk=11)

    # Rede dobrada sobre a travessa: pano comprido na frente (+z), curto atrás, com a barra recortada
    ridge = RACK_BAR + 0.045
    xs = [-NET_X, -0.82, 0.0, 0.82, NET_X]
    front = [(0.62, 0.2), (0.3, 0.3), (0.46, 0.23), (0.28, 0.32), (0.66, 0.19)]     # (altura da barra, z)
    back = [(1.25, -0.15), (1.0, -0.2), (1.12, -0.16), (0.95, -0.21), (1.3, -0.14)]
    mid_y = 1.3
    for i in range(4):
        u = (0.0, 1.0) if i % 2 == 0 else (1.0, 0.0)
        xa, xb = xs[i], xs[i + 1]
        (ya, za), (yb, zb) = front[i], front[i + 1]
        ka, kb = (ridge - mid_y) / (ridge - ya), (ridge - mid_y) / (ridge - yb)
        ma, mb_ = (xa, mid_y, za * ka + 0.03), (xb, mid_y, zb * kb + 0.03)
        net_quad(b, [ma, mb_, (xb, ridge, 0), (xa, ridge, 0)], (0, 0.2, 1), u, (0.5, 1.0))
        net_quad(b, [(xa, ya, za), (xb, yb, zb), mb_, ma], (0, 0.2, 1), u, (0.0, 0.5))
        (ya, za), (yb, zb) = back[i], back[i + 1]
        net_quad(b, [(xb, yb, zb), (xa, ya, za), (xa, ridge, 0), (xb, ridge, 0)], (0, 0.2, -1), u[::-1], (0.35, 1.0))
    # Boias de madeira na barra do pano de trás e pesos de pedra na do pano da frente
    for i, x in enumerate((-1.25, -0.4, 0.45, 1.3)):
        k = (x + NET_X) / (2 * NET_X) * 4
        j = min(int(k), 3)
        f = k - j
        y, z = (back[j][n] + (back[j + 1][n] - back[j][n]) * f for n in range(2))
        cbox(b, S.WOOD, (x, y - 0.05, z - 0.03), (0.2, 0.08, 0.08), faces='xXzZY', along='x')
    # Cesto de palha ao pé do varal
    drum(b, S.THATCH, RACK_X + 0.1, 0.95, 0.2, 0.27, 0, 0.36, sides=6, top=S.DARK, inner=0.08, vscale=3.0)

    # Colisão: as varas (acima, pela viga do kit) e a rede, numa caixa fina até o chão
    b.col_box((-NET_X, 0, -0.1), (NET_X, ridge, 0.12))
    return b


if __name__ == '__main__':
    pieces = [build_hut(), build_pier(), build_boat(), build_net_rack()]
    finish(pieces, name='fishing-hut', budget=max(BUDGET.values()), sunk=('pier',))
    for piece in pieces:  # cada peça tem o seu orçamento (finish só confere o maior)
        if piece.triangles > BUDGET[piece.name]:
            print(f'FISHING_HUT AVISO peca={piece.name} passou do orcamento: {piece.triangles} > {BUDGET[piece.name]} triangulos')
