"""
Javali (inoshishi, o javali do Japão): macho adulto, corpo em cunha com a cernelha alta e a garupa
baixa, cabeça comprida em cone levada baixa, disco do focinho, presas claras e crista de cerdas da
nuca ao lombo. Fuça o chão da mata e dos campos; acuado, investe.

Rodar:  blender -b -P tools/blender/build-animal-boar.py
Gera:   assets-src/animal-boar.blend, assets-src/textures/animal-boar.png, docs/previews/animal-boar.png,
        frontend/public/assets/models/animal-boar.glb, frontend/src/data/animal-boar-skeleton.json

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
from lib.textures import Canvas, fbm2, mix, smoothstep, srgb  # noqa: E402

TEX = 128

# Pedaços do retângulo 'extra' do atlas (u0, v0, u1, v1): crista embaixo, presa e disco do focinho em cima
CREST = (0.0, 0.0, 1.0, 0.5)
TUSK = (0.0, 0.56, 0.42, 1.0)
DISC = (0.5, 0.5, 1.0, 1.0)


def sub(rect, pairs):
    """Leva pares (u, v) de 0 a 1 para dentro de um pedaço do retângulo 'extra'."""
    u0, v0, u1, v1 = rect
    return [(u0 + (u1 - u0) * u, v0 + (v1 - v0) * v) for u, v in pairs]


def crest(z0, z1, low0, low1, high0, high1, u0, u1, bone):
    """Um trecho da crista: placa em pé no plano do meio, de z0 (atrás) a z1 (na frente)."""
    return dict(
        points=[(0, low0, z0), (0, low1, z1), (0, high1, z1), (0, high0, z0)],
        uvs=sub(CREST, [(u0, 0), (u1, 0), (u1, 1), (u0, 1)]),
        bone=bone, mirror=False, normal=(0, 1, 0),
    )


# Fim do focinho: o disco fica de través ao eixo da cabeça, um fio à frente da tampa do cone
SNOUT = (0.79, 0.275)  # (z, y)
SNOUT_BACK = (0.69, 0.335)
_dz, _dy = SNOUT[0] - SNOUT_BACK[0], SNOUT[1] - SNOUT_BACK[1]
_n = math.hypot(_dz, _dy)
AXIS = (_dz / _n, _dy / _n)   # (z, y) para a frente
UP = (-AXIS[1], AXIS[0])      # (z, y) para cima, de través


def disc_plate(half=0.058, ahead=0.004):
    cz, cy = SNOUT[0] + AXIS[0] * ahead, SNOUT[1] + AXIS[1] * ahead
    pts = []
    for sx, su in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        pts.append((sx * half, cy + UP[1] * half * su, cz + UP[0] * half * su))
    return dict(points=pts, uvs=sub(DISC, [(0, 0), (1, 0), (1, 1), (0, 1)]), bone='head', mirror=False,
                normal=(0, AXIS[1], AXIS[0]))


# 0,72 m no ombro, 1,25 m do focinho à garupa
SPEC = dict(
    body=[(-0.46, 0.44, 0.045, 0.06), (-0.435, 0.43, 0.105, 0.125), (-0.36, 0.42, 0.15, 0.175), (-0.22, 0.415, 0.172, 0.2),
          (-0.02, 0.42, 0.19, 0.225), (0.18, 0.44, 0.2, 0.26), (0.31, 0.46, 0.175, 0.26), (0.4, 0.45, 0.1, 0.16)],
    neck=[(0.29, 0.475, 0.16, 0.215), (0.39, 0.46, 0.14, 0.185), (0.48, 0.435, 0.12, 0.15), (0.58, 0.395, 0.095, 0.115),
          (0.69, 0.335, 0.065, 0.078), (0.76, 0.293, 0.05, 0.055), (0.79, 0.275, 0.052, 0.056)],
    head=2,
    tail=[(-0.435, 0.5, 0.02, 0.02), (-0.485, 0.46, 0.013, 0.013), (-0.51, 0.37, 0.011, 0.011),
          (-0.515, 0.31, 0.024, 0.026), (-0.515, 0.255, 0.008, 0.008)],
    fore=dict(rings=[(0.115, 0.4, 0.22, 0.062, 0.095), (0.118, 0.26, 0.225, 0.044, 0.056), (0.118, 0.16, 0.23, 0.029, 0.033),
                     (0.118, 0.05, 0.226, 0.024, 0.027), (0.118, 0.0, 0.24, 0.03, 0.038)], joint=2),
    hind=dict(rings=[(0.105, 0.42, -0.28, 0.068, 0.125), (0.112, 0.28, -0.26, 0.05, 0.075), (0.112, 0.18, -0.345, 0.029, 0.036),
                     (0.112, 0.05, -0.33, 0.023, 0.026), (0.112, 0.0, -0.315, 0.029, 0.037)], joint=2),
    ears=dict(at=(0.08, 0.535, 0.49), length=0.13, width=0.095, out=24, back=12, face=38),
    plates=[
        # Crista de cerdas: três trechos, da garupa à nuca
        crest(-0.3, -0.03, 0.585, 0.625, 0.635, 0.705, 0.0, 0.36, {'hips': 0.6, 'chest': 0.4}),
        crest(-0.03, 0.32, 0.625, 0.69, 0.705, 0.82, 0.36, 0.8, 'chest'),
        crest(0.32, 0.5, 0.69, 0.56, 0.82, 0.64, 0.8, 1.0, 'neck'),
        # Presa esquerda: sai da mandíbula para cima e para fora
        dict(points=[(0.052, 0.285, 0.745), (0.052, 0.285, 0.675), (0.082, 0.365, 0.67), (0.082, 0.365, 0.74)],
             uvs=sub(TUSK, [(0, 0), (1, 0), (1, 1), (0, 1)]), bone='head'),
        disc_plate(),
    ],
    segments=dict(body=10, neck=8, leg=6, tail=4),
)

COAT = srgb('#3d332b')
DARK = srgb('#1c1815')
FLANK = srgb('#7a6249')
PALE = srgb('#8a745d')
HOOF = srgb('#100e0d')
SNOUT_SKIN = srgb('#5b4740')
TUSK_COL = srgb('#e2d8bd')

BODY_V = animal.path_v(SPEC['body'])
NECK_V = animal.path_v(SPEC['neck'])


def paint_body(U, V):
    b = animal.belly(U)
    # Lombo quase preto, flancos acastanhados, barriga de novo escura
    col = mix(DARK, COAT, smoothstep(0.05, 0.25, b))
    flank = smoothstep(0.2, 0.42, b) * (1 - smoothstep(0.62, 0.85, b))
    grizzle = 0.5 + 0.5 * fbm2(U * 9, V * 6, 3, seed=21)
    col = mix(col, FLANK, flank * (0.45 + 0.4 * grizzle))
    col = mix(col, DARK, smoothstep(0.8, 1.0, b) * 0.6)
    # Peito e garupa mais escuros
    col = mix(col, DARK, (smoothstep(0.8, 0.98, V) + (1 - smoothstep(0.02, 0.1, V))) * 0.4)
    return col * animal.fur(U, V, seed=3, strands=34, depth=0.24), np.ones(U.shape)


def paint_head(U, V):
    b = animal.belly(U)
    col = mix(DARK, COAT, smoothstep(0.05, 0.3, b))
    cheek = smoothstep(0.3, 0.5, b) * (1 - smoothstep(0.75, 0.95, b))
    col = mix(col, FLANK, cheek * 0.55 * (1 - smoothstep(NECK_V[3], NECK_V[4], V) * 0.4))
    # Focinho acastanhado, mais claro para a ponta, com a risca escura da boca
    muzzle = smoothstep(NECK_V[4] - 0.08, NECK_V[5], V)
    col = mix(col, PALE, muzzle * 0.5 * smoothstep(0.1, 0.4, b))
    col = col * animal.fur(U, V, seed=5, strands=30, depth=0.18)
    mouth = (np.abs(b - 0.62) < 0.045) & (V > NECK_V[4] - 0.06)
    col = mix(col, DARK, mouth * 0.8)
    col = mix(col, SNOUT_SKIN, smoothstep(NECK_V[5] + 0.02, NECK_V[5] + 0.05, V))
    pupil, around = animal.eyes(U, V, v=NECK_V[3] - 0.015, u=0.17, size=0.02)
    col = mix(col, DARK, around * 0.6)
    col = mix(col, srgb('#060504'), pupil)
    return col, np.ones(U.shape)


def paint_leg(U, V, seed):
    col = mix(mix(COAT, FLANK, 0.5 * (1 - smoothstep(0.0, 0.3, V))), DARK, smoothstep(0.15, 0.55, V) * 0.85)  # canelas pretas
    col = col * animal.fur(U, V, seed=seed, depth=0.14)
    return mix(col, HOOF, smoothstep(0.88, 0.92, V)), np.ones(U.shape)


def paint_tail(U, V):
    col = mix(COAT, DARK, smoothstep(0.55, 0.75, V))  # tufo preto na ponta
    return col * animal.fur(U, V, seed=9, depth=0.1), np.ones(U.shape)


def paint_ear(U, V):
    inner = np.hypot((U - 0.5) / 0.2, (V - 0.4) / 0.32) < 1
    col = mix(mix(COAT, FLANK, 0.35), SNOUT_SKIN * 1.15, inner * 0.8)
    col = mix(col, DARK, smoothstep(0.7, 0.95, V) * 0.7)  # ponta peluda e escura
    return col * np.ones(U.shape + (1,)), animal.ear_alpha(U, V, point=0.45)


def inside(U, V, rect):
    """Coordenadas (0 a 1) dentro de um pedaço do retângulo e a máscara de quem está nele."""
    u0, v0, u1, v1 = rect
    return (U - u0) / (u1 - u0), (V - v0) / (v1 - v0), (U >= u0) & (U < u1) & (V >= v0) & (V < v1)


def paint_extra(U, V):
    col = np.empty(U.shape + (3,))
    col[:] = DARK
    alpha = np.zeros(U.shape)

    # Crista: cerdas eriçadas, deitadas para trás, mais altas na cernelha (u = 0 é a garupa)
    u, v, on = inside(U, V, CREST)
    lean = u + v * 0.1
    tall = 0.3 + 0.7 * smoothstep(0.0, 0.55, u) * (1 - 0.35 * smoothstep(0.85, 1.0, u))
    spikes = 0.5 + 0.5 * np.abs(((lean * 11) % 1) * 2 - 1) + 0.25 * fbm2(lean * 40, v * 0 + 1.5, 2, seed=41)
    bristle = v < np.clip(tall * spikes, 0, 0.97)
    shade = (0.75 + 0.55 * v + 0.3 * fbm2(lean * 46, v * 3, 2, seed=43))[..., None]
    col = np.where((on & bristle)[..., None], mix(DARK, COAT * 1.15, 0.6) * shade, col)
    alpha = np.where(on, bristle.astype(float), alpha)

    # Presa: um gancho claro, largo na base e pontudo em cima, curvado para trás (u = 1)
    u, v, on = inside(U, V, TUSK)
    mid = 0.3 + 0.42 * v ** 1.6
    tusk = (np.abs(u - mid) < 0.2 * (1 - v) ** 0.8 + 0.05) & (v < 0.95)
    col = np.where((on & tusk)[..., None], TUSK_COL * (0.72 + 0.3 * v)[..., None], col)
    alpha = np.where(on, tusk.astype(float), alpha)

    # Disco do focinho: pele escura com a borda mais clara e as duas narinas
    u, v, on = inside(U, V, DISC)
    r = np.hypot(u - 0.5, v - 0.5)
    disc = r < 0.47
    skin = mix(SNOUT_SKIN, PALE * 0.9, smoothstep(0.3, 0.47, r) * 0.5)
    nostril = np.minimum(np.hypot((u - 0.3) * 1.3, v - 0.52), np.hypot((u - 0.7) * 1.3, v - 0.52)) < 0.12
    skin = mix(skin, srgb('#0c0908'), nostril)
    col = np.where((on & disc)[..., None], skin, col)
    alpha = np.where(on, disc.astype(float), alpha)
    return col, alpha


def paint_texture(path):
    canvas = Canvas(TEX, fill='#3d332b', alpha=True)
    canvas.paint(RECT['body'], paint_body)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['fore'], lambda U, V: paint_leg(U, V, 13))
    canvas.paint(RECT['hind'], lambda U, V: paint_leg(U, V, 17))
    canvas.paint(RECT['tail'], paint_tail)
    canvas.paint(RECT['ear'], paint_ear)
    canvas.paint(RECT['extra'], paint_extra)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('animal-boar', path)


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'animal-boar.png'))
    animal.finish('boar', SPEC, image)


main()
