"""
Ninja Kawauso, soldado do daimyo (inimigo). Visual retrô realista (era PS2): homem de 1,70 m, magro,
proporções reais, poucos polígonos, uma textura pintada de 256 px. Roupa de shinobi castanho-acinzentada,
quase carvão (o índigo é da Nagi), capuz com uma gola caída sobre os ombros, calça folgada presa por
faixas nas canelas, faixas nos antebraços, sandálias de palha com tabi e faixa de cintura ocre-escura.

A marca do clã é a MÁSCARA DE LONTRA: madeira laqueada cor de marfim envelhecido, focinho curto e largo,
nariz escuro, bigodes pintados, duas orelhinhas redondas no alto e os buracos escuros dos olhos.
Um tantō na bainha vai atravessado na parte de trás da cintura, preso a `hips`.

Rodar:  blender -b -P tools/blender/build-kawauso.py
Gera:   assets-src/kawauso.blend, assets-src/textures/kawauso.png, docs/previews/kawauso.png,
        frontend/public/assets/models/kawauso.glb, frontend/src/data/kawauso-skeleton.json

Espaço do jogo: x = direita do mundo (lado ESQUERDO dele), y = cima, z = frente dele. Metros.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import character, export  # noqa: E402
from lib.mesh import MeshBuilder, ring, ring_vs  # noqa: E402
from lib.textures import Canvas, band, fbm2, mix, perlin2, smoothstep, srgb  # noqa: E402

TEX = 256

AX = 0.176  # centro do braço esquerdo
LX = 0.092  # centro da perna esquerda

# ---------- esqueleto (posições absolutas; o lado direito sai do espelho) ----------
BONES = character.mirror_bones([
    ('hips', None, (0, 0.955, 0)),
    ('spine', 'hips', (0, 1.04, 0)),
    ('chest', 'spine', (0, 1.19, 0)),
    ('neck', 'chest', (0, 1.455, 0)),
    ('head', 'neck', (0, 1.515, 0)),
    ('upperArm_L', 'chest', (AX, 1.40, 0)),
    ('forearm_L', 'upperArm_L', (AX, 1.115, 0)),
    ('hand_L', 'forearm_L', (AX, 0.855, 0)),
    ('thigh_L', 'hips', (LX, 0.915, 0)),
    ('shin_L', 'thigh_L', (LX, 0.49, 0)),
    ('foot_L', 'shin_L', (LX, 0.075, 0)),
])

# ---------- atlas (u0, v0, u1, v1) ----------
RECT = {
    'torso': (0.0, 0.5, 0.5, 1.0),
    'mask': (0.5, 0.5, 1.0, 1.0),      # a máscara leva um quarto do atlas: é o que se lê de longe
    'leg': (0.0, 0.0, 0.25, 0.5),
    'arm': (0.25, 0.0, 0.5, 0.5),
    'hood': (0.5, 0.25, 0.75, 0.5),
    'sash': (0.75, 0.375, 1.0, 0.5),
    'cowl': (0.75, 0.25, 1.0, 0.375),
    'foot': (0.5, 0.0, 0.625, 0.25),
    'hand': (0.625, 0.0, 0.75, 0.25),
    'blade': (0.75, 0.0, 0.875, 0.25),
    'ear': (0.875, 0.125, 1.0, 0.25),
    'tail': (0.875, 0.0, 1.0, 0.125),  # as pontas caídas da faixa de cintura
}

# ---------- cores ----------
CLOTH = srgb('#40382f')       # castanho-acinzentado, quase carvão
CLOTH_DARK = srgb('#2a2520')
TRIM = srgb('#5a4f41')
UNDER = srgb('#16130f')
WRAP = srgb('#786d5a')        # faixas de linho cru, sujo
SASH = srgb('#8f6a2a')        # ocre-escuro
SASH_DARK = srgb('#5c431a')
SKIN = srgb('#c79a74')
SKIN_DARK = srgb('#7a5640')
STRAW = srgb('#8c7a54')
IVORY = srgb('#dccfae')       # a laca da máscara
IVORY_OLD = srgb('#a48d63')
FUR = srgb('#7d5c3c')         # o alto da cabeça da lontra, pintado
LACQUER = srgb('#2b1b12')
HOLE = srgb('#070504')
RED = srgb('#7c2f22')
IRON = srgb('#2b2b30')
WOOD = srgb('#3a2616')


def lerp(a, b, t):
    return a + (b - a) * t


def shade(color, amount):
    return color[None, None, :] * amount[..., None]


def y_at(rings, V):
    return np.interp(V, ring_vs(rings), [r['c'].y for r in rings])


def cloth(U, V, base, seed=0, folds=1.0, period=8):
    """Tecido: trama fina, manchas largas e vincos pintados (Perlin fBm, sem emenda em u)."""
    grain = perlin2(U * 64, V * 64, (64, None), seed)
    drape = fbm2(U * period / 2, V * 2.2, 3, (period // 2, None), seed + 3)
    blot = fbm2(U * period, V * 9, 3, (period, None), seed + 5)
    return shade(base, 0.96 + 0.30 * drape * folds + 0.08 * blot + 0.04 * grain)


def wrinkles(U, y, y0, width, freq=260.0, seed=0, strength=0.22):
    """Vincos horizontais pintados numa articulação (cotovelo, joelho, cintura). Devolve um fator."""
    wobble = 2.5 * perlin2(U * 5, y * 30, (5, None), seed)
    lines = (0.5 + 0.5 * np.sin((y - y0) * freq + wobble)) ** 3
    return 1 - strength * lines * band(y, y0, width, width)


def wraps(U, along, turns_per_m=30.0, seed=0):
    """Faixas enroladas: cada volta fica mais clara numa borda e tem uma linha escura na outra."""
    f = np.mod(along * turns_per_m + U, 1.0)
    grain = perlin2(U * 32, along * 160, (32, None), seed)
    return shade(WRAP, 0.74 + 0.40 * f + 0.08 * grain - 0.50 * (1 - smoothstep(0.0, 0.16, f)))


def wrapped_distance(U, u_line):
    return np.abs(np.mod(U - u_line + 0.5, 1.0) - 0.5)


# ---------- anéis de cada parte ----------
def skirt(amount):
    """A barra do casaco acompanha um pouco as coxas, para não ser atravessada ao andar."""
    def weights(p):
        side = max(0.0, min(1.0, (abs(p.x) - 0.02) / 0.08)) * amount
        return {'hips': 1 - side, ('thigh_L' if p.x > 0 else 'thigh_R'): side}
    return weights


TORSO = [
    ring((0, 0.845, 0.004), 0.166, 0.118, skirt(0.6), rz_back=0.124),
    ring((0, 0.900, 0.004), 0.164, 0.116, skirt(0.35), rz_back=0.124),
    ring((0, 0.975, 0.002), 0.152, 0.108, {'hips': 1}, rz_back=0.114),
    ring((0, 1.030, 0.000), 0.134, 0.098, {'hips': 0.5, 'spine': 0.5}, rz_back=0.096),
    ring((0, 1.092, 0.000), 0.130, 0.096, {'spine': 1}, rz_back=0.092),
    ring((0, 1.187, 0.004), 0.146, 0.112, {'spine': 0.4, 'chest': 0.6}, rz_back=0.102),
    ring((0, 1.293, 0.006), 0.162, 0.120, {'chest': 1}, rz_back=0.108),
    ring((0, 1.378, 0.004), 0.158, 0.106, {'chest': 1}, rz_back=0.106),
    ring((0, 1.426, 0.000), 0.124, 0.084, {'chest': 1}, rz_back=0.090),
    ring((0, 1.458, 0.000), 0.060, 0.060, {'chest': 0.5, 'neck': 0.5}, rz_back=0.062),
]

# Faixa de cintura, um pouco por fora do casaco
SASH_RINGS = [
    ring((0, 0.978, 0.002), 0.157, 0.113, {'hips': 1}, rz_back=0.119),
    ring((0, 1.030, 0.000), 0.141, 0.105, {'hips': 0.5, 'spine': 0.5}, rz_back=0.103),
    ring((0, 1.082, 0.000), 0.137, 0.103, {'spine': 1}, rz_back=0.099),
]
# O nó e as duas pontas caídas, na frente do quadril esquerdo
TAIL = [
    ring((0.070, 1.040, 0.100), 0.026, 0.016, {'hips': 1}),
    ring((0.076, 0.990, 0.114), 0.030, 0.010, {'hips': 1}),
    ring((0.082, 0.900, 0.122), 0.034, 0.007, {'hips': 0.7, 'thigh_L': 0.3}),
    ring((0.086, 0.820, 0.118), 0.036, 0.005, {'hips': 0.5, 'thigh_L': 0.5}),
]

LEG = [
    ring((LX, 0.955, 0), 0.082, 0.096, {'thigh_L': 1}),
    ring((LX, 0.850, 0), 0.086, 0.100, {'thigh_L': 1}),
    ring((LX, 0.700, 0.002), 0.082, 0.092, {'thigh_L': 1}),
    ring((LX, 0.565, 0.004), 0.072, 0.080, {'thigh_L': 0.75, 'shin_L': 0.25}),
    ring((LX, 0.490, 0.006), 0.065, 0.075, {'thigh_L': 0.5, 'shin_L': 0.5}, rz_back=0.069),
    ring((LX, 0.425, 0.004), 0.068, 0.072, {'thigh_L': 0.2, 'shin_L': 0.8}),
    ring((LX, 0.385, 0.002), 0.072, 0.076, {'shin_L': 1}),                      # a calça folgada acaba aqui
    ring((LX, 0.356, 0.000), 0.054, 0.056, {'shin_L': 1}, rz_back=0.060),
    ring((LX, 0.245, -0.004), 0.052, 0.050, {'shin_L': 1}, rz_back=0.066),      # panturrilha
    ring((LX, 0.128, 0.000), 0.039, 0.041, {'shin_L': 1}),
    ring((LX, 0.075, 0.002), 0.037, 0.043, {'shin_L': 0.5, 'foot_L': 0.5}),
]
PANTS_END = 0.356

UP = (0, 1, 0)
FOOT = [
    ring((LX, 0.036, -0.062), 0.028, 0.032, {'foot_L': 1}, f_axis=UP),
    ring((LX, 0.049, -0.021), 0.040, 0.049, {'foot_L': 1}, f_axis=UP),
    ring((LX, 0.039, 0.053), 0.047, 0.039, {'foot_L': 1}, f_axis=UP),
    ring((LX, 0.029, 0.127), 0.050, 0.029, {'foot_L': 1}, f_axis=UP),
    ring((LX, 0.019, 0.182), 0.038, 0.019, {'foot_L': 1}, f_axis=UP),
]

ARM = [
    ring((AX - 0.030, 1.424, 0), 0.012, 0.020, {'chest': 0.6, 'upperArm_L': 0.4}),
    ring((AX - 0.016, 1.413, 0), 0.032, 0.043, {'chest': 0.3, 'upperArm_L': 0.7}),
    ring((AX - 0.004, 1.386, 0), 0.046, 0.054, {'chest': 0.1, 'upperArm_L': 0.9}),
    ring((AX, 1.330, 0), 0.050, 0.056, {'upperArm_L': 1}),
    ring((AX, 1.225, 0), 0.044, 0.050, {'upperArm_L': 1}),
    ring((AX, 1.142, 0), 0.041, 0.045, {'upperArm_L': 0.7, 'forearm_L': 0.3}),
    ring((AX, 1.115, 0), 0.040, 0.043, {'upperArm_L': 0.5, 'forearm_L': 0.5}),
    ring((AX, 1.083, 0), 0.041, 0.044, {'upperArm_L': 0.2, 'forearm_L': 0.8}),
    ring((AX, 1.025, 0), 0.043, 0.045, {'forearm_L': 1}),                        # boca da manga
    ring((AX, 1.010, 0), 0.036, 0.038, {'forearm_L': 1}),
    ring((AX, 0.915, 0), 0.030, 0.032, {'forearm_L': 1}),
    ring((AX, 0.855, 0), 0.026, 0.029, {'forearm_L': 0.5, 'hand_L': 0.5}),
]
SLEEVE_END = 1.015

HAND = [
    ring((AX, 0.855, 0.000), 0.024, 0.030, {'hand_L': 1}),
    ring((AX, 0.812, 0.004), 0.022, 0.043, {'hand_L': 1}),
    ring((AX, 0.768, 0.008), 0.021, 0.046, {'hand_L': 1}),
    ring((AX, 0.712, 0.012), 0.016, 0.040, {'hand_L': 1}),
    ring((AX, 0.672, 0.016), 0.011, 0.028, {'hand_L': 1}),
]
THUMB = [
    ring((AX - 0.004, 0.816, 0.038), 0.014, 0.014, {'hand_L': 1}),
    ring((AX - 0.008, 0.781, 0.059), 0.013, 0.013, {'hand_L': 1}),
    ring((AX - 0.010, 0.749, 0.066), 0.008, 0.008, {'hand_L': 1}),
]

HZ = 0.010  # a cabeça fica um pouco à frente do pescoço
HEAD = [
    ring((0, 1.440, 0.000), 0.055, 0.058, {'neck': 1}),
    ring((0, 1.483, HZ * 0.5), 0.064, 0.070, {'neck': 0.5, 'head': 0.5}, rz_back=0.068),
    ring((0, 1.509, HZ), 0.072, 0.088, {'head': 1}, rz_back=0.083),
    ring((0, 1.541, HZ), 0.078, 0.094, {'head': 1}, rz_back=0.095),
    ring((0, 1.578, HZ), 0.082, 0.094, {'head': 1}, rz_back=0.104),
    ring((0, 1.615, HZ), 0.084, 0.096, {'head': 1}, rz_back=0.106),
    ring((0, 1.652, HZ), 0.078, 0.090, {'head': 1}, rz_back=0.098),
    ring((0, 1.684, HZ), 0.054, 0.061, {'head': 1}, rz_back=0.068),
    ring((0, 1.700, HZ), 0.024, 0.027, {'head': 1}),
]

# A gola do capuz, caída sobre os ombros
COWL = [
    ring((0, 1.502, 0.004), 0.074, 0.084, {'neck': 1}, rz_back=0.082),
    ring((0, 1.474, 0.004), 0.098, 0.098, {'chest': 0.5, 'neck': 0.5}, rz_back=0.096),
    ring((0, 1.446, 0.004), 0.126, 0.102, {'chest': 1}, rz_back=0.102),
    ring((0, 1.416, 0.004), 0.146, 0.108, {'chest': 1}, rz_back=0.110),
]

# A máscara: anéis de trás para a frente (o loft anda em +z). Do 2º ao 3º anel fica a placa do rosto,
# onde estão os olhos; do 3º em diante, o focinho; o último anel é o nariz.
MASK_Y = 1.575
MASK_RX, MASK_RY = 0.090, 0.081   # mais larga que alta: a cara chata da lontra
MASK = [
    ring((0, MASK_Y, 0.070), 0.066, 0.066, {'head': 1}, f_axis=UP),
    ring((0, MASK_Y, 0.102), MASK_RX, MASK_RY, {'head': 1}, f_axis=UP),
    ring((0, MASK_Y - 0.001, 0.118), 0.077, 0.069, {'head': 1}, f_axis=UP),
    ring((0, 1.551, 0.127), 0.060, 0.036, {'head': 1}, f_axis=UP),
    ring((0, 1.549, 0.160), 0.048, 0.028, {'head': 1}, f_axis=UP),
    ring((0, 1.558, 0.171), 0.021, 0.013, {'head': 1}, f_axis=UP),
]
EYE_X, EYE_Y = 0.033, 1.603
# Orelhas pequenas e redondas, baixas, nos cantos de cima
EAR = [
    ring((0.070, 1.628, 0.084), 0.013, 0.013, {'head': 1}, f_axis=UP),
    ring((0.075, 1.634, 0.104), 0.019, 0.019, {'head': 1}, f_axis=UP),
    ring((0.075, 1.634, 0.110), 0.011, 0.011, {'head': 1}, f_axis=UP),
]


def tanto_rings():
    """Tantō atravessado atrás da cintura: cabo para o lado direito dele, ponta para o quadril esquerdo."""
    pommel = Vector((-0.195, 1.100, -0.120))
    tip = Vector((0.145, 0.948, -0.140))
    d = (tip - pommel).normalized()
    back = Vector((0, 0, -1))
    side = d.cross(back).normalized()
    w = {'hips': 1}

    def at(dist, rx, rz):
        return ring(pommel + d * dist, rx, rz, w, u_axis=side, f_axis=back)

    return [
        at(0.000, 0.015, 0.012),   # pomo
        at(0.010, 0.020, 0.015),
        at(0.125, 0.019, 0.014),   # fim do cabo
        at(0.128, 0.032, 0.024),   # guarda
        at(0.137, 0.032, 0.024),
        at(0.140, 0.024, 0.016),   # boca da bainha
        at(0.330, 0.021, 0.014),
        at(0.372, 0.012, 0.008),   # ponta
    ]


TANTO = tanto_rings()


# ---------- pintura ----------
def paint_torso(U, V):
    y = y_at(TORSO, V)
    col = cloth(U, V, CLOTH, seed=1)

    # Sombra pintada: debaixo dos braços, sob o peito e na cintura
    underarm = np.maximum(band(U, 0.25, 0.06, 0.05), band(U, 0.75, 0.06, 0.05))
    underarm = underarm * smoothstep(1.10, 1.25, y) * (1 - smoothstep(1.38, 1.44, y))
    col = col * (1 - 0.32 * underarm[..., None])
    col = col * (1 - 0.12 * (band(y, 1.20, 0.03, 0.03) * band(U, 0.5, 0.16, 0.08))[..., None])
    col = col * wrinkles(U, y, 1.11, 0.03, 240, seed=3)[..., None]
    col = col * wrinkles(U, y, 0.95, 0.03, 200, seed=4, strength=0.15)[..., None]
    col = col * (1 - 0.30 * smoothstep(1.39, 1.44, y))[..., None]   # sombra da gola do capuz

    # Gola cruzada do casaco: o lado esquerdo dele passa por cima
    lap1 = lerp(0.455, 0.585, (y - 1.06) / 0.39)
    lap2 = lerp(0.53, 0.415, (y - 1.145) / 0.31)
    upper = smoothstep(1.075, 1.085, y) * (1 - smoothstep(1.452, 1.458, y))
    opening = (U > lap2) & (U < lap1) & (y > 1.212) & (y < 1.456)
    # por baixo, uma malha escura
    net = 0.75 + 0.35 * (np.mod((U + V) * 46, 1.0) < 0.5) * (np.mod((U - V) * 46, 1.0) < 0.5)
    col = np.where(opening[..., None], shade(UNDER, net), col)
    trim = cloth(U, V, TRIM, seed=2, folds=0.4)
    col = mix(col, trim, band(U, lap2, 0.014) * upper * (y > 1.212) * (U < lap1 + 0.01))
    col = mix(col, trim, band(U, lap1, 0.016) * upper)
    col = mix(col, shade(CLOTH_DARK, np.ones_like(U) * 0.7), band(U, lap1 - 0.021, 0.004, 0.003) * upper)

    # Abaixo da faixa: a borda da aba da frente e a barra
    lower = 1 - smoothstep(0.97, 0.99, y)
    edge = lerp(0.47, 0.455, (y - 0.845) / 0.14)
    col = mix(col, trim, band(U, edge, 0.010) * lower)
    col = mix(col, shade(CLOTH_DARK, np.ones_like(U) * 0.7), band(U, edge - 0.014, 0.004, 0.003) * lower)
    col = mix(col, trim, 1 - smoothstep(0.852, 0.860, y))
    col = col * (1 - 0.25 * band(y, 0.866, 0.004, 0.003)[..., None])
    # Sombra que a faixa de cintura deixa logo abaixo e acima
    col = col * (1 - 0.30 * band(y, 0.966, 0.010, 0.010))[..., None]
    col = col * (1 - 0.25 * band(y, 1.094, 0.010, 0.010))[..., None]
    return col


def paint_sash(U, V):
    """Faixa de cintura: pano ocre dado em três voltas, mais escuro nas bordas."""
    turns = np.mod(V * 3 + 0.35 * U, 1.0)
    weave = perlin2(U * 96, V * 24, (96, None), 21)
    amount = 0.80 + 0.22 * turns + 0.14 * fbm2(U * 8, V * 3, 3, (8, None), 22) + 0.05 * weave
    col = shade(SASH, amount)
    col = mix(col, SASH_DARK, (1 - smoothstep(0.0, 0.14, turns)) * 0.8)
    edge = np.minimum(V, 1 - V)
    return col * (0.70 + 0.30 * smoothstep(0.0, 0.14, edge))[..., None]


def paint_tail(U, V):
    """As pontas caídas da faixa: o nó em cima, duas tiras e a franja embaixo."""
    amount = 0.85 + 0.18 * fbm2(U * 4, V * 4, 3, (4, None), 25) + 0.10 * np.sin(V * 40)
    col = shade(SASH, amount)
    col = mix(col, SASH_DARK, band(U, 0.5, 0.03, 0.03) * 0.8)                       # entre as duas tiras
    col = mix(col, SASH_DARK, (1 - smoothstep(0.10, 0.20, V)) * 0.5)                 # o nó
    fringe = smoothstep(0.88, 0.92, V) * (np.mod(U * 16, 1.0) < 0.45)
    return mix(col, SASH_DARK, fringe * 0.8)


def paint_leg(U, V):
    y = y_at(LEG, V)
    pants = cloth(U, V, CLOTH, seed=11, folds=1.3)
    pants = pants * (1 - 0.34 * band(y, 0.372, 0.024, 0.03))[..., None]   # sombra onde a calça dobra
    pants = pants * wrinkles(U, y, 0.50, 0.05, 230, seed=13)[..., None]
    pants = pants * wrinkles(U, y, 0.85, 0.04, 180, seed=14, strength=0.14)[..., None]
    # a parte de dentro das coxas fica na sombra
    inner = band(U, 0.25, 0.07, 0.06) * smoothstep(0.55, 0.75, y)
    pants = pants * (1 - 0.22 * inner)[..., None]
    col = mix(pants, wraps(U, y, 30.0, seed=12), 1 - smoothstep(PANTS_END - 0.004, PANTS_END + 0.004, y))
    col = mix(col, shade(WRAP, np.ones_like(U) * 1.30), band(y, PANTS_END - 0.008, 0.006, 0.003))  # amarra no topo
    return col


def paint_arm(U, V):
    y = y_at(ARM, V)
    sleeve = cloth(U, V, CLOTH, seed=31)
    sleeve = sleeve * (1 - 0.30 * band(y, SLEEVE_END + 0.012, 0.016, 0.02))[..., None]
    sleeve = sleeve * wrinkles(U, y, 1.12, 0.04, 260, seed=33)[..., None]
    sleeve = sleeve * wrinkles(U, y, 1.35, 0.03, 220, seed=34, strength=0.14)[..., None]
    sleeve = sleeve * (1 - 0.25 * smoothstep(1.39, 1.44, y))[..., None]
    return mix(sleeve, wraps(U, y, 36.0, seed=32), 1 - smoothstep(SLEEVE_END - 0.004, SLEEVE_END + 0.004, y))


def paint_hand(U, V):
    glove = shade(WRAP, 0.85 + 0.2 * fbm2(U * 8, V * 8, 3, (8, None), 41) - 0.18 * (np.mod(V * 14, 1.0) < 0.2))
    skin = shade(SKIN, 0.95 + 0.08 * fbm2(U * 6, V * 6, 3, (6, None), 42))
    fingers = np.zeros_like(U)
    for u_line in (0.125, 0.25, 0.375, 0.625, 0.75, 0.875):
        fingers = np.maximum(fingers, band(U, u_line, 0.014, 0.012))
    skin = mix(skin, SKIN_DARK, fingers * smoothstep(0.58, 0.66, V) * 0.8)
    col = mix(glove, skin, smoothstep(0.50, 0.54, V))
    return col * (1 - 0.3 * band(V, 0.52, 0.016, 0.014))[..., None]


def paint_foot(U, V):
    top = np.abs(U - 0.5)   # 0 = peito do pé, 0,5 = sola
    tabi = cloth(U, V, CLOTH_DARK, seed=51, folds=0.5)
    sole = shade(STRAW, 0.8 + 0.2 * np.sin(V * 90) * 0.5 + 0.1 * perlin2(U * 16, V * 16, (16, None), 52))
    col = mix(tabi, sole, smoothstep(0.33, 0.37, top))
    rope = shade(STRAW, 0.85 + 0.25 * np.sin((U + V) * 80))
    upper = 1 - smoothstep(0.35, 0.38, top)
    thong = band(U, 0.5 - 0.05 * (V - 0.45), 0.030, 0.012) * smoothstep(0.44, 0.48, V) * (1 - smoothstep(0.84, 0.9, V))
    straps = np.maximum(band(V, 0.45, 0.036, 0.012), band(V, 0.14, 0.034, 0.012))
    col = mix(col, rope, np.maximum(straps, thong) * upper)
    return col * (1 - 0.5 * band(U, 0.45, 0.012, 0.008) * smoothstep(0.84, 0.9, V))[..., None]  # dedo separado


def paint_hood(U, V):
    y = y_at(HEAD, V)
    du = np.abs(U - 0.5)
    col = cloth(U, V, CLOTH, seed=61, folds=0.8, period=4)
    # Atrás da máscara fica tudo no escuro
    behind = (1 - smoothstep(0.18, 0.26, du)) * smoothstep(1.47, 1.50, y) * (1 - smoothstep(1.66, 1.69, y))
    col = mix(col, UNDER, behind * 0.85)
    # Costura do capuz, do alto até a nuca
    col = col * (1 - 0.25 * band(wrapped_distance(U, 0.0), 0.0, 0.012, 0.010))[..., None]
    # O cordão que prende a máscara, com o nó atrás
    cord = band(y, 1.612, 0.006, 0.004) * smoothstep(0.16, 0.20, du)
    col = mix(col, shade(SASH, 0.8 + 0.3 * (np.mod(U * 40, 1.0) < 0.5)), cord)
    knot = np.exp(-((wrapped_distance(U, 0.0) / 0.035) ** 2) - (((y - 1.606) / 0.014) ** 2))
    col = mix(col, SASH_DARK, smoothstep(0.4, 0.7, knot))
    # Vincos no pescoço
    col = col * wrinkles(U, y, 1.47, 0.03, 300, seed=63, strength=0.25)[..., None]
    return col


def paint_cowl(U, V):
    col = cloth(U, V, CLOTH, seed=71, folds=1.2, period=8) * 1.08
    col = mix(col, cloth(U, V, TRIM, seed=72, folds=0.4), smoothstep(0.82, 0.90, V))      # a barra
    col = col * (1 - 0.35 * (1 - smoothstep(0.0, 0.25, V)))[..., None]                   # junto ao pescoço
    return col


def mask_xy(U, V):
    """Posição (x, y) de cada ponto da textura da máscara, vista de frente, e a sua profundidade."""
    vs = ring_vs(MASK)
    th = 2 * np.pi * U + np.pi
    rx = np.interp(V, vs, [r['rx'] for r in MASK])
    ry = np.interp(V, vs, [r['rz'] for r in MASK])
    cy = np.interp(V, vs, [r['c'].y for r in MASK])
    return rx * np.sin(th), cy + ry * np.cos(th), vs


def paint_mask(U, V):
    x, y, vs = mask_xy(U, V)
    ax = np.abs(x)
    snout = smoothstep(vs[3] - 0.02, vs[3], V)   # 1 do focinho em diante

    # Madeira laqueada cor de marfim, com veios e desgaste
    veins = perlin2(x * 260, y * 45, seed=81)
    blot = fbm2(x * 40, y * 40, 3, seed=82)
    col = shade(IVORY, 0.95 + 0.07 * blot + 0.035 * veins)
    r = np.hypot(x / MASK_RX, (y - MASK_Y) / MASK_RY)
    col = mix(col, IVORY_OLD, smoothstep(0.62, 1.0, r) * 0.55 * (1 - snout))
    col = mix(col, IVORY_OLD, smoothstep(0.50, 0.75, fbm2(x * 70, y * 70, 2, seed=83)) * 0.30)

    # O alto da cabeça da lontra: pelo castanho pintado, numa curva suave que desce pelos lados
    brow = y - (1.622 - 4.0 * ax * ax)
    fur = shade(FUR, 0.9 + 0.2 * perlin2(x * 300, y * 80, seed=84))
    col = mix(col, fur, smoothstep(-0.005, 0.005, brow) * (1 - snout) * 0.9)
    # Bochechas: um leve sombreado em volta do focinho, para ele saltar
    ring_shadow = np.exp(-((np.hypot(x / 0.068, (y - 1.551) / 0.044) - 1.0) / 0.16) ** 2) * (1 - snout)
    col = col * (1 - 0.22 * ring_shadow)[..., None]

    # Olhos: buracos escuros pequenos e redondos, perto do focinho, com um contorno fino
    for s in (-1, 1):
        ex = (x - s * EYE_X) / 0.0115
        ey = (y - EYE_Y) / 0.0090 - 0.15 * ex * s
        e = ex ** 2 + ey ** 2
        col = mix(col, RED, (1 - smoothstep(1.35, 1.75, e)) * (1 - snout) * 0.85)
        col = mix(col, HOLE, (1 - smoothstep(0.85, 1.15, e)) * (1 - snout))

    # Focinho: mais claro em cima, nariz escuro largo, risco da boca e pintas dos bigodes
    col = mix(col, IVORY * 1.06, snout * smoothstep(1.540, 1.570, y) * 0.5)
    col = mix(col, IVORY_OLD, snout * (1 - smoothstep(1.520, 1.538, y)) * 0.6)
    front = smoothstep(vs[4] - 0.03, vs[4], V)
    # nariz largo, em forma de coração achatado
    nose = np.hypot(x / 0.026, (y - 1.561 - 0.10 * ax) / 0.0145)
    col = mix(col, srgb('#1a1210'), (1 - smoothstep(0.85, 1.05, nose)) * front)
    col = mix(col, srgb('#6a5a50'), np.exp(-((x + 0.006) / 0.007) ** 2 - ((y - 1.568) / 0.003) ** 2) * front * 0.7)
    mouth = band(ax, 0.0, 0.0022, 0.0015) * (y < 1.550) * (y > 1.535)
    mouth = np.maximum(mouth, band(y, 1.533 + 0.38 * ax - 5.0 * ax * ax, 0.0020, 0.0015) * (ax < 0.040))
    col = mix(col, LACQUER, mouth * snout)
    for dx, dy in ((0.020, 1.5455), (0.031, 1.551), (0.030, 1.5405), (0.040, 1.546)):
        col = mix(col, LACQUER, (1 - smoothstep(0.0016, 0.0032, np.hypot(ax - dx, y - dy))) * snout)

    # Bigodes pintados: três riscos de cada lado, abrindo do focinho para fora
    for slope, y0 in ((0.40, 1.557), (0.04, 1.549), (-0.36, 1.541)):
        line = band(y, y0 + slope * (ax - 0.054), 0.0017, 0.0014)
        col = mix(col, LACQUER, line * smoothstep(0.054, 0.060, ax) * (1 - smoothstep(0.078, 0.086, ax)) * 0.9)

    # A borda e o lado da máscara: laca escura
    side = 1 - smoothstep(vs[1] - 0.05, vs[1] - 0.005, V)
    col = mix(col, LACQUER, side)
    return col


def paint_ear(U, V):
    col = shade(IVORY, 0.92 + 0.08 * perlin2(U * 8, V * 8, (8, None), 91))
    col = mix(col, FUR, 0.55)                                             # orelha castanha, como o alto da cabeça
    col = mix(col, LACQUER, 1 - smoothstep(0.10, 0.45, V))                # o lado de trás, escuro
    return mix(col, srgb('#3a2418'), smoothstep(0.86, 0.96, V))           # o miolo da orelha


def paint_blade(U, V):
    vs = ring_vs(TANTO)
    handle_end, guard_end = vs[2], vs[5]
    grain = perlin2(U * 12, V * 60, (12, None), 95)
    a = np.mod(U * 2 + V * 9, 1.0)
    b = np.mod(U * 2 - V * 9, 1.0)
    diamonds = (np.abs(a - 0.5) < 0.17) & (np.abs(b - 0.5) < 0.17)
    handle = np.where(diamonds[..., None], shade(srgb('#cfc6a6'), 0.9 + 0.1 * grain), shade(SASH_DARK, 0.9 + 0.5 * np.abs(a - 0.5)))
    handle = mix(handle, shade(IRON, 1.2 + 0.2 * grain), 1 - smoothstep(vs[1] - 0.01, vs[1], V))
    scabbard = shade(WOOD, 1 + 0.2 * grain) + 0.14 * band(U, 0.62, 0.04, 0.06)[..., None]   # brilho pintado da laca
    scabbard = mix(scabbard, shade(SASH, 0.8 + 0.4 * np.mod(U * 6 + V * 40, 1.0)), band(V, guard_end + 0.09, 0.03, 0.008))
    scabbard = mix(scabbard, shade(IRON, 1.3 + 0.2 * grain), smoothstep(vs[6] - 0.02, vs[6], V))
    col = np.where((V < handle_end)[..., None], handle, scabbard)
    guard = shade(IRON, 1.2 + 0.3 * grain)
    return np.where(((V >= handle_end) & (V <= guard_end))[..., None], guard, col)


def paint_texture(path):
    canvas = Canvas(TEX, fill='#40382f')
    canvas.paint(RECT['torso'], paint_torso)
    canvas.paint(RECT['mask'], paint_mask)
    canvas.paint(RECT['leg'], paint_leg)
    canvas.paint(RECT['arm'], paint_arm)
    canvas.paint(RECT['hood'], paint_hood)
    canvas.paint(RECT['sash'], paint_sash)
    canvas.paint(RECT['cowl'], paint_cowl)
    canvas.paint(RECT['foot'], paint_foot)
    canvas.paint(RECT['hand'], paint_hand)
    canvas.paint(RECT['blade'], paint_blade)
    canvas.paint(RECT['ear'], paint_ear)
    canvas.paint(RECT['tail'], paint_tail)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('kawauso', path)


# ---------- malha ----------
def build_mesh():
    body = MeshBuilder()
    body.loft(TORSO, RECT['torso'], segments=14)
    body.loft(SASH_RINGS, RECT['sash'], segments=14)
    body.loft(TAIL, RECT['tail'], segments=4, cap_start=True, cap_end=True)
    body.loft(HEAD, RECT['hood'], segments=14, cap_end=True)
    body.loft(COWL, RECT['cowl'], segments=12)
    body.loft(MASK, RECT['mask'], segments=16, cap_end=True)
    body.loft(TANTO, RECT['blade'], segments=6, cap_start=True, cap_end=True)

    ears = MeshBuilder()
    ears.loft(EAR, RECT['ear'], segments=7, cap_end=True)
    body.both_sides(ears)

    limbs = MeshBuilder()
    limbs.loft(LEG, RECT['leg'], segments=10)
    limbs.loft(FOOT, RECT['foot'], segments=8, cap_start=True, cap_end=True)
    limbs.loft(ARM, RECT['arm'], segments=10, cap_start=True)
    limbs.loft(HAND, RECT['hand'], segments=8, cap_end=True)
    limbs.loft(THUMB, RECT['hand'], segments=5, cap_end=True)
    body.both_sides(limbs)
    return body


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'kawauso.png'))
    character.finish(
        'kawauso', build_mesh, BONES, image, tris=(1500, 2500), tex=TEX,
        face=(0, 1.585, 0.10), measures={'eyes': EYE_Y, 'shoulder': 1.40},
    )


main()
