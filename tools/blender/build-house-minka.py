"""
Casa de fazenda (minka): estrutura de madeira escura, paredes de barro com saia de tábuas, shoji na
frente com varanda (engawa), entrada de chão batido com porta de tábuas e telhado alto de palha em
irimoya, com respiro de fumaça na cumeeira.

É o exemplo do kit: toda construção segue esta ordem (base, estrutura, paredes, piso, telhado,
detalhes, finish).

Rodar:  blender -b -P tools/blender/build-house-minka.py   (ou: npm run assets:build -- house-minka)
Gera:   assets-src/house-minka.blend, frontend/public/assets/models/house-minka.glb,
        docs/previews/house-minka.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN
NX, NZ = 5, 3                      # vãos de frente e de fundo
X1, Z1 = NX * K / 2, NZ * K / 2    # meia largura e meia profundidade das paredes
FOOT = 0.2                         # altura da base de pedra
PLATE = 3.05                       # topo das paredes: alto para o beiral grosso de palha deixar passar
RAIL = 2.2                         # travessa acima das portas
SKIRT = 1.0                        # topo da saia de tábuas


def earth_bay(b, a, c, window=False):
    """Vão fechado: saia de tábuas, barro e uma faixa de reboco em cima."""
    b.wall(a, c, FOOT, SKIRT, S.WOOD)
    b.wall(a, c, SKIRT, RAIL, S.EARTH)
    b.wall(a, c, RAIL, PLATE, S.PLASTER)
    if window:
        b.panel(a, c, SKIRT + 0.15, RAIL - 0.15, 'lattice')


def open_bay(b, a, c, kind):
    """Vão com porta ou shoji até a travessa e reboco em cima."""
    b.wall(a, c, FOOT, RAIL, kind)
    b.wall(a, c, RAIL, PLATE, S.PLASTER)


def build():
    b = Building('house-minka')
    rect = (-X1, -Z1, X1, Z1)
    b.base((-X1 - 0.2, -Z1 - 0.2, X1 + 0.2, Z1 + 0.2), h=FOOT)
    bays = b.frame(rect, FOOT, PLATE, NX, NZ, rail=RAIL - FOOT)

    # Frente: entrada de chão batido à esquerda, uma janela e três vãos de shoji para a varanda
    front = bays['front']
    open_bay(b, *front[0], 'door')
    earth_bay(b, *front[1], window=True)
    for a, c in front[2:]:
        open_bay(b, a, c, 'shoji')
    for i, (a, c) in enumerate(bays['right']):
        earth_bay(b, a, c, window=(i == 1))
    for i, (a, c) in enumerate(bays['back']):
        if i == 3:
            open_bay(b, a, c, 'door')
        else:
            earth_bay(b, a, c, window=(i == 1))
    for a, c in bays['left']:
        b.wall(a, c, FOOT, RAIL, S.WOOD)
        b.wall(a, c, RAIL, PLATE, S.PLASTER)

    # Varanda na frente dos shoji, com um degrau de pedra (steps dá a rampa de colisão)
    vx0 = front[2][0][0]
    b.deck((vx0, Z1, X1 + 0.15, Z1 + 0.95), along='x')
    b.steps(((vx0 + X1) / 2, S.FLOOR_H, Z1 + 0.95), '+z', 1.3, run=0.42, mat=S.STONE)
    # Soleira de pedra na porta de entrada
    dx0, dx1 = front[0][0][0], front[0][1][0]
    b.box(S.STONE, (dx0 + 0.15, 0, Z1), (dx1 - 0.15, 0.12, Z1 + 0.5), faces='xXzZY')

    # Telhado de palha em irimoya, com empena de tábuas e respiro
    roof = b.roof(rect, PLATE, S.ROOF_THATCH, hip=0.55, gable_mat=S.WOOD)
    ridge = roof['ridge_y']
    for sign in (1, -1):  # treliça de respiro em cada empena
        gx = sign * (X1 + S.ROOF_THATCH['overhang'] - (Z1 + S.ROOF_THATCH['overhang']) * 0.55 - 0.4)
        b.center = (0.0, 0.0)
        b.panel((gx, -0.55), (gx, 0.55), ridge - 1.75, ridge - 0.85, 'lattice')
    # Travessas que seguram a capa da cumeeira
    half = roof['half'][0] - (Z1 + S.ROOF_THATCH['overhang']) * 0.55
    for i in range(5):
        x = -half + 0.5 + (2 * half - 1.0) * i / 4
        b.box(S.DARK, (x - 0.09, ridge - 0.42, -0.62), (x + 0.09, ridge + 0.1, 0.62), along='z', faces='xXzZY')
    return b


finish(build(), budget=1500)
