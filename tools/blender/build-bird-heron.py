"""
Garça (daisagi, a garça-branca-grande dos lagos e arrozais do Japão): toda branca, pescoço muito
comprido e fino em curva, bico longo e reto amarelo, pernas longas e pretas, asas largas e
arredondadas. Fica parada na água rasa das terras baixas e levanta voo devagar.

Rodar:  blender -b -P tools/blender/build-bird-heron.py
Gera:   assets-src/bird-heron.blend, assets-src/textures/bird-heron.png, docs/previews/bird-heron.png,
        frontend/public/assets/models/bird-heron.glb, frontend/src/data/bird-heron-skeleton.json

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

TEX = 128

# Em pé chega a 0,9 m; envergadura 1,45 m; quadril a 0,45 m do chão.
# O pescoço sobe do peito em S: para a frente, recua um pouco e sobe até a cabeça.
SPEC = dict(
    body=[(-0.2, 0.5, 0.02, 0.02), (-0.13, 0.5, 0.055, 0.055), (0.0, 0.495, 0.075, 0.075), (0.1, 0.505, 0.065, 0.065), (0.16, 0.52, 0.04, 0.045)],
    neck=[
        (0.13, 0.525, 0.04, 0.042), (0.195, 0.595, 0.027, 0.03), (0.215, 0.675, 0.02, 0.022), (0.195, 0.755, 0.017, 0.019),
        (0.185, 0.825, 0.016, 0.018), (0.2, 0.872, 0.019, 0.021), (0.24, 0.888, 0.021, 0.023), (0.285, 0.882, 0.012, 0.013),
    ],
    head=5,
    beak=dict(length=0.12, radius=0.011, drop=0.012),
    wing=dict(shoulder=(0.06, 0.545, 0.06), wrist=0.3, tip=0.665, chord_root=0.22, chord_wrist=0.25, chord_tip=0.2, sweep=0.03),
    tail=dict(base=(0.5, -0.17), length=0.11, width_base=0.06, width_tip=0.11, lift=0.0),
    legs=dict(hip=(0.035, 0.45, -0.01), radius=0.008, foot=0.05),
)

WHITE = srgb('#f0ede4')   # branco levemente quente
SHADE = srgb('#aab3c2')   # sombra azul-acinzentada das penas
BEAK = srgb('#d2a83a')
BEAK_TIP = srgb('#8a6a2a')
LORE = srgb('#b9b45a')    # pele amarelo-esverdeada entre o olho e o bico
LEG = srgb('#19191b')


def plumage(U, V, seed, rows=5, per_row=9, depth=0.5):
    """Branco quente; a sombra das penas e as manchas suaves puxam para o azul-acinzentado."""
    rows_shade = 1 - bird.feather_rows(U, V, rows=rows, per_row=per_row, depth=depth, seed=seed)[..., 0]
    cloud = smoothstep(-0.1, 0.6, fbm2(U * 4, V * 4, 3, seed=seed)) * 0.18
    return mix(WHITE, SHADE, np.clip(rows_shade * 1.1 + cloud, 0, 1))


def paint_wing(U, V):
    # rêmiges compridas atrás, cobertas curtas na frente; ponta larga e arredondada, sem dedos
    col = plumage(U, V, 3, rows=3, per_row=13)
    quill = (np.abs(np.sin(U * np.pi * 13)) < 0.12) & (V < 0.6)
    col = mix(col, SHADE * 0.9, quill * 0.6)
    return col, bird.wing_alpha(U, V, taper=0.3, point=0.5, scallops=13, fingers=0, round_tip=0.22)


def paint_tail(U, V):
    col = plumage(U, V, 5, rows=2, per_row=6)
    return col, bird.tail_alpha(U, V, fan=0.4, feathers=6, round_tip=0.7)


def paint_body(U, V):
    col = plumage(U, V, 7, rows=5, per_row=8, depth=0.4)
    # barriga um pouco mais sombreada que as costas
    belly = smoothstep(0.25, 0.5, np.abs(U - 0.5))
    return mix(col, SHADE, belly * 0.3), np.ones(U.shape)


def paint_head(U, V):
    # a faixa cobre o pescoço inteiro (v de 0 a ~0,82) e a cabeça (acima disso)
    col = plumage(U, V, 9, rows=9, per_row=6, depth=0.28)
    side = np.abs(U - 0.5)
    col = mix(col, SHADE, smoothstep(0.3, 0.5, side) * 0.3)  # garganta em sombra
    # pele nua entre o olho e o bico
    lore = smoothstep(0.925, 0.96, V) * smoothstep(0.1, 0.16, side) * (1 - smoothstep(0.36, 0.42, side))
    col = mix(col, LORE, lore * 0.9)
    # a faixa é ~3x mais comprida que larga: aperta u para o olho sair redondo
    k = 0.32
    pupil, around = bird.eye(0.5 + (U - 0.5) * k, V, at=(0.5 - 0.23 * k, 0.905), size=0.02)
    col = mix(col, srgb('#c9b24a'), around * 0.9)
    col = mix(col, srgb('#0c0c0c'), pupil)
    return col, np.ones(U.shape)


def paint_beak(U, V):
    col = mix(BEAK, BEAK_TIP, smoothstep(0.7, 1.0, V))
    return col * np.ones(U.shape + (1,)), np.ones(U.shape)


def paint_leg(U, V):
    # pretas, com as juntas e as escamas um pouco mais claras
    scales = 0.85 + 0.3 * (np.sin(V * 50) > 0)
    return (LEG * scales[..., None]), np.ones(U.shape)


def paint_texture(path):
    canvas = Canvas(TEX, fill='#dcdcda', alpha=True)
    canvas.paint(RECT['wing'], paint_wing)
    canvas.paint(RECT['tail'], paint_tail)
    canvas.paint(RECT['body'], paint_body)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['beak'], paint_beak)
    canvas.paint(RECT['leg'], paint_leg)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('bird-heron', path)


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'bird-heron.png'))
    bird.finish('heron', SPEC, image, pose=bird.perched_pose(pitch=12, fold=84, droop=40, tuck=0.28))


main()
