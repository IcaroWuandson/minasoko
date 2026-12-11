"""
Casa geminada de aluguel (nagaya): a moradia da gente simples do pouso. Um casarão comprido e baixo
de 6 x 2 vãos, dividido em três moradas iguais de 2 vãos; cada uma tem a sua porta de correr (shoji
ou tábuas, alternando) e a sua janela de treliça, e as divisas são marcadas por pilares mais grossos.
Paredes de barro com rodapé de tábuas, madeiramento escuro, soleira de pedra baixa e telhado de
tábuas em duas águas, com varas de bambu e fileiras de pedras segurando as tábuas. O beiral da
frente é mais comprido (1,1 m) e faz de alpendre: a cumeeira fica um pouco à frente do meio.

Na frente, sob o beiral, cada morada tem a sua tralha: banco com tina e vassoura, pilha de lenha,
barril de chuva com tampa e vasos. Na ponta direita, um varal de bambu com panos índigo. Na ponta
esquerda, nos fundos, um puxadinho baixo de tábuas (despensa/latrina comum) com telhado de uma água.

Jogo: a Nagi não entra. Do chão ela se pendura no beiral da frente (ou no de trás) e sobe no
telhado; ou se pendura na aba do puxadinho, sobe nele e dali pula para a água de trás do telhado
principal. A tralha fica encostada na parede (até 0,6 m dela) e não fecha a passagem da frente.

Rodar:  blender -b -P tools/blender/build-row-house.py   (ou: npm run assets:build -- row-house)
Gera:   assets-src/row-house.blend, frontend/public/assets/models/row-house.glb,
        docs/previews/row-house.png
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
NX, NZ = 6, 2                       # vãos de frente e de fundo
X1, Z1 = NX * K / 2, NZ * K / 2     # meia largura e meia profundidade das paredes
FOOT = 0.12                         # soleira de pedra baixa
PLATE = 2.7                         # topo das paredes: a aba de colisão do beiral fica a ~2,74 m
RAIL = 2.05                         # travessa acima das portas
SKIRT = 0.8                         # topo do rodapé de tábuas
PORCH = 0.5                         # quanto o beiral da frente é mais comprido que o de trás
ROOF = dict(S.ROOF_BOARD, overhang=0.6, verge=0.4)
ROOF_RECT = (-X1, -Z1, X1, Z1 + PORCH)   # o telhado é simétrico em volta deste retângulo
DIVS = [-X1 + 2 * K * i for i in range(4)]   # x das divisas entre as moradas (e das duas pontas)

# Puxadinho na ponta esquerda, metade dos fundos: (largura para fora, z0, z1), topo e caimento
SHED_W, SHED_Z0, SHED_Z1 = 1.5, -Z1, 0.0
SHED_TOP, SHED_PITCH, SHED_EAVE, SHED_SIDE = 2.45, math.radians(12), 0.35, 0.25
PROP_Z = Z1 + 0.6                   # a tralha da frente não passa desta linha


def drum(b, mat, x, z, r, y0, y1, sides=8, top=None, inner=None, r_top=None):
    """
    Prisma de `sides` lados (tina, barril, vaso). `top`: material da tampa, em y1 - (`inner` ou 0).
    `inner`: desenha também a parede de dentro, da borda até essa profundidade. `r_top`: raio em cima.
    """
    def ring(rad):
        return [(x + rad * math.cos(2 * math.pi * (i + 0.5) / sides), z + rad * math.sin(2 * math.pi * (i + 0.5) / sides))
                for i in range(sides)]

    lo, hi = ring(r), ring(r_top or r)
    for i in range(sides):
        j = (i + 1) % sides
        w = math.hypot(lo[j][0] - lo[i][0], lo[j][1] - lo[i][1]) / T
        out = ((lo[i][0] + lo[j][0]) / 2 - x, 0, (lo[i][1] + lo[j][1]) / 2 - z)
        uvs = [(i * w, y0 / T), ((i + 1) * w, y0 / T), ((i + 1) * w, y1 / T), (i * w, y1 / T)]
        b.quad(mat, [(lo[i][0], y0, lo[i][1]), (lo[j][0], y0, lo[j][1]), (hi[j][0], y1, hi[j][1]), (hi[i][0], y1, hi[i][1])],
               uvs, out)
        if inner:
            b.quad(mat, [(hi[i][0], y1 - inner, hi[i][1]), (hi[j][0], y1 - inner, hi[j][1]), (hi[j][0], y1, hi[j][1]),
                         (hi[i][0], y1, hi[i][1])], uvs, tuple(-c for c in out))
    if top:
        y = y1 - (inner or 0.0)
        b.quad(top, [(px, y, pz) for px, pz in hi], [(px / T, pz / T) for px, pz in hi], (0, 1, 0))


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
    base = [(px, roof_y(px, pz) - 0.02, pz) for px, pz in (corner(sx, sz, 1.0) for sx, sz in signs)]
    top = [(px, roof_y(x, z) + h * rng.uniform(0.8, 1.0), pz)
           for px, pz in (corner(sx, sz, rng.uniform(0.5, 0.7), ox, oz) for sx, sz in signs)]
    for i in range(4):
        j = (i + 1) % 4
        mid = ((base[i][0] + base[j][0]) / 2 - x, 0.3, (base[i][2] + base[j][2]) / 2 - z)
        b.quad(S.STONE, [base[i], base[j], top[j], top[i]], out=mid)
    b.quad(S.STONE, top, [(p[0] / T, p[2] / T) for p in top], (0, 1, 0))


def lean_to(b, preset, wall, span, y_top, run, **over):
    """
    Telhado de uma água (não existe no kit) encostado na parede x = `wall`: ocupa `span` = (z0, z1)
    e desce `run` metros para -x a partir de `y_top`. Colisão igual à de `roof`: aba plana no beiral
    (laje com FASCIA de altura) e uma rampa daí até a parede. Entra em `b.roofs` (relatório).
    """
    o = dict(preset)
    o.update(over)
    th, tan = o['thickness'], math.tan(o['pitch'])
    z0, z1 = span
    y_low = y_top - tan * run

    def P(d, z, y):
        return (wall - d, y, z)

    arc = math.hypot(run, tan * run)
    uvs = [(z0 / T, arc / T), (z1 / T, arc / T), (z1 / T, 0), (z0 / T, 0)]
    b.quad(o['mat'], [P(0, z0, y_top), P(0, z1, y_top), P(run, z1, y_low), P(run, z0, y_low)], uvs, (0, 1, 0))
    b.quad(o['soffit_mat'], [P(0, z0, y_top - th), P(0, z1, y_top - th), P(run, z1, y_low - th), P(run, z0, y_low - th)],
           uvs, (0, -1, 0))
    b.quad(o['mat'], [P(run, z0, y_low), P(run, z1, y_low), P(run, z1, y_low - th), P(run, z0, y_low - th)],
           [(z0 / T, th / T), (z1 / T, th / T), (z1 / T, 0), (z0 / T, 0)], (-1, 0, 0))
    for z, sign in ((z0, -1), (z1, 1)):
        b.quad(o['ridge_mat'], [P(0, z, y_top), P(run, z, y_low), P(run, z, y_low - th), P(0, z, y_top - th)],
               [(0, 0), (0, arc / T), (th / T, arc / T), (th / T, 0)], (0, 0, sign))

    lip = min(o.get('lip', 0.9), run * 0.6)
    lip_y = y_low + tan * lip / 2
    b.col_box(P(run, z0, lip_y - FASCIA), P(0, z1, lip_y))
    b.col_ramp(P(0, (z0 + z1) / 2, y_top), '-x', z1 - z0, run - lip, bottom_y=lip_y)
    info = dict(eave_y=y_low, lip_y=lip_y, ridge_y=y_top, plate_y=y_top - th - tan * SHED_W, th=th, tan=tan)
    b.roofs.append(info)
    return info


def walls(b, bays):
    """Panos de parede: três moradas na frente, fundo fechado com janelinhas altas, pontas de barro."""
    def earth_bay(a, c):
        b.wall(a, c, FOOT, SKIRT, S.WOOD)
        b.wall(a, c, SKIRT, PLATE, S.EARTH)

    s = S.POST / 2
    front = bays['front']
    for i in range(3):
        # Vão da porta: shoji nas moradas das pontas, tábuas na do meio
        a, c = front[2 * i]
        b.wall(a, c, FOOT, RAIL, 'door' if i == 1 else 'shoji')
        b.wall(a, c, RAIL, PLATE, S.EARTH)
        mx = (a[0] + c[0]) / 2
        b.box(S.GRANITE, (mx - 0.55, 0, Z1 + 0.15), (mx + 0.55, 0.07, Z1 + 0.5), faces='xXZY')  # pedra de pisar
        # Vão da janela: rodapé de tábuas, barro e treliça com peitoril
        a, c = front[2 * i + 1]
        earth_bay(a, c)
        mx = (a[0] + c[0]) / 2
        b.box(S.DARK, (a[0] + s, SKIRT - 0.03, Z1), (c[0] - s, SKIRT + 0.07, Z1 + 0.05), along='x', faces='ZyY')
        b.panel((mx - 0.55, Z1), (mx + 0.55, Z1), 1.08, 1.86, 'lattice')
        b.box(S.DARK, (mx - 0.63, 1.0, Z1), (mx + 0.63, 1.08, Z1 + 0.09), along='x', faces='xXZyY')
    for i, (a, c) in enumerate(bays['back']):
        earth_bay(a, c)
        if i % 2 == 0:   # uma janelinha alta por morada
            mx = (a[0] + c[0]) / 2
            b.panel((mx + 0.3, -Z1), (mx - 0.3, -Z1), 1.42, 1.9, 'lattice')
            b.box(S.DARK, (mx - 0.36, 1.35, -Z1 - 0.07), (mx + 0.36, 1.42, -Z1), along='x', faces='xXzyY')
    for a, c in bays['right']:
        earth_bay(a, c)
    a, c = bays['left'][1]
    earth_bay(a, c)
    a, c = bays['left'][0]     # atrás do puxadinho: só o que aparece acima do telhado dele
    b.wall(a, c, SHED_TOP - 0.25, PLATE, S.EARTH)
    # Régua escura sobre o rodapé, nos fundos e nas pontas
    f = 0.05
    b.box(S.DARK, (-X1, SKIRT - 0.03, -Z1 - f), (X1, SKIRT + 0.07, -Z1), along='x', faces='zyY')
    b.box(S.DARK, (X1, SKIRT - 0.03, -Z1), (X1 + f, SKIRT + 0.07, Z1), along='z', faces='XyY')
    b.box(S.DARK, (-X1 - f, SKIRT - 0.03, SHED_Z1), (-X1, SKIRT + 0.07, Z1), along='z', faces='xyY')

    # Pilares mais grossos nas divisas das moradas, na frente e nos fundos
    for x in DIVS:
        b.box(S.DARK, (x - 0.12, 0, Z1), (x + 0.12, PLATE, Z1 + 0.13), faces='xXZ')
        b.box(S.DARK, (x - 0.12, 0, -Z1 - 0.13), (x + 0.12, PLATE, -Z1), faces='xXz')


def roof_and_porch(b):
    """Telhado de tábuas com varas de bambu e pedras; na frente, a terça do alpendre sobre mãos-francesas."""
    roof = b.roof(ROOF_RECT, PLATE, ROOF, gable_mat=S.WOOD)
    ex, ez = roof['half']
    cz = (ROOF_RECT[1] + ROOF_RECT[3]) / 2
    th, tan = ROOF['thickness'], math.tan(ROOF['pitch'])

    def roof_y(_x, z):
        return roof['eave_y'] + tan * (ez - abs(z - cz))

    # A parede da frente fica atrás da linha do telhado: fecho de tábuas até o forro e o forro do alpendre
    top = PLATE + tan * PORCH
    b.wall((-X1, Z1), (X1, Z1), PLATE, top, S.WOOD)
    b.quad(S.DARK, [(-X1, top, Z1), (X1, top, Z1), (X1, PLATE, Z1 + PORCH), (-X1, PLATE, Z1 + PORCH)], out=(0, -1, 0))
    # Terça do alpendre, apoiada em mãos-francesas que saem dos pilares das divisas
    zp = Z1 + PORCH
    b.box(S.DARK, (-ex + 0.05, PLATE - 0.13, zp - 0.07), (ex - 0.05, PLATE, zp + 0.07), along='x', faces='xXyzZ')
    for x in DIVS:
        end = abs(x) > X1 - 0.01
        b.box(S.DARK, (x - 0.07, PLATE - (0.2 if end else 0.25), Z1 + 0.13), (x + 0.07, PLATE if end else PLATE - 0.13, zp + 0.16),
              along='z', faces='xXyZ' + ('' if end else 'Y'))
        b.beam(S.DARK, (x, PLATE - 0.75, Z1 + 0.13), (x, PLATE - 0.24, zp + 0.02), 0.08, 0.08, ends=False)
    # Pontas da terça da cumeeira e da viga dos fundos, sob o beiral das empenas
    peak = roof['ridge_y'] - ROOF['ridge'][1] - th
    for sign in (-1, 1):
        xa, xb = sorted((sign * X1, sign * (ex - 0.05)))
        face = 'X' if sign > 0 else 'x'
        b.box(S.DARK, (xa, peak - 0.2, cz - 0.07), (xb, peak - 0.04, cz + 0.07), along='x', faces=face + 'yzZ')
        b.box(S.DARK, (xa, PLATE - 0.16, -Z1 - 0.07), (xb, PLATE, -Z1 + 0.07), along='x', faces=face + 'yzZ')
        # Respiro de treliça no alto da empena
        b.panel((sign * X1, cz - 0.4), (sign * X1, cz + 0.4), PLATE + 0.2, PLATE + 0.62, 'lattice')

    # Varas de bambu ao comprido do telhado e pedras em cima (enfeite: sem colisão)
    rng = random.Random(23)
    for sign in (-1, 1):
        for row, d in enumerate((0.85, 1.95)):
            z = cz + sign * d
            y = roof_y(0, z) + 0.03
            b.beam(S.BAMBOO, (-ex + 0.1, y, z), (ex - 0.1, y, z), 0.08, 0.07, bottom=False)
            n = 5 if (row == 0 or sign < 0) else 6
            for k in range(n):
                x = ((k + 0.5) / n * 2 - 1) * (ex - 0.7) + rng.uniform(-0.4, 0.4)
                rock(b, rng, x, z + rng.uniform(-0.03, 0.03), roof_y)
    return roof


def shed(b):
    """Puxadinho de tábuas na ponta esquerda (despensa/latrina comum), com telhado de uma água."""
    xw, xo = -X1, -X1 - SHED_W
    info = lean_to(b, S.ROOF_BOARD, xw, (SHED_Z0 - SHED_SIDE, SHED_Z1 + SHED_SIDE), SHED_TOP, SHED_W + SHED_EAVE,
                   pitch=SHED_PITCH)
    y_in, y_out = SHED_TOP - info['th'], info['plate_y']
    for z, sign in ((SHED_Z0, -1), (SHED_Z1, 1)):
        b.quad(S.WOOD, [(xw, 0, z), (xo, 0, z), (xo, y_out, z), (xw, y_in, z)], out=(0, 0, sign))
        b.post(xo, z, 0, y_out, size=0.12, col=False)
    b.quad(S.WOOD, [(xo, 0, SHED_Z0), (xo, 0, SHED_Z1), (xo, y_out, SHED_Z1), (xo, y_out, SHED_Z0)], out=(-1, 0, 0))
    b.box(S.DARK, (xo - 0.04, y_out - 0.12, SHED_Z0), (xo, y_out, SHED_Z1), along='z', faces='xy')
    # Porta de tábuas virada para a frente e um respiro de treliça no lado de fora
    b.center = (xw, SHED_Z0)
    b.panel((xo + 0.35, SHED_Z1), (xo + 1.15, SHED_Z1), 0, 1.78, 'door')
    b.panel((xo, SHED_Z0 + 0.55), (xo, SHED_Z1 - 0.55), 1.3, 1.7, 'lattice')
    b.center = (0.0, 0.0)
    b.box(S.GRANITE, (xo + 0.3, 0, SHED_Z1), (xo + 1.2, 0.06, SHED_Z1 + 0.32), faces='xXZY')
    # Ripas que seguram as tábuas e duas pedras
    run = SHED_W + SHED_EAVE
    for z in (SHED_Z0 + 0.1, (SHED_Z0 + SHED_Z1) / 2, SHED_Z1 - 0.1):
        b.beam(S.DARK, (xw - 0.42, SHED_TOP - info['tan'] * 0.42 + 0.02, z), (xw - run, info['eave_y'] + 0.02, z), 0.08, 0.05,
               bottom=False)
    rng = random.Random(4)
    for x, z in ((xw - 0.85, SHED_Z0 + 0.5), (xw - 1.45, SHED_Z1 - 0.45)):
        rock(b, rng, x, z, lambda px, _pz: SHED_TOP - info['tan'] * (xw - px))
    b.col_box((xo, 0, SHED_Z0), (xw, y_out, SHED_Z1))
    return info


def props(b, bays):
    """Tralha da frente, encostada na parede sob o beiral: uma coisa diferente em cada morada."""
    z0 = Z1 + 0.2
    # Morada 1: banco com tina, e uma vassoura encostada na parede
    x0, x1 = -3.42, -2.3
    b.box(S.WOOD, (x0, 0.34, z0), (x1, 0.4, z0 + 0.38), along='x', faces='xXyzZY')
    for x in (x0 + 0.1, x1 - 0.16):
        b.box(S.DARK, (x, 0, z0 + 0.04), (x + 0.06, 0.34, z0 + 0.34), faces='xXzZ')
    drum(b, S.WOOD, x0 + 0.36, z0 + 0.19, 0.17, 0.4, 0.64, sides=6, top=S.DARK, inner=0.06, r_top=0.2)
    b.col_box((x0, 0, z0), (x1, 0.4, z0 + 0.38))
    bx = -2.02
    b.beam(S.BAMBOO, (bx, 0.22, z0 + 0.3), (bx + 0.03, 1.5, Z1 + 0.04), 0.035, 0.035, bottom=False)
    b.quad(S.THATCH, [(bx - 0.13, 0, z0 + 0.36), (bx + 0.13, 0, z0 + 0.36), (bx + 0.05, 0.34, z0 + 0.27), (bx - 0.05, 0.34, z0 + 0.27)],
           out=(0, 0.2, 1))
    b.quad(S.THATCH, [(bx - 0.13, 0, z0 + 0.36), (bx + 0.13, 0, z0 + 0.36), (bx + 0.05, 0.34, z0 + 0.27), (bx - 0.05, 0.34, z0 + 0.27)],
           out=(0, -0.2, -1))

    # Morada 2: pilha de lenha entre duas estacas
    x0, x1 = 0.3, 1.55
    b.box(S.DARK, (x0, 0, z0), (x1, 0.24, z0 + 0.38), along='x', faces='xXZY')
    b.box(S.WOOD, (x0 + 0.06, 0.24, z0 + 0.02), (x1 - 0.03, 0.47, z0 + 0.36), along='x', faces='xXZY')
    for i, (xa, xb, z) in enumerate(((x0 + 0.02, x1 - 0.12, z0 + 0.09), (x0 + 0.12, x1 - 0.04, z0 + 0.27), (x0 + 0.2, x1 - 0.2, z0 + 0.18))):
        y = 0.53 if i < 2 else 0.64
        b.beam(S.DARK if i == 1 else S.WOOD, (xa, y, z), (xb, y, z), 0.12, 0.12, bottom=False)
    for x in (x0 - 0.04, x1 + 0.04):
        b.post(x, z0 + 0.36, 0, 0.8, size=0.06, mat=S.WOOD, col=False)
    b.col_box((x0 - 0.05, 0, z0), (x1 + 0.05, 0.6, z0 + 0.38))

    # Morada 3: vasos e o barril de chuva com tampa
    for x, r, h in ((3.95, 0.15, 0.3), (4.3, 0.12, 0.22), (4.57, 0.14, 0.36)):
        drum(b, S.EARTH, x, z0 + 0.14, r * 0.7, 0, h, sides=6, top=S.DARK, inner=0.03, r_top=r)
    bx, bz, r, h = 5.02, Z1 + 0.33, 0.27, 0.86
    drum(b, S.WOOD, bx, bz, r, 0, h, sides=8)
    drum(b, S.DARK, bx, bz, r + 0.012, 0.58, 0.64, sides=8)   # aro
    drum(b, S.WOOD, bx, bz, r + 0.04, h, h + 0.04, sides=8, top=S.WOOD)
    b.box(S.DARK, (bx - 0.22, h + 0.04, bz - 0.04), (bx + 0.22, h + 0.08, bz + 0.04), along='x', faces='xXzZY')
    b.col_box((bx - r, 0, bz - r), (bx + r, h + 0.04, bz + r))


def clothesline(b):
    """Varal na ponta direita: duas varas de bambu em pé, uma atravessada e três panos (sem colisão)."""
    x = X1 + 1.25
    za, zb, y = -1.0, 1.4, 1.82
    for z in (za, zb):
        b.beam(S.BAMBOO, (x, 0, z), (x, 2.02, z), 0.06, 0.06, bottom=False)
    b.beam(S.BAMBOO, (x, y, za - 0.22), (x, y, zb + 0.22), 0.045, 0.045, bottom=False)
    for z, w, low in ((za + 0.18, 0.62, 0.78), (za + 0.98, 0.5, 1.02), (za + 1.62, 0.6, 0.66)):
        pts = [(x, low, z), (x, low, z + w), (x, y + 0.02, z + w), (x, y + 0.02, z)]
        b.quad(S.CLOTH, pts, out=(1, 0, 0))
        b.quad(S.CLOTH, [(px - 0.008, py, pz) for px, py, pz in pts], out=(-1, 0, 0))


def build():
    b = Building('row-house')
    rect = (-X1, -Z1, X1, Z1)
    b.base((-X1 - 0.15, -Z1 - 0.15, X1 + 0.15, Z1 + 0.15), h=FOOT)
    bays = b.frame(rect, FOOT, PLATE, NX, NZ, rail=RAIL - FOOT)
    walls(b, bays)
    roof = roof_and_porch(b)
    info = shed(b)
    props(b, bays)
    clothesline(b)

    # Conferência das medidas de jogo
    under = roof['lip_y'] - FASCIA
    assert 2.3 <= roof['lip_y'] <= 2.8, f'aba do beiral da frente: {roof["lip_y"]:.2f}'
    assert 1.8 <= info['lip_y'] <= 2.2, f'aba do puxadinho: {info["lip_y"]:.2f}'
    assert under >= S.OPENING_MIN[1], f'altura livre sob o beiral: {under:.2f}'
    print(f'ROW_HOUSE passagem: altura_livre_sob_beiral={under:.2f} beiral_da_frente={PORCH + ROOF["overhang"]:.2f} '
          f'tralha_ate={PROP_Z - Z1:.2f} m da parede')
    return b


finish(build(), budget=1300)
