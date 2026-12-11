"""
Fogueira de acampamento: roda de pedras, cama de cinza e toras em pé, encostadas umas nas outras,
com mais três de reserva deitadas ao lado. Uma peça só. O fogo em si (chama, brasas e luz) é do
jogo (frontend/src/title/campfire.ts): aqui fica só o que é sólido.

A chama nasce na origem, a 0,12 m do chão; as toras em pé fecham um vão no meio para ela.

Jogo: a colisão é um prisma baixo em volta das pedras. A Nagi não pisa no fogo, mas pula por cima.

Rodar:  blender -b -P tools/blender/build-campfire.py   (ou: npm run assets:build -- campfire)
Gera:   assets-src/campfire.blend, frontend/public/assets/models/campfire.glb, docs/previews/campfire.png
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

T = S.TILE_M
RING_R = 0.56             # raio do eixo da roda de pedras
STONES = 9
ASH_R = 0.47
LOGS = 5                  # toras em pé
LOG_FOOT = 0.36           # a que distância do centro cada tora apoia no chão
LOG_TOP = (0.05, 0.5)     # (distância do centro, altura) da ponta de cima
LOG_SIDE = 0.1
COL_R, COL_H = 0.7, 0.3

rng = random.Random(11)


def ring(r, y, sides, cx=0.0, cz=0.0, turn=0.0, squash=1.0):
    """Anel de `sides` lados em volta de (cx, cz); `squash` achata num dos eixos (pedra oblonga)."""
    pts = []
    for i in range(sides):
        a = 2 * math.pi * (i + 0.5) / sides
        px, pz = r * math.cos(a), r * squash * math.sin(a)
        pts.append((cx + px * math.cos(turn) - pz * math.sin(turn), y, cz + px * math.sin(turn) + pz * math.cos(turn)))
    return pts


def stone(b, cx, cz, r, h, turn, squash):
    """Pedra de rio: prisma de seis lados que afina para cima, com o topo chanfrado."""
    low, mid, top = ring(r, 0, 6, cx, cz, turn, squash), ring(r * 0.94, h * 0.6, 6, cx, cz, turn, squash), \
        ring(r * 0.55, h, 6, cx, cz, turn, squash)
    for lower, upper in ((low, mid), (mid, top)):
        for i in range(6):
            a0, a1, b1, b0 = lower[i], lower[(i + 1) % 6], upper[(i + 1) % 6], upper[i]
            out = ((a0[0] + a1[0]) / 2 - cx, 0.35, (a0[2] + a1[2]) / 2 - cz)
            u0, u1 = i * r / T, (i + 1) * r / T
            b.quad(S.GRANITE, [a0, a1, b1, b0], [(u0, a0[1] / T), (u1, a0[1] / T), (u1, b0[1] / T), (u0, b0[1] / T)],
                   out=out)
    b.quad(S.GRANITE, top, [(p[0] / T, p[2] / T) for p in top], out=(0, 1, 0))


def build():
    b = Building('campfire')

    # Cama de cinza: um disco escuro logo acima do chão (um ponto só da madeira escura, sem veio)
    ash = ring(ASH_R, 0.015, 10)
    b.quad(S.DARK, ash, [(0.31 + p[0] * 0.03, 0.47 + p[2] * 0.03) for p in ash], out=(0, 1, 0))

    for i in range(STONES):
        a = 2 * math.pi * i / STONES + rng.uniform(-0.12, 0.12)
        r = RING_R + rng.uniform(-0.03, 0.04)
        stone(b, r * math.cos(a), r * math.sin(a), rng.uniform(0.15, 0.2), rng.uniform(0.13, 0.21),
              a + math.pi / 2 + rng.uniform(-0.4, 0.4), rng.uniform(0.7, 0.9))

    # Toras em pé: cada uma sai do chão e encosta no meio, desencontrada das outras
    for i in range(LOGS):
        a = 2 * math.pi * i / LOGS + 0.3 + rng.uniform(-0.15, 0.15)
        foot = (LOG_FOOT * math.cos(a), 0.07, LOG_FOOT * math.sin(a))
        lean = a + math.pi + rng.uniform(-0.5, 0.5)
        tr, ty = LOG_TOP
        top = (tr * math.cos(lean), ty + rng.uniform(-0.06, 0.05), tr * math.sin(lean))
        b.beam(S.DARK if i % 2 else S.WOOD, foot, top, LOG_SIDE, LOG_SIDE)

    # Lenha de reserva, deitada fora da roda
    for (x, z, turn, y, length) in ((1.02, 0.2, 0.25, 0.06, 0.62), (1.14, 0.3, 0.1, 0.06, 0.56), (1.07, 0.27, 0.4, 0.17, 0.6)):
        dx, dz = math.sin(turn) * length / 2, math.cos(turn) * length / 2
        b.beam(S.WOOD, (x - dx, y, z - dz), (x + dx, y, z + dz), 0.11, 0.11)

    plan = [(p[0], p[2]) for p in ring(COL_R, 0, 8)]
    b.col_prism(plan, 0, COL_H)
    return b


finish(build(), budget=400)
