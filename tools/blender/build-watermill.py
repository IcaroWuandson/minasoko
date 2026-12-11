"""
Moinho d'água (suisha-goya): cabana de 2 x 2 ken sobre base alta de pedra, onde o arroz é pilado,
com telhado de palha de duas águas (cumeeira ao longo de z, empenas na frente e no fundo). Na
lateral direita (+x) fica a roda de madeira de 3,2 m, num canal de pedra; o eixo entra na parede e
apoia, do lado de fora, numa torre de quatro pilares sobre a borda do canal. A mesma torre segura a
ponta da calha, que vem de trás (-z) sobre um cavalete e despeja no alto da roda. Na frente, a base
avança num patamar com um degrau de pedra; ao lado da porta ficam os fardos de arroz, um barril e,
no chão, o pilão (usu) com a mão de pilão (kine).

Jogo: a Nagi sobe o degrau até a porta e não entra. A roda é a única parte abaixo do chão (desce
0,5 m no canal); a colisão dela são três caixas em degraus, que acompanham o círculo. A calha é
uma caixa fina: dá para andar em cima. A palha é íngreme e sem aba: escorrega.

Rodar:  blender -b -P tools/blender/build-watermill.py   (ou: npm run assets:build -- watermill)
Gera:   assets-src/watermill.blend, frontend/public/assets/models/watermill.glb,
        docs/previews/watermill.png
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

T = S.TILE_M
K = S.KEN

# ---------- cabana ----------
X1 = Z1 = K                # meia largura e meia profundidade das paredes (2 x 2 ken)
FOOT = 0.5                 # altura da base de pedra
PORCH = 0.9                # quanto a base avança na frente (patamar da porta)
PLATE = 3.0                # topo das paredes: o beiral grosso de palha deixa passar quem está no patamar
RAIL = 2.5                 # travessa acima da porta (porta de 2,0 m)
SKIRT = 1.4                # topo da saia de tábuas
# Beiral mais curto (a roda fica rente à parede) e capa de cumeeira menor, na medida da cabana
ROOF = dict(S.ROOF_THATCH, overhang=0.5, verge=0.4, ridge=(0.56, 0.26))
DOOR_X = -K / 2            # meio do vão da porta
STEP_W = 1.3

# ---------- roda ----------
WR = 1.6                   # raio (3,2 m de diâmetro)
WY = WR - 0.5              # eixo: a roda desce 0,5 m abaixo do chão
WZ = -0.5                  # eixo fora do pilar do meio da parede (entra no vão de trás)
WX0, WX1 = 2.6, 3.1        # faces de dentro e de fora (0,5 m de largura)
WXC = (WX0 + WX1) / 2
SIDES = 16
PHASE = math.pi / SIDES    # um lado do aro deitado no alto da roda
RIM_IN = 1.44              # raio de dentro dos aros
RIM_T = 0.07               # espessura de cada aro (em x)
BLADE_IN = 1.28            # onde as pás começam
HUB_R, AXLE_R = 0.24, 0.12

# ---------- canal ----------
CANAL = (2.52, 3.18)       # paredes de dentro do canal (x)
CURB = (X1 + 0.2, 3.5)     # bordas de pedra: da base da cabana até depois da torre
CURB_H = 0.1
CANAL_Z = (WZ - 2.0, WZ + 2.0)

# ---------- torre do eixo e calha ----------
TOWER_Z = (WZ - 0.6, WZ + 0.6)      # os dois pórticos, um de cada lado do eixo
TOWER_X = (2.44, 3.3)               # pilares de dentro (entre a base e a roda) e de fora
PILLAR = 0.12
FLUME_TOP = 3.05                    # borda da calha: a Nagi alcança do chão (até ~3,1 m), na ponta de trás
FLUME_H = 0.24
FLUME_W = 0.44
FLUME_Y = FLUME_TOP - FLUME_H       # fundo da calha = topo das travessas (11 cm acima da roda)
BOARD = 0.04
TRESTLE_Z = -3.9                    # cavalete de trás, bem na ponta da calha
# De trás até logo depois do alto da roda. A ponta de trás passa só 5 cm do cavalete: assim a borda
# de pendurar é a ponta da calha (por baixo da calha, contra o cavalete, não há borda)
FLUME_Z = (TRESTLE_Z - 0.12, TOWER_Z[1] + 0.1)

WATER_UV = (0.31, 0.47)             # um ponto só da madeira escura: água lisa, sem veio


# =================== auxiliares (peças que o kit não tem) ===================
def drum(b, mat, c0, c1, r0, r1=None, sides=8, cap0=None, cap1=None, apothem=True):
    """
    Tronco de prisma regular do centro `c0` (raio r0) ao centro `c1` (raio r1), em qualquer direção,
    com as faces viradas para os eixos. O veio segue o comprimento. cap0/cap1: material da tampa.
    """
    r1 = r0 if r1 is None else r1
    c0, c1 = Vector(c0), Vector(c1)
    axis = (c1 - c0).normalized()
    u = axis.cross(Vector((0, 1, 0)))
    if u.length < 1e-4:
        u = Vector((1, 0, 0))
    u.normalize()
    w = axis.cross(u)
    k = 1 / math.cos(math.pi / sides) if apothem else 1.0

    def ring(c, r):
        return [c + (u * math.cos(2 * math.pi * (i + 0.5) / sides) + w * math.sin(2 * math.pi * (i + 0.5) / sides)) * r * k
                for i in range(sides)]

    low, high = ring(c0, r0), ring(c1, r1)
    seg = (low[0] - low[1]).length / T
    length = (c1 - c0).length / T
    for i in range(sides):
        j = (i + 1) % sides
        mid = (low[i] + low[j]) / 2 - c0
        b.quad(mat, [low[i], low[j], high[j], high[i]],
               [(i * seg, 0), ((i + 1) * seg, 0), ((i + 1) * seg, length), (i * seg, length)], out=mid)
    for cap, pts, c, out in ((cap0, low, c0, -axis), (cap1, high, c1, axis)):
        if cap:
            b.quad(cap, pts, [((p - c).dot(u) / T + 0.25, (p - c).dot(w) / T + 0.25) for p in pts], out=out)


def wheel_point(angle, r, x, side=0.0):
    """Ponto no plano da roda: ângulo a partir da frente (+z) subindo, raio, e desvio de lado."""
    s, c = math.sin(angle), math.cos(angle)
    return (x, WY + r * s + side * c, WZ + r * c - side * s)


def rim(b, xa, xb, faces):
    """Aro de 16 lados entre xa e xb. faces: 'x'/'X' = lados virados para -x/+x, 'o' = fora, 'i' = dentro."""
    step = 2 * math.pi / SIDES
    arc = (RIM_IN + WR) / 2 * step / T
    for i in range(SIDES):
        a0, a1 = PHASE + i * step, PHASE + (i + 1) * step
        am = (a0 + a1) / 2
        radial = (0, math.sin(am), math.cos(am))
        v0, v1 = i * arc, (i + 1) * arc
        for key, x, out in (('x', xa, (-1, 0, 0)), ('X', xb, (1, 0, 0))):
            if key in faces:
                b.quad(S.DARK, [wheel_point(a0, RIM_IN, x), wheel_point(a0, WR, x), wheel_point(a1, WR, x),
                                wheel_point(a1, RIM_IN, x)],
                       [(RIM_IN / T, v0), (WR / T, v0), (WR / T, v1), (RIM_IN / T, v1)], out=out)
        for key, r, sign in (('o', WR, 1), ('i', RIM_IN, -1)):
            if key in faces:
                b.quad(S.DARK, [wheel_point(a0, r, xa), wheel_point(a0, r, xb), wheel_point(a1, r, xb),
                                wheel_point(a1, r, xa)],
                       [(xa / T, v0), (xb / T, v0), (xb / T, v1), (xa / T, v1)],
                       out=tuple(sign * k for k in radial))


def plank(b, mat, angle, r0, r1, xa, xb, half, faces, grain='r'):
    """
    Tábua no plano da roda, do raio r0 ao r1 (negativo = do outro lado do eixo) no ângulo dado,
    entre xa e xb, com meia espessura `half`. faces: 'x'/'X' = lados virados para -x/+x,
    'u'/'U' = os dois flancos, 'E' = a ponta de fora. grain: 'r' = veio ao longo do raio, 'x' = de lado a lado.
    """
    def p(r, side, x):
        return wheel_point(angle, r, x, side * half)

    s, c = math.sin(angle), math.cos(angle)
    for key, x, out in (('x', xa, (-1, 0, 0)), ('X', xb, (1, 0, 0))):
        if key in faces:
            b.quad(mat, [p(r0, -1, x), p(r0, 1, x), p(r1, 1, x), p(r1, -1, x)],
                   [(0, r0 / T), (2 * half / T, r0 / T), (2 * half / T, r1 / T), (0, r1 / T)], out=out)
    for key, side in (('u', -1), ('U', 1)):
        if key in faces:
            uvs = [(xa / T, r0 / T), (xb / T, r0 / T), (xb / T, r1 / T), (xa / T, r1 / T)]
            if grain == 'x':
                uvs = [(v, u) for u, v in uvs]
            b.quad(mat, [p(r0, side, xa), p(r0, side, xb), p(r1, side, xb), p(r1, side, xa)], uvs,
                   out=(0, side * c, -side * s))
    if 'E' in faces:
        b.quad(mat, [p(r1, -1, xa), p(r1, 1, xa), p(r1, 1, xb), p(r1, -1, xb)],
               [(0, xa / T), (2 * half / T, xa / T), (2 * half / T, xb / T), (0, xb / T)], out=(0, s, c))


def water(b, x0, x1, z0, z1, y):
    """Lâmina d'água escura (como a do poço)."""
    b.quad(S.DARK, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [WATER_UV] * 4, out=(0, 1, 0))


# =================== partes ===================
def wheel(b):
    """Roda: dois aros, 8 raios de cada lado (4 tábuas que cruzam no cubo), 16 pás, cubo e eixo."""
    # O aro de dentro é visto pelos dois lados (de fora, através da roda); o de fora, só por fora
    rim(b, WX0, WX0 + RIM_T, 'xXoi')
    rim(b, WX1 - RIM_T, WX1, 'Xoi')
    # Raios: um pouco mais finos que o aro e com a ponta enterrada nele (sem faces coplanares)
    for i in range(4):
        a = PHASE + i * math.pi / 4
        plank(b, S.DARK, a, -RIM_IN - 0.05, RIM_IN + 0.05, WX0 + 0.012, WX0 + RIM_T - 0.012, 0.055, 'xXuU')
        plank(b, S.DARK, a, -RIM_IN - 0.05, RIM_IN + 0.05, WX1 - RIM_T + 0.012, WX1 - 0.012, 0.055, 'XuU')
    # Pás entre os aros, no meio de cada lado (a de cima fica de pé)
    for i in range(SIDES):
        a = i * 2 * math.pi / SIDES
        plank(b, S.WOOD, a, BLADE_IN, WR, WX0 + RIM_T, WX1 - RIM_T, 0.016, 'uUE', grain='x')
    # Cubo e eixo: o eixo sai da parede, atravessa o cubo e passa do mancal de fora
    drum(b, S.DARK, (WX0 - 0.05, WY, WZ), (WX1 + 0.05, WY, WZ), HUB_R, cap0=S.DARK, cap1=S.DARK)
    drum(b, S.WOOD, (X1, WY, WZ), (TOWER_X[1] + 0.3, WY, WZ), AXLE_R, cap1=S.WOOD)
    # Mancal na parede
    b.box(S.DARK, (X1, WY - 0.26, WZ - 0.26), (X1 + 0.08, WY + 0.26, WZ + 0.26), along='z', faces='XyYzZ')

    # Colisão: três caixas em degraus, do chão para cima, acompanhando o círculo
    for half_z, top in ((0.66, WY + WR), (1.0, WY + math.sqrt(WR * WR - 1.0)), (WR, WY + 0.7)):
        b.col_box((WX0, 0, WZ - half_z), (WX1, top, WZ + half_z))


def canal(b):
    """Canal da roda: duas bordas de pedra rentes ao chão e a água escura entre elas."""
    z0, z1 = CANAL_Z
    b.box(S.STONE, (CURB[0], 0, z0), (CANAL[0], CURB_H, z1), faces='XYzZ')
    b.box(S.STONE, (CANAL[1], 0, z0), (CURB[1], CURB_H, z1), faces='xXYzZ')
    water(b, CANAL[0], CANAL[1], z0, z1, 0.03)


def tower(b):
    """Torre sobre o canal: dois pórticos que seguram a ponta da calha e, do lado de fora, o mancal do eixo."""
    xi, xo = TOWER_X
    top = FLUME_Y
    for z in TOWER_Z:
        for x in (xi, xo):
            b.post(x, z, CURB_H, top - 0.12, size=PILLAR, col=False)
        b.box(S.DARK, (xi - 0.1, top - 0.12, z - 0.06), (xo + 0.1, top, z + 0.06), along='x')
    # Viga do mancal entre os pilares de fora, com o eixo deitado em cima
    seat = WY - AXLE_R
    b.box(S.DARK, (xo - 0.07, seat - 0.16, TOWER_Z[0]), (xo + 0.07, seat, TOWER_Z[1]), along='z', faces='xXyY')
    # Travessa alta entre os pilares de fora (contraventamento)
    b.box(S.DARK, (xo - 0.04, 2.05, TOWER_Z[0]), (xo + 0.04, 2.17, TOWER_Z[1]), along='z', faces='xXyY')
    # Colisão: o lado de fora da torre é uma placa só (atrás dela está a roda)
    h = PILLAR / 2 + 0.01
    b.col_box((xo - h, 0, TOWER_Z[0] - h), (xo + h, top, TOWER_Z[1] + h))


def trestle(b, z):
    """Cavalete da calha: dois pilares sobre pedras, travessa em cima e uma amarração no meio."""
    xi, xo = WXC - 0.42, WXC + 0.42
    top = FLUME_Y
    for x in (xi, xo):
        b.box(S.GRANITE, (x - 0.15, 0, z - 0.15), (x + 0.15, 0.1, z + 0.15), faces='xXzZY')
        b.post(x, z, 0.1, top - 0.12, size=PILLAR, col=False)
    b.box(S.DARK, (xi - 0.12, top - 0.12, z - 0.06), (xo + 0.12, top, z + 0.06), along='x')
    b.box(S.DARK, (xi, 1.25, z - 0.035), (xo, 1.37, z + 0.035), along='x', faces='yYzZ')
    h = PILLAR / 2 + 0.01
    b.col_box((xi - h, 0, z - h), (xo + h, top, z + h))


def flume(b):
    """Calha: cocho de três tábuas em U, com água dentro, aberta nas duas pontas."""
    z0, z1 = FLUME_Z
    x0, x1 = WXC - FLUME_W / 2, WXC + FLUME_W / 2
    y0, y1 = FLUME_Y, FLUME_TOP
    level = y1 - 0.08                                   # nível da água
    b.box(S.WOOD, (x0, y0, z0), (x1, y1, z1), along='z', faces='xXy')
    for xa, xb, inner in ((x0, x0 + BOARD, 'X'), (x1 - BOARD, x1, 'x')):
        b.box(S.WOOD, (xa, level, z0), (xb, y1, z1), along='z', faces=inner + 'Y')
        b.box(S.WOOD, (xa, y0, z0), (xb, y1, z1), faces='zZ')          # topos das tábuas de lado
    b.box(S.WOOD, (x0 + BOARD, y0, z0), (x1 - BOARD, y0 + BOARD, z1), along='x', faces='zZ')
    water(b, x0 + BOARD, x1 - BOARD, z0, z1, level)
    for z, out in ((z0, -1), (z1, 1)):                                 # a água vista de frente, nas pontas
        b.quad(S.DARK, [(x0 + BOARD, y0 + BOARD, z), (x1 - BOARD, y0 + BOARD, z), (x1 - BOARD, level, z),
                        (x0 + BOARD, level, z)], [WATER_UV] * 4, out=(0, 0, out))
    b.col_box((x0, y0, z0), (x1, y1, z1))


def rice_bales(b, x, z0, z1):
    """Três fardos de palha de arroz (tawara) empilhados, com a boca para a frente."""
    r = 0.2
    for cx, cy in ((x - r - 0.01, FOOT + r), (x + r + 0.01, FOOT + r), (x, FOOT + r + 0.36)):
        drum(b, S.THATCH, (cx, cy, z0), (cx, cy, z1), r, cap1=S.THATCH)


def barrel(b, x, z):
    """Barril de aduelas com dois aros de bambu trançado e tampa."""
    r0, r1, h = 0.26, 0.3, 0.78
    drum(b, S.WOOD, (x, FOOT, z), (x, FOOT + h, z), r0, r1, cap1=S.WOOD)
    for f in (0.16, 0.7):
        ra, rb = r0 + (r1 - r0) * f + 0.01, r0 + (r1 - r0) * (f + 0.1) + 0.01
        drum(b, S.BAMBOO, (x, FOOT + h * f, z), (x, FOOT + h * (f + 0.1), z), ra, rb)


def mortar(b, x, z):
    """Pilão (usu): tronco de madeira com cintura e a boca cavada; a mão de pilão (kine) descansa dentro."""
    drum(b, S.WOOD, (x, 0, z), (x, 0.3, z), 0.28, 0.23)
    drum(b, S.WOOD, (x, 0.3, z), (x, 0.58, z), 0.23, 0.29)
    k = 1 / math.cos(math.pi / 8)
    outer = [(x + 0.29 * k * math.cos(math.pi * (i + 0.5) / 4), 0.58, z + 0.29 * k * math.sin(math.pi * (i + 0.5) / 4))
             for i in range(8)]
    inner = [(x + 0.19 * k * math.cos(math.pi * (i + 0.5) / 4), 0.58, z + 0.19 * k * math.sin(math.pi * (i + 0.5) / 4))
             for i in range(8)]
    for i in range(8):
        j = (i + 1) % 8
        b.quad(S.WOOD, [inner[i], inner[j], outer[j], outer[i]], out=(0, 1, 0))
        b.quad(S.DARK, [inner[i], inner[j], (x, 0.4, z)], out=(0, 1, 0))
    # Mão de pilão: a cabeça dentro da boca, o cabo encostado na base de pedra
    head, tip = (x - 0.02, 0.5, z - 0.02), (x - 0.02, 0.86, z - 0.02)
    b.beam(S.DARK, head, tip, 0.1, 0.1)
    b.beam(S.WOOD, (x - 0.02, 0.76, z + 0.12), (x - 0.02, 0.86, z - 0.55), 0.045, 0.045)
    b.col_box((x - 0.29, 0, z - 0.29), (x + 0.29, 0.58, z + 0.29))


def build():
    b = Building('watermill')
    rect = (-X1, -Z1, X1, Z1)
    front_z = Z1 + PORCH

    # Base alta de pedra, que avança na frente e vira o patamar da porta, com um degrau de pedra
    b.base((-X1 - 0.2, -Z1 - 0.2, X1 + 0.2, front_z), h=FOOT)
    b.steps((DOOR_X, FOOT, front_z), '+z', STEP_W, rise=0.25, run=0.36, mat=S.STONE)

    # Estrutura escura, saia de tábuas e barro
    bays = b.frame(rect, FOOT, PLATE, 2, 2, rail=RAIL - FOOT)
    for side in ('front', 'right', 'back', 'left'):
        for i, (a, c) in enumerate(bays[side]):
            if side == 'front' and i == 0:              # porta de tábuas
                b.wall(a, c, FOOT, RAIL, 'door')
                b.wall(a, c, RAIL, PLATE, S.EARTH)
                continue
            b.wall(a, c, FOOT, SKIRT, S.WOOD)
            b.wall(a, c, SKIRT, PLATE, S.EARTH)
            if (side, i) in (('front', 1), ('left', 1), ('back', 0)):   # janelas de treliça
                b.panel(a, c, SKIRT + 0.12, RAIL - 0.12, 'lattice')

    # Telhado de palha de duas águas, cumeeira ao longo de z, empenas de tábuas com respiro
    roof = b.roof(rect, PLATE, ROOF, axis='z', gable_mat=S.WOOD)
    ridge = roof['ridge_y']
    for sign in (1, -1):
        b.panel((-0.4, sign * Z1), (0.4, sign * Z1), PLATE + 0.45, PLATE + 1.2, 'lattice')
    for z in (-1.45, 0.0, 1.45):      # travessas que seguram a capa da cumeeira
        b.box(S.DARK, (-0.5, ridge - 0.38, z - 0.08), (0.5, ridge + 0.09, z + 0.08), along='x', faces='xXzZY')

    # Roda, canal, torre do eixo, calha e o cavalete de trás
    canal(b)
    wheel(b)
    tower(b)
    flume(b)
    trestle(b, TRESTLE_Z)

    # Ao lado da porta: fardos de arroz e barril no patamar, pilão no chão
    rice_bales(b, 0.62, Z1 + 0.05, Z1 + 0.67)
    barrel(b, 1.52, Z1 + 0.4)
    b.col_box((0.16, FOOT, Z1), (1.86, FOOT + 0.8, Z1 + 0.72))
    mortar(b, 0.75, front_z + 0.5)
    return b


finish(build(), budget=1400, sunk=('watermill',))
