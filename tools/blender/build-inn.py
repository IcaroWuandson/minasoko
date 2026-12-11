"""
Hospedaria de dois andares (hatago): a maior casa da rua, onde os viajantes dormem. Térreo de
5 x 3 vãos sobre base de pedra baixa, com fachada de treliça, painéis de reboco com rodapé de tábuas
e a entrada no vão do meio (porta de correr com noren índigo); laterais e fundos de reboco com o
madeiramento aparente. Um telhadinho de telha (hisashi) corre pela frente e pelas duas laterais na
altura do piso de cima. O segundo andar é recuado meio vão na frente: no recuo fica a sacada, com
piso de tábuas e guarda-corpo, e os shoji atrás dela. Telhado principal de telha em irimoya, com os
cantos levantados. Nos fundos, a cozinha: um anexo baixo com telhado de uma água, lenha e um barril.

Por onde a Nagi anda (ela não entra): do chão pendura na aba do telhadinho (frente ou laterais) e
sobe; pelas pontas abertas da sacada entra nela andando (ou pula o guarda-corpo); de pé na aba da
frente, do lado de fora do beiral de cima, pula, agarra o beiral do telhado principal e sobe até a
cumeeira. Pelos fundos: beiral da cozinha, água da cozinha e dali o beiral principal.

A origem fica no centro da planta inteira (com telhadinho e cozinha), por isso o corpo principal
está 0,7 m para a frente dela (ZC).

Rodar:  blender -b -P tools/blender/build-inn.py   (ou: npm run assets:build -- inn)
Gera:   assets-src/inn.blend, frontend/public/assets/models/inn.glb, docs/previews/inn.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M
NX, NZ = 5, 3                      # vãos de frente e de fundo do térreo
X1, Z1 = NX * K / 2, NZ * K / 2    # meia largura e meia profundidade das paredes do térreo
ZC = 0.7                           # centro do corpo principal (a origem é o centro da planta toda)
ZF, ZB = ZC + Z1, ZC - Z1          # parede da frente e parede dos fundos
XS = [-X1 + i * K for i in range(NX + 1)]   # linhas dos pilares da frente
FOOT = 0.2                         # base de pedra
RAIL = 2.2                         # travessa acima da porta e das treliças do térreo
DADO = 0.95                        # topo do rodapé de tábuas

# Telhadinho (hisashi): placa reta de telha, na frente e nas laterais, presa na altura do piso de cima
H_OV = 1.1                         # quanto sai da parede do térreo
H_TAN = math.tan(math.radians(16))
H_TH = 0.14                        # espessura na borda
H_EAVE = 2.45                      # topo da borda do beiral
H_TOP = H_EAVE + H_OV * H_TAN      # onde a telha encosta na parede (~2,77 m)
H_LIP = H_EAVE + 0.45 * H_TAN      # aba plana de colisão (~2,58 m): é nela que a Nagi pendura e anda

# Segundo andar: recuado meio vão na frente (a sacada fica no recuo), alinhado nos lados e nos fundos
P1 = 2.73                          # topo da estrutura do térreo = pé da estrutura de cima
REC = K / 2                        # recuo da parede de cima
Z2 = ZF - REC                      # parede da frente do segundo andar
FLOOR2 = 2.81                      # piso da sacada (0,23 m acima da aba do telhadinho: ela sobe andando)
BALC_OUT = 0.2                     # quanto a sacada passa da parede do térreo, por cima das telhas
RAIL2 = FLOOR2 + 1.85              # travessa acima dos shoji
P2 = 5.36                          # topo das paredes de cima (a aba do beiral principal fica a ~5,33 m)
M_OV = 0.95                        # beiral do telhado principal: 1,06 m para dentro da borda do telhadinho
ZR = (ZB + Z2) / 2                 # eixo da cumeeira
# Irimoya com a quebra na fiada em que roof() já divide a colisão de um telhado curvo (dois troncos)
HIP = (S.ROOF_TILED['lip'] / ((Z2 - ZB) / 2 + M_OV) + 1.0) / 2

# Cozinha nos fundos: anexo baixo de dois vãos, com telhado de uma água encostado na parede
AX0, AX1 = XS[2], XS[4]
AXC = (AX0 + AX1) / 2
A_D = 2.0                          # profundidade
ZA = ZB - A_D                      # parede dos fundos do anexo
A_OV = 0.5                         # beiral
A_VERGE = 0.3                      # quanto o telhado passa das paredes laterais
A_TAN = 0.3                        # caimento (~17 graus)
A_TH = 0.12
A_TOP = 3.25                       # topo da telha na parede da casa
A_EAVE = A_TOP - (A_D + A_OV) * A_TAN        # topo da borda do beiral (2,50 m)
A_LIP = A_EAVE + 0.45 * A_TAN                # aba de colisão (~2,64 m)
A_PLATE = A_EAVE - A_TH + A_OV * A_TAN       # topo da parede dos fundos do anexo
A_BOARD = 1.45                     # topo das tábuas do anexo


def wall_box(b, mat, a, c, y0, y1, depth, ends=True):
    """
    Caixa encostada por fora num pano de parede alinhado aos eixos, do ponto de planta `a` ao `c`,
    saindo `depth` (régua, travessa). Sem a face de trás; `ends=False` tira as pontas.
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


def window(b, a, c, y0, y1, margin=0.2):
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


def ground_floor(b):
    """Base, estrutura e paredes do térreo."""
    b.base((-X1 - 0.1, ZB - 0.1, X1 + 0.1, ZF + 0.1), h=FOOT, col=False)
    bays = b.frame((-X1, ZB, X1, ZF), FOOT, P1, NX, NZ, rail=RAIL - FOOT, col=False)
    b.col_box((-X1, 0, ZB), (X1, P1, ZF))       # base e térreo num bloco só (a Nagi não entra)
    front, right, back, left = bays['front'], bays['right'], bays['back'], bays['left']
    lintel = RAIL - S.BEAM / 2

    # Frente: reboco com rodapé nas pontas, treliça dos dois lados da entrada, porta de correr no meio
    for i in (0, 4):
        b.wall(*front[i], FOOT, DADO, S.WOOD)
        b.wall(*front[i], DADO, RAIL, S.PLASTER)
        wall_box(b, S.DARK, *front[i], DADO - 0.05, DADO + 0.06, 0.05, ends=False)
        window(b, *front[i], DADO + 0.3, lintel - 0.2, margin=0.24)
    for i in (1, 3):
        b.wall(*front[i], FOOT, 0.72, S.WOOD)
        b.wall(*front[i], 0.72, lintel, 'lattice', panels=2)
        wall_box(b, S.DARK, *front[i], 0.66, 0.76, 0.06, ends=False)
    b.wall(*front[2], FOOT + S.BEAM, lintel, 'shoji', panels=2)
    b.wall(front[0][0], front[4][1], RAIL, P1, S.PLASTER)

    # Laterais e fundos: reboco de alto a baixo, com mais uma travessa a meia altura
    for side, windows in ((right, (1,)), (left, (1,)), (back, (0, 4))):
        a, c = side[0][0], side[-1][1]
        b.wall(a, c, FOOT, P1, S.PLASTER)
        wall_box(b, S.DARK, a, c, 1.08, 1.2, 0.05, ends=False)
        for i in windows:
            window(b, *side[i], 1.34, lintel - 0.14, margin=0.26)

    # Pedra de soleira na entrada (rasa, sem colisão)
    b.box(S.GRANITE, (XS[2] + 0.1, 0, ZF + 0.1), (XS[3] - 0.1, 0.1, ZF + 0.62), faces='xXZY')
    return bays


def hisashi(b):
    """
    Telhadinho corrido (não existe no kit: roof() não faz saia em só três lados): placas retas de
    telha na frente e nas laterais, com espigão nos dois cantos da frente, forro escuro, e a mão
    francesa de cada pilar da frente até a terça do beiral. Colisão: uma aba plana só.
    """
    xo, zo = X1 + H_OV, ZF + H_OV
    v1 = math.hypot(H_OV, H_TOP - H_EAVE) / T
    slabs = [([(-xo, zo), (xo, zo), (X1, ZF), (-X1, ZF)], [(-xo / T, 0), (xo / T, 0), (X1 / T, v1), (-X1 / T, v1)],
              (0, 1, 0.3))]
    for s in (1, -1):
        slabs.append(([(s * xo, ZB), (s * xo, zo), (s * X1, ZF), (s * X1, ZB)],
                      [(ZB / T, 0), (zo / T, 0), (ZF / T, v1), (ZB / T, v1)], (s * 0.3, 1, 0)))
    for plan, uvs, out in slabs:
        ys = (H_EAVE, H_EAVE, H_TOP, H_TOP)
        b.quad(S.KAWARA, [(x, y, z) for (x, z), y in zip(plan, ys)], uvs, out)
        b.quad(S.DARK, [(x, y - H_TH, z) for (x, z), y in zip(plan, ys)], uvs, (0, -1, 0))
        (ax, az), (bx, bz) = plan[0], plan[1]      # borda do beiral
        length = math.hypot(bx - ax, bz - az) / T
        b.quad(S.KAWARA, [(ax, H_EAVE, az), (bx, H_EAVE, bz), (bx, H_EAVE - H_TH, bz), (ax, H_EAVE - H_TH, az)],
               [(0, H_TH / T), (length, H_TH / T), (length, 0), (0, 0)], (out[0], 0, out[2]))
    for s in (1, -1):
        # ponta das placas laterais, nos fundos, e o espigão do canto da frente
        b.quad(S.DARK, [(s * xo, H_EAVE, ZB), (s * X1, H_TOP, ZB), (s * X1, H_TOP - H_TH, ZB),
                        (s * xo, H_EAVE - H_TH, ZB)], out=(0, 0, -1))
        b.beam(S.KAWARA, (s * xo, H_EAVE + 0.03, zo), (s * X1, H_TOP + 0.03, ZF), 0.22, 0.12, bottom=False)

    # Terça sob o beiral da frente e mãos francesas saindo dos pilares
    def soffit(z):
        return H_EAVE - H_TH + (zo - z) * H_TAN

    zp = ZF + 0.9
    b.box(S.DARK, (-xo + 0.3, soffit(zp) - 0.12, zp - 0.05), (xo - 0.3, soffit(zp) - 0.005, zp + 0.05), along='x',
          faces='xXyzZ')
    for x in XS:
        b.beam(S.DARK, (x, soffit(ZF + 0.08) - 0.065, ZF + 0.08), (x, soffit(zp) - 0.065, zp - 0.05), 0.09, 0.11,
               ends=False)
    b.col_box((-xo, H_LIP - 0.45, ZB), (xo, H_LIP, zo))


def upper_floor(b):
    """Estrutura e paredes do segundo andar (shoji na frente, para a sacada)."""
    rect = (-X1, ZB, X1, Z2)
    bays = b.frame(rect, P1, P2, NX, 1, rail=RAIL2 - P1, col=False)
    b.col_box((-X1, P1, ZB), (X1, P2, Z2))
    s = S.POST / 2
    for sign in (1, -1):            # pilares das laterais, em cima dos do térreo
        for z in (ZB + K, ZB + 2 * K):
            b.box(S.DARK, (sign * X1 - s, P1, z - s), (sign * X1 + s, P2, z + s), faces='zZ' + ('X' if sign > 0 else 'x'))
    front, right, back, left = bays['front'], bays['right'], bays['back'], bays['left']
    sill = P1 + S.BEAM
    lintel = RAIL2 - S.BEAM / 2
    b.wall(front[0][0], front[4][1], sill, lintel, 'shoji', panels=10)
    b.wall(front[0][0], front[4][1], RAIL2, P2, S.PLASTER)
    for side in (right, left):
        a, c = side[0][0], side[-1][1]
        b.wall(a, c, P1, P2, S.PLASTER)
        za, zb = ZB + K, ZB + 2 * K
        b.panel((a[0], za + 0.4), (a[0], zb - 0.4), FLOOR2 + 0.75, lintel - 0.1, 'lattice')
    b.wall(back[0][0], back[4][1], P1, P2, S.PLASTER)
    for i in (0, 2, 4):
        window(b, *back[i], FLOOR2 + 0.75, lintel - 0.1, margin=0.24)
    return bays


def balcony(b):
    """Sacada: piso de tábuas no recuo do segundo andar, guarda-corpo na frente, pontas abertas."""
    zf = ZF + BALC_OUT
    b.box(S.WOOD, (-X1, FLOOR2 - 0.1, Z2), (X1, FLOOR2, zf), along='x', faces='xXY')
    b.box(S.DARK, (-X1, FLOOR2 - 0.13, zf), (X1, FLOOR2 + 0.01, zf + 0.06), along='x', faces='xXZY')
    b.col_box((-X1, H_LIP, Z2), (X1, FLOOR2, zf + 0.06))
    zr = zf - 0.06
    b.railing((-X1 + 0.06, zr), (X1 - 0.06, zr), FLOOR2, height=0.8)
    # Balaústres finos entre os pilares do guarda-corpo
    n = 20
    for i in range(1, n):
        if i % 4 == 0:
            continue
        x = (-X1 + 0.06) + (2 * X1 - 0.12) * i / n
        b.box(S.DARK, (x - 0.02, FLOOR2, zr - 0.015), (x + 0.02, FLOOR2 + 0.36, zr + 0.015), faces='xXzZ')


def noren(b):
    """Noren índigo na frente da porta: vara e quatro panos soltos, vistos dos dois lados. Sem colisão."""
    z = ZF + 0.16
    top, low = 2.06, 1.34
    b.beam(S.DARK, (XS[2] + 0.06, top + 0.02, z), (XS[3] - 0.06, top + 0.02, z), 0.045, 0.045)
    w, gap, n = 0.37, 0.035, 4
    x0 = -(n * w + (n - 1) * gap) / 2
    for i in range(n):
        xa = x0 + i * (w + gap)
        pts = [(xa, low, z), (xa + w, low, z), (xa + w, top, z), (xa, top, z)]
        b.quad(S.CLOTH, pts, out=(0, 0, 1))
        b.quad(S.CLOTH, [(x, y, zz - 0.006) for x, y, zz in pts], out=(0, 0, -1))
        if i in (1, 2):   # brasão claro nos dois panos do meio
            cx, cy, r = xa + w / 2, (top + low) / 2 + 0.05, 0.1
            b.quad(S.PLASTER, [(cx, cy - r, z + 0.008), (cx + r, cy, z + 0.008), (cx, cy + r, z + 0.008),
                               (cx - r, cy, z + 0.008)], out=(0, 0, 1))


def lantern(b, x, z, top):
    """Lanterna de papel pendurada: cordão, tampas escuras e o corpo claro."""
    b.box(S.DARK, (x - 0.012, top - 0.16, z - 0.012), (x + 0.012, top, z + 0.012), faces='xXzZ')
    y1 = top - 0.16
    b.box(S.DARK, (x - 0.15, y1 - 0.05, z - 0.15), (x + 0.15, y1, z + 0.15))
    b.box(S.PLASTER, (x - 0.125, y1 - 0.47, z - 0.125), (x + 0.125, y1 - 0.05, z + 0.125), faces='xXzZ')
    b.box(S.DARK, (x - 0.14, y1 - 0.51, z - 0.14), (x + 0.14, y1 - 0.47, z + 0.14))


def signboard(b, x, z, top):
    """Placa de madeira pendurada de lado para a rua (lida de quem vem pelos dois lados)."""
    for dz in (-0.17, 0.17):
        b.box(S.DARK, (x - 0.01, top - 0.14, z + dz - 0.01), (x + 0.01, top, z + dz + 0.01), faces='xXzZ')
    y1 = top - 0.14
    b.box(S.DARK, (x - 0.045, y1 - 0.07, z - 0.27), (x + 0.045, y1, z + 0.27), along='z')
    b.box(S.WOOD, (x - 0.025, y1 - 0.92, z - 0.23), (x + 0.025, y1 - 0.07, z + 0.23), faces='xXzZy')


def street_props(b):
    """Na frente, debaixo do telhadinho: banco de espera e o barril de água da chuva com balde."""
    x0, x1, z0, z1 = XS[0] + 0.2, XS[1] - 0.2, ZF + 0.14, ZF + 0.56
    b.box(S.WOOD, (x0, 0.34, z0), (x1, 0.4, z1), along='x')
    for x in (x0 + 0.12, x1 - 0.12):
        b.box(S.DARK, (x - 0.04, 0, z0 + 0.04), (x + 0.04, 0.34, z1 - 0.04), faces='xXzZ')
    b.col_box((x0, 0, z0), (x1, 0.4, z1))
    bx, bz, r = XS[5] - 0.55, ZF + 0.5, 0.31
    barrel(b, bx, bz, r, 0.82)
    b.box(S.WOOD, (bx - 0.13, 0.82, bz - 0.13), (bx + 0.13, 1.02, bz + 0.13), faces='xXzZ')
    b.box(S.DARK, (bx - 0.11, 0.98, bz - 0.11), (bx + 0.11, 0.99, bz + 0.11), faces='Y')
    b.col_prism([(bx - r, bz - r * 0.6), (bx + r, bz - r * 0.6), (bx, bz + r)], 0, 0.82)


def kitchen(b):
    """Cozinha nos fundos: tábuas embaixo, reboco em cima, porta, janela e telhado de uma água."""
    b.center = (AXC, (ZA + ZB) / 2)
    b.box(S.STONE, (AX0 - 0.08, 0, ZA - 0.08), (AX1 + 0.08, FOOT, ZB), faces='xXzY')
    s = S.POST / 2
    for x in (AX0, AXC, AX1):
        b.box(S.DARK, (x - s, FOOT, ZA - s), (x + s, A_PLATE, ZA + s), faces='xXzZ')
    a, c = (AX0, ZA), (AX1, ZA)
    b.wall(a, c, FOOT, A_BOARD, S.WOOD)
    b.wall(a, c, A_BOARD, A_PLATE, S.PLASTER)
    wall_box(b, S.DARK, a, c, A_PLATE - 0.16, A_PLATE, 0.07, ends=False)
    wall_box(b, S.DARK, a, c, A_BOARD - 0.05, A_BOARD + 0.06, 0.05, ends=False)
    side_top = A_TOP - A_TH - 0.01           # o reboco das laterais sobe em cunha até o forro
    for x, sign in ((AX0, -1), (AX1, 1)):
        a, c = (x, ZA), (x, ZB)
        b.wall(a, c, FOOT, A_BOARD, S.WOOD)
        b.quad(S.PLASTER, [(x, A_BOARD, ZA), (x, A_BOARD, ZB), (x, side_top, ZB), (x, A_PLATE, ZA)], out=(sign, 0, 0))
        wall_box(b, S.DARK, a, c, A_BOARD - 0.05, A_BOARD + 0.06, 0.05, ends=False)
    b.panel((AX0 + 0.42, ZA), (AXC - 0.42, ZA), FOOT, 2.05, 'door')
    b.panel((AXC + 0.45, ZA), (AX1 - 0.45, ZA), 1.05, 1.8, 'lattice')
    b.box(S.GRANITE, (AX0 + 0.3, 0, ZA - 0.5), (AXC - 0.3, 0.1, ZA - 0.08), faces='xXzY')
    b.col_box((AX0, 0, ZA), (AX1, A_PLATE, ZB))

    # Telhado de uma água (não existe no kit): placa de telha, forro, borda do beiral e das laterais
    xa, xb, ze = AX0 - A_VERGE, AX1 + A_VERGE, ZA - A_OV
    v1 = math.hypot(A_D + A_OV, A_TOP - A_EAVE) / T
    plan = [(xb, ze), (xa, ze), (xa, ZB), (xb, ZB)]
    ys = (A_EAVE, A_EAVE, A_TOP, A_TOP)
    uvs = [(xb / T, 0), (xa / T, 0), (xa / T, v1), (xb / T, v1)]
    b.quad(S.KAWARA, [(x, y, z) for (x, z), y in zip(plan, ys)], uvs, (0, 1, -0.3))
    b.quad(S.DARK, [(x, y - A_TH, z) for (x, z), y in zip(plan, ys)], uvs, (0, -1, 0))
    b.quad(S.KAWARA, [(xa, A_EAVE, ze), (xb, A_EAVE, ze), (xb, A_EAVE - A_TH, ze), (xa, A_EAVE - A_TH, ze)],
           [(xa / T, A_TH / T), (xb / T, A_TH / T), (xb / T, 0), (xa / T, 0)], (0, 0, -1))
    for x, sign in ((xa, -1), (xb, 1)):
        b.quad(S.DARK, [(x, A_EAVE, ze), (x, A_TOP, ZB), (x, A_TOP - A_TH, ZB), (x, A_EAVE - A_TH, ze)],
               out=(sign, 0, 0))
    # fiada de telha de arremate onde a água encosta na parede da casa
    b.box(S.KAWARA, (xa, A_TOP - 0.06, ZB - 0.16), (xb, A_TOP + 0.08, ZB), along='x', faces='xXzY')
    # Colisão: aba plana no beiral e uma rampa daí até a parede
    b.col_box((xa, A_LIP - 0.45, ze), (xb, A_LIP, ZB))
    b.col_ramp((AXC, A_TOP, ZB), '-z', xb - xa, A_D + A_OV - 0.9, bottom_y=A_LIP)

    # Lenha empilhada e um barril ao lado da cozinha, encostados na parede dos fundos
    z1 = ZB - 0.12
    x0, x1 = AX0 - 1.75, AX0 - 0.45
    b.box(S.DARK, (x0, 0, z1 - 0.46), (x1, 0.62, z1), along='x', faces='xXzY')
    b.box(S.WOOD, (x0 + 0.12, 0.62, z1 - 0.42), (x1 - 0.12, 0.88, z1 - 0.02), along='x', faces='xXzY')
    for x in (x0 - 0.03, x1 + 0.03):
        b.box(S.DARK, (x - 0.04, 0, z1 - 0.3), (x + 0.04, 1.0, z1 - 0.22), faces='xXzZY')
    barrel(b, x0 - 0.5, z1 - 0.3, 0.28, 0.8)
    b.col_box((x0 - 0.8, 0, z1 - 0.6), (x1 + 0.05, 0.84, ZB))
    b.center = (0.0, ZC)


def build():
    b = Building('inn', center=(0.0, ZC))
    ground_floor(b)
    hisashi(b)
    upper_floor(b)
    balcony(b)

    # Telhado principal: telha, irimoya, cantos levantados, empena de reboco
    roof = b.roof((-X1, ZB, X1, Z2), P2, S.ROOF_TILED, hip=HIP, gable_mat=S.PLASTER, overhang=M_OV,
                  pitch=math.radians(28), sag=0.35, lift=0.34, corner_span=1.8, ridge=(0.36, 0.28))
    ridge = roof['ridge_y']
    half = roof['half'][0] - ((Z2 - ZB) / 2 + M_OV) * HIP      # meia cumeeira = borda da empena
    for sign in (1, -1):
        gx = sign * (half - 0.4)                              # plano da empena (gable_inset padrão)
        b.panel((gx, ZR - 0.4), (gx, ZR + 0.4), ridge - 1.02, ridge - 0.62, 'lattice')
        # pingente de madeira na ponta da empena e telhão de ponta na cumeeira
        b.box(S.DARK, (sign * half - 0.04, ridge - 0.86, ZR - 0.13), (sign * half + 0.05, ridge - 0.34, ZR + 0.13),
              faces='xXzZy')
        xe = sign * (half + 0.12)
        b.box(S.KAWARA, (xe - 0.06, ridge - 0.34, ZR - 0.26), (xe + 0.06, ridge + 0.12, ZR + 0.26), faces='xXzZY')

    noren(b)
    zp = ZF + 0.9
    hang = H_EAVE - H_TH + (H_OV - 0.9) * H_TAN - 0.12        # fundo da terça do beiral
    lantern(b, X1 + 0.45, zp, hang)
    signboard(b, -X1 - 0.45, zp, hang)
    street_props(b)
    kitchen(b)
    return b


finish(build(), budget=2000)
