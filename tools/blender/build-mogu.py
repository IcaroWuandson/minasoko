"""
Mogu, o kappa companheiro. Visual retrô realista (era PS2): 1 m de altura, cabeça grande (um terço
do corpo), olhos grandes, bico curto de tartaruga, casco de tartaruga nas costas, mãos e pés com membrana e o
prato d'água no alto da cabeça, com uma franja de cabelo em volta. Jovem e simpático.

O prato é a barra de energia dele: a água é um disco preso ao osso `dish`, que o jogo sobe, desce
e esconde conforme o prato enche ou seca.

Rodar:  blender -b -P tools/blender/build-mogu.py
Gera:   assets-src/mogu.blend, assets-src/textures/mogu.png, docs/previews/mogu.png,
        frontend/public/assets/models/mogu.glb, frontend/src/data/mogu-skeleton.json

Espaço do jogo: x = direita do mundo (lado ESQUERDO dele), y = cima, z = frente dele. Metros.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from lib import character, export  # noqa: E402
from lib.mesh import MeshBuilder, ring, ring_vs  # noqa: E402
from lib.textures import Canvas, band, fbm2, mix, perlin2, smoothstep, srgb  # noqa: E402

TEX = 512

AX = 0.165  # centro do braço esquerdo
LX = 0.08   # centro da perna esquerda
DISH_Y = 0.955

BONES = character.mirror_bones([
    ('hips', None, (0, 0.34, 0)),
    ('spine', 'hips', (0, 0.40, 0)),
    ('chest', 'spine', (0, 0.48, 0)),
    ('neck', 'chest', (0, 0.60, 0)),
    ('head', 'neck', (0, 0.64, 0)),
    ('dish', 'head', (0, DISH_Y, 0)),  # a água do prato: o jogo move este osso
    ('upperArm_L', 'chest', (AX - 0.01, 0.565, 0)),
    ('forearm_L', 'upperArm_L', (AX, 0.44, 0)),
    ('hand_L', 'forearm_L', (AX, 0.32, 0)),
    ('thigh_L', 'hips', (LX, 0.33, 0)),
    ('shin_L', 'thigh_L', (LX, 0.19, 0)),
    ('foot_L', 'shin_L', (LX, 0.05, 0)),
])

RECT = {
    'torso': (0.0, 0.5, 0.5, 1.0),
    'head': (0.5, 0.5, 1.0, 1.0),
    'shell': (0.0, 0.0, 0.375, 0.5),
    'arm': (0.375, 0.0, 0.5, 0.5),
    'leg': (0.5, 0.0, 0.625, 0.5),
    'hand': (0.625, 0.25, 0.75, 0.5),
    'foot': (0.625, 0.0, 0.75, 0.25),
    'beak': (0.75, 0.25, 0.875, 0.5),
    'dish': (0.875, 0.25, 1.0, 0.5),
    'water': (0.75, 0.125, 0.875, 0.25),
    'fringe': (0.75, 0.0, 1.0, 0.125),
}

SKIN = srgb('#6f9658')
SKIN_DARK = srgb('#3d5f34')
SKIN_LIGHT = srgb('#a9c287')
BELLY = srgb('#d3c48f')
BELLY_LINE = srgb('#9c8a58')
SHELL = srgb('#3d5a3c')
SHELL_DARK = srgb('#22331f')
SHELL_RIM = srgb('#8a8450')
BEAK = srgb('#cdb96e')
BEAK_DARK = srgb('#7d6a33')
DISH = srgb('#d9d2b4')
WATER = srgb('#a6dde6')
HAIR = srgb('#18241f')
WEB = srgb('#9db873')

# ---------- anéis ----------
TORSO = [
    ring((0, 0.255, 0.000), 0.105, 0.090, {'hips': 1}),
    ring((0, 0.320, 0.004), 0.160, 0.135, {'hips': 1}, rz_back=0.120),
    ring((0, 0.390, 0.008), 0.172, 0.155, {'hips': 0.5, 'spine': 0.5}, rz_back=0.125),
    ring((0, 0.460, 0.006), 0.164, 0.145, {'spine': 0.5, 'chest': 0.5}, rz_back=0.120),
    ring((0, 0.530, 0.002), 0.146, 0.118, {'chest': 1}, rz_back=0.110),
    ring((0, 0.585, 0.000), 0.112, 0.090, {'chest': 1}, rz_back=0.090),
    ring((0, 0.622, 0.000), 0.066, 0.064, {'chest': 0.5, 'neck': 0.5}),
]

HZ = 0.012  # a cabeça fica um pouco à frente do pescoço
HEAD = [
    ring((0, 0.605, 0.000), 0.062, 0.060, {'neck': 1}),
    ring((0, 0.640, HZ * 0.5), 0.118, 0.110, {'neck': 0.4, 'head': 0.6}),
    ring((0, 0.690, HZ), 0.170, 0.160, {'head': 1}),
    ring((0, 0.750, HZ), 0.192, 0.180, {'head': 1}),
    ring((0, 0.815, HZ), 0.194, 0.182, {'head': 1}),
    ring((0, 0.875, HZ), 0.174, 0.166, {'head': 1}),
    ring((0, 0.920, HZ), 0.142, 0.138, {'head': 1}),
    ring((0, 0.946, HZ), 0.112, 0.110, {'head': 1}),
]

# O prato: borda levantada e fundo raso
DISH_RINGS = [
    ring((0, 0.940, HZ), 0.118, 0.116, {'head': 1}),
    ring((0, 0.962, HZ), 0.132, 0.130, {'head': 1}),
    ring((0, 0.984, HZ), 0.128, 0.126, {'head': 1}),
    ring((0, 0.983, HZ), 0.108, 0.106, {'head': 1}),
    ring((0, 0.956, HZ), 0.098, 0.096, {'head': 1}),
]
WATER_Y = 0.972
WATER_R = 0.106

FRINGE = [
    ring((0, 0.948, HZ), 0.128, 0.126, {'head': 1}),
    ring((0, 0.905, HZ), 0.186, 0.180, {'head': 1}),
    ring((0, 0.868, HZ), 0.204, 0.196, {'head': 1}),
]

UP = (0, 1, 0)
BEAK_RINGS = [
    ring((0, 0.742, 0.150), 0.092, 0.060, {'head': 1}, f_axis=UP),
    ring((0, 0.738, 0.200), 0.074, 0.050, {'head': 1}, f_axis=UP),
    ring((0, 0.730, 0.236), 0.044, 0.034, {'head': 1}, f_axis=UP),
    ring((0, 0.720, 0.252), 0.014, 0.012, {'head': 1}, f_axis=UP),
]

SZ = -0.075  # o casco fica atrás da coluna
SHELL_RINGS = [
    ring((0, 0.285, SZ), 0.070, 0.020, {'hips': 1}, rz_back=0.050),
    ring((0, 0.335, SZ), 0.165, 0.030, {'hips': 0.6, 'spine': 0.4}, rz_back=0.130),
    ring((0, 0.420, SZ), 0.205, 0.030, {'spine': 0.6, 'chest': 0.4}, rz_back=0.185),
    ring((0, 0.505, SZ), 0.200, 0.030, {'chest': 1}, rz_back=0.180),
    ring((0, 0.575, SZ), 0.150, 0.030, {'chest': 1}, rz_back=0.125),
    ring((0, 0.618, SZ), 0.060, 0.020, {'chest': 1}, rz_back=0.050),
]

ARM = [
    ring((AX - 0.040, 0.594, 0), 0.016, 0.020, {'chest': 0.5, 'upperArm_L': 0.5}),
    ring((AX - 0.020, 0.584, 0), 0.036, 0.040, {'chest': 0.3, 'upperArm_L': 0.7}),
    ring((AX - 0.004, 0.560, 0), 0.045, 0.048, {'upperArm_L': 1}),
    ring((AX, 0.505, 0), 0.042, 0.046, {'upperArm_L': 1}),
    ring((AX, 0.462, 0), 0.038, 0.042, {'upperArm_L': 0.7, 'forearm_L': 0.3}),
    ring((AX, 0.440, 0), 0.037, 0.040, {'upperArm_L': 0.5, 'forearm_L': 0.5}),
    ring((AX, 0.418, 0), 0.038, 0.041, {'upperArm_L': 0.2, 'forearm_L': 0.8}),
    ring((AX, 0.370, 0), 0.036, 0.038, {'forearm_L': 1}),
    ring((AX, 0.320, 0), 0.028, 0.031, {'forearm_L': 0.5, 'hand_L': 0.5}),
]
HAND = [
    ring((AX, 0.320, 0.000), 0.026, 0.032, {'hand_L': 1}),
    ring((AX, 0.285, 0.004), 0.024, 0.052, {'hand_L': 1}),
    ring((AX, 0.250, 0.008), 0.020, 0.058, {'hand_L': 1}),
    ring((AX, 0.222, 0.010), 0.012, 0.044, {'hand_L': 1}),
]

LEG = [
    ring((LX, 0.345, 0), 0.074, 0.084, {'thigh_L': 1}),
    ring((LX, 0.275, 0), 0.070, 0.078, {'thigh_L': 1}),
    ring((LX, 0.215, 0.002), 0.060, 0.066, {'thigh_L': 0.7, 'shin_L': 0.3}),
    ring((LX, 0.190, 0.004), 0.055, 0.062, {'thigh_L': 0.5, 'shin_L': 0.5}),
    ring((LX, 0.165, 0.002), 0.054, 0.058, {'thigh_L': 0.2, 'shin_L': 0.8}),
    ring((LX, 0.110, 0.000), 0.046, 0.048, {'shin_L': 1}),
    ring((LX, 0.050, 0.002), 0.040, 0.044, {'shin_L': 0.5, 'foot_L': 0.5}),
]
FOOT = [
    ring((LX, 0.036, -0.055), 0.034, 0.032, {'foot_L': 1}, f_axis=UP),
    ring((LX + 0.004, 0.042, 0.010), 0.054, 0.040, {'foot_L': 1}, f_axis=UP),
    ring((LX + 0.010, 0.032, 0.090), 0.082, 0.030, {'foot_L': 1}, f_axis=UP),
    ring((LX + 0.014, 0.020, 0.160), 0.098, 0.018, {'foot_L': 1}, f_axis=UP),
    ring((LX + 0.014, 0.012, 0.190), 0.080, 0.010, {'foot_L': 1}, f_axis=UP),
]


def y_at(rings, V):
    return np.interp(V, ring_vs(rings), [r['c'].y for r in rings])


def shade(color, amount):
    return color[None, None, :] * amount[..., None]


def skin(U, V, seed, period=8):
    """Pele de anfíbio: manchas largas e pintas escuras, sem emenda em u."""
    blot = fbm2(U * period, V * 6, 3, (period, None), seed)
    fine = perlin2(U * 64, V * 64, (64, None), seed + 3)
    col = shade(SKIN, 0.97 + 0.16 * blot + 0.04 * fine)
    spots = smoothstep(0.42, 0.6, fbm2(U * period * 3, V * 18, 2, (period * 3, None), seed + 7))
    return mix(col, SKIN_DARK, spots * 0.45)


def back_of(U):
    """0 na frente (u = 0,5), 1 nas costas (u = 0 e 1)."""
    return np.abs(U - 0.5) * 2


# ---------- pintura ----------
def paint_torso(U, V):
    y = y_at(TORSO, V)
    du = np.abs(U - 0.5)
    col = skin(U, V, 1)
    col = mix(col, SKIN_DARK, smoothstep(0.55, 0.95, back_of(U)) * 0.5)
    # Plastrão: barriga clara, com as placas marcadas
    plate = (1 - smoothstep(0.150, 0.172, du)) * smoothstep(0.268, 0.285, y) * (1 - smoothstep(0.560, 0.590, y))
    belly = shade(BELLY, 0.95 + 0.10 * fbm2(U * 10, V * 10, 3, (10, None), 5))
    seams = np.maximum(band(U, 0.5, 0.004, 0.003), np.maximum.reduce([band(y, yy, 0.003, 0.003) for yy in (0.33, 0.40, 0.47, 0.53)]))
    belly = mix(belly, BELLY_LINE, seams * 0.75)
    belly = belly * (1 - 0.25 * smoothstep(0.10, 0.17, du))[..., None]
    col = mix(col, belly, plate)
    # Sombra debaixo do queixo e entre as pernas
    col = col * (1 - 0.30 * smoothstep(0.575, 0.625, y))[..., None]
    col = col * (1 - 0.25 * (1 - smoothstep(0.255, 0.30, y)))[..., None]
    return col


def paint_head(U, V):
    y = y_at(HEAD, V)
    du = np.abs(U - 0.5)
    col = skin(U, V, 11)
    col = mix(col, SKIN_DARK, smoothstep(0.5, 0.95, back_of(U)) * 0.4)
    # Papo e bochechas mais claros
    col = mix(col, SKIN_LIGHT, (1 - smoothstep(0.10, 0.22, du)) * (1 - smoothstep(0.66, 0.72, y)) * 0.8)
    col = mix(col, SKIN_LIGHT, np.exp(-(((du - 0.15) / 0.035) ** 2) - (((y - 0.725) / 0.03) ** 2)) * 0.45)
    col = col * (1 - 0.35 * (1 - smoothstep(0.605, 0.66, y)))[..., None]

    # Olhos grandes: branco, íris castanha, pupila e brilho
    for s in (-1, 1):
        cu = 0.5 + s * 0.098
        eu = (U - cu) / 0.040
        ey = (y - 0.800) / 0.047
        e = eu ** 2 + ey ** 2
        col = mix(col, SKIN_DARK * 0.55, (1 - smoothstep(1.0, 1.45, e)))            # contorno
        white = shade(srgb('#efe9d6'), 1 - 0.18 * np.clip(e, 0, 1))
        col = mix(col, white, 1 - smoothstep(0.86, 1.0, e))
        iu = (U - cu + s * 0.006) / 0.026
        iy = (y - 0.798) / 0.032
        iris = iu ** 2 + iy ** 2
        col = mix(col, srgb('#6b4a1f'), (1 - smoothstep(0.8, 1.0, iris)) * (e < 1.0))
        col = mix(col, srgb('#0d0a07'), (1 - smoothstep(0.30, 0.42, iris)) * (e < 1.0))
        glint = ((U - cu + s * 0.006 + 0.008) / 0.008) ** 2 + ((y - 0.812) / 0.010) ** 2
        col = mix(col, srgb('#ffffff'), 1 - smoothstep(0.6, 1.0, glint))
        # pálpebra de cima: uma sombra que dá expressão mansa
        lid = (1 - smoothstep(0.85, 1.0, e)) * smoothstep(0.55, 0.8, ey)
        col = mix(col, SKIN_DARK, lid * 0.7)

    # Em volta do prato a cabeça escurece (a raiz do cabelo)
    col = mix(col, HAIR, smoothstep(0.895, 0.93, y) * 0.9)
    return col


def paint_shell(U, V):
    back = back_of(U)
    # Escudos: uma fileira no meio das costas e uma de cada lado
    w = np.mod(U + 0.5, 1.0)  # 0,5 = meio das costas
    col_i = np.floor(w * 6)
    row = V * 4 + 0.5 * (col_i % 2)
    fu = w * 6 - col_i - 0.5
    fv = row - np.floor(row) - 0.5
    edge = np.maximum(np.abs(fu), np.abs(fv))
    col = shade(SHELL, 0.80 + 0.5 * (0.5 - edge) + 0.10 * fbm2(U * 12, V * 12, 3, (12, None), 21))
    col = mix(col, SHELL_DARK, smoothstep(0.40, 0.48, edge))
    # Só as costas levam escudo; a face de dentro e a borda são lisas e claras
    rim = 1 - smoothstep(0.30, 0.42, back)
    col = mix(col, shade(SHELL_RIM, 0.9 + 0.15 * perlin2(U * 40, V * 40, (40, None), 23)), rim)
    return col


def paint_limb(U, V, seed, dark_from=0.75):
    col = skin(U, V, seed, period=4)
    col = mix(col, SKIN_DARK, smoothstep(0.55, 0.95, back_of(U)) * 0.35)
    return mix(col, SKIN_DARK, smoothstep(dark_from, 1.0, V) * 0.25)


def paint_webbed(U, V, seed, fingers):
    """Mão ou pé: dedos escuros com a membrana clara entre eles, abrindo para a ponta."""
    col = skin(U, V, seed, period=4)
    web = np.zeros_like(U)
    for u_line in fingers:
        web = np.maximum(web, band(np.abs(U - 0.5), u_line, 0.018, 0.012))
    spread = smoothstep(0.35, 0.6, V)
    col = mix(col, WEB, spread * 0.75)
    col = mix(col, SKIN_DARK, web * spread * 0.8)
    return mix(col, srgb('#1d2a24'), smoothstep(0.93, 0.98, V) * web)  # unhas


def paint_beak(U, V):
    du = np.abs(U - 0.5)   # 0 = em cima, 0,5 = embaixo
    col = shade(BEAK, 0.92 + 0.14 * fbm2(U * 8, V * 8, 3, (8, None), 31) + 0.10 * (1 - du * 2))
    col = mix(col, BEAK_DARK, band(du, 0.25, 0.012, 0.010) * 0.9)                       # a linha da boca
    col = mix(col, BEAK_DARK, smoothstep(0.30, 0.5, du) * 0.35)                          # por baixo, mais escuro
    nostril = np.exp(-(((du - 0.075) / 0.022) ** 2) - (((V - 0.30) / 0.06) ** 2))
    col = mix(col, srgb('#3a2710'), smoothstep(0.5, 0.8, nostril))
    return mix(col, BEAK_DARK, smoothstep(0.9, 1.0, V) * 0.5)


def paint_dish(U, V):
    col = shade(DISH, 0.9 + 0.12 * fbm2(U * 8, V * 4, 3, (8, None), 41))
    col = col * (1 - 0.22 * (1 - smoothstep(0.0, 0.25, V)))[..., None]   # onde a borda sai da cabeça
    return mix(col, DISH * 0.62, smoothstep(0.62, 0.72, V))               # o fundo, molhado


def paint_water(U, V):
    r = np.hypot(U - 0.5, V - 0.5) * 2
    col = shade(WATER, 1.0 - 0.18 * r + 0.06 * fbm2(U * 6, V * 6, 2, seed=43))
    return mix(col, srgb('#ffffff'), np.exp(-(((U - 0.36) / 0.10) ** 2) - (((V - 0.64) / 0.05) ** 2)) * 0.7)


def paint_fringe(U, V):
    """Franja em volta do prato: v = 0 na raiz, v = 1 nas pontas, recortadas em mechas."""
    strands = perlin2(U * 60, V * 3, (60, None), 51)
    col = shade(HAIR, 0.9 + 0.5 * strands + 0.5 * V)
    length = 0.62 + 0.38 * np.abs(np.sin(U * np.pi * 13 + 2.0 * perlin2(U * 6, V * 0, (6, None), 53)))
    # curta na frente, para não cair sobre os olhos
    length = length * (0.62 + 0.38 * smoothstep(0.10, 0.22, np.abs(U - 0.5)))
    return col, (V < length).astype(float)


def paint_texture(path):
    canvas = Canvas(TEX, fill='#6f9658', alpha=True)
    canvas.paint(RECT['torso'], paint_torso)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['shell'], paint_shell)
    canvas.paint(RECT['arm'], lambda U, V: paint_limb(U, V, 61))
    canvas.paint(RECT['leg'], lambda U, V: paint_limb(U, V, 63))
    canvas.paint(RECT['hand'], lambda U, V: paint_webbed(U, V, 65, (0.0, 0.17, 0.34)))
    canvas.paint(RECT['foot'], lambda U, V: paint_webbed(U, V, 67, (0.0, 0.14, 0.28)))
    canvas.paint(RECT['beak'], paint_beak)
    canvas.paint(RECT['dish'], paint_dish)
    canvas.paint(RECT['water'], paint_water)
    canvas.paint(RECT['fringe'], paint_fringe)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('mogu', path)


# ---------- malha ----------
def build_mesh():
    body = MeshBuilder()
    body.loft(TORSO, RECT['torso'], segments=14, cap_start=True)
    body.loft(HEAD, RECT['head'], segments=16)
    body.loft(DISH_RINGS, RECT['dish'], segments=12, cap_end=True)
    body.loft(FRINGE, RECT['fringe'], segments=14)
    body.loft(BEAK_RINGS, RECT['beak'], segments=8, cap_end=True)
    body.loft(SHELL_RINGS, RECT['shell'], segments=12, cap_start=True, cap_end=True)

    # A água do prato: um disco, preso ao osso `dish`
    n = 12
    rim = [(WATER_R * math.sin(2 * math.pi * i / n), WATER_Y, HZ + WATER_R * math.cos(2 * math.pi * i / n)) for i in range(n)]
    uv = [(0.5 + 0.5 * math.sin(2 * math.pi * i / n), 0.5 + 0.5 * math.cos(2 * math.pi * i / n)) for i in range(n)]
    first = len(body.verts)
    body.add_fan((0, WATER_Y, HZ), rim, (0.5, 0.5), uv, RECT['water'], normals=[(0, 1, 0)] * (n + 1))
    for i in range(first, len(body.verts)):
        body.weights[i] = {'dish': 1}
    # o leque nasce virado para baixo ou para cima conforme a ordem: garante para cima
    a, b, c = (body.verts[i] for i in body.faces[-1])
    if (b - a).cross(c - a).y < 0:
        for k in range(len(body.faces) - n, len(body.faces)):
            body.faces[k] = tuple(reversed(body.faces[k]))
            body.uvs[k] = list(reversed(body.uvs[k]))

    limbs = MeshBuilder()
    limbs.loft(ARM, RECT['arm'], segments=8, cap_start=True)
    limbs.loft(HAND, RECT['hand'], segments=8, cap_end=True)
    limbs.loft(LEG, RECT['leg'], segments=8)
    limbs.loft(FOOT, RECT['foot'], segments=8, cap_start=True, cap_end=True)
    body.both_sides(limbs)
    return body


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'mogu.png'))
    character.finish(
        'mogu', build_mesh, BONES, image, tris=(1200, 2500), tex=512, cutout=True,
        required=character.BIPED + ('dish',), face=(0, 0.79, 0.1),
        measures={'dish': DISH_Y, 'waterRadius': WATER_R, 'eyes': 0.80},
    )


main()
