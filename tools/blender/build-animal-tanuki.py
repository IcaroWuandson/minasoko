"""
Tanuki (cão-guaxinim japonês, Nyctereutes viverrinus): o bicho de verdade, baixo, redondo e peludo.
Pelagem cinza-acastanhada amarelada com pontas pretas no lombo e nos ombros (a "cruz" escura), peito e
patas pretos, máscara preta em volta dos olhos descendo pelas bochechas, focinho curto e claro com a
ponta escura, orelhas pequenas e redondas de borda escura, cauda curta, grossa e caída, sem anéis.
Anda sozinho ou em par na beira da mata e perto da água, de noite e ao entardecer.

Rodar:  blender -b -P tools/blender/build-animal-tanuki.py
Gera:   assets-src/animal-tanuki.blend, assets-src/textures/animal-tanuki.png, docs/previews/animal-tanuki.png,
        frontend/public/assets/models/animal-tanuki.glb, frontend/src/data/animal-tanuki-skeleton.json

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

# 0,25 m no ombro, 0,55 m do focinho à garupa, cauda de 0,17 m
SPEC = dict(
    body=[(-0.215, 0.17, 0.04, 0.05), (-0.19, 0.165, 0.085, 0.088), (-0.11, 0.16, 0.106, 0.104),
          (-0.01, 0.156, 0.112, 0.106), (0.08, 0.158, 0.106, 0.1), (0.145, 0.163, 0.086, 0.088),
          (0.18, 0.168, 0.045, 0.055)],
    neck=[(0.12, 0.176, 0.08, 0.086), (0.168, 0.188, 0.076, 0.079), (0.208, 0.198, 0.088, 0.076),
          (0.248, 0.193, 0.08, 0.066), (0.284, 0.178, 0.041, 0.038), (0.318, 0.168, 0.025, 0.024),
          (0.335, 0.164, 0.015, 0.015)],
    head=2,
    tail=[(-0.195, 0.19, 0.03, 0.03), (-0.232, 0.155, 0.046, 0.042), (-0.244, 0.105, 0.046, 0.04),
          (-0.242, 0.058, 0.034, 0.03), (-0.238, 0.028, 0.012, 0.012)],
    fore=dict(rings=[(0.062, 0.15, 0.11, 0.04, 0.05), (0.062, 0.1, 0.114, 0.029, 0.033), (0.062, 0.06, 0.114, 0.022, 0.024),
                     (0.062, 0.02, 0.114, 0.019, 0.021), (0.062, 0.0, 0.124, 0.022, 0.029)], joint=2),
    hind=dict(rings=[(0.066, 0.16, -0.13, 0.046, 0.068), (0.066, 0.105, -0.122, 0.033, 0.044), (0.066, 0.065, -0.15, 0.022, 0.026),
                     (0.066, 0.02, -0.142, 0.019, 0.021), (0.066, 0.0, -0.132, 0.022, 0.029)], joint=2),
    ears=dict(at=(0.052, 0.258, 0.205), length=0.05, width=0.054, out=34, back=12, face=40),
    # Tufo de pelo da bochecha: alarga a cara, para trás e para baixo
    plates=[dict(points=[(0.062, 0.232, 0.25), (0.066, 0.14, 0.24), (0.128, 0.118, 0.165), (0.122, 0.222, 0.175)], bone='head')],
    segments=dict(body=10, neck=8, leg=6, tail=6),
)

COAT = srgb('#8c7a5c')     # cinza-acastanhado amarelado
PALE = srgb('#c9b88f')     # flancos, focinho e sobrancelhas
DARK = srgb('#2c241d')     # pontas pretas do lombo e dos ombros
BLACK = srgb('#14110f')    # patas, máscara, peito
NOSE = srgb('#0c0a09')

BODY_V = animal.path_v(SPEC['body'])
NECK_V = animal.path_v(SPEC['neck'])


def paint_body(U, V):
    b = animal.belly(U)
    col = mix(COAT, PALE, smoothstep(0.35, 0.55, b) * (1 - smoothstep(0.62, 0.8, b)) * 0.5)  # flancos mais claros
    # Pontas pretas: lombo salpicado
    ragged = fbm2(U * 22, V * 7, 3, seed=21) * 0.1
    col = mix(col, DARK, (1 - smoothstep(0.14, 0.48, b + ragged)) * 0.9)
    # A "cruz": faixa escura que desce pelos ombros
    cross = (1 - smoothstep(0.05, 0.11, np.abs(V - 0.76) + ragged * 0.5)) * (1 - smoothstep(0.55, 0.8, b))
    col = mix(col, DARK, cross * 0.85)
    # Barriga e peito escuros
    col = mix(col, DARK, smoothstep(0.7, 0.92, b) * 0.85)
    col = mix(col, BLACK, smoothstep(0.86, 0.97, V) * smoothstep(0.3, 0.6, b) * 0.9)
    return col * animal.fur(U, V, seed=3, strands=30, depth=0.2), np.ones(U.shape)


def paint_head(U, V):
    b = animal.belly(U)
    side = np.abs(U - 0.5)
    eye_v = (NECK_V[2] + NECK_V[3]) / 2 + 0.03
    col = mix(COAT, DARK, (1 - smoothstep(0.0, 0.3, b)) * 0.45)  # nuca e testa acinzentadas
    # Claro: sobrancelha acima da máscara e os lados do focinho
    brow = (1 - smoothstep(0.05, 0.1, np.abs(V - eye_v + 0.11))) * smoothstep(0.08, 0.16, side) * (side < 0.42)
    muzzle = smoothstep(eye_v + 0.02, eye_v + 0.1, V)
    col = mix(col, PALE, np.maximum(brow * 0.8, muzzle * 0.9))
    col = mix(col, BLACK, (1 - smoothstep(NECK_V[1] - 0.1, NECK_V[1] + 0.06, V)) * smoothstep(0.4, 0.7, b) * 0.9)  # peito
    col = mix(col, DARK, smoothstep(0.82, 0.96, b) * (V < NECK_V[4]) * 0.7)  # garganta
    col = col * animal.fur(U, V, seed=5, depth=0.12)
    # Máscara: mancha em volta de cada olho, descendo para trás pelas bochechas; o meio do focinho fica claro
    dv = V - eye_v
    mask = 1 - smoothstep(0.7, 1.0, np.hypot((side - 0.2) / 0.1, (dv - 0.01) / 0.1))
    mask = np.maximum(mask, 1 - smoothstep(0.7, 1.0, np.hypot((side - 0.31) / 0.13, (dv + 0.07) / 0.14)))  # bochecha
    mask = np.maximum(mask, 1 - smoothstep(0.7, 1.0, np.hypot((side - 0.15) / 0.055, (dv - 0.1) / 0.09)))  # lágrima para o focinho
    mask = mask * smoothstep(0.04, 0.085, side)
    col = mix(col, BLACK, mask * 0.95)
    # Ponta do focinho
    col = mix(col, NOSE, smoothstep(NECK_V[5] + 0.015, NECK_V[5] + 0.04, V) * (b < 0.7))
    # Olhos: âmbar escuro com contorno preto, para aparecerem dentro da máscara
    # (animal.eyes supõe um pescoço comprido; nesta cabeça curta a faixa estica o olho em volta, daí a conta própria)
    d = np.hypot((side - 0.165) * 1.85, V - eye_v - 0.03)
    col = mix(col, srgb('#050404'), d < 0.08)
    col = mix(col, srgb('#4d3319'), d < 0.045)
    return col, np.ones(U.shape)


def paint_leg(U, V, seed):
    col = mix(mix(COAT, PALE, 0.25), BLACK, smoothstep(0.1, 0.42, V))  # patas pretas, o alto ainda da cor do flanco
    col = col * animal.fur(U, V, seed=seed, depth=0.12)
    return col, np.ones(U.shape)


def paint_tail(U, V):
    b = animal.belly(U)
    col = mix(COAT, PALE, smoothstep(0.4, 0.8, b) * 0.4)
    ragged = fbm2(U * 14, V * 6, 3, seed=27) * 0.1
    col = mix(col, DARK, (1 - smoothstep(0.1, 0.45, b + ragged)) * 0.75)  # de cima escura, sem anéis
    col = mix(col, BLACK, smoothstep(0.68, 0.92, V + ragged) * 0.9)  # ponta preta
    return col * animal.fur(U, V, seed=9, strands=20, depth=0.2), np.ones(U.shape)


def paint_ear(U, V):
    alpha = animal.ear_alpha(U, V, point=0.05)
    inner = animal.ear_alpha(0.5 + (U - 0.5) * 1.7, V * 1.25, point=0.05)
    col = mix(BLACK, PALE * 0.9, inner * (V < 0.72))  # borda escura, miolo claro
    return col * np.ones(U.shape + (1,)), alpha


def paint_cheek(U, V):
    """Tufo da bochecha: u = de cima (0) para baixo (1) ao longo da cara, v = da cara (0) para a ponta dos pelos (1)."""
    tooth = np.abs(((U * 4) % 1) - 0.5) * 2  # quatro mechas
    reach = (0.55 + 0.4 * (1 - tooth)) * np.sin(np.pi * np.clip(U, 0, 1)) ** 0.5
    col = mix(BLACK, COAT, smoothstep(0.1, 0.45, V) * smoothstep(0.15, 0.5, U))  # em cima continua a máscara
    col = mix(col, PALE, smoothstep(0.3, 0.6, V) * smoothstep(0.35, 0.6, U) * 0.6)
    col = mix(col, DARK, smoothstep(0.75, 1.0, V / np.maximum(reach, 0.01)) * 0.7)  # pontas pretas
    return col * animal.fur(V, U, seed=23, strands=14, depth=0.15), (V < reach).astype(float)


def paint_texture(path):
    canvas = Canvas(TEX, fill='#8c7a5c', alpha=True)
    canvas.paint(RECT['body'], paint_body)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['fore'], lambda U, V: paint_leg(U, V, 13))
    canvas.paint(RECT['hind'], lambda U, V: paint_leg(U, V, 17))
    canvas.paint(RECT['tail'], paint_tail)
    canvas.paint(RECT['ear'], paint_ear)
    canvas.paint(RECT['extra'], paint_cheek)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('animal-tanuki', path)


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'animal-tanuki.png'))
    animal.finish('tanuki', SPEC, image)


main()
