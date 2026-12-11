"""
Casa de banho da vila (yuya): salão alto e fechado de reboco branco, com rodapé alto de tábuas e
madeiramento escuro aparente, janelas de treliça só no alto das laterais (o vapor sai, ninguém
espia), telhado de telha de duas águas e, sobre o meio da cumeeira, um lanternim de ventilação.
Na fachada, entrada de dois vãos dividida por um pilar, com dois noren índigo na frente das portas
de correr, um degrau de pedra, um banco e uma tina. Nos fundos, um telheiro de tábuas cobre a
fornalha (bloco de pedra com boca de fogo e caldeirão), a tina grande e um balde; a lenha fica
empilhada contra a parede, ao lado.

A Nagi não entra. Sobe pelos fundos: pendura no beiral do telheiro, dali alcança o beiral do
telhado principal e anda até a cumeeira; o lanternim é uma caixa de colisão em que ela sobe pulando.

Rodar:  blender -b -P tools/blender/build-bathhouse.py   (ou: npm run assets:build -- bathhouse)
Gera:   assets-src/bathhouse.blend, frontend/public/assets/models/bathhouse.glb,
        docs/previews/bathhouse.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import FASCIA, Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M
NX, NZ = 4, 3                      # vãos de frente e de fundo
HX, HZ = NX * K / 2, NZ * K / 2    # meia largura e meia profundidade das paredes
FOOT = 0.25                        # base de pedra baixa
PLATE = 4.3                        # topo das paredes: salão alto, para o beiral ficar ~1,95 m acima do telheiro
SKIRT = FOOT + 1.2                 # topo do rodapé de tábuas
RAIL = FOOT + 2.1                  # travessa sobre as portas
SILL = 3.3                         # régua sob a faixa de janelas
# Telhado principal: beiral um pouco mais curto e cantos quase retos (construção de vila)
MAIN = dict(overhang=0.8, lift=0.15, sag=0.25)
# Lanternim: meio comprimento (2 vãos ao todo), meia largura e quanto sobe acima do topo das águas
LX, LZ, L_UP = K, 0.65, 0.5
# Telheiro da fornalha, nos fundos: pilares em x = SX0 e SX1, a SHED_D da parede
SX0, SX1, SHED_D = -1.5 * K, 0.5 * K, 2.0
SHED_SIDE, SHED_EAVE = 0.35, 0.35  # beiral dos lados e de fora
SHED_TOP = 2.77                    # topo das tábuas na parede: a aba fica a ~2,37 m do chão
SHED_PITCH = math.radians(12)


def main_y(z):
    """Altura do topo das águas do telhado principal em z (mesma conta de `Building.roof`)."""
    o = dict(S.ROOF_TILED)
    o.update(MAIN)
    ez = HZ + o['overhang']
    rise = math.tan(o['pitch']) * ez

    def prof(t):
        return rise * ((1 - o['sag']) * t + o['sag'] * t * t)

    return PLATE + o['thickness'] - prof(o['overhang'] / ez) + prof(1 - abs(z) / ez)


def belt(b, ya, yb, door_gap=False, h=0.06):
    """Régua escura em volta do corpo, de ya a yb (na frente, pode parar nos vãos da entrada)."""
    s = S.POST / 2
    fronts = [(-HX - s, -K), (K, HX + s)] if door_gap else [(-HX - s, HX + s)]
    for xa, xb in fronts:
        b.box(S.DARK, (xa, ya, HZ - h), (xb, yb, HZ + h), along='x', faces='ZyY')
    b.box(S.DARK, (-HX - s, ya, -HZ - h), (HX + s, yb, -HZ + h), along='x', faces='zyY')
    b.box(S.DARK, (HX - h, ya, -HZ - s), (HX + h, yb, HZ + s), along='z', faces='XyY')
    b.box(S.DARK, (-HX - h, ya, -HZ - s), (-HX + h, yb, HZ + s), along='z', faces='xyY')


def lean_to(b, preset, x0, x1, y_top, run, **over):
    """
    Telhado de uma água (não existe no kit) encostado na parede dos fundos: ocupa de x0 a x1 e
    desce `run` metros para -z a partir de `y_top`. Colisão igual à de `roof`: aba plana no beiral
    (laje com FASCIA de altura) e uma rampa daí até a parede. Entra em `b.roofs` (relatório).
    """
    o = dict(preset)
    o.update(over)
    th, tan = o['thickness'], math.tan(o['pitch'])
    y_low = y_top - tan * run

    def P(d, x, y):
        return (x, y, -HZ - d)

    arc = math.hypot(run, tan * run)
    uvs = [(x0 / T, arc / T), (x1 / T, arc / T), (x1 / T, 0), (x0 / T, 0)]
    b.quad(o['mat'], [P(0, x0, y_top), P(0, x1, y_top), P(run, x1, y_low), P(run, x0, y_low)], uvs, (0, 1, 0))
    b.quad(o['soffit_mat'], [P(0, x0, y_top - th), P(0, x1, y_top - th), P(run, x1, y_low - th), P(run, x0, y_low - th)],
           uvs, (0, -1, 0))
    b.quad(o['mat'], [P(run, x0, y_low), P(run, x1, y_low), P(run, x1, y_low - th), P(run, x0, y_low - th)],
           [(x0 / T, th / T), (x1 / T, th / T), (x1 / T, 0), (x0 / T, 0)], (0, 0, -1))
    for x, sign in ((x0, -1), (x1, 1)):
        b.quad(o['ridge_mat'], [P(0, x, y_top), P(run, x, y_low), P(run, x, y_low - th), P(0, x, y_top - th)],
               [(0, 0), (0, arc / T), (th / T, arc / T), (th / T, 0)], (sign, 0, 0))

    lip = min(o.get('lip', 0.9), run * 0.6)
    lip_y = y_low + tan * lip / 2
    b.col_box(P(0, x0, lip_y - FASCIA), P(run, x1, lip_y))
    b.col_ramp(P(0, (x0 + x1) / 2, y_top), '-z', x1 - x0, run - lip, bottom_y=lip_y)
    info = dict(eave_y=y_low, lip_y=lip_y, ridge_y=y_top, plate_y=y_top - th - tan * SHED_D, th=th, tan=tan)
    b.roofs.append(info)
    return info


def tub(b, x, z, r, y0, y1, sides=8, mat=S.WOOD, top=S.WOOD, hoops=()):
    """Tina/barril/balde: prisma de aduelas com tampa e aros escuros nas alturas `hoops`."""
    def ring(rad):
        return [(x + rad * math.cos(2 * math.pi * (i + 0.5) / sides), z + rad * math.sin(2 * math.pi * (i + 0.5) / sides))
                for i in range(sides)]

    def band(mat_, rad, ya, yb):
        pts = ring(rad)
        for i, ((ax, az), (bx, bz)) in enumerate(zip(pts, pts[1:] + pts[:1])):
            w = math.hypot(bx - ax, bz - az) / T
            b.quad(mat_, [(ax, ya, az), (bx, ya, bz), (bx, yb, bz), (ax, yb, az)],
                   [(i * w, ya / T), ((i + 1) * w, ya / T), ((i + 1) * w, yb / T), (i * w, yb / T)],
                   ((ax + bx) / 2 - x, 0, (az + bz) / 2 - z))

    band(mat, r, y0, y1)
    b.quad(top, [(px, y1, pz) for px, pz in ring(r)], [(px / T, pz / T) for px, pz in ring(r)], (0, 1, 0))
    for y in hoops:
        band(S.DARK, r + 0.03, y, y + 0.07)


LOG = 0.18  # diâmetro de uma acha de lenha


def woodpile(b, x0, x1, z_front, y0, rows):
    """
    Fiadas de achas deitadas ao longo da parede dos fundos, de x0 a x1: a frente é ondulada (uma
    quina por acha), as pontas são escuras e o topo é plano. Vai de `z_front` até a parede.
    """
    zv, zb = z_front + 0.07, z_front  # fundo do vinco entre duas achas e barriga da acha
    for i in range(rows):
        ya, ym, yb = y0 + i * LOG, y0 + (i + 0.5) * LOG, y0 + (i + 1) * LOG
        for (za, y_a), (zc, y_c) in (((zv, ya), (zb, ym)), ((zb, ym), (zv, yb))):
            b.quad(S.WOOD, [(x0, y_a, za), (x1, y_a, za), (x1, y_c, zc), (x0, y_c, zc)],
                   [(y_a / T, x0 / T), (y_a / T, x1 / T), (y_c / T, x1 / T), (y_c / T, x0 / T)], (0, 0, -1))
        for x, sign in ((x0, -1), (x1, 1)):
            b.quad(S.DARK, [(x, ya, zv), (x, ym, zb), (x, yb, zv), (x, yb, -HZ), (x, ya, -HZ)], out=(sign, 0, 0))
    top = y0 + rows * LOG
    b.quad(S.WOOD, [(x0, top, zv), (x1, top, zv), (x1, top, -HZ), (x0, top, -HZ)],
           [(zv / T, x0 / T), (zv / T, x1 / T), (-HZ / T, x1 / T), (-HZ / T, x0 / T)], (0, 1, 0))


def build():
    b = Building('bathhouse')
    rect = (-HX, -HZ, HX, HZ)
    b.base((-HX - 0.2, -HZ - 0.2, HX + 0.2, HZ + 0.2), h=FOOT)
    bays = b.frame(rect, FOOT, PLATE, NX, NZ, rail=RAIL - FOOT)

    # ---------- paredes: rodapé de tábuas, reboco, janelas de treliça só no alto das laterais ----------
    for side in ('front', 'right', 'back', 'left'):
        for i, (a, c) in enumerate(bays[side]):
            if side == 'front' and i in (1, 2):  # entrada: portas de correr até a travessa
                b.wall(a, c, FOOT, RAIL, 'shoji', panels=2)
                b.wall(a, c, RAIL, PLATE, S.PLASTER)
                continue
            b.wall(a, c, FOOT, SKIRT, S.WOOD)
            b.wall(a, c, SKIRT, PLATE, S.PLASTER)
            if side in ('left', 'right'):
                b.panel(a, c, SILL + 0.06, PLATE - S.BEAM * 1.3, 'lattice', panels=3)
    belt(b, SKIRT - 0.04, SKIRT + 0.05, door_gap=True)
    belt(b, SILL - 0.06, SILL + 0.06)

    # ---------- entrada: degrau de pedra, varão e dois noren ----------
    b.box(S.GRANITE, (-1.6, 0, HZ + 0.2), (1.6, 0.13, HZ + 0.72), faces='xXZY', col=True)
    rod_y, rod_z = 2.2, HZ + 0.25
    b.beam(S.DARK, (-K + 0.05, rod_y, rod_z), (K - 0.05, rod_y, rod_z), 0.05, 0.05)
    for x in (-K, 0.0, K):  # mãos-francesas que seguram o varão, uma em cada pilar
        b.box(S.DARK, (x - 0.035, rod_y - 0.04, HZ + 0.08), (x + 0.035, rod_y + 0.03, rod_z + 0.06), along='z',
              faces='xXyYZ')
    for sign in (-1, 1):  # cada noren: três tiras de pano, vistas dos dois lados
        for i in range(3):
            x0, x1 = sorted((sign * (0.17 + i * 0.5), sign * (0.17 + i * 0.5 + 0.475)))
            pts = [(x0, 1.22, rod_z), (x1, 1.22, rod_z), (x1, rod_y - 0.02, rod_z), (x0, rod_y - 0.02, rod_z)]
            b.quad(S.CLOTH, pts, out=(0, 0, 1))
            b.quad(S.CLOTH, pts, out=(0, 0, -1))

    # ---------- banco baixo e tina pequena ao lado da entrada (direita) ----------
    bz = HZ + 0.3
    b.box(S.WOOD, (2.0, 0.34, bz), (3.0, 0.4, bz + 0.36), along='x', faces='xXzZY')
    for x in (2.1, 2.84):
        b.box(S.DARK, (x, 0, bz + 0.04), (x + 0.06, 0.34, bz + 0.32), faces='xXzZ')
    tub(b, 3.32, bz + 0.2, 0.26, 0, 0.44, hoops=(0.08, 0.3))
    b.col_box((2.0, 0, bz - 0.06), (3.58, 0.42, bz + 0.46))

    # ---------- telhado principal: duas águas de telha, empenas de reboco ----------
    roof = b.roof(rect, PLATE, S.ROOF_TILED, hip=0.0, **MAIN)
    apex = main_y(0)
    for sign in (-1, 1):
        x = sign * roof['half'][0]  # telhão de ponta (onigawara) em cada ponta da cumeeira
        b.box(S.KAWARA, (x - 0.07 if sign < 0 else x - 0.02, roof['ridge_y'] - 0.5, -0.22),
              (x + 0.02 if sign < 0 else x + 0.07, roof['ridge_y'] + 0.03, 0.22), faces='xXyYzZ')
        b.panel((sign * HX, -0.5), (sign * HX, 0.5), PLATE + 0.45, PLATE + 1.1, 'lattice')  # respiro da empena

    # ---------- lanternim: telhadinho de ventilação sobre o meio da cumeeira ----------
    lp = apex + L_UP                 # topo das paredinhas
    yb = main_y(LZ) - 0.05           # elas descem até entrar nas águas do telhado
    for sign in (-1, 1):
        b.wall((-LX, sign * LZ), (LX, sign * LZ), yb, lp, S.DARK)
        b.panel((-LX + 0.1, sign * LZ), (LX - 0.1, sign * LZ), yb + 0.2, lp - 0.1, 'lattice', panels=4)
        b.wall((sign * LX, -LZ), (sign * LX, LZ), yb, lp, S.WOOD)
    b.roof((-LX, -LZ, LX, LZ), lp, S.ROOF_TILED, hip=0.0, overhang=0.3, verge=0.25, lift=0.0, sag=0.0,
           pitch=math.radians(26), thickness=0.12, ridge=(0.24, 0.16), gable_mat=S.WOOD, col=False)
    b.col_box((-LX - 0.1, apex - 0.7, -LZ - 0.15), (LX + 0.1, lp + 0.3, LZ + 0.15))

    # ---------- fundos: telheiro de tábuas sobre a fornalha ----------
    x0, x1 = SX0 - SHED_SIDE, SX1 + SHED_SIDE
    run = SHED_D + SHED_EAVE
    shed = lean_to(b, S.ROOF_BOARD, x0, x1, SHED_TOP, run, pitch=SHED_PITCH)
    zp = -HZ - SHED_D                                   # linha dos pilares
    under = shed['plate_y']                             # forro do telheiro sobre os pilares
    for x in (SX0, SX1):
        b.post(x, zp, 0, under - 0.12)
        b.beam(S.DARK, (x, SHED_TOP - shed['th'] - 0.06, -HZ), (x, under - 0.06, zp), 0.1, 0.12, ends=False)
    b.box(S.DARK, (x0 + 0.1, under - 0.14, zp - 0.07), (x1 - 0.1, under, zp + 0.07), along='x', faces='xXyzZ')
    b.box(S.DARK, (x0, SHED_TOP - 0.24, -HZ - 0.06), (x1, SHED_TOP + 0.07, -HZ), along='x', faces='xXyYz')  # régua na parede
    for i in range(5):  # ripas que seguram as tábuas
        x = x0 + 0.12 + (x1 - x0 - 0.24) * i / 4
        b.beam(S.DARK, (x, SHED_TOP + 0.02, -HZ - 0.06), (x, shed['eave_y'] + 0.02, -HZ - run), 0.09, 0.06, bottom=False)

    # Fornalha: bloco de pedra com a boca de fogo virada para fora e o caldeirão em cima
    fx0, fx1, fz, fh = -2.45, -1.15, -HZ - 1.0, 0.95
    mx0, mx1, my0, my1, md = -2.08, -1.52, 0.1, 0.56, 0.4   # boca: largura, altura e fundo
    b.box(S.STONE, (fx0, 0, fz), (fx1, fh, -HZ), faces='xXY')
    for pts in ([(fx0, 0, fz), (mx0, 0, fz), (mx0, fh, fz), (fx0, fh, fz)],
                [(mx1, 0, fz), (fx1, 0, fz), (fx1, fh, fz), (mx1, fh, fz)],
                [(mx0, my1, fz), (mx1, my1, fz), (mx1, fh, fz), (mx0, fh, fz)],
                [(mx0, 0, fz), (mx1, 0, fz), (mx1, my0, fz), (mx0, my0, fz)]):
        b.quad(S.STONE, pts, out=(0, 0, -1))
    zi = fz + md  # o vão, visto por dentro (faces viradas para o meio da boca)
    for pts, out in (([(mx0, my0, fz), (mx0, my0, zi), (mx0, my1, zi), (mx0, my1, fz)], (1, 0, 0)),
                     ([(mx1, my0, fz), (mx1, my0, zi), (mx1, my1, zi), (mx1, my1, fz)], (-1, 0, 0)),
                     ([(mx0, my1, fz), (mx1, my1, fz), (mx1, my1, zi), (mx0, my1, zi)], (0, -1, 0)),
                     ([(mx0, my0, fz), (mx1, my0, fz), (mx1, my0, zi), (mx0, my0, zi)], (0, 1, 0)),
                     ([(mx0, my0, zi), (mx1, my0, zi), (mx1, my1, zi), (mx0, my1, zi)], (0, 0, -1))):
        b.quad(S.DARK, pts, out=out)
    b.box(S.GRANITE, (mx0 - 0.12, my1, fz - 0.06), (mx1 + 0.12, my1 + 0.16, fz), faces='xXyYz')  # verga
    for dx, tilt in ((-0.1, 0.05), (0.12, -0.04)):  # lenha na boca
        xm = (mx0 + mx1) / 2 + dx
        b.beam(S.WOOD, (xm + tilt, my0 + 0.05, fz + 0.25), (xm - tilt, my0 + 0.05, fz - 0.3), 0.1, 0.1, bottom=False)
    cx, cz = (fx0 + fx1) / 2, -HZ - 0.52
    tub(b, cx, cz, 0.4, fh, fh + 0.2, mat=S.BRONZE, top=S.WOOD)  # caldeirão com tampa de madeira
    b.box(S.DARK, (cx - 0.3, fh + 0.2, cz - 0.04), (cx + 0.3, fh + 0.25, cz + 0.04), along='x', faces='xXzZY')

    # Tina grande com aros (barril largo), balde e achas soltas
    tub(b, -0.2, -HZ - 0.72, 0.5, 0, 1.0, hoops=(0.14, 0.52, 0.86))
    b.box(S.DARK, (-0.6, 1.0, -HZ - 0.77), (0.2, 1.04, -HZ - 0.67), along='x', faces='xXzZY')  # travessa da tampa
    b.col_box((fx0, 0, -HZ - 1.2), (0.3, 0.97, -HZ))
    tub(b, 0.62, -HZ - 1.32, 0.17, 0, 0.3, sides=6, top=S.DARK, hoops=(0.19,))
    for dx in (-0.14, 0.14):  # as duas aduelas altas e a alça do balde
        b.box(S.WOOD, (0.62 + dx - 0.025, 0.3, -HZ - 1.35), (0.62 + dx + 0.025, 0.44, -HZ - 1.29), faces='xXzZ')
    b.beam(S.DARK, (0.45, 0.43, -HZ - 1.32), (0.79, 0.43, -HZ - 1.32), 0.04, 0.04)
    b.beam(S.WOOD, (-1.35, 0.05, fz - 0.55), (-0.85, 0.05, fz - 0.4), 0.1, 0.1, bottom=False)

    # Lenha empilhada contra a parede, ao lado do telheiro, entre duas estacas
    wx0, wx1, wz = 1.45, 3.35, -HZ - 0.62
    woodpile(b, wx0, wx1, wz, 0.0, 4)
    woodpile(b, wx0 + 0.15, wx1 - 0.3, wz + 0.1, 4 * LOG, 2)
    for x in (wx0 - 0.05, wx1 + 0.05):
        b.post(x, wz + 0.12, 0, 1.25, size=0.08, col=False)
    b.col_box((wx0 - 0.09, 0, wz), (wx1 + 0.09, 6 * LOG - 0.03, -HZ))
    return b


finish(build(), budget=1300)
