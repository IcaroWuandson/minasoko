"""
Armazém (kura): bloco alto de reboco branco sobre base de pedra, com saia de tábuas, porta pesada
de tábuas entre folhas grossas de reboco abertas, alpendre de telha na entrada, janelinhas de
treliça no alto e telhado de telha de duas águas com a empena para a frente. Um telheiro de tábuas
encostado na lateral direita é o caminho da Nagi para o telhado principal.

Planta: 2 vãos de frente por 3 de fundo (a cumeeira corre para o fundo), para o beiral do telhado
principal ficar sobre a lateral onde o telheiro encosta.

Rodar:  blender -b -P tools/blender/build-storehouse-kura.py
Gera:   assets-src/storehouse-kura.blend, frontend/public/assets/models/storehouse-kura.glb,
        docs/previews/storehouse-kura.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import FASCIA, Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M
HX, HZ = K, 1.5 * K                # meia largura (2 vãos) e meia profundidade (3 vãos) das paredes
FOOT = 0.5                         # altura da base de pedra
PLATE = 4.9                        # topo das paredes (dois andares)
BAND = FOOT + 1.2                  # topo da saia de tábuas
DOOR_W, DOOR_H = 1.3, 2.0          # porta de tábuas
PORCH_TOP, PORCH_RUN = 3.25, 1.35  # alpendre: topo na parede e quanto avança (aba a ~2,9 m do chão)
# Telheiro lateral (direita): corpo de x = HX até HX + SHED_W, de SHED_Z0 a SHED_Z1
SHED_W, SHED_Z0, SHED_Z1 = 2.3, -2.2, 0.4
# Topo do telhado do telheiro na parede e caimento (raso): a aba dele fica a ~2,35 m do chão e a aba
# do telhado principal de 2,4 a 2,65 m acima das tábuas, as duas na faixa em que a Nagi se pendura
SHED_TOP = 2.77
SHED_PITCH = math.radians(10)


def side_box(b, mat, side, u0, u1, y0, y1, depth, along='y'):
    """Caixa encostada numa parede do corpo principal, saindo `depth` para fora (sem a face de trás)."""
    lo, hi, hidden = {
        'front': ((u0, y0, HZ), (u1, y1, HZ + depth), 'z'),
        'back': ((u0, y0, -HZ - depth), (u1, y1, -HZ), 'Z'),
        'right': ((HX, y0, u0), (HX + depth, y1, u1), 'x'),
        'left': ((-HX - depth, y0, u0), (-HX, y1, u1), 'X'),
    }[side]
    b.box(mat, lo, hi, along=along, faces='xXyYzZ'.replace(hidden, ''))


def side_span(side, u0, u1):
    """Dois pontos de planta sobre uma parede do corpo principal."""
    return {
        'front': ((u0, HZ), (u1, HZ)), 'back': ((u0, -HZ), (u1, -HZ)),
        'right': ((HX, u0), (HX, u1)), 'left': ((-HX, u0), (-HX, u1)),
    }[side]


def window(b, side, u, y0, w=0.66, h=0.66, shutters=True):
    """Janelinha de kura: treliça numa moldura escura, com as duas folhas grossas de reboco abertas."""
    u0, u1, y1 = u - w / 2, u + w / 2, y0 + h
    side_box(b, S.DARK, side, u0 - 0.09, u1 + 0.09, y0 - 0.09, y1 + 0.09, 0.1)
    b.panel(*side_span(side, u0, u1), y0, y1, 'lattice', offset=0.115)
    if not shutters:
        return
    for a in (u0 - 0.11 - w / 2 - 0.06, u1 + 0.11):
        side_box(b, S.PLASTER, side, a, a + w / 2 + 0.06, y0 - 0.07, y1 + 0.07, 0.13)


def shed_roof(b, preset, wall, span, y_top, run, direction, plate_y, **over):
    """
    Telhado de uma água (não existe no kit): encosta numa parede na coordenada `wall`, ocupa `span`
    = (s0, s1) ao longo dela e desce `run` metros na direção '+x' ou '+z' a partir de `y_top`.
    Colisão igual à de `roof`: aba plana no beiral (laje com FASCIA de altura) e uma rampa daí até
    a parede. Entra em `b.roofs` para sair no relatório.
    """
    o = dict(preset)
    o.update(over)
    th, tan = o['thickness'], math.tan(o['pitch'])
    s0, s1 = span
    y_low = y_top - tan * run

    def P(d, s, y):
        return (wall + d, y, s) if direction == '+x' else (s, y, wall + d)

    out = (1, 0, 0) if direction == '+x' else (0, 0, 1)
    side = (0, 0, 1) if direction == '+x' else (1, 0, 0)
    arc = math.hypot(run, tan * run)
    uvs = [(s0 / T, arc / T), (s1 / T, arc / T), (s1 / T, 0), (s0 / T, 0)]
    b.quad(o['mat'], [P(0, s0, y_top), P(0, s1, y_top), P(run, s1, y_low), P(run, s0, y_low)], uvs, (0, 1, 0))
    b.quad(o['soffit_mat'], [P(0, s0, y_top - th), P(0, s1, y_top - th), P(run, s1, y_low - th), P(run, s0, y_low - th)],
           uvs, (0, -1, 0))
    b.quad(o.get('edge_mat', o['mat']), [P(run, s0, y_low), P(run, s1, y_low), P(run, s1, y_low - th), P(run, s0, y_low - th)],
           [(s0 / T, th / T), (s1 / T, th / T), (s1 / T, 0), (s0 / T, 0)], out)
    for s, sign in ((s0, -1), (s1, 1)):
        b.quad(o['ridge_mat'], [P(0, s, y_top), P(run, s, y_low), P(run, s, y_low - th), P(0, s, y_top - th)],
               [(0, 0), (0, arc / T), (th / T, arc / T), (th / T, 0)], tuple(c * sign for c in side))

    lip = min(o.get('lip', 0.9), run * 0.6)
    lip_y = y_low + tan * lip / 2
    b.col_box(P(0, s0, lip_y - FASCIA), P(run, s1, lip_y))
    b.col_ramp(P(0, (s0 + s1) / 2, y_top), direction, s1 - s0, run - lip, bottom_y=lip_y)
    info = dict(eave_y=y_low, lip_y=lip_y, ridge_y=y_top, plate_y=plate_y, th=th, tan=tan)
    b.roofs.append(info)
    return info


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


def build():
    b = Building('storehouse-kura')
    rect = (-HX, -HZ, HX, HZ)
    b.base((-HX - 0.25, -HZ - 0.25, HX + 0.25, HZ + 0.25), h=FOOT)
    # Só os cantos e a viga do topo: o kura é um bloco de reboco
    bays = b.frame(rect, FOOT, PLATE, 1, 1, sill=False)
    for side in ('front', 'right', 'back', 'left'):
        a, c = bays[side][0]
        b.wall(a, c, FOOT, BAND, S.WOOD)
        b.wall(a, c, BAND, PLATE - S.BEAM * 1.3, S.PLASTER)
    # Régua escura sobre a saia (na frente, interrompida pela porta)
    half_door = DOOR_W / 2 + 0.14
    for side, u0, u1 in (('front', -HX, -half_door), ('front', half_door, HX), ('back', -HX, HX),
                         ('left', -HZ, HZ), ('right', -HZ, HZ)):
        side_box(b, S.DARK, side, u0, u1, BAND - 0.02, BAND + 0.1, 0.05, along='x' if side in ('front', 'back') else 'z')

    # Porta: tábuas com tranca, batente escuro e as folhas grossas de reboco abertas dos lados
    top = FOOT + DOOR_H
    b.panel((-DOOR_W / 2, HZ), (DOOR_W / 2, HZ), FOOT, top, 'door')
    for sign in (-1, 1):
        x0, x1 = sorted((sign * DOOR_W / 2, sign * half_door))
        b.box(S.DARK, (x0, FOOT, HZ), (x1, top, HZ + 0.12), faces='xXZ')
        x0, x1 = sorted((sign * (half_door + 0.03), sign * (half_door + 0.6)))
        b.box(S.PLASTER, (x0, FOOT + 0.04, HZ), (x1, top, HZ + 0.17), faces='xXYZ')
    b.box(S.DARK, (-half_door, top, HZ), (half_door, top + 0.16, HZ + 0.14), along='x', faces='xXyZ')
    b.box(S.DARK, (-DOOR_W / 2 + 0.04, FOOT + 0.95, HZ + 0.03), (DOOR_W / 2 - 0.04, FOOT + 1.07, HZ + 0.1),
          along='x', faces='xXyYZ')
    b.steps((0, FOOT, HZ + 0.25), '+z', 1.6, mat=S.STONE)

    # Alpendre de telha sobre a porta, em dois pilares com caibros até a parede
    porch = shed_roof(b, S.ROOF_TILED, HZ, (-1.3, 1.3), PORCH_TOP, PORCH_RUN, '+z', top + 0.16,
                      pitch=math.radians(22), thickness=0.14)
    pz = HZ + PORCH_RUN - 0.25                                   # linha dos pilares
    under = PORCH_TOP - porch['th'] - porch['tan'] * (pz - HZ)   # forro do alpendre sobre os pilares
    for x in (-1.15, 1.15):
        b.post(x, pz, 0, under - 0.12)
        b.beam(S.DARK, (x, PORCH_TOP - porch['th'] - 0.06, HZ), (x, under - 0.06, pz), 0.1, 0.12, ends=False)
    b.box(S.DARK, (-1.27, under - 0.14, pz - 0.07), (1.27, under, pz + 0.07), along='x', faces='xXyzZ')

    # Janelinhas no alto
    window(b, 'front', 0.0, 3.8)
    window(b, 'front', 0.0, 5.1, w=0.4, h=0.4, shutters=False)  # respiro da empena
    window(b, 'back', 0.0, 3.65)
    for z in (-1.37, 1.37):
        window(b, 'left', z, 3.65)
        window(b, 'right', z, 3.65)

    # Telhado principal: duas águas, beiral curto, empena de reboco para a frente
    roof = b.roof(rect, PLATE, S.ROOF_TILED, hip=0.0, overhang=0.6, lift=0.06, sag=0.15)
    for sign in (-1, 1):  # telhão de ponta (onigawara) em cada ponta da cumeeira
        z = sign * roof['half'][1]
        b.box(S.KAWARA, (-0.22, roof['ridge_y'] - 0.52, z - 0.02), (0.22, roof['ridge_y'] + 0.03, z + 0.07),
              faces='xXyYzZ')

    # Telheiro de tábuas encostado na lateral direita
    x1, run = HX + SHED_W, SHED_W + 0.45
    shed = shed_roof(b, S.ROOF_BOARD, HX, (SHED_Z0 - 0.3, SHED_Z1 + 0.3), SHED_TOP, run, '+x', 0.0, pitch=SHED_PITCH)
    y_in = SHED_TOP - shed['th']
    y_out = y_in - shed['tan'] * SHED_W
    shed['plate_y'] = y_out  # só para o relatório: topo da parede de fora
    for z, sign in ((SHED_Z0, -1), (SHED_Z1, 1)):
        b.quad(S.WOOD, [(HX, 0, z), (x1, 0, z), (x1, y_out, z), (HX, y_in, z)], out=(0, 0, sign))
        b.post(x1, z, 0, y_out, col=False)
    b.center = (HX, (SHED_Z0 + SHED_Z1) / 2)
    b.wall((x1, SHED_Z0), (x1, SHED_Z1), 0, y_out, S.WOOD)
    b.panel((x1, -1.35), (x1, -0.45), 1.05, 1.85, 'lattice')
    b.panel((HX + 0.85, SHED_Z1), (HX + 1.75, SHED_Z1), 0, 1.8, 'door')
    b.center = (0.0, 0.0)
    b.col_box((HX, 0, SHED_Z0), (x1, y_out, SHED_Z1))
    b.box(S.STONE, (HX + 0.25, 0, SHED_Z0 - 0.08), (x1 + 0.08, 0.16, SHED_Z1 + 0.08), faces='XzZY')
    # Ripas que seguram as tábuas do telhado
    for i in range(4):
        z = SHED_Z0 - 0.1 + (SHED_Z1 - SHED_Z0 + 0.2) * i / 3
        b.beam(S.DARK, (HX, SHED_TOP + 0.02, z), (HX + run, shed['eave_y'] + 0.02, z), 0.09, 0.06, bottom=False)

    # Barris e um caixote encostados na lateral esquerda (longe do telheiro e do alpendre)
    barrel(b, -2.43, 1.0, 0.33, 0.86)
    barrel(b, -2.4, 1.68, 0.3, 0.8)
    b.box(S.WOOD, (-2.74, 0, 2.08), (-2.12, 0.62, 2.7), along='x', faces='xXzZY')
    b.col_box((-2.76, 0, 0.67), (-2.07, 0.8, 2.7))
    return b


finish(build(), budget=1000)
