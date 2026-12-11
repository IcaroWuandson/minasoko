"""
Poço da vila: boca octogonal de pedra lavrada com água escura lá dentro, laje de pedra em volta,
dois pilares de madeira com um telhadinho de tábuas de duas águas, viga da roldana, corda e balde de
madeira com aros de bronze pendurado sobre a boca.

Planta: os pilares ficam em x = -0,95 e +0,95, a cumeeira corre de um ao outro e as águas caem para
a frente (+z) e para trás.

Jogo: a boca (prisma maciço de 0,80 m), os pilares e o telhado seguram a Nagi. A laje do chão tem
5 cm e não tem colisão (ela pisa no chão e os pés somem na laje). A aba de colisão do beiral fica na
faixa em que ela se pendura vinda do chão.

Rodar:  blender -b -P tools/blender/build-well.py   (ou: npm run assets:build -- well)
Gera:   assets-src/well.blend, frontend/public/assets/models/well.glb, docs/previews/well.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

T = S.TILE_M

# ---------- boca ----------
SIDES = 8
BODY_R = 0.66          # apótema do corpo da boca (do centro até o meio de uma face)
CAP_R = 0.72           # apótema da pedra de cima, que avança um pouco (1,44 m de face a face)
INNER_R = 0.5          # apótema do furo
CAP_Y = 0.64           # onde a pedra de cima começa
RIM_Y = 0.8            # topo da boca
WATER_Y = RIM_Y - 0.4  # água 0,40 m abaixo da borda
SLAB = (1.3, 1.1)      # meia largura e meia profundidade da laje do chão
SLAB_H = 0.05

# ---------- pilares e telhado ----------
POST_X = 0.95
POST = 0.14
PLATE = 2.48           # topo das terças, onde o telhado assenta
ROOF_HALF_Z = 0.42     # meia distância entre as terças
ROOF = dict(S.ROOF_BOARD, pitch=math.radians(28), overhang=0.45, verge=0.3)
BEAM_Y = 2.02          # eixo da viga da roldana

# ---------- roldana, corda e balde ----------
WHEEL_R, WHEEL_T = 0.13, 0.05
WHEEL_Y = BEAM_Y - 0.07 - 0.17      # eixo da roldana
BUCKET_X = -WHEEL_R                 # o balde pende de um lado da roldana
BUCKET_Y = 0.98                     # fundo do balde (acima da borda)
BUCKET_H = 0.3
BUCKET_R = (0.13, 0.16)             # raio no fundo e na boca
ROPE = 0.03


def ring(r, y, sides=SIDES, cx=0.0, cz=0.0, apothem=True):
    """Pontos de um polígono regular com as faces viradas para os eixos."""
    if apothem:
        r = r / math.cos(math.pi / sides)
    return [(cx + r * math.cos(2 * math.pi * (i + 0.5) / sides), y, cz + r * math.sin(2 * math.pi * (i + 0.5) / sides))
            for i in range(sides)]


def band(b, mat, lower, upper, outward=True, cx=0.0, cz=0.0, v=None):
    """Faixa entre dois anéis de mesmo número de lados. `v`: (v0, v1) fixa a textura na vertical."""
    n = len(lower)
    seg = math.dist(lower[0], lower[1]) / T
    for i in range(n):
        a0, a1, b1, b0 = lower[i], lower[(i + 1) % n], upper[(i + 1) % n], upper[i]
        mid = ((a0[0] + a1[0]) / 2 - cx, 0, (a0[2] + a1[2]) / 2 - cz)
        out = mid if outward else (-mid[0], 0, -mid[2])
        if abs(a0[1] - b0[1]) < 1e-4:  # anel horizontal (topo ou aba)
            out = (0, 1 if outward else -1, 0)
            b.quad(mat, [a0, a1, b1, b0], out=out)
            continue
        v0, v1 = v if v else (a0[1] / T, b0[1] / T)
        b.quad(mat, [a0, a1, b1, b0], [(i * seg, v0), ((i + 1) * seg, v0), ((i + 1) * seg, v1), (i * seg, v1)], out=out)


def mouth(b):
    """Boca octogonal: corpo, pedra de cima mais larga, furo e a água escura no fundo."""
    band(b, S.GRANITE, ring(BODY_R, 0), ring(BODY_R, CAP_Y))
    band(b, S.GRANITE, ring(BODY_R, CAP_Y), ring(CAP_R, CAP_Y), outward=False)   # por baixo da aba
    band(b, S.GRANITE, ring(CAP_R, CAP_Y), ring(CAP_R, RIM_Y))
    band(b, S.GRANITE, ring(INNER_R, RIM_Y), ring(CAP_R, RIM_Y))                 # topo da borda
    band(b, S.GRANITE, ring(INNER_R, WATER_Y), ring(INNER_R, RIM_Y), outward=False)
    # Água: um ponto só da madeira escura, para ficar lisa e sem veio
    water = ring(INNER_R, WATER_Y)
    b.quad(S.DARK, water, [(0.31 + p[0] * 0.02, 0.47 + p[2] * 0.02) for p in water], out=(0, 1, 0))
    plan = [(p[0], p[2]) for p in ring(CAP_R, 0)]
    b.col_prism(plan, 0, RIM_Y)


def bucket(b, x, y, z):
    """Balde de aduelas com dois aros de bronze, fundo, e a travessa onde a corda amarra."""
    r0, r1 = BUCKET_R
    top = y + BUCKET_H
    low, high = ring(r0, y, 8, x, z, apothem=False), ring(r1, top, 8, x, z, apothem=False)
    band(b, S.WOOD, low, high, cx=x, cz=z)
    b.quad(S.WOOD, low, [(p[0] / T, p[2] / T) for p in low], out=(0, -1, 0))
    inside = ring(r1 - 0.015, top - 0.05, 8, x, z, apothem=False)
    b.quad(S.DARK, inside, [(p[0] / T, p[2] / T) for p in inside], out=(0, 1, 0))
    for f in (0.2, 0.72):  # aros
        ra = r0 + (r1 - r0) * f + 0.008
        rb = r0 + (r1 - r0) * (f + 0.14) + 0.008
        ya, yb = y + BUCKET_H * f, y + BUCKET_H * (f + 0.14)
        band(b, S.BRONZE, ring(ra, ya, 8, x, z, apothem=False), ring(rb, yb, 8, x, z, apothem=False), cx=x, cz=z,
             v=(0.2, 0.26))
    # Duas aduelas mais altas e a travessa entre elas
    bar_y = top + 0.11
    for s in (1, -1):
        zs = z + s * (r1 - 0.02)
        b.box(S.WOOD, (x - 0.025, top - 0.04, zs - 0.015), (x + 0.025, bar_y + 0.02, zs + 0.015), faces='xXzZY')
    b.box(S.DARK, (x - 0.018, bar_y - 0.018, z - r1 + 0.02), (x + 0.018, bar_y + 0.018, z + r1 - 0.02), along='z',
          faces='xXyY')
    return bar_y


def wheel(b, x, y):
    """Roldana de madeira (disco de oito lados, de pé, no plano xy) entre duas talas presas na viga."""
    h = WHEEL_T / 2
    pts = [(x + WHEEL_R * math.cos(2 * math.pi * (i + 0.5) / 8), y + WHEEL_R * math.sin(2 * math.pi * (i + 0.5) / 8))
           for i in range(8)]
    for s in (1, -1):
        b.quad(S.WOOD, [(px, py, s * h) for px, py in pts], [(px / T, py / T) for px, py in pts], out=(0, 0, s))
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        b.quad(S.DARK, [(ax, ay, -h), (bx, by, -h), (bx, by, h), (ax, ay, h)],
               [(0, 0), (0.05, 0), (0.05, 0.03), (0, 0.03)], out=((ax + bx) / 2 - x, (ay + by) / 2 - y, 0))
    for s in (1, -1):  # talas
        z0, z1 = sorted((s * (h + 0.012), s * (h + 0.04)))
        b.box(S.DARK, (x - 0.035, y - 0.05, z0), (x + 0.035, BEAM_Y - 0.07, z1), faces='xXzZy')


def build():
    b = Building('well')
    sx, sz = SLAB
    b.box(S.STONE, (-sx, 0, -sz), (sx, SLAB_H, sz), faces='xXzZY')
    mouth(b)

    # Pilares, braços sobre eles, terças e a viga da roldana
    arm_y = PLATE - 0.12 - 0.14
    for sign in (1, -1):
        x = sign * POST_X
        b.box(S.GRANITE, (x - 0.13, 0, -0.13), (x + 0.13, 0.12, 0.13), faces='xXzZY')   # pedra de base
        b.post(x, 0, 0.12, arm_y, size=POST, col=False)
        b.col_box((x - POST / 2, 0, -POST / 2), (x + POST / 2, arm_y, POST / 2))
        b.box(S.DARK, (x - 0.06, arm_y, -ROOF_HALF_Z - 0.2), (x + 0.06, arm_y + 0.14, ROOF_HALF_Z + 0.2), along='z',
              faces='xXyzZ')
        # mão-francesa do pilar ao braço, dos dois lados
        for s in (1, -1):
            b.beam(S.DARK, (x, arm_y - 0.42, s * POST / 2), (x, arm_y, s * (ROOF_HALF_Z - 0.02)), 0.06, 0.06, ends=False)
    for s in (1, -1):
        z = s * ROOF_HALF_Z
        b.box(S.DARK, (-POST_X - 0.22, arm_y + 0.14, z - 0.06), (POST_X + 0.22, PLATE, z + 0.06), along='x',
              faces='xXyzZ')
    b.box(S.DARK, (-POST_X, BEAM_Y - 0.07, -0.06), (POST_X, BEAM_Y + 0.07, 0.06), along='x', faces='yYzZ')

    # Telhadinho de tábuas de duas águas, com empena de tábuas e forro por dentro
    rect = (-POST_X - 0.1, -ROOF_HALF_Z, POST_X + 0.1, ROOF_HALF_Z)
    roof = b.roof(rect, PLATE, ROOF, axis='x', gable_mat=S.WOOD)
    peak = roof['ridge_y'] - ROOF['ridge'][1] - ROOF['thickness']
    x0, z0, x1, z1 = rect
    for z in (z0, z1):
        b.quad(S.WOOD, [(x0, PLATE, z), (x1, PLATE, z), (x1, peak, 0), (x0, peak, 0)], out=(0, -1, 0))
    for sign in (1, -1):
        x = sign * (x1 - 0.01)
        b.quad(S.WOOD, [(x, PLATE, z0), (x, PLATE, z1), (x, peak, 0)], out=(-sign, 0, 0))

    # Roldana, balde pendurado sobre a boca e a outra ponta da corda amarrada no pilar
    wheel(b, 0.0, WHEEL_Y)
    bar_y = bucket(b, BUCKET_X, BUCKET_Y, 0.0)
    b.beam(S.THATCH, (BUCKET_X, bar_y, 0), (BUCKET_X, WHEEL_Y, 0), ROPE, ROPE, ends=False)
    tie = (POST_X - POST / 2 - 0.02, 1.05, 0.0)
    b.beam(S.THATCH, (WHEEL_R, WHEEL_Y, 0), tie, ROPE, ROPE, ends=False)
    # voltas da corda no pilar
    p = POST / 2 + 0.02
    b.box(S.THATCH, (POST_X - p, 0.98, -p), (POST_X + p, 1.12, p), faces='xXzZyY')
    return b


finish(build(), budget=500)
