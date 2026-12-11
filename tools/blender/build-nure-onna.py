"""
Nure-onna, a "mulher molhada": inimigo sobrenatural da margem do lago. Visual retrô realista (era
PS2): cabeça e tronco de mulher adulta, de pele lívida, cabelo preto comprido e encharcado que
escorre pelas costas e cobre parte do rosto, olhos amarelos de cobra e um quimono velho, verde-musgo,
colado ao corpo e rasgado na cintura. Da cintura para baixo, um corpo de serpente de 3,6 m: dorso
quase preto com losangos discretos, ventre amarelado.

Pose de descanso: o tronco erguido na vertical sobre a origem (quadris a 0,80 m), olhando para +z;
dos quadris a serpente desce em curva para trás até o chão e segue reta ao longo de -z. O jogo é que
a ondula, girando os ossos `tail_1` a `tail_8` (um a cada 45 cm do corpo de serpente).

Rodar:  blender -b -P tools/blender/build-nure-onna.py
Gera:   assets-src/nure-onna.blend, assets-src/textures/nure-onna.png, docs/previews/nure-onna.png,
        frontend/public/assets/models/nure-onna.glb, frontend/src/data/nure-onna-skeleton.json

Espaço do jogo: x = direita do mundo (lado ESQUERDO dela), y = cima, z = frente dela. Metros.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from lib import character, export  # noqa: E402
from lib.mesh import UV_PAD, MeshBuilder, ring, ring_vs  # noqa: E402
from lib.textures import Canvas, band, fbm2, mix, perlin2, smoothstep, srgb  # noqa: E402

TEX = 256

# ---------- a serpente: caminho, raios e ossos ----------
HIPS_Y = 0.80
TAIL_LENGTH = 3.6
TAIL_SPACING = TAIL_LENGTH / 8   # 45 cm entre um osso e o seguinte
TAIL_FIRST = 0.15                # distância, ao longo do corpo, dos quadris até `tail_1`
GROUND = 0.004                   # folga do ventre para o chão

_R_S = (0.0, 0.15, 0.35, 1.0, 1.8, 2.6, 3.1, 3.4, 3.55, 3.6)
_R_R = (0.148, 0.156, 0.160, 0.156, 0.135, 0.098, 0.062, 0.034, 0.016, 0.006)


def tail_radius(s):
    """Raio lateral do corpo de serpente a `s` metros dos quadris."""
    return float(np.interp(s, _R_S, _R_R))


def tail_dorsal(s):
    """Raio para o lado do dorso (na cintura, casa com as costas do tronco)."""
    return tail_radius(s) * float(np.interp(s, (0.0, 0.6), (0.81, 0.95)))


def tail_ventral(s):
    """Raio para o lado do ventre (na cintura, casa com a barriga do tronco)."""
    return tail_radius(s) * float(np.interp(s, (0.0, 0.6), (0.785, 0.88)))


def _arc_radius():
    """Raio do quarto de círculo que leva dos quadris ao chão, de modo que o ventre pouse em y = 0."""
    r = 0.66
    for _ in range(8):
        r = HIPS_Y - tail_ventral(math.pi * r / 2) - GROUND
    return r


ARC_R = _arc_radius()
ARC_LEN = math.pi * ARC_R / 2


def tail_point(s):
    """Centro do corpo de serpente a `s` metros dos quadris e o eixo que aponta para o dorso."""
    if s < ARC_LEN:
        th = s / ARC_R
        return (0.0, HIPS_Y - ARC_R * math.sin(th), -ARC_R * (1 - math.cos(th))), (0.0, math.sin(th), -math.cos(th))
    return (0.0, tail_ventral(s) + GROUND, -ARC_R - (s - ARC_LEN)), (0.0, 1.0, 0.0)


TAIL_NAMES = tuple(f'tail_{i}' for i in range(1, 9))
TAIL_BONE_S = [TAIL_FIRST + i * TAIL_SPACING for i in range(8)]


def tail_weights(s):
    """Cada osso manda inteiro no meio do seu trecho e divide meio a meio com o vizinho na junta."""
    if s <= 1e-4:
        return {'hips': 1}
    names = ('hips',) + TAIL_NAMES
    x = (s - TAIL_FIRST) / TAIL_SPACING
    i = int(math.floor(x))
    t = x - i
    cur = names[i + 1]
    if t < 0.5:
        return {names[i]: 0.5 - t, cur: 0.5 + t}
    if i + 2 >= len(names):
        return {cur: 1}
    return {cur: 1.5 - t, names[i + 2]: t - 0.5}


AX = 0.150  # centro do braço esquerdo

BONES = character.mirror_bones([
    ('hips', None, (0, HIPS_Y, 0)),
    ('spine', 'hips', (0, 0.88, 0)),
    ('chest', 'spine', (0, 1.02, 0)),
    ('neck', 'chest', (0, 1.27, 0)),
    ('head', 'neck', (0, 1.33, 0)),
    ('upperArm_L', 'chest', (AX, 1.22, 0)),
    ('forearm_L', 'upperArm_L', (AX, 0.96, 0)),
    ('hand_L', 'forearm_L', (AX, 0.73, 0)),
]) + [
    (name, 'hips' if i == 0 else TAIL_NAMES[i - 1], tuple(round(c, 4) for c in tail_point(TAIL_BONE_S[i])[0]))
    for i, name in enumerate(TAIL_NAMES)
]

# ---------- atlas (u0, v0, u1, v1) ----------
RECT = {
    'head': (0.0, 0.5, 0.5, 1.0),
    'skirt': (0.5, 0.75, 0.75, 1.0),
    'hand': (0.5, 0.5, 0.625, 0.75),
    'hair': (0.0, 0.0, 0.375, 0.5),
    'torso': (0.375, 0.0, 0.625, 0.5),
    'arm': (0.625, 0.0, 0.75, 0.5),
    'tail': (0.75, 0.0, 1.0, 1.0),
}

# ---------- cores ----------
SKIN = srgb('#929c97')
SKIN_DARK = srgb('#4a5654')
SKIN_BLUE = srgb('#788591')
SOCKET = srgb('#2f3238')
LIP = srgb('#5a4a52')
EYE = srgb('#b3962c')
EYE_LIGHT = srgb('#d8c45c')
HAIR = srgb('#0d0f12')
HAIR_SHEEN = srgb('#46525c')
KIMONO = srgb('#2e3930')
KIMONO_DARK = srgb('#171e19')
KIMONO_TRIM = srgb('#454f40')
SCALE = srgb('#1f3024')
SCALE_DARK = srgb('#0b120e')
SCALE_LIGHT = srgb('#3f5232')
BELLY = srgb('#a39a6c')
BELLY_LINE = srgb('#5e5636')


def shade(color, amount):
    return color[None, None, :] * amount[..., None]


# O rosto e a frente do tronco ganham mais pixels: a metade da frente do anel ocupa 3/4 do retângulo
_WARP_ANGLE = (0.0, 0.25, 0.75, 1.0)
_WARP_TEX = (0.0, 0.125, 0.875, 1.0)


def unwarp(U):
    """u da textura -> u em volta do anel (0,5 = frente)."""
    return np.interp(U, _WARP_TEX, _WARP_ANGLE)


def warp_uvs(mb, first_face, rect):
    """Aplica a deformação às faces de um loft recém-criado (os cortes caem em cima de vértices)."""
    u0, u1 = rect[0] + UV_PAD, rect[2] - UV_PAD
    for k in range(first_face, len(mb.faces)):
        mb.uvs[k] = [(u0 + (u1 - u0) * float(np.interp((u - u0) / (u1 - u0), _WARP_ANGLE, _WARP_TEX)), v) for u, v in mb.uvs[k]]


# ---------- anéis ----------
TORSO = [
    ring((0, 0.800, 0.000), 0.150, 0.118, {'hips': 1}, rz_back=0.122),
    ring((0, 0.850, 0.000), 0.140, 0.104, {'hips': 1}, rz_back=0.108),
    ring((0, 0.900, 0.000), 0.116, 0.088, {'hips': 0.5, 'spine': 0.5}, rz_back=0.086),
    ring((0, 0.950, 0.000), 0.108, 0.084, {'spine': 1}, rz_back=0.080),
    ring((0, 1.020, 0.004), 0.120, 0.100, {'spine': 0.4, 'chest': 0.6}, rz_back=0.088),
    ring((0, 1.120, 0.008), 0.134, 0.116, {'chest': 1}, rz_back=0.094),
    ring((0, 1.200, 0.004), 0.144, 0.098, {'chest': 1}, rz_back=0.094),
    ring((0, 1.245, 0.000), 0.108, 0.076, {'chest': 1}, rz_back=0.080),
    ring((0, 1.275, 0.000), 0.052, 0.052, {'chest': 0.5, 'neck': 0.5}, rz_back=0.054),
]

# A barra rasgada do quimono: uma saia curta, recortada pelo alfa, que esconde a passagem para a serpente
SKIRT = [
    ring((0, 0.905, 0.000), 0.121, 0.093, {'hips': 0.5, 'spine': 0.5}, rz_back=0.091),
    ring((0, 0.850, 0.000), 0.148, 0.112, {'hips': 1}, rz_back=0.116),
    ring((0, 0.775, -0.002), 0.166, 0.134, {'hips': 0.85, 'tail_1': 0.15}, rz_back=0.142),
    ring((0, 0.690, -0.010), 0.180, 0.148, {'hips': 0.6, 'tail_1': 0.4}, rz_back=0.160),
]


def nose(a):
    return 1 + 0.10 * math.exp(-(a / 0.30) ** 2)


HZ = 0.010  # a cabeça fica um pouco à frente do pescoço
HEAD = [
    ring((0, 1.260, 0.000), 0.048, 0.050, {'neck': 1}),
    ring((0, 1.296, HZ * 0.5), 0.047, 0.060, {'neck': 0.5, 'head': 0.5}, rz_back=0.060),
    ring((0, 1.318, HZ), 0.055, 0.079, {'head': 1}, rz_back=0.076),
    ring((0, 1.352, HZ), 0.067, 0.088, {'head': 1}, rz_back=0.090, mod=nose),
    ring((0, 1.390, HZ), 0.074, 0.089, {'head': 1}, rz_back=0.098),
    ring((0, 1.425, HZ), 0.077, 0.093, {'head': 1}, rz_back=0.100),
    ring((0, 1.460, HZ), 0.071, 0.085, {'head': 1}, rz_back=0.092),
    ring((0, 1.490, HZ), 0.050, 0.058, {'head': 1}, rz_back=0.064),
    ring((0, 1.505, HZ), 0.022, 0.026, {'head': 1}),
]
EYE_Y = 1.388
EYE_U = 0.062

# O cabelo: um tubo em volta da cabeça que desce pelas costas e pelo peito; o alfa abre o rosto,
# separa as mechas da frente do véu das costas e recorta as pontas
HAIR_RINGS = [
    ring((0, 1.513, HZ - 0.004), 0.020, 0.022, {'head': 1}),
    ring((0, 1.498, HZ), 0.058, 0.068, {'head': 1}, rz_back=0.074),
    ring((0, 1.462, HZ), 0.080, 0.095, {'head': 1}, rz_back=0.102),
    ring((0, 1.425, HZ), 0.087, 0.104, {'head': 1}, rz_back=0.110),
    ring((0, 1.390, HZ), 0.086, 0.103, {'head': 1}, rz_back=0.109),
    ring((0, 1.352, HZ), 0.083, 0.110, {'head': 1}, rz_back=0.103),
    ring((0, 1.310, HZ * 0.5), 0.084, 0.100, {'head': 0.6, 'neck': 0.4}, rz_back=0.096),
    ring((0, 1.270, 0.000), 0.096, 0.092, {'neck': 0.5, 'chest': 0.5}, rz_back=0.094),
    ring((0, 1.225, 0.000), 0.148, 0.112, {'chest': 1}, rz_back=0.108),
    ring((0, 1.120, 0.004), 0.148, 0.136, {'chest': 1}, rz_back=0.104),
    ring((0, 1.020, 0.002), 0.138, 0.120, {'chest': 0.6, 'spine': 0.4}, rz_back=0.100),
    ring((0, 0.930, 0.000), 0.130, 0.106, {'spine': 1}, rz_back=0.100),
    ring((0, 0.840, 0.000), 0.152, 0.122, {'spine': 0.5, 'hips': 0.5}, rz_back=0.130),
]

ARM = [
    ring((AX - 0.026, 1.256, 0), 0.016, 0.022, {'chest': 0.6, 'upperArm_L': 0.4}),
    ring((AX - 0.010, 1.243, 0), 0.034, 0.040, {'chest': 0.4, 'upperArm_L': 0.6}),
    ring((AX - 0.002, 1.212, 0), 0.043, 0.049, {'chest': 0.15, 'upperArm_L': 0.85}),
    ring((AX, 1.150, 0), 0.042, 0.047, {'upperArm_L': 1}),
    ring((AX, 1.060, 0), 0.037, 0.041, {'upperArm_L': 1}),
    ring((AX, 0.985, 0), 0.034, 0.037, {'upperArm_L': 0.7, 'forearm_L': 0.3}),
    ring((AX, 0.960, 0), 0.033, 0.036, {'upperArm_L': 0.5, 'forearm_L': 0.5}),
    ring((AX, 0.930, 0), 0.034, 0.037, {'upperArm_L': 0.2, 'forearm_L': 0.8}),
    ring((AX, 0.880, 0), 0.033, 0.035, {'forearm_L': 1}),
    ring((AX, 0.790, 0), 0.026, 0.028, {'forearm_L': 1}),
    ring((AX, 0.730, 0), 0.021, 0.024, {'forearm_L': 0.5, 'hand_L': 0.5}),
]

# Mãos magras, de dedos compridos
HAND = [
    ring((AX, 0.730, 0.000), 0.019, 0.025, {'hand_L': 1}),
    ring((AX, 0.690, 0.004), 0.018, 0.037, {'hand_L': 1}),
    ring((AX, 0.650, 0.008), 0.017, 0.040, {'hand_L': 1}),
    ring((AX, 0.595, 0.012), 0.013, 0.034, {'hand_L': 1}),
    ring((AX, 0.550, 0.016), 0.007, 0.020, {'hand_L': 1}),
]
THUMB = [
    ring((AX - 0.004, 0.695, 0.032), 0.012, 0.012, {'hand_L': 1}),
    ring((AX - 0.008, 0.660, 0.052), 0.010, 0.010, {'hand_L': 1}),
    ring((AX - 0.010, 0.622, 0.058), 0.005, 0.005, {'hand_L': 1}),
]

# Anéis da serpente: três por osso (na junta e a um e dois terços do trecho) e a ponta
TAIL_S = [round(0.15 * i, 3) for i in range(24)] + [3.55, TAIL_LENGTH]


def tail_rings():
    out = []
    for s in TAIL_S:
        c, dorsal = tail_point(s)
        # f_axis = dorso: u = 0,5 fica em cima (no chão, f_axis = (0, 1, 0)) e o ventre em u = 0 e 1
        out.append(ring(c, tail_radius(s), tail_dorsal(s), tail_weights(s), rz_back=tail_ventral(s), f_axis=dorsal))
    return out


TAIL = tail_rings()


def y_at(rings, V):
    return np.interp(V, ring_vs(rings), [r['c'].y for r in rings])


# ---------- pintura ----------
def cloth(U, V, base, seed=0, period=8):
    """Pano encharcado: trama fina, manchas largas e escorridos na vertical."""
    grain = perlin2(U * 64, V * 96, (64, None), seed)
    drape = fbm2(U * period / 2, V * 2.0, 3, (period // 2, None), seed + 3)
    drips = perlin2(U * 32, V * 3.0, (32, None), seed + 5)
    return shade(base, 0.92 + 0.24 * drape + 0.10 * drips + 0.04 * grain)


def pale_skin(U, V, seed, period=6):
    """Pele lívida: cinzenta, com manchas frias."""
    blot = fbm2(U * period, V * 6, 3, (period, None), seed)
    col = shade(SKIN, 0.97 + 0.07 * blot)
    return mix(col, SKIN_BLUE, smoothstep(0.1, 0.6, fbm2(U * period, V * 4, 2, (period, None), seed + 9)) * 0.35)


def scales(Ud, s, seed=0):
    """
    Pele da serpente. Ud = volta do corpo com o dorso em 0,5 (ventre em 0 e 1); s = metros ao longo
    do corpo. Dorso quase preto com escamas em losango e uma fileira de losangos grandes; ventre
    amarelado, com as placas atravessadas.
    """
    du = np.abs(Ud - 0.5)
    a = np.mod(Ud * 16 + s * 18, 1.0)
    b = np.mod(Ud * 16 - s * 18, 1.0)
    edge = np.maximum(np.abs(a - 0.5), np.abs(b - 0.5))
    noise = fbm2(Ud * 8, s * 6, 3, (8, None), seed)
    dorsal = shade(SCALE, 0.78 + 0.55 * (0.5 - edge) + 0.14 * noise)
    dorsal = mix(dorsal, SCALE_DARK, smoothstep(0.38, 0.48, edge) * 0.8)

    ph = np.abs(np.mod(s / 0.30, 1.0) - 0.5)
    d = du / 0.15 + ph / 0.5
    dorsal = mix(dorsal, SCALE_LIGHT, band(d, 0.84, 0.09, 0.06) * 0.42)
    dorsal = mix(dorsal, SCALE_DARK, (1 - smoothstep(0.45, 0.72, d)) * 0.65)
    spot = ((du - 0.25) / 0.035) ** 2 + ((ph - 0.5) / 0.16) ** 2
    dorsal = mix(dorsal, SCALE_LIGHT, (1 - smoothstep(0.5, 1.0, spot)) * 0.28)
    dorsal = mix(dorsal, HAIR_SHEEN, band(du, 0.09, 0.02, 0.03) * 0.10)   # brilho de molhado

    scute = np.mod(s / 0.05, 1.0)
    belly = shade(BELLY, 0.80 + 0.22 * scute + 0.08 * noise)
    belly = mix(belly, BELLY_LINE, (1 - smoothstep(0.0, 0.16, scute)) * 0.8)
    # perto da cintura as placas ainda têm a cor da pele dela; o amarelo vem aos poucos
    pale = shade(SKIN, 0.72 + 0.26 * scute + 0.06 * noise)
    pale = mix(pale, SKIN_DARK, (1 - smoothstep(0.0, 0.16, scute)) * 0.7)
    belly = mix(pale, belly, smoothstep(0.05, 0.85, s))
    belly = belly * (0.62 + 0.38 * smoothstep(0.36, 0.47, du))[..., None]
    return mix(dorsal, belly, smoothstep(0.34, 0.385, du))


def paint_tail(U, V):
    s = np.interp(V, ring_vs(TAIL), TAIL_S)
    col = scales(U, s, 3)
    du = np.abs(U - 0.5)
    # sombra de contato com o chão e debaixo da barra do quimono
    col = col * (1 - 0.30 * smoothstep(0.42, 0.5, du) * smoothstep(0.8, 1.1, s))[..., None]
    col = col * (1 - 0.40 * (1 - smoothstep(0.02, 0.16, s)))[..., None]
    return mix(col, SCALE_DARK, smoothstep(3.3, 3.6, s) * 0.5)


def paint_torso(Ut, V):
    U = unwarp(Ut)
    y = y_at(TORSO, V)
    d = U - 0.5
    du = np.abs(d)
    col = cloth(U, V, KIMONO, seed=11)

    # Sombras pintadas: debaixo dos braços, sob o busto, na cintura
    underarm = np.maximum(band(U, 0.25, 0.06, 0.05), band(U, 0.75, 0.06, 0.05))
    col = col * (1 - 0.35 * underarm * smoothstep(0.94, 1.08, y) * (1 - smoothstep(1.20, 1.26, y)))[..., None]
    col = col * (1 - 0.22 * band(y, 1.055, 0.022, 0.03) * band(du, 0.10, 0.07, 0.05))[..., None]
    col = col * (1 + 0.10 * np.exp(-(((du - 0.085) / 0.045) ** 2) - (((y - 1.125) / 0.035) ** 2)))[..., None]
    folds = (0.5 + 0.5 * np.sin((y - 0.92) * 230 + 2.5 * perlin2(U * 5, y * 30, (5, None), 13))) ** 3
    col = col * (1 - 0.14 * folds * band(y, 0.925, 0.035, 0.03))[..., None]

    # Quimono aberto: a pele aparece do pescoço à cintura, mais larga em cima
    wob = 0.008 * perlin2(V * 7, U * 0, seed=15)
    half = np.interp(y, (0.86, 0.95, 1.10, 1.20, 1.26), (0.060, 0.034, 0.040, 0.070, 0.120)) + wob
    skin = pale_skin(U, V, 17)
    skin = skin * (1 - 0.22 * band(du, 0.0, 0.006, 0.010) * smoothstep(0.95, 1.02, y) * (1 - smoothstep(1.12, 1.18, y)))[..., None]  # esterno
    clav = band(y, 1.228 + 0.10 * du, 0.004, 0.006) * smoothstep(0.012, 0.03, du)
    skin = mix(skin, SKIN_DARK, clav * 0.55)                                                  # clavículas
    skin = mix(skin, SKIN_DARK, band(y, 1.262, 0.016, 0.014) * 0.55)                          # debaixo do queixo
    ribs = (0.5 + 0.5 * np.sin(y * 150)) ** 2 * band(y, 1.00, 0.06, 0.03) * smoothstep(0.008, 0.03, du)
    skin = mix(skin, SKIN_DARK, ribs * 0.22)
    skin = skin * (0.60 + 0.40 * smoothstep(0.0, 0.035, half - du))[..., None]                # sombra da gola
    skin = skin * (1 - 0.16 * band(y, 1.075, 0.02, 0.03))[..., None]                          # debaixo do peito
    skin = skin * (0.86 + 0.14 * smoothstep(0.92, 1.20, y))[..., None]
    opening = 1 - smoothstep(-0.004, 0.004, du - half)
    trim = cloth(U, V, KIMONO_TRIM, seed=19)
    col = mix(col, trim, band(du, half + 0.014, 0.012, 0.004))
    col = mix(col, KIMONO_DARK, band(du, half + 0.029, 0.003, 0.003) * 0.7)
    col = mix(col, skin, opening)

    # Onde o pano acaba rasgado, a pele vira escama: a barriga clara na frente, o dorso escuro atrás
    hem = 0.868 + 0.028 * fbm2(U * 8, V * 0, 2, (8, None), 21)
    snake = scales(np.mod(U + 0.5, 1.0), HIPS_Y - y, 3)
    creep = 0.885 + 0.06 * fbm2(U * 12, V * 10, 3, (12, None), 23)
    body = mix(pale_skin(U, V, 17), snake, 1 - smoothstep(creep - 0.03, creep + 0.03, y))
    body = body * (0.62 + 0.38 * (1 - smoothstep(hem - 0.05, hem, y)))[..., None]             # sombra da barra
    below = 1 - smoothstep(hem - 0.004, hem + 0.004, y)
    col = mix(col, body, np.maximum(below, opening * (1 - smoothstep(creep - 0.03, creep + 0.03, y))))
    return col


def paint_skirt(U, V):
    """A barra do quimono: v = 0 na cintura, v = 1 nas pontas, rasgadas em tiras."""
    du = np.abs(U - 0.5)
    col = cloth(U, V, KIMONO, seed=31)
    col = mix(col, KIMONO_DARK, smoothstep(0.25, 1.0, V) * 0.65)              # mais encharcada embaixo
    col = col * (1 - 0.30 * (1 - smoothstep(0.0, 0.10, V)))[..., None]
    rag = fbm2(U * 6, V * 0, 2, (6, None), 33)
    length = 0.38 + 0.62 * np.abs(np.sin(U * np.pi * 9 + 3.0 * rag)) ** 0.7
    length = length * (0.75 + 0.25 * smoothstep(0.1, 0.3, du))
    slits = smoothstep(0.55, 0.7, perlin2(U * 32, V * 1.5, (32, None), 35)) * smoothstep(0.35, 0.6, V)
    front = du < 0.035 + 0.075 * V                                             # aberta na frente
    alpha = (V < length) & (slits < 0.5) & ~front
    col = mix(col, KIMONO_TRIM, band(du, 0.035 + 0.075 * V + 0.02, 0.014, 0.006) * 0.8)
    return col, alpha.astype(float)


def paint_arm(U, V):
    y = y_at(ARM, V)
    sleeve = cloth(U, V, KIMONO, seed=41, period=4)
    folds = (0.5 + 0.5 * np.sin((y - 0.96) * 250 + 2.5 * perlin2(U * 4, y * 30, (4, None), 43))) ** 3
    sleeve = sleeve * (1 - 0.13 * folds * band(y, 0.965, 0.04, 0.03))[..., None]
    sleeve = sleeve * (1 - 0.18 * smoothstep(1.16, 1.26, y))[..., None]   # sombra do cabelo no ombro
    skin = pale_skin(U, V, 45, period=4)
    veins = smoothstep(0.35, 0.6, perlin2(U * 8, V * 5, (8, None), 47))
    skin = mix(skin, SKIN_BLUE * 0.8, veins * 0.3)
    # a manga acaba rasgada no antebraço
    hem = 0.845 + 0.045 * fbm2(U * 4, V * 0, 2, (4, None), 49)
    skin = skin * (0.6 + 0.4 * (1 - smoothstep(hem - 0.035, hem, y)))[..., None]
    col = mix(skin, sleeve, smoothstep(hem - 0.004, hem + 0.004, y))
    return mix(col, KIMONO_DARK, band(y, hem + 0.012, 0.008, 0.006) * 0.6)


def paint_hand(U, V):
    skin = pale_skin(U, V, 51, period=4)
    fingers = np.zeros_like(U)
    for u_line in (0.125, 0.25, 0.375, 0.625, 0.75, 0.875):
        fingers = np.maximum(fingers, band(U, u_line, 0.012, 0.010))
    skin = mix(skin, SKIN_DARK * 0.7, fingers * smoothstep(0.48, 0.58, V) * 0.85)
    skin = mix(skin, SKIN_DARK, smoothstep(0.55, 1.0, V) * 0.35)                 # pontas arroxeadas
    return mix(skin, srgb('#22262a'), smoothstep(0.90, 0.96, V) * (1 - fingers) * 0.9)  # unhas escuras


def paint_head(Ut, V):
    U = unwarp(Ut)
    y = y_at(HEAD, V)
    d = U - 0.5
    du = np.abs(d)
    col = pale_skin(U, V, 61, period=8)
    col = col * (1 - 0.30 * smoothstep(0.09, 0.24, du))[..., None]

    # Olheiras fundas, maçãs do rosto magras
    socket = np.exp(-(((du - EYE_U) / 0.048) ** 2) - (((y - EYE_Y - 0.002) / 0.021) ** 2))
    col = mix(col, SOCKET, socket * 0.80)
    hollow = np.exp(-(((du - 0.115) / 0.035) ** 2) - (((y - 1.334) / 0.026) ** 2))
    col = mix(col, SKIN_DARK, hollow * 0.50)
    col = col * (1 + 0.10 * np.exp(-(((du - 0.085) / 0.03) ** 2) - (((y - 1.362) / 0.012) ** 2)))[..., None]

    brow = band(y, EYE_Y + 0.0155 - 0.06 * np.abs(du - EYE_U), 0.0035, 0.004) * band(du, EYE_U, 0.04, 0.02)
    col = mix(col, SOCKET, brow * 0.55)                                         # arcada, sem sobrancelha

    # Nariz: dorso claro, sombra dos lados, narinas e a sombra debaixo
    on_nose = smoothstep(1.342, 1.352, y) * (1 - smoothstep(1.385, 1.40, y))
    col = col * (1 + 0.14 * np.exp(-((du / 0.011) ** 2)) * on_nose)[..., None]
    col = col * (1 - 0.24 * band(du, 0.027, 0.007, 0.008) * on_nose)[..., None]
    nostril = np.exp(-(((du - 0.014) / 0.007) ** 2) - (((y - 1.3435) / 0.0035) ** 2))
    col = mix(col, srgb('#1c1a1d'), smoothstep(0.45, 0.8, nostril))
    col = col * (1 - 0.25 * np.exp(-((du / 0.03) ** 2) - (((y - 1.337) / 0.005) ** 2)))[..., None]

    # Boca fina e larga, de cantos caídos
    mouth_y = 1.3215 - 0.07 * np.maximum(du - 0.035, 0)
    wide = 1 - smoothstep(0.056, 0.064, du)
    col = mix(col, LIP, band(y, mouth_y, 0.0045, 0.003) * (1 - smoothstep(0.030, 0.046, du)) * 0.40)
    col = mix(col, srgb('#17110f'), band(y, mouth_y, 0.0013, 0.0012) * wide)
    col = col * (1 - 0.20 * np.exp(-((du / 0.035) ** 2) - (((y - 1.306) / 0.006) ** 2)))[..., None]

    # Olhos de cobra: amarelos, pupila em fenda, sem brilho amigo
    for s in (-1, 1):
        cu = 0.5 + s * EYE_U
        eu = (U - cu) / 0.0275
        ey = (y - EYE_Y) / 0.0068
        ey = ey - 0.22 * eu * s  # canto de fora um pouco mais alto
        e = eu ** 2 + ey ** 2
        col = mix(col, srgb('#120e0d'), 1 - smoothstep(1.0, 1.7, e))
        ball = shade(EYE, 1 - 0.45 * np.clip(e, 0, 1))
        glow = ((U - cu) / 0.012) ** 2 + ((y - EYE_Y) / 0.0065) ** 2
        ball = mix(ball, EYE_LIGHT, (1 - smoothstep(0.2, 1.0, glow)) * 0.55)
        ball = ball * (1 - 0.45 * smoothstep(0.25, 0.9, ey))[..., None]      # sombra da pálpebra
        col = mix(col, ball, 1 - smoothstep(0.82, 1.0, e))
        slit = ((U - cu) / 0.0048) ** 2 + ((y - EYE_Y) / 0.0066) ** 2
        col = mix(col, srgb('#050404'), (1 - smoothstep(0.7, 1.0, slit)) * (e < 1.0))

    # Pescoço e debaixo do queixo
    col = col * (1 - 0.40 * (1 - smoothstep(1.285, 1.312, y)))[..., None]

    # Raiz do cabelo e mechas molhadas coladas na testa e nas têmporas
    strands = 0.9 + 0.5 * perlin2(U * 64, V * 3, (64, None), 63)
    hair = shade(HAIR, strands)
    hairline = 1.452 - 0.10 * du + 0.006 * perlin2(U * 40, V * 0, (40, None), 65)
    scalp = np.maximum(smoothstep(hairline - 0.006, hairline + 0.004, y), smoothstep(0.185, 0.21, du + 0.3 * np.maximum(y - 1.36, 0)))
    for u_line, y_end, width in ((0.5 - 0.020, 1.398, 0.0030), (0.5 + 0.050, 1.352, 0.0030), (0.5 - 0.105, 1.335, 0.005),
                                 (0.5 + 0.118, 1.318, 0.005), (0.5 + 0.014, 1.425, 0.0028), (0.5 + 0.082, 1.33, 0.0030)):
        wob = 0.006 * perlin2(V * 9, U * 0 + u_line * 50, seed=67)
        lock = band(U, u_line + wob, width, 0.002) * smoothstep(y_end, y_end + 0.03, y)
        scalp = np.maximum(scalp, lock)
    return mix(col, hair, scalp)


def paint_hair(U, V):
    """Cabelo liso e encharcado: v = 0 no alto da cabeça. Devolve (cor, alfa)."""
    y = y_at(HAIR_RINGS, V)
    d = U - 0.5
    du = np.abs(d)
    strands = perlin2(U * 48, V * 2.5, (48, None), 71)
    col = shade(HAIR, 0.75 + 0.9 * np.clip(strands, -0.5, 1))
    sheen = band(y, 1.445 + 0.012 * perlin2(U * 12, V * 0, (12, None), 72), 0.016, 0.014) + 0.6 * band(y, 1.13, 0.03, 0.03)
    col = mix(col, HAIR_SHEEN, np.clip(sheen, 0, 1) * smoothstep(-0.1, 0.5, strands) * 0.55)

    rag = perlin2(U * 12, V * 0, (12, None), 73)
    tooth = np.abs(np.sin(U * np.pi * 13 + 2.5 * rag)) ** 0.8
    end_back = 0.86 + 0.11 * tooth          # o véu das costas vai até a cintura
    end_front = 0.99 + 0.13 * tooth         # as mechas da frente, até debaixo do peito
    end_side = 1.205 + 0.04 * tooth         # nos ombros o cabelo se abre
    back = (du > 0.355) & (y > end_back)
    front = (du > 0.050) & (du < 0.165) & (y > end_front)
    upper = y > end_side

    # O rosto: uma abertura em ogiva, mais fechada do lado direito dela (cobre meio olho)
    wob = 0.007 * perlin2(V * 10, U * 0, seed=75)
    left = np.where(y > 1.29, -0.066, -0.050) + wob
    right = np.where(y > 1.29, 0.104, 0.050) + wob
    arch = 1.468 - 0.95 * np.abs(d - 0.018)
    window = (d > left) & (d < right) & (y < arch)
    # fios soltos atravessando o rosto
    loose = np.zeros_like(U, dtype=bool)
    for u_line, y_end, width in ((0.030, 1.345, 0.007),):
        w2 = 0.010 * perlin2(V * 6, U * 0 + u_line * 40, seed=77)
        loose |= (np.abs(d - u_line - w2) < width) & (y > y_end)

    alpha = (upper | back | front) & (~window | loose)
    # as pontas se desfazem em fios
    thin = smoothstep(0.45, 0.7, perlin2(U * 48, V * 1.5, (48, None), 79))
    near_end = np.where(du > 0.355, y < end_back + 0.10, y < end_front + 0.08) & (y < 1.18)
    alpha &= ~(near_end & (thin > 0.5))
    return col, alpha.astype(float)


def paint_texture(path):
    canvas = Canvas(TEX, fill='#2e3930', alpha=True)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['torso'], paint_torso)
    canvas.paint(RECT['tail'], paint_tail)
    canvas.paint(RECT['arm'], paint_arm)
    canvas.paint(RECT['hand'], paint_hand)
    canvas.paint(RECT['skirt'], paint_skirt)
    canvas.paint(RECT['hair'], paint_hair)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('nure-onna', path)


# ---------- malha ----------
def build_mesh():
    body = MeshBuilder()
    first = len(body.faces)
    body.loft(TORSO, RECT['torso'], segments=16)
    warp_uvs(body, first, RECT['torso'])
    first = len(body.faces)
    body.loft(HEAD, RECT['head'], segments=16, cap_end=True)
    warp_uvs(body, first, RECT['head'])
    body.loft(TAIL, RECT['tail'], segments=12, cap_end=True)
    body.loft(SKIRT, RECT['skirt'], segments=14)
    body.loft(HAIR_RINGS, RECT['hair'], segments=16, cap_start=True)

    limbs = MeshBuilder()
    limbs.loft(ARM, RECT['arm'], segments=8, cap_start=True)
    limbs.loft(HAND, RECT['hand'], segments=6, cap_end=True)
    limbs.loft(THUMB, RECT['hand'], segments=4, cap_end=True)
    body.both_sides(limbs)
    return body


# Pose da prévia: a serpente ondulando, o tronco inclinado para a frente e o braço esquerdo erguido
POSE = {
    'tail_3': (0, 22, 0), 'tail_4': (0, -38, 0), 'tail_5': (0, 38, 0), 'tail_6': (0, -38, 0),
    'tail_7': (0, 38, 0), 'tail_8': (0, -30, 0),
    'spine': (10, 0, 0), 'chest': (6, 10, 0), 'head': (8, -16, 0),
    'upperArm_L': (-72, 0, 8), 'forearm_L': (-38, 0, 0), 'upperArm_R': (-8, 0, -6),
}


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'nure-onna.png'))
    character.finish(
        'nure-onna', build_mesh, BONES, image, tris=(1500, 2500), tex=TEX, cutout=True, pose=POSE,
        required=character.UPPER + TAIL_NAMES, face=(0, 1.385, 0.09),
        torso=(0, 1.02, -0.15, 1.7), pose_top=True,
        measures={
            'tailLength': TAIL_LENGTH, 'tailSpacing': TAIL_SPACING, 'tailFirst': TAIL_FIRST,
            'tailRadius': 0.16, 'hips': HIPS_Y, 'eyes': EYE_Y,
        },
    )
    for name, _, pos in BONES:
        if name.startswith('tail_'):
            print(f'NURE_ONNA osso {name} = {pos}')


main()
