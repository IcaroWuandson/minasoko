"""
Portão de templo de dois andares (nijūmon): base baixa de pedra lavrada, doze colunas oitavadas de
laca vermelha, passagem no vão do meio (aberta de frente a fundo, com as duas folhas de tábuas
vermelhas encostadas para dentro), nichos dos guardiões fechados nos vãos laterais (treliça na
frente, reboco nos lados), um telhado de telha em saia a toda a volta, andar de cima recuado com
sacada e guarda-corpo, janelas de treliça, a placa sobre a passagem e um telhado irimoya.

Planta de 3 x 2 ken (5,46 x 3,64 m); o vão do meio é mais largo (2,2 m) que os dos nichos (1,63 m).

Jogo: a Nagi atravessa a passagem andando e correndo (1,9 m livres entre as colunas). Do chão, vinda
de fora, pendura na aba do primeiro telhado (~2,94 m); de pé nela, do lado de fora do beiral de cima,
pula e pendura na aba do segundo telhado (~2,5 m acima) e anda até a cumeeira. Da aba de baixo ela
também sobe andando a água até a sacada (o guarda-corpo é enfeite, sem colisão, como no pagode).

Rodar:  blender -b -P tools/blender/build-temple-gate.py   (ou: npm run assets:build -- temple-gate)
Gera:   assets-src/temple-gate.blend, frontend/public/assets/models/temple-gate.glb,
        docs/previews/temple-gate.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN
X1, Z1 = 1.5 * K, K        # meia largura e meia profundidade (eixo das colunas)
CX = 1.1                   # eixo das colunas da passagem (vão do meio de 2,2 m)
COL = 0.15                 # meia espessura da coluna (0,3 m entre faces)
FOOT = 0.2                 # base de pedra lavrada
BASE_OUT = 0.55            # quanto a base passa do eixo das colunas
PLATE1 = 3.25              # onde o primeiro telhado assenta (a aba de colisão sai ~0,3 m abaixo)
BRACKET = 0.25             # faixa de mísulas entre a viga de cima e o telhado
Y1 = PLATE1 - BRACKET      # topo da viga de cima do térreo
HEAD = 0.2                 # altura dessa viga: a passagem fica com Y1 - HEAD - FOOT = 2,6 m livres
DADO = 0.85                # topo do lambri da frente dos nichos
RAIL_H = 0.12              # altura das travessas
UPPER = 2.42               # base da travessa de cima dos nichos
T_RAIL = 0.06              # meia espessura das travessas (saem 6 cm do reboco)

# Primeiro telhado: saia de quatro águas, cortada onde começa a sacada. Aba de colisão de 0,7 m:
# com 0,9 m o primeiro tronco da colisão passava de 40 graus e ela não subia andando até a sacada.
OVER1 = 1.5
ROOF1 = dict(pitch=math.radians(28), sag=0.45, lift=0.45, overhang=OVER1, lip=0.7)

# Andar de cima: recuado 0,42 m; a sacada (0,4 m) acaba em cima da linha das colunas de baixo.
X2, Z2 = X1 - 0.42, Z1 - 0.42
BALCONY = 0.4
# Onde o telhado de cima assenta. A aba dele fica ~2,8 m acima da de baixo (ela agarra até 3,0) e a
# colisão do beiral (0,45 m) deixa 1,87 m livres sobre o piso da sacada: com menos ela não cabe
PLATE2 = 5.85
Y2 = PLATE2 - BRACKET      # topo das paredes do andar de cima
SILL = 0.6                 # travessa sob as janelas, acima do piso da sacada
RAIL_TOP = 0.6             # altura do guarda-corpo
# Telhado de cima: irimoya. O beiral fica 0,92 m para dentro do de baixo, para ela pular de pé na
# aba de baixo e agarrar a de cima vinda de fora.
OVER2 = 1.0
HIP2 = 0.55
ROOF2 = dict(pitch=math.radians(27), sag=0.35, lift=0.4, overhang=OVER2, lip=0.75, ridge=(0.4, 0.34))


def column(b, x, z, y0, y1, r=COL):
    """Coluna oitavada de laca (kit só tem pilar quadrado): oito faces, sem tampas."""
    rv = r / math.cos(math.pi / 8)
    ring = [(x + rv * math.cos(math.pi / 8 + i * math.pi / 4), z + rv * math.sin(math.pi / 8 + i * math.pi / 4))
            for i in range(8)]
    for (ax, az), (bx, bz) in zip(ring, ring[1:] + ring[:1]):
        out = ((ax + bx) / 2 - x, 0, (az + bz) / 2 - z)
        b.quad(S.LACQUER, [(ax, y0, az), (bx, y0, bz), (bx, y1, bz), (ax, y1, az)], out=out)


def rail_x(b, x0, x1, z, y0, y1, faces, t=T_RAIL, mat=S.LACQUER):
    """Travessa ao longo de x, centrada em z. `faces`: 'z', 'Z' (lados que aparecem), 'y', 'Y'."""
    b.box(mat, (x0, y0, z - t), (x1, y1, z + t), along='x', faces=faces)


def rail_z(b, x, z0, z1, y0, y1, faces, t=T_RAIL, mat=S.LACQUER):
    """Travessa ao longo de z, centrada em x."""
    b.box(mat, (x - t, y0, z0), (x + t, y1, z1), along='z', faces=faces)


def ring(b, mat, hx, hz, y0, y1, faces='xXzZy'):
    b.box(mat, (-hx, y0, -hz), (hx, y1, hz), along='x', faces=faces)


def brackets(b, hx, hz, y):
    """Faixa de mísulas simplificada: duas cintas de laca em degrau até o forro do beiral."""
    ring(b, S.LACQUER, hx + 0.10, hz + 0.10, y, y + BRACKET * 0.5)
    ring(b, S.LACQUER, hx + 0.24, hz + 0.24, y + BRACKET * 0.5, y + BRACKET)


def niche(b, sign):
    """Nicho de um guardião: treliça sobre lambri na frente, reboco nos outros três lados."""
    xa, xb = sign * CX, sign * X1
    lo, hi = min(xa, xb), max(xa, xb)
    b.center = (sign * (CX + X1) / 2, 0.0)   # as quatro paredes olham para fora do nicho
    top = Y1 - HEAD
    # frente: lambri de tábuas, treliça de madeira e uma faixa de reboco em cima
    b.wall((xa, Z1), (xb, Z1), FOOT, DADO, S.DARK)
    b.wall((xa, Z1), (xb, Z1), DADO + RAIL_H, UPPER, 'lattice', panels=2)
    b.wall((xa, Z1), (xb, Z1), UPPER + RAIL_H, top, S.PLASTER)
    rail_x(b, lo + COL, hi - COL, Z1, DADO, DADO + RAIL_H, 'ZY')
    rail_x(b, lo + COL, hi - COL, Z1, UPPER, UPPER + RAIL_H, 'ZyY')
    # fundos e os dois lados: reboco, com uma travessa na altura do lambri
    b.wall((xa, -Z1), (xb, -Z1), FOOT, top, S.PLASTER)
    rail_x(b, lo + COL, hi - COL, -Z1, DADO, DADO + RAIL_H, 'zyY')
    out, inn = ('X', 'x') if sign > 0 else ('x', 'X')
    b.wall((xb, -Z1), (xb, Z1), FOOT, top, S.PLASTER)
    b.wall((xa, -Z1), (xa, Z1), FOOT, top, S.PLASTER)
    for z0, z1 in ((-Z1 + COL, -COL), (COL, Z1 - COL)):
        rail_z(b, xb, z0, z1, DADO, DADO + RAIL_H, out + 'yY')
    rail_z(b, xa, COL, Z1 - COL, DADO, DADO + RAIL_H, inn + 'yY')   # atrás, a folha da porta cobre
    b.center = (0.0, 0.0)
    # colisão: um bloco por nicho, com as colunas da passagem e a folha aberta dentro
    b.col_box((sign * (CX - COL), 0, -Z1 - COL), (sign * (X1 + COL), Y1, Z1 + COL))


def door_leaf(b, sign):
    """Folha de tábuas vermelhas com ferragens de bronze, aberta para dentro, encostada no nicho."""
    x_wall = sign * (CX - T_RAIL - 0.01)     # costas da folha, rente às travessas
    x_face = sign * (CX - COL + 0.02)        # face que aparece (2 cm para dentro da face da coluna)
    z0, z1 = -COL - 0.95, -COL               # da coluna do meio para os fundos
    y0, y1 = FOOT + 0.05, Y1 - HEAD - 0.05
    face = 'x' if sign > 0 else 'X'
    b.box(S.LACQUER, (min(x_wall, x_face), y0, z0), (max(x_wall, x_face), y1, z1), faces=face + 'zZY')
    xf = x_face - sign * 0.015
    for y in (y0 + 0.28, (y0 + y1) / 2, y1 - 0.28):      # três cintas de bronze
        b.box(S.BRONZE, (min(xf, x_face), y - 0.06, z0), (max(xf, x_face), y + 0.06, z1), along='z',
              faces=face + 'yY')
    xr = x_face - sign * 0.04                             # espelho da argola, na borda de fechar
    b.box(S.BRONZE, (min(xr, x_face), 1.25, z0 + 0.1), (max(xr, x_face), 1.47, z0 + 0.32), faces=face + 'yYzZ')


def railing(b, hx, hz, y):
    """Guarda-corpo de laca da sacada (enfeite, sem colisão): cantos, balaústres e duas travessas."""
    s = 0.03
    xs = [-hx + 2 * hx * i / 4 for i in range(1, 4)]
    zs = [0.0]
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.post(sx * hx, sz * hz, y, y + RAIL_TOP + 0.1, size=0.1, mat=S.LACQUER, col=False)
    for sgn in (-1, 1):
        for x in xs:
            b.post(x, sgn * hz, y, y + RAIL_TOP, size=0.07, mat=S.LACQUER, col=False)
        for z in zs:
            b.post(sgn * hx, z, y, y + RAIL_TOP, size=0.07, mat=S.LACQUER, col=False)
    for h in (RAIL_TOP * 0.5, RAIL_TOP):
        ya, yb = y + h - s, y + h + s
        for sgn in (-1, 1):
            b.box(S.LACQUER, (-hx - 0.14, ya, sgn * hz - s), (hx + 0.14, yb, sgn * hz + s), along='x')
            b.box(S.LACQUER, (sgn * hx - s, ya, -hz - 0.14), (sgn * hx + s, yb, hz + 0.14), along='z')


def plaque(b, y0, y1, z, width=1.0, lean=0.12):
    """Placa de madeira com moldura escura, pendurada na viga, inclinada para a frente (sem texto)."""
    def p(u, v):   # u: -1..1 na largura · v: 0..1 de baixo para cima
        return (u * width / 2, y0 + (y1 - y0) * v, z + lean * v)

    b.quad(S.WOOD, [p(-1, 0), p(1, 0), p(1, 1), p(-1, 1)], out=(0, 0, 1))
    for a, c in ((p(-1, 0), p(1, 0)), (p(-1, 1), p(1, 1)), (p(-1, 0), p(-1, 1)), (p(1, 0), p(1, 1))):
        fa, fc = (a[0], a[1], a[2] + 0.02), (c[0], c[1], c[2] + 0.02)
        b.beam(S.DARK, fa, fc, 0.08, 0.08, ends=True)


def ridge_end(b, x, sign, ridge):
    """Remate de telha (onigawara) na ponta da cumeeira: uma placa em bico, um pouco mais alta que ela."""
    xa, xb = x - sign * 0.04, x + sign * 0.1
    prof = [(-0.27, ridge - 0.46), (0.27, ridge - 0.46), (0.27, ridge - 0.06), (0, ridge + 0.14), (-0.27, ridge - 0.06)]
    for xf, out in ((xa, -sign), (xb, sign)):
        b.quad(S.KAWARA, [(xf, y, z) for z, y in prof], out=(out, 0, 0))
    for (za, ya), (zb, yb) in zip(prof[1:], prof[2:] + prof[:1]):
        mid = (0, (ya + yb) / 2 - (ridge - 0.2), (za + zb) / 2)
        b.quad(S.KAWARA, [(xa, ya, za), (xb, ya, za), (xb, yb, zb), (xa, yb, zb)], out=mid)


def build():
    b = Building('temple-gate')
    rect1 = (-X1, -Z1, X1, Z1)
    bx, bz = X1 + BASE_OUT, Z1 + BASE_OUT

    # Base de pedra lavrada e um degrau baixo de cada lado da passagem (colisão em rampa)
    b.base((-bx, -bz, bx, bz), h=FOOT, mat=S.GRANITE)
    for sgn, d in ((1, '+z'), (-1, '-z')):
        b.steps((0, FOOT, sgn * bz), d, 2.6, rise=0.1, run=0.32, mat=S.GRANITE)

    # Colunas e nichos
    for x in (-X1, -CX, CX, X1):
        for z in (-Z1, 0.0, Z1):
            column(b, x, z, FOOT, Y1)
    for sign in (1, -1):
        niche(b, sign)
        door_leaf(b, sign)

    # Viga de cima: anel por fora, as duas da passagem e a do meio, sobre as folhas
    hb = 0.08
    rail_x(b, -X1, X1, Z1, Y1 - HEAD, Y1, 'zZy', t=hb)
    rail_x(b, -X1, X1, -Z1, Y1 - HEAD, Y1, 'zZy', t=hb)
    for sgn, f in ((1, 'X'), (-1, 'x')):
        rail_z(b, sgn * X1, -Z1, Z1, Y1 - HEAD, Y1, f + 'y', t=hb)
        rail_z(b, sgn * CX, -Z1 + hb, Z1 - hb, Y1 - HEAD, Y1, ('x' if sgn > 0 else 'X') + 'y', t=hb)
    rail_x(b, -CX + hb, CX - hb, 0.0, Y1 - HEAD, Y1, 'zZy', t=hb)
    # Forro de tábuas da passagem
    yc = Y1 - 0.03
    b.quad(S.WOOD, [(-CX, yc, -Z1), (CX, yc, -Z1), (CX, yc, Z1), (-CX, yc, Z1)], out=(0, -1, 0))

    # Mísulas: cintas em degrau e um braço saindo de cada coluna, por baixo do beiral
    brackets(b, X1, Z1, Y1)
    arm, aw = 0.5, 0.07
    for x in (-X1, -CX, CX, X1):
        for sz in (1, -1):
            z0, z1 = sorted((sz * (Z1 + hb), sz * (Z1 + arm)))
            b.box(S.LACQUER, (x - aw, Y1 - 0.17, z0), (x + aw, Y1 - 0.01, z1), along='z',
                  faces='xXy' + ('Z' if sz > 0 else 'z'))
    for sx in (1, -1):
        for z in (-Z1, 0.0, Z1):
            x0, x1 = sorted((sx * (X1 + hb), sx * (X1 + arm)))
            b.box(S.LACQUER, (x0, Y1 - 0.17, z - aw), (x1, Y1 - 0.01, z + aw), along='x',
                  faces='zZy' + ('X' if sx > 0 else 'x'))

    # Primeiro telhado: saia cortada na borda da sacada
    ez1 = Z1 + OVER1
    cut = 1 - (Z2 + BALCONY) / ez1
    roof1 = b.roof(rect1, PLATE1, S.ROOF_TILED, hip=1.0, cut=cut, corner_span=ez1 * 0.42, **ROOF1)
    fy = roof1['ridge_y']     # piso da sacada (topo plano da colisão da saia)

    # Andar de cima: sacada, estrutura de laca, reboco e uma janela de treliça em cada face
    sx_, sz_ = X2 + BALCONY, Z2 + BALCONY
    b.box(S.LACQUER, (-sx_ - 0.05, fy - 0.12, -sz_ - 0.05), (sx_ + 0.05, fy + 0.05, sz_ + 0.05), along='x',
          faces='xXzZ')
    b.box(S.WOOD, (-sx_ - 0.05, fy - 0.12, -sz_ - 0.05), (sx_ + 0.05, fy + 0.05, sz_ + 0.05), along='x', faces='Y')
    railing(b, sx_ - 0.04, sz_ - 0.04, fy + 0.05)

    rect2 = (-X2, -Z2, X2, Z2)
    bays = b.frame(rect2, fy, Y2, 3, 1, mat=S.LACQUER, post=0.18, sill=False, rail=SILL, col=False)
    b.col_box((-X2, fy, -Z2), (X2, PLATE2, Z2))
    w0, w1 = fy + SILL + S.BEAM / 2, fy + SILL + 0.62
    for side, walls in bays.items():
        for j, (a, c) in enumerate(walls):
            b.wall(a, c, fy, Y2, S.PLASTER)
            if side in ('front', 'back') and j == 1:
                b.panel((a[0] * 0.86, a[1]), (c[0] * 0.86, c[1]), w0, w1, 'lattice', panels=2)
            elif side in ('left', 'right'):
                b.panel((a[0], a[1] * 0.5), (c[0], c[1] * 0.5), w0, w1, 'lattice', panels=2)
    brackets(b, X2, Z2, Y2)
    plaque(b, w1 + 0.1, Y2 - 0.12, Z2 + 0.1)

    # Telhado de cima: irimoya, com cumeeira alta, remates nas pontas e tábua pendente na empena
    roof2 = b.roof(rect2, PLATE2, S.ROOF_TILED, hip=HIP2, axis='x', gable_mat=S.PLASTER,
                   corner_span=(Z2 + OVER2) * 0.42, **ROOF2)
    ridge = roof2['ridge_y']
    half = roof2['half'][0] - (Z2 + OVER2) * HIP2     # meia cumeeira
    for sgn in (1, -1):
        ridge_end(b, sgn * (half + 0.12), sgn, ridge)
        gx = sgn * (half - 0.4)
        ga, gb = sorted((gx + sgn * 0.02, gx + sgn * 0.08))
        b.box(S.LACQUER, (ga, ridge - 0.95, -0.15), (gb, ridge - 0.42, 0.15), faces='xXzZy')
    return b


finish(build(), budget=2000)
