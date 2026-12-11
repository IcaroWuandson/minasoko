"""
Estábulo da vila (umaya): galpão comprido e baixo de 4 x 2 vãos, ABERTO NA FRENTE, para os cavalos e
o boi de carga. Fundo e laterais de barro com saia de tábuas sobre um rodapé de pedra, frente só de
pilares escuros, chão de terra e telhado de tábuas em duas águas, com ripas e pedras em cima. O
beiral da frente é mais comprido que o de trás: a terça dele fica 0,40 m à frente dos pilares, na
ponta dos tirantes, escorada por mãos-francesas.

Dentro: três baias de um vão (as da esquerda), separadas por meias-paredes de tábuas de 1,20 m e
fechadas na frente por duas traves de correr; em cada uma, palha no chão e um cocho no fundo. O
quarto vão (o da direita) é o depósito, aberto: monte de feno, cavalete com sela, arreios na parede,
forcado e balde. Na frente, a 1,5 m dos pilares, a trave de amarrar e um cocho d'água de pedra.
Sem animais: eles são modelos à parte.

Jogo: a Nagi ENTRA andando no vão do depósito (1,66 m entre os pilares, 2,39 m livres sob o beiral).
A colisão do telhado é própria e OCA (aba plana no beiral da frente + uma laje inclinada por água),
para ela poder pular lá dentro: no meio da profundidade, onde o telhado é alto, ela pula as
meias-paredes de uma baia para a outra. Do chão, de fora, ela se pendura no beiral da frente (aba a
~2,84 m) e anda no telhado até a cumeeira.

Rodar:  blender -b -P tools/blender/build-stable.py   (ou: npm run assets:build -- stable)
Gera:   assets-src/stable.blend, frontend/public/assets/models/stable.glb,
        docs/previews/stable.png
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
NX, NZ = 4, 2                       # vãos de frente e de fundo
X1, Z1 = NX * K / 2, NZ * K / 2     # meia largura e meia profundidade das paredes
PLATE = 2.8                         # topo das paredes e da terça do beiral da frente
TOP_BEAM = S.BEAM * 1.3             # altura da viga do topo que frame() desenha
TIE_Y1 = PLATE - TOP_BEAM           # topo dos tirantes (passam por baixo da viga da frente)
TIE_Y0 = TIE_Y1 - 0.17
FOOT = 0.2                          # rodapé de pedra sob as paredes
SKIRT = 1.05                        # topo da saia de tábuas
INNER = 0.04                        # a face de dentro da parede fica este tanto para dentro do eixo
ZW = -Z1 + INNER                    # face de dentro da parede do fundo

# Telhado: o retângulo dele avança EXT além dos pilares da frente (a terça do beiral), então a
# cumeeira fica em z = EXT / 2 e o beiral da frente tem 1,0 m contra 0,6 m do de trás
EXT = 0.4
ZP = Z1 + EXT                       # eixo da terça do beiral da frente
CZ = EXT / 2                        # z da cumeeira
ROOF = dict(S.ROOF_BOARD, overhang=0.6, verge=0.5)
LIP = 0.9                           # largura da aba plana de colisão no beiral da frente
SLAB = 0.16                         # espessura das lajes inclinadas de colisão
RAFTER = 0.09                       # altura dos caibros sob o forro

# Baias (três vãos da esquerda) e depósito (vão da direita)
STALLS = [(-X1 + i * K, -X1 + (i + 1) * K) for i in range(3)]
DIVIDERS = (-K, 0.0, K)             # meias-paredes; a última separa a baia 3 do depósito
DIV_H = 1.2
BAR, BAR_TOP, BAR_LOW = 0.09, 1.12, 0.6   # traves da frente das baias: seção, topo da de cima, eixo da de baixo
MANGER = (0.3, 0.7, 0.42)           # cocho: fundo, borda, profundidade
HAY = (K + 0.1, K + 1.22, -0.55)     # monte de feno: x0, x1, z da frente
RACK_X = X1 - 0.34                  # eixo do cavalete da sela
STORE_H = 1.0                       # altura da colisão do feno + cavalete

# Na frente: trave de amarrar e cocho d'água de pedra, a 1,5 m dos pilares
RAIL_Z = Z1 + 1.5
RAIL_X = (-3.25, -0.35)
RAIL_H = 1.1
TROUGH = (0.25, RAIL_Z - 0.3, 1.55, RAIL_Z + 0.3)
TROUGH_H = 0.48


def drum(b, mat, x, z, r, y0, y1, sides=6, top=None, inner=None, taper=1.0):
    """
    Prisma de `sides` lados (balde). `taper`: raio da base em relação ao da boca. `top`: material da
    tampa, em y1 - (`inner` ou 0). `inner`: desenha também a parede de dentro até essa profundidade.
    """
    def ring(k):
        return [(x + r * k * math.cos(2 * math.pi * (i + 0.5) / sides), z + r * k * math.sin(2 * math.pi * (i + 0.5) / sides))
                for i in range(sides)]

    lo, hi = ring(taper), ring(1.0)
    for i in range(sides):
        j = (i + 1) % sides
        w = math.hypot(hi[j][0] - hi[i][0], hi[j][1] - hi[i][1]) / T
        out = ((hi[i][0] + hi[j][0]) / 2 - x, 0, (hi[i][1] + hi[j][1]) / 2 - z)
        uvs = [(i * w, y0 / T), ((i + 1) * w, y0 / T), ((i + 1) * w, y1 / T), (i * w, y1 / T)]
        b.quad(mat, [(lo[i][0], y0, lo[i][1]), (lo[j][0], y0, lo[j][1]), (hi[j][0], y1, hi[j][1]), (hi[i][0], y1, hi[i][1])], uvs, out)
        if inner:
            b.quad(mat, [(hi[i][0], y1 - inner, hi[i][1]), (hi[j][0], y1 - inner, hi[j][1]), (hi[j][0], y1, hi[j][1]), (hi[i][0], y1, hi[i][1])],
                   uvs, tuple(-c for c in out))
    if top:
        y = y1 - (inner or 0.0)
        b.quad(top, [(px, y, pz) for px, pz in hi], [(0.31 + px * 0.02, 0.47 + pz * 0.02) for px, pz in hi], (0, 1, 0))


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


def col_slab(b, lo, hi, width, thick=SLAB):
    """
    Laje inclinada só de colisão: a face de cima vai do ponto `lo` ao `hi` (meio de cada borda) e tem
    `width` de largura. Usa beam(col=True) do kit, que cria o sólido convexo, e descarta a malha
    visível que vem junto (o kit não tem um sólido inclinado sem malha).
    """
    lo, hi = Vector(lo), Vector(hi)
    n = (hi - lo).normalized().cross(Vector((1, 0, 0)))
    if n.y < 0:
        n = -n
    mb = b.mb(S.DARK)
    nv, nf = len(mb.verts), len(mb.faces)
    b.beam(S.DARK, lo - n * (thick / 2), hi - n * (thick / 2), width, thick, col=True)
    del mb.verts[nv:], mb.weights[nv:], mb.faces[nf:], mb.uvs[nf:], mb.smooth[nf:]


def walls(b):
    """Três paredes: por fora saia de tábuas e barro, por dentro o mesmo; rodapé de pedra; colisão."""
    top = PLATE - TOP_BEAM
    sides = (
        ((-X1, -Z1), (X1, -Z1), (0, 0, 1)),
        ((-X1, -Z1), (-X1, Z1), (1, 0, 0)),
        ((X1, -Z1), (X1, Z1), (-1, 0, 0)),
    )
    for a, c, inward in sides:
        b.center = (0.0, 0.0)
        b.wall(a, c, FOOT, SKIRT, S.WOOD)
        b.wall(a, c, SKIRT, top, S.EARTH)
        # Face de dentro: o kit só desenha a de fora, então viro o "centro" para o lado de fora
        b.center = (a[0] - inward[0] * 50, a[1] - inward[2] * 50)
        b.wall(a, c, 0, SKIRT, S.WOOD, offset=INNER)
        b.wall(a, c, SKIRT, top, S.EARTH, offset=INNER)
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

    # Respiro de treliça no alto do fundo de cada baia (por fora e por dentro)
    for x0, x1 in STALLS:
        b.center = (0.0, 0.0)
        b.panel((x0 + 0.46, -Z1), (x1 - 0.46, -Z1), 1.5, 2.05, 'lattice')
        b.center = (0.0, -50.0)
        b.panel((x0 + 0.46, -Z1), (x1 - 0.46, -Z1), 1.5, 2.05, 'lattice', offset=INNER + 0.02)
    b.center = (0.0, 0.0)

    # Colisão: uma placa por parede (as laterais cobrem os pilares de canto)
    o, i = 0.1, 0.1
    b.col_box((-X1 - o, 0, -Z1 - o), (X1 + o, PLATE, -Z1 + i))
    b.col_box((-X1 - o, 0, -Z1 + i), (-X1 + i, PLATE, Z1 + o))
    b.col_box((X1 - i, 0, -Z1 + i), (X1 + o, PLATE, Z1 + o))


def roof_and_ceiling(b):
    """Telhado de tábuas com ripas e pedras; por baixo forro, caibros, terças, tirantes e mãos-francesas."""
    roof = b.roof((-X1, -Z1, X1, ZP), PLATE, ROOF, gable_mat=S.WOOD, col=False)
    ex, ez = roof['half']
    th, tan = ROOF['thickness'], math.tan(ROOF['pitch'])
    zf, zb = CZ + ez, CZ - ez               # bordas dos beirais da frente e de trás
    crest = roof['eave_y'] + tan * ez       # topo das tábuas na cumeeira
    peak = crest - th                       # face de baixo das tábuas na cumeeira

    def roof_y(z):
        return roof['eave_y'] + tan * (ez - abs(z - CZ))

    # Colisão oca: aba plana no beiral da frente (onde ela se pendura) e uma laje por água. A da
    # frente sai da aba, como a do kit; a de trás acompanha as tábuas até a borda (sem aba)
    lip = roof['lip_y']
    b.col_box((-ex, lip - FASCIA, zf - LIP), (ex, lip, zf))
    col_slab(b, (0, lip, zf - LIP), (0, crest, CZ), 2 * ex)
    col_slab(b, (0, roof['eave_y'], zb), (0, crest, CZ), 2 * ex)

    # Forro: a face de baixo das tábuas entre as paredes (o kit só fecha os beirais) e a empena por dentro
    for z in (-Z1, ZP):
        b.quad(S.WOOD, [(-X1, PLATE, z), (X1, PLATE, z), (X1, peak, CZ), (-X1, peak, CZ)], out=(0, -1, 0))
    for sign in (-1, 1):
        x = sign * (X1 - S.BEAM / 2)
        b.quad(S.WOOD, [(x, PLATE, -Z1), (x, PLATE, ZP), (x, peak, CZ)], out=(-sign, 0, 0))
        # Respiro de treliça no alto da empena, por fora
        b.panel((sign * X1, CZ - 0.45), (sign * X1, CZ + 0.45), PLATE + 0.1, PLATE + 0.5, 'lattice')

    # Caibros do beiral à cumeeira, a cada meio vão (as pontas aparecem por fora, sob o beiral)
    for i in range(-3, 4):
        rafter(b, i * K / 2, 1, (roof['eave_y'] - th, zf - 0.05), (peak, CZ))
        rafter(b, i * K / 2, -1, (roof['eave_y'] - th, zb + 0.05), (peak, CZ))
    # Cumeeira e terça do beiral da frente: passam pelas empenas e aparecem sob o beiral lateral
    xe = ex - 0.1
    b.box(S.DARK, (-xe, peak - 0.24, CZ - 0.07), (xe, peak - 0.07, CZ + 0.07), along='x', faces='xXyzZ')
    b.box(S.DARK, (-xe, TIE_Y1, ZP - 0.06), (xe, PLATE, ZP + 0.06), along='x', faces='xXyzZ')
    for sign in (-1, 1):  # pontas da viga do topo da parede do fundo, sob o beiral lateral
        xa, xb = sorted((sign * (X1 + S.POST / 2), sign * xe))
        b.box(S.DARK, (xa, TIE_Y1, -Z1 - 0.07), (xb, PLATE, -Z1 + 0.07), along='x',
              faces=('X' if sign > 0 else 'x') + 'yzZ')
    # Tirantes do fundo até a terça do beiral (nas pontas, só o balanço), pendurais e mãos-francesas
    for i in range(NX + 1):
        x = -X1 + i * K
        inside = 0 < i < NX
        b.box(S.DARK, (x - 0.07, TIE_Y0, -Z1 + 0.07 if inside else Z1 + S.POST / 2), (x + 0.07, TIE_Y1, ZP + 0.14),
              along='z', faces='xXyZ')
        if inside:
            b.post(x, CZ, TIE_Y1, peak - 0.24, size=0.12, col=False)
        b.beam(S.DARK, (x, 1.92, Z1 + 0.04), (x, TIE_Y0 + 0.03, ZP + 0.02), 0.08, 0.08, ends=False)

    # Ripas ao comprido do telhado e pedras em cima, segurando as tábuas (enfeite: sem colisão)
    rng = random.Random(23)
    for sign in (-1, 1):
        for row, d in enumerate((0.8, 1.9)):
            z = CZ + sign * d
            y = roof_y(z) + 0.035
            b.beam(S.DARK, (-ex + 0.12, y, z), (ex - 0.12, y, z), 0.1, 0.07, bottom=False)
            n = 3 if row == 0 else 2
            for k in range(n):
                x = (k + 0.5) / n * 2 * (ex - 0.7) - (ex - 0.7) + rng.uniform(-0.4, 0.4)
                rock(b, rng, x, z + rng.uniform(-0.03, 0.03), roof_y)
    return roof, roof_y


def stalls(b):
    """Baias: meias-paredes de tábuas, traves de correr na frente, palha no chão e cocho no fundo."""
    for x in DIVIDERS:
        b.box(S.WOOD, (x - 0.035, 0, ZW), (x + 0.035, DIV_H - 0.08, Z1 - S.POST / 2), faces='xX')
        b.box(S.DARK, (x - 0.055, DIV_H - 0.08, ZW), (x + 0.055, DIV_H, Z1 - S.POST / 2), along='z', faces='xXyY')
        # A colisão vai até a frente do pilar: os pilares do meio da frente não têm colisão própria
        b.col_box((x - 0.08, 0, -Z1 + 0.1), (x + 0.08, DIV_H, Z1 + S.POST / 2))

    h = BAR / 2
    m0, m1, depth = MANGER
    for x0, x1 in STALLS:
        # Duas traves de correr entre os pilares
        for y in (BAR_LOW, BAR_TOP - h):
            b.box(S.WOOD, (x0 + S.POST / 2, y - h, Z1 - h), (x1 - S.POST / 2, y + h, Z1 + h), along='x', faces='yYzZ')
        # Cama de palha
        b.box(S.THATCH, (x0 + 0.1, 0.03, ZW + 0.02), (x1 - 0.1, 0.045, Z1 - 0.2), along='x', faces='Y')
        # Cocho sobre dois pés, cheio de feno
        xa, xb = x0 + 0.22, x1 - 0.22
        b.box(S.WOOD, (xa, m0, ZW), (xb, m1, ZW + depth), along='x', faces='xXZ')
        for x in (xa + 0.1, xb - 0.18):
            b.box(S.DARK, (x, 0, ZW + 0.06), (x + 0.08, m0, ZW + depth - 0.06), faces='xXZ')
        rim = [(xa, m1, ZW), (xb, m1, ZW), (xb, m1, ZW + depth), (xa, m1, ZW + depth)]
        tip = ((xa + xb) / 2, m1 + 0.12, ZW + depth * 0.45)
        for i, out in enumerate(((0, 1, -1), (1, 1, 0), (0, 1, 1), (-1, 1, 0))):
            b.quad(S.THATCH, [rim[i], rim[(i + 1) % 4], tip], out=out)

    # Colisão: as traves das três baias num prisma só (afina até o pilar do depósito, que a
    # meia-parede cobre) e os cochos numa cunha encostada no fundo
    xa, xb = -X1 + 0.1, K - 0.08
    b.col_prism([(xa, Z1 - 0.07), (xa, Z1 + 0.07), (xb, Z1)], 0, BAR_TOP)
    b.col_ramp(((xa + xb) / 2, m1, -Z1 + 0.1), '+z', xb - xa, depth - 0.06)


def store(b):
    """Depósito: monte de feno e cavalete com sela no fundo, arreios na parede, forcado e balde."""
    # Monte de feno encostado no fundo e na meia-parede: dois degraus tortos e um cume
    x0, x1, z1 = HAY
    base = [(x0, 0, ZW), (x1 + 0.12, 0, ZW), (x1, 0, z1), (x0, 0, z1 + 0.12)]
    mid = [(x0, 0.62, ZW), (x1 - 0.06, 0.55, ZW), (x1 - 0.14, 0.5, z1 - 0.16), (x0, 0.58, z1 - 0.1)]
    top = [(x0, 1.0, ZW), (x1 - 0.3, 0.94, ZW), (x1 - 0.42, 0.86, z1 - 0.5), (x0, 0.9, z1 - 0.42)]
    for lo, hi in ((base, mid), (mid, top)):
        for i, out in ((1, (1, 0.5, 0)), (2, (0, 0.5, 1))):
            b.quad(S.THATCH, [lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]], out=out)
    tip = ((x0 + x1) / 2 - 0.2, 1.16, (ZW + z1) / 2 - 0.3)
    for i in range(4):
        b.quad(S.THATCH, [top[i], top[(i + 1) % 4], tip], out=(0, 1, 0))
    b.box(S.THATCH, (x0 + 0.1, 0.03, z1 + 0.05), (X1 - 0.5, 0.045, z1 + 0.7), along='x', faces='Y')  # feno solto no chão

    # Cavalete encostado na parede direita, com a sela em cima
    x, za, zc = RACK_X, ZW + 0.08, -0.62
    b.box(S.DARK, (x - 0.05, 0.78, za), (x + 0.05, 0.88, zc), along='z', faces='xXYZ')
    for z, bottom in ((zc - 0.1, True), (za + 0.1, False)):
        for sign in (-1, 1):
            b.beam(S.DARK, (x + sign * 0.03, 0.8, z), (x + sign * 0.22, 0.0, z + 0.03), 0.06, 0.06, ends=False, bottom=bottom)
    zs0, zs1 = -1.36, -0.84  # sela: manta de couro caída dos dois lados e os dois arções de laca
    low, high = [(x - 0.23, 0.62), (x + 0.23, 0.62)], [(x - 0.12, 0.95), (x + 0.12, 0.95)]
    b.quad(S.DARK, [(low[0][0], low[0][1], zs0), (low[0][0], low[0][1], zs1), (high[0][0], high[0][1], zs1), (high[0][0], high[0][1], zs0)], out=(-1, 0.3, 0))
    b.quad(S.DARK, [(low[1][0], low[1][1], zs0), (low[1][0], low[1][1], zs1), (high[1][0], high[1][1], zs1), (high[1][0], high[1][1], zs0)], out=(1, 0.3, 0))
    b.quad(S.DARK, [(high[0][0], 0.95, zs0), (high[1][0], 0.95, zs0), (high[1][0], 0.95, zs1), (high[0][0], 0.95, zs1)], out=(0, 1, 0))
    b.quad(S.DARK, [(low[0][0], 0.62, zs1), (low[1][0], 0.62, zs1), (high[1][0], 0.95, zs1), (high[0][0], 0.95, zs1)], out=(0, 0, 1))
    for z, rise in ((zs1 - 0.05, 0.13), (zs0, 0.17)):
        b.box(S.LACQUER, (x - 0.14, 0.9, z), (x + 0.14, 0.95 + rise, z + 0.05), along='x', faces='xXYzZ')
    # Feno e cavalete numa colisão só, da meia-parede à parede direita
    b.col_box((K + 0.08, 0, -Z1 + 0.1), (X1 - 0.1, STORE_H, z1))

    # Régua com pinos na parede direita: corda de palha enrolada, cabresto e rédeas
    xw = X1 - INNER
    b.box(S.DARK, (xw - 0.045, 1.74, 0.16), (xw, 1.83, 1.4), along='z', faces='xyYzZ')
    xf = xw - 0.02

    def flat(mat, pts):
        b.quad(mat, [(xf, py, pz) for py, pz in pts], out=(-1, 0, 0))

    for z0, z1 in ((0.34, 0.39), (0.53, 0.58)):  # corda de palha pendurada em laçada
        flat(S.THATCH, [(1.2, z0), (1.2, z1), (1.78, z1 - 0.06 * (z0 > 0.5)), (1.78, z0 + 0.06 * (z0 < 0.5))])
    flat(S.THATCH, [(1.15, 0.34), (1.15, 0.58), (1.21, 0.58), (1.21, 0.34)])
    flat(S.DARK, [(1.1, 0.84), (1.1, 0.9), (1.76, 0.9), (1.76, 0.84)])
    flat(S.DARK, [(1.1, 1.0), (1.1, 1.06), (1.76, 1.06), (1.76, 1.0)])
    flat(S.DARK, [(1.1, 0.84), (1.1, 1.06), (1.16, 1.06), (1.16, 0.84)])
    flat(S.LACQUER, [(0.95, 1.22), (0.95, 1.3), (1.76, 1.3), (1.76, 1.22)])

    # Forcado de madeira encostado no canto da frente
    foot, head = Vector((xw - 0.42, 0.0, 1.35)), Vector((xw - 0.05, 1.5, 1.5))
    b.beam(S.WOOD, foot, head, 0.04, 0.04, ends=False)
    u = (head - foot).normalized()
    side = Vector((0, 0, 1))
    for k in (-1, 0, 1):
        a, c = head + side * (k * 0.1), head + side * (k * 0.13) + u * 0.36
        b.quad(S.WOOD, [a - side * 0.015, a + side * 0.015, c + side * 0.012, c - side * 0.012], out=(-1, 0, 0))
    b.quad(S.WOOD, [head - side * 0.12 - u * 0.02, head + side * 0.12 - u * 0.02, head + side * 0.12 + u * 0.03, head - side * 0.12 + u * 0.03],
           out=(-1, 0, 0))
    # Balde emborcado ao lado do pilar
    drum(b, S.WOOD, K + 0.42, 1.35, 0.17, 0, 0.3, top=S.WOOD, taper=1.12)


def yard(b):
    """Na frente: trave de amarrar (dois postes e a barra), cocho d'água de pedra e um balde."""
    xa, xb = RAIL_X
    for x in (xa + 0.28, xb - 0.28):
        b.post(x, RAIL_Z, 0, RAIL_H + 0.18, size=0.14, col=False)
        b.box(S.DARK, (x - 0.07, RAIL_H + 0.17, RAIL_Z - 0.07), (x + 0.07, RAIL_H + 0.18, RAIL_Z + 0.07), faces='Y')
    b.box(S.WOOD, (xa, RAIL_H - 0.1, RAIL_Z - 0.05), (xb, RAIL_H, RAIL_Z + 0.05), along='x')
    # Corda de palha amarrada na barra, com a ponta caída
    xr = (xa + xb) / 2 + 0.3
    b.box(S.THATCH, (xr - 0.04, RAIL_H - 0.12, RAIL_Z - 0.07), (xr + 0.04, RAIL_H + 0.02, RAIL_Z + 0.07), faces='xXYzZ')
    b.box(S.THATCH, (xr - 0.02, RAIL_H - 0.6, RAIL_Z + 0.07), (xr + 0.02, RAIL_H - 0.1, RAIL_Z + 0.075), faces='Z')
    b.col_box((xa, 0, RAIL_Z - 0.07), (xb, RAIL_H, RAIL_Z + 0.07))

    # Cocho d'água: bloco de pedra lavrada escavado, com a água escura lá dentro
    x0, z0, x1, z1 = TROUGH
    w, h, wy = 0.09, TROUGH_H, TROUGH_H - 0.1
    b.box(S.GRANITE, (x0, 0, z0), (x1, h, z1), faces='xXzZ')
    outer = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    inner = [(x0 + w, z0 + w), (x1 - w, z0 + w), (x1 - w, z1 - w), (x0 + w, z1 - w)]
    for i in range(4):
        j = (i + 1) % 4
        b.quad(S.GRANITE, [(outer[i][0], h, outer[i][1]), (outer[j][0], h, outer[j][1]), (inner[j][0], h, inner[j][1]), (inner[i][0], h, inner[i][1])],
               out=(0, 1, 0))
        mid = ((x0 + x1) / 2 - (inner[i][0] + inner[j][0]) / 2, 0, (z0 + z1) / 2 - (inner[i][1] + inner[j][1]) / 2)
        b.quad(S.GRANITE, [(inner[i][0], wy, inner[i][1]), (inner[j][0], wy, inner[j][1]), (inner[j][0], h, inner[j][1]), (inner[i][0], h, inner[i][1])],
               out=mid)
    # Água: um ponto só da madeira escura, para ficar lisa e sem veio (como no poço)
    b.quad(S.DARK, [(px, wy, pz) for px, pz in inner], [(0.31 + px * 0.02, 0.47 + pz * 0.02) for px, pz in inner], (0, 1, 0))
    b.col_box((x0, 0, z0), (x1, h, z1))
    # Balde com água ao lado do cocho
    drum(b, S.WOOD, x1 + 0.3, z1 - 0.12, 0.17, 0, 0.3, top=S.DARK, inner=0.06, taper=0.88)


def build():
    b = Building('stable')
    # Chão de terra batida, um pouco para fora da frente (3 cm: sem colisão)
    b.box(S.EARTH, (-X1, 0, -Z1), (X1, 0.03, Z1 + 0.5), faces='YZ')
    # Corpo aberto: a estrutura não fecha a colisão; paredes, meias-paredes e móveis têm a sua
    b.frame((-X1, -Z1, X1, Z1), 0, PLATE, NX, NZ, sill=False, col=False)
    walls(b)
    roof, roof_y = roof_and_ceiling(b)
    stalls(b)
    store(b)
    yard(b)

    # Conferência das medidas de jogo
    lip = roof['lip_y']
    under_eave = lip - FASCIA                                   # sob a aba do beiral da frente
    drop = SLAB / math.cos(math.atan2(roof_y(CZ) - lip, roof['half'][1] - LIP))
    under_mid = roof_y(CZ) - drop                               # sob a laje, na cumeeira
    assert S.EAVE_GRAB[0] <= lip <= S.EAVE_GRAB[1], f'aba de colisão fora do alcance: {lip:.2f}'
    assert under_eave >= S.OPENING_MIN[1], f'altura livre sob o beiral: {under_eave:.2f} m'
    assert TIE_Y0 >= S.OPENING_MIN[1], f'altura livre sob os tirantes: {TIE_Y0:.2f} m'
    assert K - S.POST >= S.OPENING_MIN[0]
    print(f'STABLE passagem: vao_do_deposito={K - S.POST:.2f} altura_livre_beiral={under_eave:.2f} '
          f'altura_livre_tirante={TIE_Y0:.2f} altura_livre_cumeeira={under_mid:.2f} m')
    return b


finish(build(), budget=1100)
