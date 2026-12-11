"""
Pardal (suzume, o pardal-montês das vilas japonesas): bolinha castanha de cauda curta, alto da cabeça
cor de chocolate, bochecha branca com uma mancha preta, babador preto e barriga bege-acinzentada.
Anda em bando no chão da vila, nos arrozais e nos beirais.

Rodar:  blender -b -P tools/blender/build-bird-sparrow.py
Gera:   assets-src/bird-sparrow.blend, assets-src/textures/bird-sparrow.png, docs/previews/bird-sparrow.png,
        frontend/public/assets/models/bird-sparrow.glb, frontend/src/data/bird-sparrow-skeleton.json

Espaço do jogo: x = direita, y = cima, z = frente. Metros. Em pé na origem, asas abertas.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from lib import bird, export  # noqa: E402
from lib.bird import RECT  # noqa: E402
from lib.textures import Canvas, fbm2, mix, smoothstep, srgb  # noqa: E402

TEX = 64

# Comprimento 0,14 m, envergadura 0,21 m, uns 0,08 m de altura; corpo rechonchudo e pernas curtas
SPEC = dict(
    body=[(-0.034, 0.05, 0.007, 0.007), (-0.022, 0.048, 0.019, 0.017), (0.003, 0.046, 0.026, 0.024), (0.026, 0.048, 0.024, 0.023), (0.04, 0.052, 0.016, 0.016)],
    neck=[(0.03, 0.053, 0.016, 0.016), (0.043, 0.06, 0.016, 0.016), (0.054, 0.064, 0.017, 0.016), (0.064, 0.063, 0.014, 0.014), (0.071, 0.061, 0.008, 0.008)],
    head=2,
    beak=dict(length=0.011, radius=0.0058, drop=0.002),
    wing=dict(shoulder=(0.02, 0.06, 0.02), wrist=0.04, tip=0.085, chord_root=0.052, chord_wrist=0.054, chord_tip=0.042, sweep=0.012),
    tail=dict(base=(0.052, -0.018), length=0.04, width_base=0.016, width_tip=0.03, lift=0.0),
    legs=dict(hip=(0.011, 0.03, 0.002), radius=0.0022, foot=0.012),
)

BROWN = srgb('#8a5f3c')      # castanho das costas e das asas
CROWN = srgb('#6b3d26')      # chocolate do alto da cabeça
STREAK = srgb('#1e1814')     # riscas pretas das costas
BELLY = srgb('#c9bfae')      # bege-acinzentado
CHEEK = srgb('#ece6d8')
BLACK = srgb('#16130f')
BAR = srgb('#e2d6bd')        # barrinhas claras da asa
QUILL = srgb('#5f4732')      # rêmiges, mais escuras
BEAK = srgb('#26211e')
LEG = srgb('#a8806a')


def paint_wing(U, V):
    # rêmiges escuras de borda clara atrás, cobertas castanhas na frente, duas barrinhas claras
    feather = np.abs(np.sin(U * np.pi * 11))
    quills = mix(QUILL, BROWN, smoothstep(0.35, 1.0, feather) * 0.85)
    coverts = BROWN * bird.feather_rows(U, V, rows=3, per_row=9, depth=0.3, seed=3)
    col = mix(quills, coverts, smoothstep(0.52, 0.6, V + U * 0.12))
    spots = (np.sin(U * np.pi * 9) > -0.2) & (U < 0.6)
    col = mix(col, STREAK, ((np.abs(V + U * 0.12 - 0.69) < 0.045) & (U < 0.62)) * 0.6)
    for at in (0.62, 0.78):
        col = mix(col, BAR, (np.abs(V + U * 0.12 - at) < 0.04) & spots)
    return col, bird.wing_alpha(U, V, taper=0.42, point=0.5, scallops=10, round_tip=0.12)


def paint_tail(U, V):
    feather = np.abs(np.sin(U * np.pi * 5))
    col = mix(QUILL, BROWN, smoothstep(0.3, 1.0, feather) * 0.7)
    return col, bird.tail_alpha(U, V, fan=0.45, feathers=5, round_tip=0.25)


def paint_body(U, V):
    side = np.abs(U - 0.5) * 2  # 0 = costas, 1 = barriga
    back = BROWN * (0.9 + 0.2 * fbm2(U * 6, V * 6, 2, seed=7)[..., None])
    # riscas pretas ao longo das costas, quebradas pelo ruído
    streak = (np.abs(np.sin(U * np.pi * 14)) > 0.72) & (fbm2(U * 5, V * 9, 2, seed=11) > -0.15) & (V > 0.2)
    back = mix(back, STREAK, streak * 0.85)
    # uropígio liso, castanho-acinzentado, perto da cauda
    back = mix(srgb('#8b735a'), back, smoothstep(0.15, 0.35, V))
    belly = BELLY * (0.94 + 0.1 * fbm2(U * 5, V * 5, 2, seed=5)[..., None])
    flank = mix(belly, srgb('#b39d84'), 1 - smoothstep(0.5, 0.8, side))
    return mix(back, flank, smoothstep(0.42, 0.56, side)), np.ones(U.shape)


def paint_head(U, V):
    side = np.abs(U - 0.5) * 2  # 0 = nuca e alto da cabeça, 1 = garganta
    col = np.ones(U.shape + (3,)) * CHEEK
    # garganta e peito claros embaixo, colar branco na nuca
    col = mix(col, BELLY, (1 - smoothstep(0.1, 0.3, V)) * smoothstep(0.5, 0.7, side))
    col = mix(col, BROWN, (1 - smoothstep(0.08, 0.2, V)) * (1 - smoothstep(0.4, 0.55, side)))
    # capuz chocolate: do alto da cabeça à nuca
    col = mix(col, CROWN, (1 - smoothstep(0.3, 0.4, side)) * smoothstep(0.24, 0.32, V))
    col = mix(col, CROWN, (1 - smoothstep(0.38, 0.5, side)) * smoothstep(0.82, 0.9, V))
    # babador preto sob o bico e freio preto até o olho
    col = mix(col, BLACK, smoothstep(0.78, 0.86, side) * smoothstep(0.45, 0.55, V))
    col = mix(col, BLACK, (np.abs(side - 0.56) < 0.14) & (V > 0.8))
    # mancha preta no meio da bochecha
    spot = np.hypot((side - 0.62) * 0.6, V - 0.5) < 0.085
    col = mix(col, BLACK, spot)
    pupil, _ = bird.eye(U, V, at=(0.26, 0.74), size=0.05)
    col = mix(col, srgb('#080706'), pupil)
    return col, np.ones(U.shape)


def paint_texture(path):
    canvas = Canvas(TEX, fill='#7d5b3d', alpha=True)
    canvas.paint(RECT['wing'], paint_wing)
    canvas.paint(RECT['tail'], paint_tail)
    canvas.paint(RECT['body'], paint_body)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['beak'], lambda U, V: (mix(BEAK * 1.5, BEAK, V)[...] * np.ones(U.shape + (1,)), np.ones(U.shape)))
    canvas.paint(RECT['leg'], lambda U, V: (LEG * (0.85 + 0.25 * (np.sin(V * 30) > 0))[..., None], np.ones(U.shape)))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('bird-sparrow', path)


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'bird-sparrow.png'))
    bird.finish('sparrow', SPEC, image, pose=bird.perched_pose(pitch=32, fold=80, droop=24, tuck=0.45))


main()
