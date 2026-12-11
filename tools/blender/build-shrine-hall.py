"""
Salão de santuário: corpo de reboco branco com estrutura de laca vermelha, portas de treliça na
frente, varanda em volta com guarda-corpo, escadaria de pedra e um telhado de telha em irimoya,
curvo e de beiral largo. Na frente, a corda de palha (shimenawa) e a caixa de oferendas.

A Nagi não entra: sobe a escadaria, dá a volta pela varanda (debaixo do beiral) e, do chão, pula
para se pendurar na aba do beiral e subir no telhado.

Rodar:  blender -b -P tools/blender/build-shrine-hall.py   (ou: npm run assets:build -- shrine-hall)
Gera:   assets-src/shrine-hall.blend, frontend/public/assets/models/shrine-hall.glb,
        docs/previews/shrine-hall.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN
NX, NZ = 5, 3                      # vãos de frente e de fundo
X1, Z1 = NX * K / 2, NZ * K / 2    # meia largura e meia profundidade das paredes
FLOOR = 0.6                        # piso e varanda: três degraus acima do chão
PLATE = 3.2                        # topo das paredes (a aba do beiral fica a ~2,95 m do chão)
RAIL = 2.62                        # travessa acima das portas
DADO = 1.35                        # topo do lambri de tábuas
VER = 1.25                         # largura da varanda (fica inteira debaixo do beiral)
OVER = 1.4                         # beiral além da parede
HIP = 0.5                          # irimoya: quatro águas até a metade da subida
STAIR = 2.7                        # largura da escadaria


def closed_bay(b, a, c, window=False):
    """Vão fechado: lambri de tábuas escuras, reboco branco e, se pedido, janela de treliça."""
    b.wall(a, c, FLOOR, DADO, S.DARK)
    b.wall(a, c, DADO, PLATE, S.PLASTER)
    if window:
        b.panel(a, c, DADO + 0.1, RAIL - 0.15, 'lattice')


def door_bay(b, a, c):
    """Vão com porta de santuário (duas folhas) até a travessa e reboco em cima."""
    b.wall(a, c, FLOOR, RAIL, 'shrine-door', panels=2)
    b.wall(a, c, RAIL, PLATE, S.PLASTER)


def build():
    b = Building('shrine-hall')
    rect = (-X1, -Z1, X1, Z1)
    dx, dz = X1 + VER, Z1 + VER     # meia largura e meia profundidade da varanda

    # Soco de pedra sob a varanda (a colisão é o bloco do piso, mais abaixo)
    b.box(S.STONE, (-dx + 0.12, 0, -dz + 0.12), (dx - 0.12, FLOOR - 0.1, dz - 0.12), faces='xXzZ')

    # Corpo: estrutura de laca vermelha
    bays = b.frame(rect, FLOOR, PLATE, NX, NZ, mat=S.LACQUER, post=0.2, rail=RAIL - FLOOR)
    front = bays['front']
    closed_bay(b, *front[0], window=True)
    for a, c in front[1:4]:
        door_bay(b, a, c)
    closed_bay(b, *front[4], window=True)
    for side in ('left', 'right'):
        for i, (a, c) in enumerate(bays[side]):
            closed_bay(b, a, c, window=(i == 1))
    for i, (a, c) in enumerate(bays['back']):
        closed_bay(b, a, c, window=(i in (1, 3)))

    # Varanda em volta, de tábuas, com a borda de laca
    b.deck((-dx, -dz, dx, dz), y=FLOOR, thickness=0.1, along='x', supports=False)
    e = 0.07
    for x0, z0, x1, z1, along, faces in (
        (-dx - e, dz - e, dx + e, dz + e, 'x', 'ZyYxX'), (-dx - e, -dz - e, dx + e, -dz + e, 'x', 'zyYxX'),
        (dx - e, -dz, dx + e, dz, 'z', 'XyY'), (-dx - e, -dz, -dx + e, dz, 'z', 'xyY'),
    ):
        b.box(S.LACQUER, (x0, FLOOR - 0.16, z0), (x1, FLOOR + 0.02, z1), along=along, faces=faces)

    # Escadaria de pedra na frente e guarda-corpo no resto da volta
    b.steps((0, FLOOR, dz), '+z', STAIR, rise=0.2, run=0.36, mat=S.STONE)
    s = STAIR / 2 + 0.12
    for a, c in (((-dx, dz), (-s, dz)), ((s, dz), (dx, dz)), ((dx, dz), (dx, -dz)),
                 ((dx, -dz), (-dx, -dz)), ((-dx, -dz), (-dx, dz))):
        b.railing(a, c, FLOOR, height=0.78, mat=S.LACQUER)

    # Anel de vigas sob o beiral, apoiado em braços que saem de cada pilar
    arm, ry = 0.5, PLATE - 0.27
    ax, az = X1 + arm, Z1 + arm
    for x0, z0, x1, z1, along, faces in (
        (-ax, az - 0.07, ax, az + 0.07, 'x', 'zZyxX'), (-ax, -az - 0.07, ax, -az + 0.07, 'x', 'zZyxX'),
        (ax - 0.07, -az, ax + 0.07, az, 'z', 'xXy'), (-ax - 0.07, -az, -ax + 0.07, az, 'z', 'xXy'),
    ):
        b.box(S.LACQUER, (x0, ry - 0.16, z0), (x1, ry, z1), along=along, faces=faces)
    posts = {a for side in bays.values() for a, _ in side}
    for px, pz in sorted(posts):
        if abs(abs(px) - X1) < 0.01:      # pilar das laterais: braço para fora em x
            qx = math.copysign(ax, px)
            b.box(S.LACQUER, (min(px, qx), ry - 0.34, pz - 0.06), (max(px, qx), ry - 0.16, pz + 0.06), along='x', faces='xXzZy')
        if abs(abs(pz) - Z1) < 0.01:      # pilar da frente ou dos fundos: braço para fora em z
            qz = math.copysign(az, pz)
            b.box(S.LACQUER, (px - 0.06, ry - 0.34, min(pz, qz)), (px + 0.06, ry - 0.16, max(pz, qz)), along='z', faces='xXzZy')

    # Telhado de telha em irimoya, curvo, com empena de reboco e treliça
    roof = b.roof(rect, PLATE, S.ROOF_TILED, hip=HIP, gable_mat=S.PLASTER, overhang=OVER,
                  pitch=math.radians(31), lift=0.5, sag=0.42, corner_span=2.2, ridge=(0.38, 0.3))
    ridge = roof['ridge_y']
    half = roof['half'][0] - (Z1 + OVER) * HIP      # meia cumeeira
    for sign in (1, -1):
        gx = sign * (half - 0.45)
        b.panel((gx, -0.6), (gx, 0.6), ridge - 1.55, ridge - 0.7, 'lattice')
        # tábua vermelha pendurada na ponta da empena
        b.box(S.LACQUER, (sign * half - 0.05, ridge - 0.95, -0.16), (sign * half + 0.05, ridge - 0.3, 0.16), faces='xXzZy')

    # Corda de palha entre os pilares do meio, com três borlas, e a caixa de oferendas
    rx0, rx1 = front[1][0][0], front[3][1][0]
    ry2 = RAIL + 0.02
    b.beam(S.THATCH, (rx0, ry2, Z1 + 0.16), (rx1, ry2, Z1 + 0.16), 0.2, 0.2, ends=True)
    for i in range(3):
        x = rx0 + (rx1 - rx0) * (i + 1) / 4
        b.box(S.THATCH, (x - 0.09, ry2 - 0.55, Z1 + 0.1), (x + 0.09, ry2 - 0.08, Z1 + 0.22), faces='xXzZy')
        b.box(S.PLASTER, (x + 0.35, ry2 - 0.5, Z1 + 0.15), (x + 0.55, ry2 - 0.1, Z1 + 0.17), faces='zZ')
    # (encostada na porta: sobram 0,77 m de varanda na frente dela para a Nagi passar)
    b.box(S.WOOD, (-0.55, FLOOR, Z1 + 0.08), (0.55, FLOOR + 0.5, Z1 + 0.48), along='x', faces='xXzZY', col=True)
    b.box(S.DARK, (-0.6, FLOOR + 0.46, Z1 + 0.05), (0.6, FLOOR + 0.55, Z1 + 0.48), along='x', faces='xXZYy')
    return b


finish(build(), budget=2000)
