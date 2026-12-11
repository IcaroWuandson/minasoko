"""
Cervo (shika, o cervo-sika do Japão): macho de pelagem de verão, castanha com pintas brancas, faixa
escura no lombo, espelho branco na garupa e galhada de quatro pontas. Anda em pequenos grupos nos
campos e na beira da mata; pasta e foge aos saltos.

Rodar:  blender -b -P tools/blender/build-animal-deer.py
Gera:   assets-src/animal-deer.blend, assets-src/textures/animal-deer.png, docs/previews/animal-deer.png,
        frontend/public/assets/models/animal-deer.glb, frontend/src/data/animal-deer-skeleton.json

Espaço do jogo: x = direita, y = cima, z = frente. Metros. De pé na origem.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from lib import animal, export  # noqa: E402
from lib.animal import RECT  # noqa: E402
from lib.textures import Canvas, fbm2, mix, smoothstep, srgb  # noqa: E402

TEX = 128

# 0,93 m no ombro, 1,4 m do focinho à garupa
SPEC = dict(
    body=[(-0.52, 0.80, 0.05, 0.07), (-0.46, 0.78, 0.13, 0.155), (-0.27, 0.745, 0.175, 0.195), (0.0, 0.715, 0.18, 0.195),
          (0.24, 0.725, 0.172, 0.205), (0.41, 0.76, 0.125, 0.17), (0.49, 0.78, 0.06, 0.09)],
    neck=[(0.39, 0.83, 0.085, 0.125), (0.49, 1.0, 0.062, 0.088), (0.55, 1.16, 0.052, 0.07),
          (0.6, 1.255, 0.068, 0.075), (0.7, 1.25, 0.064, 0.07), (0.82, 1.2, 0.04, 0.046), (0.9, 1.17, 0.028, 0.032)],
    head=3,
    tail=[(-0.5, 0.85, 0.036, 0.03), (-0.56, 0.79, 0.04, 0.026), (-0.6, 0.7, 0.014, 0.012)],
    fore=dict(rings=[(0.1, 0.73, 0.35, 0.058, 0.09), (0.1, 0.53, 0.36, 0.04, 0.054), (0.1, 0.31, 0.365, 0.027, 0.031),
                     (0.1, 0.07, 0.36, 0.021, 0.024), (0.1, 0.0, 0.375, 0.027, 0.036)], joint=2),
    hind=dict(rings=[(0.105, 0.75, -0.33, 0.068, 0.125), (0.11, 0.52, -0.3, 0.05, 0.075), (0.11, 0.35, -0.42, 0.029, 0.036),
                     (0.11, 0.07, -0.4, 0.021, 0.024), (0.11, 0.0, -0.385, 0.027, 0.036)], joint=2),
    ears=dict(at=(0.05, 1.3, 0.6), length=0.15, width=0.085, out=58, back=20, face=40),
    plates=[dict(points=[(0.04, 1.3, 0.77), (0.04, 1.3, 0.45), (0.22, 1.75, 0.39), (0.22, 1.75, 0.71)], bone='head')],
)

COAT = srgb('#7f5a3a')
DARK = srgb('#4a2f1d')
PALE = srgb('#cdb794')
WHITE = srgb('#e9e2d2')
HOOF = srgb('#1a1613')
NOSE = srgb('#17120f')
ANTLER = srgb('#b7a27c')

BODY_V = animal.path_v(SPEC['body'])
NECK_V = animal.path_v(SPEC['neck'])


def paint_body(U, V):
    b = animal.belly(U)
    col = mix(COAT, PALE, smoothstep(0.62, 0.95, b))
    col = mix(col, DARK, (1 - smoothstep(0.03, 0.12, b)) * 0.75)  # faixa do lombo
    # Pintas brancas em fileiras nos flancos
    gu, gv = U * 14, V * 8 + 0.5 * (np.floor(U * 14) % 2)
    d = np.hypot(gu - np.floor(gu) - 0.5, gv - np.floor(gv) - 0.5)
    spots = (d < 0.26) & (b > 0.14) & (b < 0.6) & (V > 0.16) & (V < 0.86)
    col = mix(col, WHITE, spots * 0.85)
    # Espelho branco da garupa, com borda escura
    rump = (1 - smoothstep(0.1, 0.15, V)) * smoothstep(0.1, 0.2, b)
    edge = (1 - smoothstep(0.15, 0.2, V)) * smoothstep(0.1, 0.2, b) - rump
    col = mix(mix(col, DARK, edge * 0.6), WHITE, rump)
    return col * animal.fur(U, V, seed=3), np.ones(U.shape)


def paint_head(U, V):
    b = animal.belly(U)
    col = mix(COAT, PALE, smoothstep(0.55, 0.9, b))  # garganta e queixo claros
    col = mix(col, DARK, (1 - smoothstep(0.0, 0.1, b)) * 0.4 * (V < NECK_V[3]))
    muzzle = smoothstep(NECK_V[5] - 0.04, NECK_V[5] + 0.03, V)
    col = mix(col, PALE, muzzle * 0.45)
    col = mix(col, NOSE, smoothstep(0.955, 0.975, V) * (b < 0.75))
    pupil, around = animal.eyes(U, V, v=(NECK_V[3] + NECK_V[4]) / 2 + 0.01, u=0.2, size=0.03)
    col = col * animal.fur(U, V, seed=5, depth=0.1)
    col = mix(col, DARK, around * 0.8)
    col = mix(col, srgb('#080605'), pupil)
    return col, np.ones(U.shape)


def paint_leg(U, V, seed):
    col = mix(COAT, PALE, smoothstep(0.25, 0.6, V) * 0.55)
    col = mix(col, DARK, smoothstep(0.55, 0.9, V) * (np.abs(U - 0.5) < 0.2) * 0.5)  # canela escura na frente
    col = col * animal.fur(U, V, seed=seed, depth=0.1)
    return mix(col, HOOF, smoothstep(0.9, 0.93, V)), np.ones(U.shape)


def paint_tail(U, V):
    top = 1 - smoothstep(0.12, 0.3, animal.belly(U))
    return mix(WHITE, DARK, top * 0.85) * animal.fur(U, V, seed=9, depth=0.08), np.ones(U.shape)


def paint_ear(U, V):
    inner = (np.abs(U - 0.5) < 0.17) & (V > 0.12) & (V < 0.8)
    col = mix(COAT * 0.85, PALE, inner * 0.7)
    return col * np.ones(U.shape + (1,)), animal.ear_alpha(U, V, point=0.7)


def stroke(U, V, a, b, width):
    """Máscara de um traço de `a` a `b`, mais fino na ponta."""
    ax, ay = a
    bx, by = b
    t = np.clip(((U - ax) * (bx - ax) + (V - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), 0, 1)
    d = np.hypot(U - ax - t * (bx - ax), V - ay - t * (by - ay))
    return d < width * (1 - 0.45 * t)


def paint_antler(U, V):
    """Galhada vista de lado: u = 0 é a frente, v = 0 a base. Haste para trás e três pontas para a frente."""
    on = stroke(U, V, (0.42, 0.0), (0.5, 0.3), 0.07)
    on |= stroke(U, V, (0.5, 0.3), (0.74, 0.62), 0.06)
    on |= stroke(U, V, (0.74, 0.62), (0.6, 0.99), 0.05)
    on |= stroke(U, V, (0.44, 0.07), (0.1, 0.3), 0.055)
    on |= stroke(U, V, (0.52, 0.33), (0.24, 0.62), 0.05)
    on |= stroke(U, V, (0.73, 0.62), (0.9, 0.9), 0.045)
    col = ANTLER * (0.8 + 0.3 * V)[..., None] * (1 + 0.15 * fbm2(U * 9, V * 9, 2, seed=11))[..., None]
    return col, on.astype(float)


def paint_texture(path):
    canvas = Canvas(TEX, fill='#7f5a3a', alpha=True)
    canvas.paint(RECT['body'], paint_body)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['fore'], lambda U, V: paint_leg(U, V, 13))
    canvas.paint(RECT['hind'], lambda U, V: paint_leg(U, V, 17))
    canvas.paint(RECT['tail'], paint_tail)
    canvas.paint(RECT['ear'], paint_ear)
    canvas.paint(RECT['extra'], paint_antler)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('animal-deer', path)


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'animal-deer.png'))
    animal.finish('deer', SPEC, image)


main()
