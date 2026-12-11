"""
Corvo (hashibuto-garasu, o corvo-de-bico-grosso do Japão): preto com brilho azulado, bico forte,
cauda em leque e pontas das asas abertas em dedos. Vive na vila e na mata; pousa em telhados e torii.

Rodar:  blender -b -P tools/blender/build-bird-crow.py
Gera:   assets-src/bird-crow.blend, assets-src/textures/bird-crow.png, docs/previews/bird-crow.png,
        frontend/public/assets/models/bird-crow.glb, frontend/src/data/bird-crow-skeleton.json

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

# Comprimento 0,52 m, envergadura 1,0 m
SPEC = dict(
    body=[(-0.14, 0.165, 0.02, 0.02), (-0.09, 0.165, 0.055, 0.05), (0.0, 0.16, 0.075, 0.07), (0.08, 0.165, 0.07, 0.065), (0.13, 0.175, 0.045, 0.045)],
    neck=[(0.11, 0.18, 0.045, 0.045), (0.16, 0.205, 0.04, 0.04), (0.2, 0.225, 0.042, 0.045), (0.235, 0.225, 0.036, 0.038), (0.255, 0.22, 0.02, 0.022)],
    head=2,
    beak=dict(length=0.065, radius=0.018, drop=0.012),
    wing=dict(shoulder=(0.06, 0.2, 0.05), wrist=0.2, tip=0.44, chord_root=0.19, chord_wrist=0.2, chord_tip=0.17, sweep=0.05),
    tail=dict(base=(0.17, -0.11), length=0.2, width_base=0.07, width_tip=0.16, lift=0.0),
    legs=dict(hip=(0.035, 0.12, -0.01), radius=0.008, foot=0.04),
)

BLACK = srgb('#14151a')
SHEEN = srgb('#2b3044')
BEAK = srgb('#101012')
LEG = srgb('#1c1b1c')


def plumage(U, V, seed, rows=5, per_row=9):
    """Preto com brilho azulado em manchas, e a sombra das penas."""
    col = mix(BLACK, SHEEN, smoothstep(-0.2, 0.5, fbm2(U * 4, V * 4, 3, seed=seed)) * 0.7)
    return col * bird.feather_rows(U, V, rows=rows, per_row=per_row, depth=0.35, seed=seed)


def paint_wing(U, V):
    # penas compridas (rêmiges) atrás, cobertas curtas na frente
    col = plumage(U, V, 3, rows=3, per_row=14)
    quill = np.abs(np.sin(U * np.pi * 14)) < 0.12
    col = np.where((quill & (V < 0.6))[..., None], col * 0.6, col)
    return col, bird.wing_alpha(U, V, taper=0.3, point=0.45, scallops=14, fingers=5, finger_from=0.74)


def paint_tail(U, V):
    col = plumage(U, V, 5, rows=2, per_row=6)
    return col, bird.tail_alpha(U, V, fan=0.5, feathers=6, round_tip=0.6)


def paint_body(U, V):
    return plumage(U, V, 7), np.ones(U.shape)


def paint_head(U, V):
    col = plumage(U, V, 9, rows=6, per_row=10)
    pupil, around = bird.eye(U, V, at=(0.27, 0.72), size=0.045)
    col = mix(col, srgb('#3a3d48'), around * 0.8)
    col = mix(col, srgb('#050505'), pupil)
    return col, np.ones(U.shape)


def paint_texture(path):
    canvas = Canvas(TEX, fill='#14151a', alpha=True)
    canvas.paint(RECT['wing'], paint_wing)
    canvas.paint(RECT['tail'], paint_tail)
    canvas.paint(RECT['body'], paint_body)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['beak'], lambda U, V: (mix(BEAK * 1.6, BEAK, V)[...] * np.ones(U.shape + (1,)), np.ones(U.shape)))
    canvas.paint(RECT['leg'], lambda U, V: (LEG * (0.8 + 0.4 * (np.sin(V * 40) > 0))[..., None], np.ones(U.shape)))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('bird-crow', path)


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'bird-crow.png'))
    bird.finish('crow', SPEC, image)


main()
