"""
Casa do chefe da vila (shoya): a maior e mais rica da vila, para contrastar com as casas de fazenda
de palha. Corpo de 7 x 4 vãos sobre base de pedra, estrutura de madeira escura aparente, reboco
branco com lambri de tábuas, shoji na frente e na lateral direita, varanda (engawa) em L com pedra
de degrau, entrada marcada (genkan) com alpendre de telha de duas águas, telhado de telha em
irimoya levemente curvo com empena de reboco, respiro de fumaça na cumeeira e, nos fundos, uma ala
de cozinha mais baixa, com o próprio telhado de duas águas, lenha e barris ao lado.

Por onde a Nagi anda: sobe na varanda pelas pedras de degrau (uma na frente dos shoji, outra na ponta
que dá para a entrada) e anda nela debaixo do beiral; passa por baixo do alpendre; do chão, pendura
na aba do beiral (de qualquer lado) e sobe até a cumeeira; pela ala dos fundos, pendura no beiral
dela (mais baixo), sobe a água e segue andando para o telhado principal, que nasce de dentro do
telhado da ala. Fora das pedras a borda da varanda segura quem anda (debaixo do beiral não há folga
para subir o degrau de 0,36 m sozinha): encostada nela, um pulo põe em cima.

A origem fica no centro da planta inteira (com alpendre e ala), por isso o corpo principal está
0,4 m para a frente dela (ZC).

Rodar:  blender -b -P tools/blender/build-house-chief.py   (ou: npm run assets:build -- house-chief)
Gera:   assets-src/house-chief.blend, frontend/public/assets/models/house-chief.glb,
        docs/previews/house-chief.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M
NX, NZ = 7, 4                      # vãos de frente e de fundo
X1, Z1 = NX * K / 2, NZ * K / 2    # meia largura e meia profundidade das paredes
ZC = 0.4                           # centro do corpo principal (a origem é o centro da planta toda)
ZF, ZB = ZC + Z1, ZC - Z1          # parede da frente e parede dos fundos
FOOT = 0.3                         # altura da base de pedra
FLOOR = S.FLOOR_H                  # varanda
PLATE = 2.95                       # topo das paredes (a aba do beiral fica a ~2,8 m do chão)
RAIL = 2.2                         # travessa acima das portas e dos shoji
DADO = 1.15                        # topo do lambri de tábuas
OVER = 1.2                         # beiral além da parede
VER = 1.05                         # largura da varanda (inteira debaixo do beiral)
STEP_W = 0.9                       # largura da pedra de degrau na ponta da varanda
# Irimoya: a quebra fica na mesma fiada em que roof() divide a colisão de um telhado curvo (o meio
# entre a aba e a cumeeira); assim a colisão tem dois troncos em vez de três.
HIP = (S.ROOF_TILED['lip'] / ((ZF - ZB) / 2 + OVER) + 1.0) / 2

XS = [-X1 + i * K for i in range(NX + 1)]   # linhas dos pilares da frente
VX0 = XS[3]                        # a varanda da frente começa aqui (quatro vãos de shoji)

# Entrada (genkan): porta no 2º vão, alpendre de duas águas com a empena para a frente
GC = (XS[1] + XS[2]) / 2           # eixo da entrada
PORCH_W = 1.5                      # meia distância entre os pilares do alpendre
PORCH_D = 1.6                      # quanto o alpendre avança da parede
PORCH_PLATE = 2.7                  # topo dos pilares (sobram 2,29 m livres por baixo na colisão)
PORCH_BACK = 1.3                   # quanto o telhado dele entra no telhado principal

# Ala da cozinha, nos fundos: dois vãos de largura, encostada do 5º ao 6º vão
WX0, WX1 = XS[4], XS[6]
WXC = (WX0 + WX1) / 2
WING_D = 2.4                       # profundidade
ZW = ZB - WING_D                   # parede dos fundos da ala
WING_FOOT = 0.2
WING_PLATE = 2.35                  # a aba do beiral da ala fica a ~2,45 m do chão
WING_BOARD = 1.5                   # topo das tábuas da ala
WING_IN = 0.7                      # quanto o telhado dela entra no telhado principal


def wall_box(b, mat, a, c, y0, y1, depth, ends=True):
    """
    Caixa encostada por fora num pano de parede alinhado aos eixos, do ponto de planta `a` ao `c`,
    saindo `depth` (régua, soleira, viga de topo). Sem a face de trás; `ends=False` tira as pontas.
    """
    xa, xb = sorted((a[0], c[0]))
    za, zb = sorted((a[1], c[1]))
    if abs(a[1] - c[1]) < 1e-6:     # pano ao longo de x
        sign = 1 if za > b.center[1] else -1
        lo, hi = (xa, y0, za + min(0, sign * depth)), (xb, y1, za + max(0, sign * depth))
        faces, along = 'yY' + ('Z' if sign > 0 else 'z') + ('xX' if ends else ''), 'x'
    else:                           # pano ao longo de z
        sign = 1 if xa > b.center[0] else -1
        lo, hi = (xa + min(0, sign * depth), y0, za), (xa + max(0, sign * depth), y1, zb)
        faces, along = 'yY' + ('X' if sign > 0 else 'x') + ('zZ' if ends else ''), 'z'
    b.box(mat, lo, hi, along=along, faces=faces)


def part(a, c, f0, f1):
    """Trecho do pano a-c, das frações f0 a f1."""
    return ((a[0] + (c[0] - a[0]) * f0, a[1] + (c[1] - a[1]) * f0),
            (a[0] + (c[0] - a[0]) * f1, a[1] + (c[1] - a[1]) * f1))


def closed(b, a, c, top=PLATE, y0=FOOT, dado=DADO, rail=True):
    """Pano fechado: lambri de tábuas, reboco branco até `top` e uma régua escura entre os dois."""
    b.wall(a, c, y0, dado, S.WOOD)
    b.wall(a, c, dado, top, S.PLASTER)
    if rail:
        wall_box(b, S.DARK, a, c, dado - 0.05, dado + 0.06, 0.05, ends=False)


def window(b, a, c, y0=DADO + 0.14, y1=RAIL - 0.14, margin=0.17):
    """Janela de treliça no meio de um vão."""
    b.panel(*part(a, c, margin, 1 - margin), y0, y1, 'lattice')


def barrel(b, x, z, r, h, sides=8):
    """Barril simples: prisma de aduelas com tampa escura."""
    ring = [(x + r * math.cos(2 * math.pi * (i + 0.5) / sides), z + r * math.sin(2 * math.pi * (i + 0.5) / sides))
            for i in range(sides)]
    for i, ((ax, az), (bx, bz)) in enumerate(zip(ring, ring[1:] + ring[:1])):
        w = math.hypot(bx - ax, bz - az) / T
        b.quad(S.WOOD, [(ax, 0, az), (bx, 0, bz), (bx, h, bz), (ax, h, az)],
               [(i * w, 0), ((i + 1) * w, 0), ((i + 1) * w, h / T), (i * w, h / T)],
               ((ax + bx) / 2 - x, 0, (az + bz) / 2 - z))
    b.quad(S.DARK, [(px, h, pz) for px, pz in ring], [(px / T, pz / T) for px, pz in ring], (0, 1, 0))


def smoke_vent(b, x, ridge_y, half_x=0.62, half_z=0.42):
    """
    Respiro de fumaça montado na cumeeira (não existe no kit): caixa de madeira escura com treliça
    dos dois lados e uma capinha de telha de duas águas. Colisão: uma caixa.
    """
    y0, y1 = ridge_y - 0.62, ridge_y + 0.28      # a caixa desce até entrar nas águas do telhado
    b.box(S.DARK, (x - half_x, y0, ZC - half_z), (x + half_x, y1, ZC + half_z), faces='xXzZ')
    for sign in (1, -1):
        z = ZC + sign * half_z
        b.panel((x - half_x + 0.1, z), (x + half_x - 0.1, z), ridge_y - 0.2, y1 - 0.04, 'lattice')
    ex, ez, top, th = half_x + 0.16, half_z + 0.2, y1 + 0.3, 0.07
    for sign in (1, -1):
        za = ZC + sign * ez
        pts = [(x - ex, y1, za), (x + ex, y1, za), (x + ex, top, ZC), (x - ex, top, ZC)]
        b.quad(S.KAWARA, pts, out=(0, 1, sign * 0.3))
        b.quad(S.DARK, [(px, py - th, pz) for px, py, pz in pts], out=(0, -1, 0))
        b.quad(S.KAWARA, [(x - ex, y1, za), (x + ex, y1, za), (x + ex, y1 - th, za), (x - ex, y1 - th, za)],
               out=(0, 0, sign))
        xe = x + sign * half_x                  # triângulo de madeira que fecha cada ponta
        b.quad(S.DARK, [(xe, y1, ZC - half_z), (xe, y1, ZC + half_z), (xe, top - th, ZC)], out=(sign, 0, 0))
    b.col_box((x - half_x, y0, ZC - half_z), (x + half_x, top, ZC + half_z))


def main_body(b):
    """Base, estrutura e paredes do corpo principal. Devolve os vãos de cada lado."""
    rect = (-X1, ZB, X1, ZF)
    b.base((-X1 - 0.1, ZB - 0.1, X1 + 0.1, ZF + 0.1), h=FOOT, col=False)
    bays = b.frame(rect, FOOT, PLATE, NX, NZ, rail=RAIL - FOOT, col=False)
    b.col_box((-X1, 0, ZB), (X1, PLATE, ZF))    # base e corpo num bloco só (a Nagi não entra)
    front, right, back, left = bays['front'], bays['right'], bays['back'], bays['left']

    # Frente: janela, porta de entrada (duas folhas), janela e quatro vãos de shoji para a varanda
    closed(b, *front[0], top=RAIL)
    window(b, *front[0])
    b.wall(*front[1], FOOT, RAIL, 'door', panels=2)
    closed(b, *front[2], top=RAIL)
    window(b, *front[2])
    b.wall(front[3][0], front[6][1], FOOT, RAIL, 'shoji', panels=8)
    b.wall(front[0][0], front[6][1], RAIL, PLATE, S.PLASTER)

    # Lateral direita (a da varanda): dois vãos de shoji na frente e dois fechados, com janela
    b.wall(right[0][0], right[1][1], FOOT, RAIL, 'shoji', panels=4)
    closed(b, right[2][0], right[3][1], top=RAIL)
    window(b, *right[2])
    b.wall(right[0][0], right[3][1], RAIL, PLATE, S.PLASTER)

    # Fundos: tudo fechado (a ala cobre o 2º e o 3º vãos de quem olha de trás)
    closed(b, back[0][0], back[6][1])
    for i in (0, 3, 5):
        window(b, *back[i])

    # Lateral esquerda (a de serviço): porta de tábuas e uma janela
    b.wall(left[0][0], left[3][1], FOOT, DADO, S.WOOD)
    b.wall(left[0][0], left[3][1], DADO, PLATE, S.PLASTER)
    door = part(*left[1], 0.2, 0.8)
    wall_box(b, S.DARK, left[0][0], door[0], DADO - 0.05, DADO + 0.06, 0.05, ends=False)
    wall_box(b, S.DARK, door[1], left[3][1], DADO - 0.05, DADO + 0.06, 0.05, ends=False)
    b.panel(*door, FOOT, 2.1, 'door')
    window(b, *left[3])
    return bays


def veranda(b):
    """Varanda em L (frente e lateral direita), em toquinhos, com duas pedras de degrau."""
    dx, dz = X1 + VER, ZF + VER
    b.box(S.WOOD, (VX0, FLOOR - 0.1, ZF), (dx, FLOOR, dz), along='x', faces='xXZY')
    b.box(S.WOOD, (X1, FLOOR - 0.1, ZB), (dx, FLOOR, ZF), along='z', faces='XzY')
    # Borda escura sob a beirada e toquinhos a cada vão
    b.box(S.DARK, (VX0, FLOOR - 0.22, dz - 0.1), (dx, FLOOR - 0.1, dz - 0.02), along='x', faces='xzZ')
    b.box(S.DARK, (dx - 0.1, FLOOR - 0.22, ZB), (dx - 0.02, FLOOR - 0.1, dz - 0.1), along='z', faces='xXz')
    s = 0.06
    for x in [VX0 + 0.1] + XS[4:] + [dx - 0.06]:
        b.box(S.DARK, (x - s, 0, dz - 0.06 - s), (x + s, FLOOR - 0.22, dz - 0.06 + s), faces='xXzZ')
    for i in range(NZ + 1):
        z = max(ZB + 0.1, ZF - i * K)
        b.box(S.DARK, (dx - 0.06 - s, 0, z - s), (dx - 0.06 + s, FLOOR - 0.22, z + s), faces='xXzZ')
    # Colisão: um bloco só para as duas pernas do L (o resto dele fica dentro do corpo da casa)
    b.col_box((VX0, 0, ZB), (dx, FLOOR, dz))
    # Pedras de degrau (rampa na colisão): uma na frente dos shoji e uma na ponta, para quem vem da entrada
    b.steps(((VX0 + X1) / 2, FLOOR, dz), '+z', 1.5, run=0.4, mat=S.GRANITE)
    b.steps((VX0, FLOOR, ZF + 0.08 + STEP_W / 2), '-x', STEP_W, run=0.4, mat=S.GRANITE)


def genkan(b):
    """Entrada: laje de pedra, dois pilares, vigas e um telhadinho de duas águas que sai do principal."""
    pz = ZF + PORCH_D
    b.box(S.GRANITE, (GC - PORCH_W - 0.3, 0, ZF + 0.1), (GC + PORCH_W + 0.3, 0.07, pz + 0.3), faces='xXZY')
    b.box(S.GRANITE, (XS[1] + 0.12, 0.07, ZF + 0.1), (XS[2] - 0.12, 0.2, ZF + 0.48), faces='xXZY')
    top = PORCH_PLATE
    for sign in (-1, 1):
        x = GC + sign * PORCH_W
        # Colisão do pilar: prisma de três lados (8 triângulos em vez de 12), com a face plana para a frente
        b.post(x, pz, 0.07, top, size=0.18, col=False)
        b.col_prism([(x - 0.1, pz + 0.09), (x + 0.1, pz + 0.09), (x, pz - 0.11)], 0, top)
        b.box(S.GRANITE, (x - 0.16, 0.07, pz - 0.16), (x + 0.16, 0.17, pz + 0.16), faces='xXzZY')
        b.box(S.DARK, (x - 0.07, top - 0.2, ZF), (x + 0.07, top, pz), along='z', faces='xXy')
    b.box(S.DARK, (GC - PORCH_W - 0.22, top - 0.22, pz - 0.08), (GC + PORCH_W + 0.22, top, pz + 0.08),
          along='x', faces='xXyzZ')
    roof = b.roof((GC - PORCH_W, ZF - PORCH_BACK, GC + PORCH_W, pz), top, S.ROOF_TILED, hip=0.0, axis='z',
                  overhang=0.45, verge=0.35, pitch=math.radians(30), sag=0.0, lift=0.0, thickness=0.16, lip=0.5,
                  ridge=(0.26, 0.18))
    ridge = roof['ridge_y']
    # Pingente da empena e telhão de ponta
    zv = pz + 0.35
    b.box(S.DARK, (GC - 0.12, ridge - 0.72, zv - 0.03), (GC + 0.12, ridge - 0.22, zv + 0.04), faces='xXyZ')
    b.box(S.KAWARA, (GC - 0.2, ridge - 0.24, zv - 0.02), (GC + 0.2, ridge + 0.1, zv + 0.08), faces='xXyYZ')
    return roof


def wing(b):
    """Ala da cozinha nos fundos: mais baixa, de tábuas e reboco, com porta, janela e duas águas."""
    b.center = (WXC, (ZW + ZB) / 2)
    b.box(S.STONE, (WX0 - 0.1, 0, ZW - 0.1), (WX1 + 0.1, WING_FOOT, ZB), faces='xXzY')
    s = S.POST / 2
    for x in (WX0, WXC, WX1):
        b.box(S.DARK, (x - s, WING_FOOT, ZW - s), (x + s, WING_PLATE, ZW + s), faces='xXzZ')
    sides = (((WX0, ZB), (WX0, ZW)), ((WX0, ZW), (WX1, ZW)), ((WX1, ZW), (WX1, ZB)))
    for a, c in sides:
        b.wall(a, c, WING_FOOT, WING_BOARD, S.WOOD)
        b.wall(a, c, WING_BOARD, WING_PLATE, S.PLASTER)
        wall_box(b, S.DARK, a, c, WING_PLATE - 0.18, WING_PLATE, 0.07, ends=False)
        wall_box(b, S.DARK, a, c, WING_FOOT, WING_FOOT + 0.12, 0.07, ends=False)
        wall_box(b, S.DARK, a, c, WING_BOARD - 0.05, WING_BOARD + 0.06, 0.05, ends=False)
    b.panel((WX0 + 0.4, ZW), (WXC - 0.4, ZW), WING_FOOT, 2.0, 'door')
    b.panel((WXC + 0.45, ZW), (WX1 - 0.45, ZW), 1.0, 1.75, 'lattice')
    b.panel((WX1, ZW + 0.7), (WX1, ZW + 1.7), 1.0, 1.75, 'lattice')
    b.box(S.GRANITE, (WX0 + 0.3, 0, ZW - 0.5), (WXC - 0.3, 0.1, ZW - 0.1), faces='xXzY')
    b.col_box((WX0, 0, ZW), (WX1, WING_PLATE, ZB))
    roof = b.roof((WX0, ZW, WX1, ZB + WING_IN), WING_PLATE, S.ROOF_TILED, hip=0.0, axis='z', overhang=0.55,
                  verge=0.35, pitch=math.radians(26), sag=0.0, lift=0.0, thickness=0.16, ridge=(0.26, 0.18))
    ridge = roof['ridge_y']
    b.panel((WXC - 0.32, ZW), (WXC + 0.32, ZW), WING_PLATE + 0.12, WING_PLATE + 0.6, 'lattice')
    zv = ZW - 0.35
    b.box(S.KAWARA, (WXC - 0.2, ridge - 0.24, zv - 0.08), (WXC + 0.2, ridge + 0.1, zv + 0.02), faces='xXyYz')
    b.center = (0.0, ZC)
    return roof


def yard_props(b):
    """Lenha empilhada e dois barris encostados nos fundos, ao lado da ala (uma caixa de colisão)."""
    z1 = ZB - 0.12
    x0, x1 = -1.75, -0.4
    b.box(S.DARK, (x0, 0, z1 - 0.46), (x1, 0.62, z1), along='x', faces='xXzY')
    b.box(S.WOOD, (x0 + 0.12, 0.62, z1 - 0.42), (x1 - 0.12, 0.9, z1 - 0.02), along='x', faces='xXzY')
    for x in (x0 - 0.03, x1 + 0.03):
        b.box(S.DARK, (x - 0.04, 0, z1 - 0.3), (x + 0.04, 1.02, z1 - 0.22), faces='xXzZY')
    barrel(b, 0.0, z1 - 0.32, 0.29, 0.84)
    barrel(b, 0.58, z1 - 0.3, 0.27, 0.78)
    b.col_box((x0 - 0.05, 0, z1 - 0.6), (0.86, 0.86, ZB))


def build():
    b = Building('house-chief', center=(0.0, ZC))
    main_body(b)
    veranda(b)
    genkan(b)
    wing(b)

    # Telhado principal: telha, irimoya, levemente curvo, com empena de reboco
    roof = b.roof((-X1, ZB, X1, ZF), PLATE, S.ROOF_TILED, hip=HIP, gable_mat=S.PLASTER, overhang=OVER,
                  pitch=math.radians(28), sag=0.3, lift=0.32, corner_span=1.8, ridge=(0.36, 0.28))
    ridge = roof['ridge_y']
    half = roof['half'][0] - (Z1 + OVER) * HIP      # meia cumeeira = borda da empena
    for sign in (1, -1):
        gx = sign * (half - 0.4)                    # plano da empena (gable_inset padrão)
        b.panel((gx, ZC - 0.5), (gx, ZC + 0.5), ridge - 1.25, ridge - 0.72, 'lattice')
        # pingente de madeira na ponta da empena e telhão de ponta na cumeeira
        b.box(S.DARK, (sign * half - 0.04, ridge - 0.95, ZC - 0.15), (sign * half + 0.05, ridge - 0.34, ZC + 0.15),
              faces='xXzZy')
        xe = sign * (half + 0.12)
        b.box(S.KAWARA, (xe - 0.06, ridge - 0.34, ZC - 0.26), (xe + 0.06, ridge + 0.12, ZC + 0.26), faces='xXzZY')
    smoke_vent(b, -1.6, ridge)
    yard_props(b)
    return b


finish(build(), budget=1500)
