"""
Milhafre (tobi, o milhafre-preto do Japão): rapina castanho-escura de cabeça mais clara e riscada,
asas longas com as pontas abertas em dedos e uma janela clara na base delas, cauda longa com um
entalhe raso. Nunca pousa no jogo: plana alto em círculos sobre o litoral e as colinas.

Rodar:  blender -b -P tools/blender/build-bird-kite.py
Gera:   assets-src/bird-kite.blend, assets-src/textures/bird-kite.png, docs/previews/bird-kite.png,
        frontend/public/assets/models/bird-kite.glb, frontend/src/data/bird-kite-skeleton.json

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

# Comprimento 0,6 m, envergadura 1,5 m
SPEC = dict(
    body=[(-0.15, 0.15, 0.02, 0.02), (-0.09, 0.15, 0.05, 0.045), (0.0, 0.147, 0.07, 0.06), (0.07, 0.152, 0.065, 0.057), (0.115, 0.16, 0.042, 0.042)],
    neck=[(0.095, 0.163, 0.04, 0.04), (0.135, 0.18, 0.036, 0.036), (0.165, 0.192, 0.038, 0.04), (0.19, 0.192, 0.032, 0.034), (0.205, 0.187, 0.018, 0.02)],
    head=2,
    beak=dict(length=0.03, radius=0.014, drop=0.016),
    wing=dict(shoulder=(0.06, 0.18, 0.04), wrist=0.3, tip=0.69, chord_root=0.22, chord_wrist=0.25, chord_tip=0.21, sweep=0.13),
    tail=dict(base=(0.155, -0.11), length=0.26, width_base=0.08, width_tip=0.2, lift=0.0),
    legs=dict(hip=(0.035, 0.1, -0.01), radius=0.008, foot=0.04),
)

BROWN = srgb('#5a4532')
DARK = srgb('#2a2019')
RUFOUS = srgb('#77583b')
PALE = srgb('#a8926f')
WINDOW = srgb('#c9b997')
HEAD = srgb('#8a745a')
CERE = srgb('#c9a83a')
BEAK = srgb('#1a1716')
LEG = srgb('#c2a23c')


def plumage(U, V, seed, rows=5, per_row=9, depth=0.3):
    """Castanho com manchas mais ruivas, e a sombra das penas."""
    col = mix(BROWN, RUFOUS, smoothstep(-0.2, 0.5, fbm2(U * 4, V * 4, 3, seed=seed)) * 0.6)
    return col * bird.feather_rows(U, V, rows=rows, per_row=per_row, depth=depth, seed=seed)


def paint_wing(U, V):
    # rêmiges escuras atrás e na ponta, cobertas castanhas na frente
    col = plumage(U, V, 3, rows=3, per_row=16)
    flight = 1 - smoothstep(0.42, 0.58, V)
    col = mix(col, col * 0.78, flight)
    # faixa clara em diagonal nas cobertas (de cima) e a janela clara na base das penas da ponta
    stripe = np.exp(-((V - (0.86 - 0.3 * U)) / 0.07) ** 2) * smoothstep(0.05, 0.25, U) * (1 - smoothstep(0.5, 0.68, U))
    col = mix(col, PALE, stripe * 0.45)
    window = np.exp(-((U - 0.7) / 0.1) ** 2) * np.exp(-((V - 0.48) / 0.24) ** 2)
    col = mix(col, WINDOW, np.clip(window * 1.6, 0, 1) * 0.95)
    # pontas dos dedos bem escuras, e as hastes das penas
    col = mix(col, DARK, smoothstep(0.82, 0.92, U) * 0.8)
    quill = np.abs(np.sin(U * np.pi * 16)) < 0.12
    col = np.where((quill & (V < 0.5))[..., None], col * 0.75, col)
    return col, bird.wing_alpha(U, V, taper=0.3, point=0.55, scallops=16, fingers=6, finger_from=0.68, round_tip=0.05)


def paint_tail(U, V):
    col = plumage(U, V, 5, rows=2, per_row=6)
    # barras finas e apagadas, ponta mais escura
    col = col * (0.9 + 0.1 * (np.sin(V * 34) > 0))[..., None]
    col = mix(col, DARK, (1 - smoothstep(0.1, 0.3, V)) * 0.5)
    return col, bird.tail_alpha(U, V, fan=0.25, feathers=6, notch=0.4, round_tip=0.0)


def paint_body(U, V):
    col = plumage(U, V, 7)
    # barriga um pouco mais ruiva, com riscas escuras ao comprido
    belly = 1 - smoothstep(0.18, 0.34, np.abs(U - 0.5))
    belly = 1 - belly
    col = mix(col, RUFOUS, belly * 0.4)
    streak = (np.abs(np.sin(U * np.pi * 22 + fbm2(U * 6, V * 3, 2, seed=11) * 3)) < 0.2) & (V > 0.3)
    col = np.where((streak & (belly > 0.5))[..., None], col * 0.7, col)
    # o peito clareia para emendar com a cabeça
    col = mix(col, HEAD, smoothstep(0.75, 1.0, V) * 0.5)
    return col, np.ones(U.shape)


def paint_head(U, V):
    # mais clara que o corpo, riscada de escuro ao comprido
    col = mix(BROWN, HEAD, smoothstep(0.0, 0.3, V)) * (0.92 + 0.16 * fbm2(U * 6, V * 6, 2, seed=9))[..., None]
    streak = np.abs(np.sin(U * np.pi * 18 + fbm2(U * 5, V * 4, 2, seed=13) * 2.5)) < 0.22
    col = np.where(streak[..., None], col * 0.68, col)
    # mancha escura atrás do olho, e o olho
    at = (0.27, 0.72)
    d = np.minimum(np.hypot((U - at[0]) * 0.6, V - at[1] + 0.03), np.hypot((U - 1 + at[0]) * 0.6, V - at[1] + 0.03))
    col = mix(col, DARK, (1 - smoothstep(0.05, 0.11, d)) * 0.75)
    pupil, around = bird.eye(U, V, at=at, size=0.045)
    col = mix(col, srgb('#6e5a34'), around * 0.9)
    col = mix(col, srgb('#070606'), pupil)
    return col, np.ones(U.shape)


def paint_beak(U, V):
    # base amarela (a cera), o resto escuro
    col = mix(CERE, BEAK, smoothstep(0.25, 0.4, V))
    return col * np.ones(U.shape + (1,)), np.ones(U.shape)


def paint_leg(U, V):
    # calções de pena castanha no alto, depois a perna amarela com escamas
    col = LEG * (0.85 + 0.3 * (np.sin(V * 40) > 0))[..., None]
    col = mix(col, BROWN * np.ones(U.shape + (1,)), 1 - smoothstep(0.3, 0.42, V))
    return col, np.ones(U.shape)


def paint_texture(path):
    canvas = Canvas(TEX, fill='#4a3929', alpha=True)
    canvas.paint(RECT['wing'], paint_wing)
    canvas.paint(RECT['tail'], paint_tail)
    canvas.paint(RECT['body'], paint_body)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['beak'], paint_beak)
    canvas.paint(RECT['leg'], paint_leg)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('bird-kite', path)


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'bird-kite.png'))
    bird.finish('kite', SPEC, image, pose=bird.perched_pose(pitch=40, fold=82, droop=25, tuck=0.3))


main()
