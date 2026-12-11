"""
Pagode de três andares (sanju-no-to): pódio de pedra com escada na frente, três corpos quadrados de
laca vermelha e reboco que encolhem para cima, um telhado de telha curvo por andar (os dois de baixo
em saia, o de cima em pirâmide), balcões com guarda-corpo nos andares de cima e o pináculo (sorin).

Os beirais formam uma escada para a Nagi: a primeira aba de colisão fica a ~2,95 m do chão e cada
uma das outras ~2,45 m acima da anterior e 0,9 m para dentro. De pé numa aba, do lado de fora do
beiral de cima, ela pula, agarra e sobe, como faz do chão. (Abas mais juntas, de 1,3 a 2,0 m, não
servem: encostada na borda de cima, a cápsula fica presa no meio do pulo.)

Rodar:  blender -b -P tools/blender/build-pagoda.py   (ou: npm run assets:build -- pagoda)
Gera:   assets-src/pagoda.blend, frontend/public/assets/models/pagoda.glb,
        docs/previews/pagoda.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN
POD_H = 0.6      # altura do pódio de pedra
POD_OUT = 0.9    # quanto o pódio passa das paredes (fica debaixo do beiral)
BRACKET = 0.3    # faixa de mísulas entre o topo da parede e o telhado
DOOR_H = 1.95    # travessa acima das portas do 1º andar
SILL_H = 0.7     # travessa sob as janelas dos andares de cima (aparece logo acima do guarda-corpo)
SAG = 0.45       # curva dos telhados
# Inclinação média dos três telhados. Com mais que ~29 graus a colisão do telhado de cima passa
# dos 40 graus logo depois da aba e a Nagi não chega à ponta.
PITCH = math.radians(28)

# Um andar por linha. half: meia largura das paredes · wall: altura da parede · overhang: beiral ·
# lift: quanto os cantos levantam.
# half + overhang diminui 0,9 m por andar: de pé na aba de baixo, a Nagi precisa ficar do lado de
# fora do beiral de cima para pular e agarrar (com 0,7 m já não dá). As alturas das paredes saem
# da distância entre as abas (~2,45 m; o pulo alcança de 2,2 a 3,0 m).
TIERS = [
    dict(half=1.5 * K, wall=2.25, overhang=1.45, lift=0.45),
    dict(half=2.10, wall=1.55, overhang=1.18, lift=0.42),
    dict(half=1.45, wall=1.55, overhang=0.93, lift=0.38),
]


def ring(b, mat, half, y0, y1, faces='xXzZy'):
    """Caixa quadrada centrada na origem (faixas de mísulas, laje do balcão)."""
    b.box(mat, (-half, y0, -half), (half, y1, half), along='x', faces=faces)


def brackets(b, half, y):
    """Mísulas simplificadas: duas faixas de laca em degrau, saindo da parede até o forro do beiral."""
    ring(b, S.LACQUER, half + 0.13, y, y + BRACKET * 0.5)
    ring(b, S.LACQUER, half + 0.30, y + BRACKET * 0.5, y + BRACKET)


def balcony(b, half, y):
    """Balcão dos andares de cima: laje fina e guarda-corpo de laca, sem colisão (é enfeite)."""
    ring(b, S.LACQUER, half + 0.5, y - 0.08, y + 0.12, faces='xXzZyY')  # cobre o fim dos espigões de baixo
    r, top, s = half + 0.43, y + 0.12, 0.03
    for sign in (-1, 1):
        for sz in (-1, 1):   # cantos
            b.post(sign * r, sz * r, top, top + 0.6, size=0.09, mat=S.LACQUER, col=False)
        for t in (-half / 3, half / 3):   # balaústres na linha dos pilares
            b.post(t, sign * r, top, top + 0.5, size=0.07, mat=S.LACQUER, col=False)
            b.post(sign * r, t, top, top + 0.5, size=0.07, mat=S.LACQUER, col=False)
    for h in (0.24, 0.5):  # travessa do meio e corrimão, que passam um pouco dos cantos
        ya, yb, e = top + h - s, top + h + s, r + 0.14
        for sign in (-1, 1):
            b.box(S.LACQUER, (-e, ya, sign * r - s), (e, yb, sign * r + s), along='x')
            b.box(S.LACQUER, (sign * r - s, ya, -e), (sign * r + s, yb, e), along='z')


def spire(b, y):
    """Pináculo (sorin): base, mastro, nove anéis, a 'chama' recortada e a joia. `y` = ponta do telhado."""
    def block(half, y0, y1, faces='xXzZyY'):
        b.box(S.DARK, (-half, y0, -half), (half, y1, half), faces=faces)

    block(0.34, y - 0.3, y + 0.2, 'xXzZY')        # base quadrada, encaixada na ponta do telhado
    block(0.2, y + 0.2, y + 0.4, 'xXzZY')         # tigela emborcada
    rings_y, gap, n = y + 0.7, 0.26, 9
    top = rings_y + n * gap + 0.75
    block(0.05, y + 0.4, top, 'xXzZ')             # mastro
    for i in range(n):
        ya = rings_y + i * gap
        block(0.38 - 0.02 * i, ya, ya + 0.1)
    # chama: dois losangos cruzados, vistos dos dois lados
    f0 = rings_y + n * gap + 0.02
    for dx, dz in ((1, 0), (0, 1)):
        pts = [(0, f0, 0), (dx * 0.26, f0 + 0.26, dz * 0.26), (0, f0 + 0.68, 0), (-dx * 0.26, f0 + 0.26, -dz * 0.26)]
        for sign in (1, -1):
            b.quad(S.DARK, pts, out=(dz * sign, 0, dx * sign))
    block(0.09, top, top + 0.18)                   # joia
    b.col_prism([(-0.14, -0.1), (0.14, -0.1), (0.0, 0.16)], y, top)  # bloco fino, de três lados
    return top + 0.18


def build():
    b = Building('pagoda')
    pod = TIERS[0]['half'] + POD_OUT
    b.base((-pod, -pod, pod, pod), h=POD_H)
    b.steps((0, POD_H, pod), '+z', 2.0, rise=0.15, run=0.32, mat=S.STONE)

    y = POD_H
    for i, tier in enumerate(TIERS):
        half, first, last = tier['half'], i == 0, i == len(TIERS) - 1
        rect = (-half, -half, half, half)
        y1 = y + tier['wall']
        plate = y1 + BRACKET
        bays = b.frame(rect, y, y1, 3, 3, mat=S.LACQUER, sill=first, rail=DOOR_H if first else SILL_H, col=False)
        b.col_box((-half, y, -half), (half, plate, half))

        for side in bays.values():
            for j, (a, c) in enumerate(side):
                middle = j == 1
                if first and middle:    # porta de santuário, com reboco por cima da travessa
                    b.wall(a, c, y + S.BEAM, y + DOOR_H, 'shrine-door')
                    b.wall(a, c, y + DOOR_H, y1, S.PLASTER)
                elif first:             # reboco com janela de treliça
                    b.wall(a, c, y, y1, S.PLASTER)
                    inset = (c[0] - a[0]) * 0.2, (c[1] - a[1]) * 0.2
                    b.panel((a[0] + inset[0], a[1] + inset[1]), (c[0] - inset[0], c[1] - inset[1]),
                            y + 0.75, y + DOOR_H - 0.2, 'lattice')
                else:                   # andares de cima: reboco, com treliça no vão do meio
                    b.wall(a, c, y, y1, S.PLASTER)
                    if middle:
                        b.panel(a, c, y + SILL_H + S.BEAM / 2, y1 - S.BEAM * 1.3, 'lattice')

        brackets(b, half, y1)
        if not first:
            balcony(b, half, y)

        # Saia cortada onde nasce o andar de cima; o último telhado fecha em ponta
        eave = half + tier['overhang']
        cut = None if last else 1 - TIERS[i + 1]['half'] / eave
        roof = b.roof(rect, plate, S.ROOF_TILED, hip=1.0, cut=cut, overhang=tier['overhang'],
                      pitch=PITCH, sag=SAG, lift=tier['lift'], corner_span=eave * 0.42)
        y = roof['ridge_y']

    spire(b, y)
    return b


finish(build(), budget=2000)
