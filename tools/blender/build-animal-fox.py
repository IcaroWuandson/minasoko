"""
Raposa (kitsune, a raposa-vermelha do Japão): corpo esguio, patas finas de "meias" pretas, focinho
fino, orelhas grandes em pé e cauda cheia de ponta branca. Pelagem ruiva apagada, com peito, garganta
e bochechas brancos. Anda sozinha na beira da mata e nos campos; fareja, espreita e foge trotando.

Rodar:  blender -b -P tools/blender/build-animal-fox.py
Gera:   assets-src/animal-fox.blend, assets-src/textures/animal-fox.png, docs/previews/animal-fox.png,
        frontend/public/assets/models/animal-fox.glb, frontend/src/data/animal-fox-skeleton.json

Espaço do jogo: x = direita, y = cima, z = frente. Metros. De pé na origem.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from lib import animal, export  # noqa: E402
from lib.animal import RECT  # noqa: E402
from lib.textures import Canvas, mix, smoothstep, srgb  # noqa: E402

TEX = 128

# 0,38 m no ombro, 0,68 m do focinho à garupa, mais 0,38 m de cauda
SPEC = dict(
    body=[(-0.27, 0.305, 0.022, 0.032), (-0.245, 0.293, 0.058, 0.07), (-0.15, 0.28, 0.072, 0.088), (-0.02, 0.272, 0.07, 0.084),
          (0.09, 0.272, 0.074, 0.096), (0.165, 0.285, 0.06, 0.084), (0.2, 0.295, 0.03, 0.045)],
    neck=[(0.15, 0.3, 0.054, 0.062), (0.2, 0.36, 0.052, 0.062), (0.235, 0.412, 0.062, 0.057),
          (0.285, 0.424, 0.074, 0.056), (0.328, 0.406, 0.04, 0.036), (0.385, 0.39, 0.019, 0.02), (0.41, 0.385, 0.012, 0.013)],
    head=2,
    tail=[(-0.26, 0.32, 0.026, 0.026), (-0.33, 0.295, 0.047, 0.047), (-0.43, 0.26, 0.064, 0.064),
          (-0.54, 0.23, 0.058, 0.058), (-0.61, 0.215, 0.034, 0.034), (-0.645, 0.208, 0.01, 0.01)],
    fore=dict(rings=[(0.042, 0.275, 0.135, 0.024, 0.045), (0.043, 0.195, 0.14, 0.021, 0.03), (0.043, 0.115, 0.145, 0.015, 0.018),
                     (0.043, 0.03, 0.14, 0.013, 0.014), (0.043, 0.0, 0.15, 0.016, 0.022)], joint=2),
    hind=dict(rings=[(0.044, 0.285, -0.17, 0.027, 0.062), (0.047, 0.2, -0.15, 0.025, 0.04), (0.047, 0.135, -0.21, 0.016, 0.021),
                     (0.047, 0.03, -0.2, 0.013, 0.014), (0.047, 0.0, -0.19, 0.016, 0.022)], joint=2),
    segments=dict(body=10, neck=8, leg=6, tail=7),
)



def ear_plates(at, length, half, out=16, back=8, face=30, cup=55):
    """
    Orelha esquerda em concha: duas meias placas que se encontram na nervura de trás (u = 0,5 da
    textura) e abrem para a frente e para fora, para a orelha aparecer de frente e de lado.
    `face`: para onde a concha abre (0 = frente, 90 = lado); `cup`: abertura de cada meia placa.
    """
    o, b = math.radians(out), math.radians(back)
    along = (math.sin(o), math.cos(o) * math.cos(b), -math.cos(o) * math.sin(b))
    tip = tuple(p + d * length for p, d in zip(at, along))
    normal = (math.sin(math.radians(face)), 0.0, math.cos(math.radians(face)))
    plates = []
    for sign, u in ((1, 0.0), (-1, 1.0)):
        a = math.radians(face + sign * cup)
        wing = (math.sin(a) * half, 0.0, math.cos(a) * half)
        edge0 = tuple(p + w for p, w in zip(at, wing))
        edge1 = tuple(p + w for p, w in zip(tip, wing))
        plates.append(dict(points=[edge0, at, tip, edge1], uvs=[(u, 0), (0.5, 0), (0.5, 1), (u, 1)],
                           rect='ear', bone='head', normal=normal))
    return plates


SPEC['plates'] = ear_plates(at=(0.042, 0.452, 0.24), length=0.11, half=0.044)

COAT = srgb('#99694a')
DARK = srgb('#62412c')
PALE = srgb('#c9a67c')
WHITE = srgb('#e8e1d2')
SOCK = srgb('#201915')
NOSE = srgb('#15110f')

BODY_V = animal.path_v(SPEC['body'])
NECK_V = animal.path_v(SPEC['neck'])


def paint_body(U, V):
    b = animal.belly(U)
    col = mix(COAT, DARK, (1 - smoothstep(0.0, 0.3, b)) * 0.35)  # lombo um pouco mais escuro
    col = mix(col, PALE, smoothstep(0.6, 0.8, b) * 0.6)
    # Barriga clara, e o branco sobe pelo peito
    low = 0.86 - 0.45 * smoothstep(0.75, 0.95, V)
    col = mix(col, WHITE, smoothstep(low - 0.08, low + 0.04, b))
    return col * animal.fur(U, V, seed=3), np.ones(U.shape)


def paint_head(U, V):
    b = animal.belly(U)
    col = mix(COAT, DARK, (1 - smoothstep(0.0, 0.2, b)) * 0.25 * (V < NECK_V[2]))
    # Garganta branca no pescoço; nas bochechas e no focinho o branco sobe mais
    cheek = smoothstep(NECK_V[2] - 0.06, NECK_V[3], V)
    low = 0.62 - 0.2 * cheek
    col = mix(col, WHITE, smoothstep(low - 0.07, low + 0.05, b))
    col = col * animal.fur(U, V, seed=5, depth=0.1)
    col = mix(col, NOSE, smoothstep(0.945, 0.965, V) * (b < 0.7))
    pupil, around = animal.eyes(U, V, v=(NECK_V[3] + NECK_V[4]) / 2 - 0.01, u=0.17, size=0.024)
    col = mix(col, DARK * 0.6, around * 0.6)
    col = mix(col, srgb('#080605'), pupil)
    return col, np.ones(U.shape)


def paint_leg(U, V, seed, start):
    """Coxa ruiva e "meia" preta do meio da pata para baixo."""
    col = mix(COAT, SOCK, smoothstep(start, start + 0.2, V + 0.06 * (np.abs(U - 0.5) < 0.25)))
    return col * animal.fur(U, V, seed=seed, depth=0.1), np.ones(U.shape)


def paint_tail(U, V):
    b = animal.belly(U)
    col = mix(COAT, DARK, (1 - smoothstep(0.0, 0.35, b)) * 0.4)
    col = mix(col, PALE, smoothstep(0.6, 0.95, b) * 0.6)
    col = mix(col, DARK * 0.7, smoothstep(0.62, 0.74, V) * 0.5)  # escurece antes da ponta
    col = mix(col, WHITE, smoothstep(0.76, 0.82, V))
    return col * animal.fur(U, V, seed=9, strands=18, depth=0.2), np.ones(U.shape)


def paint_ear(U, V):
    inner = (np.abs(U - 0.5) < 0.2 * (1 - V)) & (V > 0.08)
    col = mix(COAT * np.ones(U.shape + (1,)), PALE, inner * 0.7)
    col = mix(col, SOCK, smoothstep(0.55, 0.75, V + 0.5 * np.abs(U - 0.5)))  # ponta e bordas pretas
    return col, animal.ear_alpha(U, V, point=0.9)


def paint_texture(path):
    canvas = Canvas(TEX, fill='#99694a', alpha=True)
    canvas.paint(RECT['body'], paint_body)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['fore'], lambda U, V: paint_leg(U, V, 13, 0.5))
    canvas.paint(RECT['hind'], lambda U, V: paint_leg(U, V, 17, 0.58))
    canvas.paint(RECT['tail'], paint_tail)
    canvas.paint(RECT['ear'], paint_ear)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('animal-fox', path)


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'animal-fox.png'))
    animal.finish('fox', SPEC, image)


main()
