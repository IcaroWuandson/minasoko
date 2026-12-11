"""
Funayūrei, o fantasma de afogado que paira sobre a água do lago e pede uma concha para encher o
barco. Visual retrô realista (era PS2): figura adulta de 1,65 m, magra, um pouco curvada. Quimono
fúnebre branco (kyōkatabira) encharcado e encardido, fechado ao contrário (lado direito por cima,
como se veste um morto), mangas largas e caídas, pano triangular de morto na testa (tenkan), cabelo
preto, comprido e molhado, pele lívida. Na mão direita, a concha de cabo comprido (hishaku).

Não tem pés: o quimono afina para baixo e termina numa barra rasgada, recortada pelo alfa da
textura (o jogo o faz flutuar). Os ossos das pernas existem, escondidos dentro do quimono, e puxam
um pouco a saia. A concha é presa só ao osso `weapon`, filho de `hand_R`.

Rodar:  blender -b -P tools/blender/build-funayurei.py
Gera:   assets-src/funayurei.blend, assets-src/textures/funayurei.png, docs/previews/funayurei.png,
        frontend/public/assets/models/funayurei.glb, frontend/src/data/funayurei-skeleton.json

Espaço do jogo: x = direita do mundo (lado ESQUERDO dele), y = cima, z = frente dele. Metros.
"""
import math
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

AX = 0.166   # centro do braço esquerdo
AZ = 0.028   # os ombros ficam um pouco à frente (ele é curvado)
LX = 0.085   # centro da perna esquerda (só osso)
HZ = 0.058   # a cabeça pende para a frente do pescoço
EYE_Y = 1.510

# A concha: o cabo passa pela palma da mão direita, apontando para a frente e para baixo
GRIP = (-(AX - 0.018), 0.772, AZ + 0.010)

BONES = character.mirror_bones([
    ('hips', None, (0, 0.92, 0)),
    ('spine', 'hips', (0, 1.00, 0)),
    ('chest', 'spine', (0, 1.14, 0.008)),
    ('neck', 'chest', (0, 1.39, 0.038)),
    ('head', 'neck', (0, 1.45, 0.048)),
    ('upperArm_L', 'chest', (AX, 1.34, AZ)),
    ('forearm_L', 'upperArm_L', (AX, 1.08, AZ)),
    ('hand_L', 'forearm_L', (AX, 0.85, AZ)),
    ('thigh_L', 'hips', (LX, 0.88, 0)),
    ('shin_L', 'thigh_L', (LX, 0.47, 0)),
    ('foot_L', 'shin_L', (LX, 0.08, 0)),
]) + [('weapon', 'hand_R', GRIP)]

# ---------- atlas (u0, v0, u1, v1) ----------
RECT = {
    'body': (0.0, 0.0, 0.375, 1.0),
    'head': (0.375, 0.5, 0.875, 1.0),
    'hair': (0.375, 0.0, 0.75, 0.5),
    'sleeve': (0.75, 0.0, 1.0, 0.5),
    'hand': (0.875, 0.875, 1.0, 1.0),
    'skin': (0.875, 0.75, 1.0, 0.875),
    'wood': (0.875, 0.5625, 1.0, 0.75),
    'tenkan': (0.875, 0.5, 1.0, 0.5625),
}

# ---------- cores ----------
KIMONO = srgb('#adb5b6')
KIMONO_SHADE = srgb('#7f8a90')
WET = srgb('#56636c')
GRIME = srgb('#7d7c68')
CORD = srgb('#9a9f9b')
TENKAN = srgb('#d2d5cf')
SKIN = srgb('#a1a99e')
SKIN_DARK = srgb('#56625a')
SOCKET = srgb('#2b302f')
LIPS = srgb('#676574')
HAIR = srgb('#0d0f12')
HAIR_SHEEN = srgb('#3a4450')
WOOD = srgb('#6c5a43')
WOOD_DARK = srgb('#33291f')


def lerp(a, b, t):
    return a + (b - a) * t


def shade(color, amount):
    return color[None, None, :] * amount[..., None]


def y_at(rings, V):
    return np.interp(V, ring_vs(rings), [r['c'].y for r in rings])


def cloth(U, V, base, seed=0, folds=1.0, period=8):
    """Pano molhado: trama fina, manchas largas e dobras verticais que escorrem (sem emenda em u)."""
    grain = perlin2(U * 64, V * 96, (64, None), seed)
    drape = fbm2(U * period, V * 1.6, 3, (period, None), seed + 3)
    blot = fbm2(U * period, V * 9, 3, (period, None), seed + 5)
    return shade(base, 0.95 + 0.30 * drape * folds + 0.07 * blot + 0.03 * grain)


# ---------- anéis ----------
def skirt(amount):
    """A saia acompanha um pouco as coxas (como a barra do gi da Nagi), para balançar na passada."""
    def weights(p):
        side = max(0.0, min(1.0, (abs(p.x) - 0.02) / 0.08)) * amount
        return {'hips': 1 - side, ('thigh_L' if p.x > 0 else 'thigh_R'): side}
    return weights


# O quimono inteiro, da barra (y = 0) ao pescoço. Abaixo do quadril não há corpo: só o pano afinando.
BODY = [
    ring((0, 0.000, 0.000), 0.078, 0.056, skirt(0.5)),
    ring((0, 0.100, 0.000), 0.094, 0.068, skirt(0.5)),
    ring((0, 0.240, 0.000), 0.110, 0.080, skirt(0.5)),
    ring((0, 0.420, 0.002), 0.126, 0.092, skirt(0.5), rz_back=0.096),
    ring((0, 0.600, 0.004), 0.138, 0.100, skirt(0.5), rz_back=0.106),
    ring((0, 0.760, 0.004), 0.138, 0.102, skirt(0.45), rz_back=0.112),
    ring((0, 0.860, 0.004), 0.139, 0.102, skirt(0.3), rz_back=0.112),
    ring((0, 0.930, 0.002), 0.136, 0.098, {'hips': 1}, rz_back=0.106),
    ring((0, 0.990, 0.000), 0.124, 0.090, {'hips': 0.5, 'spine': 0.5}, rz_back=0.088),
    ring((0, 1.045, 0.000), 0.116, 0.086, {'spine': 1}, rz_back=0.082),
    ring((0, 1.140, 0.008), 0.128, 0.098, {'spine': 0.4, 'chest': 0.6}, rz_back=0.090),
    ring((0, 1.240, 0.018), 0.142, 0.104, {'chest': 1}, rz_back=0.098),
    ring((0, 1.315, 0.028), 0.148, 0.096, {'chest': 1}, rz_back=0.098),
    ring((0, 1.362, 0.034), 0.108, 0.076, {'chest': 1}, rz_back=0.084),
    ring((0, 1.398, 0.040), 0.050, 0.052, {'chest': 0.5, 'neck': 0.5}, rz_back=0.056),
]


def nose(a):
    return 1 + 0.13 * math.exp(-(a / 0.30) ** 2)


HEAD = [
    ring((0, 1.380, 0.038), 0.040, 0.044, {'neck': 1}),
    ring((0, 1.418, 0.046), 0.041, 0.050, {'neck': 0.5, 'head': 0.5}, rz_back=0.058),
    ring((0, 1.437, HZ), 0.034, 0.073, {'head': 1}, rz_back=0.072),
    ring((0, 1.458, HZ), 0.053, 0.084, {'head': 1}, rz_back=0.084),
    ring((0, 1.482, HZ), 0.064, 0.088, {'head': 1}, rz_back=0.092, mod=nose),
    ring((0, 1.512, HZ), 0.073, 0.089, {'head': 1}, rz_back=0.098),
    ring((0, 1.546, HZ), 0.075, 0.092, {'head': 1}, rz_back=0.100),
    ring((0, 1.580, HZ), 0.070, 0.085, {'head': 1}, rz_back=0.092),
    ring((0, 1.610, HZ), 0.050, 0.058, {'head': 1}, rz_back=0.064),
    ring((0, 1.625, HZ), 0.022, 0.026, {'head': 1}),
]

# O cabelo: um tubo que desce do alto da cabeça até a cintura, colado ao corpo. O alfa abre a
# janela do rosto e recorta as pontas; nos ombros o tubo passa por dentro do quimono.
HAIR_RINGS = [
    ring((0, 1.642, HZ), 0.024, 0.028, {'head': 1}),
    ring((0, 1.629, HZ), 0.055, 0.063, {'head': 1}, rz_back=0.069),
    ring((0, 1.598, HZ), 0.077, 0.092, {'head': 1}, rz_back=0.099),
    ring((0, 1.555, HZ), 0.082, 0.099, {'head': 1}, rz_back=0.107),
    ring((0, 1.500, HZ), 0.083, 0.098, {'head': 1}, rz_back=0.106),
    ring((0, 1.440, 0.052), 0.082, 0.094, {'head': 0.6, 'neck': 0.4}, rz_back=0.100),
    ring((0, 1.385, 0.040), 0.090, 0.094, {'neck': 0.4, 'chest': 0.6}, rz_back=0.098),
    ring((0, 1.300, 0.030), 0.108, 0.114, {'chest': 1}, rz_back=0.118),
    ring((0, 1.180, 0.014), 0.108, 0.118, {'chest': 1}, rz_back=0.118),
    ring((0, 1.070, 0.002), 0.098, 0.104, {'chest': 0.5, 'spine': 0.5}, rz_back=0.106),
    ring((0, 0.990, 0.000), 0.090, 0.100, {'spine': 0.7, 'hips': 0.3}, rz_back=0.108),
]

# A faixa do tenkan, amarrada em volta da cabeça por cima do cabelo
TENKAN_BAND = [
    ring((0, 1.562, HZ), 0.087, 0.104, {'head': 1}, rz_back=0.112),
    ring((0, 1.590, HZ), 0.083, 0.099, {'head': 1}, rz_back=0.106),
]

SX = AX + 0.010  # a manga pende um pouco para fora do braço
SLEEVE = [
    ring((AX - 0.050, 1.356, AZ), 0.026, 0.040, {'chest': 0.6, 'upperArm_L': 0.4}),
    ring((AX - 0.016, 1.332, AZ), 0.040, 0.054, {'chest': 0.25, 'upperArm_L': 0.75}),
    ring((AX + 0.002, 1.270, AZ), 0.043, 0.056, {'upperArm_L': 1}, rz_back=0.062),
    ring((SX, 1.170, AZ), 0.043, 0.056, {'upperArm_L': 1}, rz_back=0.076),
    ring((SX, 1.105, AZ), 0.043, 0.056, {'upperArm_L': 0.7, 'forearm_L': 0.3}, rz_back=0.086),
    ring((SX, 1.080, AZ), 0.043, 0.056, {'upperArm_L': 0.5, 'forearm_L': 0.5}, rz_back=0.090),
    ring((SX, 1.050, AZ), 0.043, 0.056, {'upperArm_L': 0.2, 'forearm_L': 0.8}, rz_back=0.096),
    ring((SX, 0.980, AZ), 0.043, 0.056, {'forearm_L': 1}, rz_back=0.110),
    ring((SX, 0.910, AZ), 0.042, 0.055, {'forearm_L': 1}, rz_back=0.122),
    ring((SX, 0.845, AZ), 0.040, 0.054, {'forearm_L': 1}, rz_back=0.128),
]

FOREARM = [
    ring((AX, 0.990, AZ), 0.026, 0.028, {'forearm_L': 1}),
    ring((AX, 0.900, AZ), 0.023, 0.025, {'forearm_L': 1}),
    ring((AX, 0.850, AZ), 0.021, 0.025, {'forearm_L': 0.5, 'hand_L': 0.5}),
]
HAND = [
    ring((AX, 0.850, AZ + 0.000), 0.019, 0.026, {'hand_L': 1}),
    ring((AX, 0.810, AZ + 0.004), 0.018, 0.038, {'hand_L': 1}),
    ring((AX, 0.770, AZ + 0.008), 0.017, 0.041, {'hand_L': 1}),
    ring((AX, 0.718, AZ + 0.012), 0.014, 0.036, {'hand_L': 1}),
    ring((AX, 0.680, AZ + 0.016), 0.009, 0.024, {'hand_L': 1}),
]
THUMB = [
    ring((AX - 0.004, 0.815, AZ + 0.034), 0.012, 0.012, {'hand_L': 1}),
    ring((AX - 0.008, 0.782, AZ + 0.054), 0.011, 0.011, {'hand_L': 1}),
    ring((AX - 0.010, 0.752, AZ + 0.060), 0.006, 0.006, {'hand_L': 1}),
]


def ladle_rings():
    """Hishaku: cabo comprido e, na ponta, o copo cilíndrico atravessado pelo cabo."""
    grip = Vector(GRIP)
    d = Vector((0, -0.5, 0.866))   # ao longo do cabo: para a frente, 30° para baixo
    n = Vector((0, 0.866, 0.5))    # a boca do copo
    w = {'weapon': 1}
    side = (1, 0, 0)
    handle = [
        ring(grip - d * 0.10, 0.010, 0.010, w, u_axis=side, f_axis=n),
        ring(grip + d * 0.44, 0.009, 0.009, w, u_axis=side, f_axis=n),
    ]
    c = grip + d * 0.47
    cup = [
        ring(c - n * 0.036, 0.041, 0.041, w, u_axis=side, f_axis=d),
        ring(c + n * 0.036, 0.043, 0.043, w, u_axis=side, f_axis=d),
        ring(c + n * 0.036, 0.036, 0.036, w, u_axis=side, f_axis=d),
        ring(c - n * 0.022, 0.034, 0.034, w, u_axis=side, f_axis=d),
    ]
    return handle, cup


LADLE_HANDLE, LADLE_CUP = ladle_rings()


# ---------- pintura ----------
def paint_body(U, V):
    y = y_at(BODY, V)
    du = np.abs(U - 0.5)
    col = cloth(U, V, KIMONO, seed=1, folds=1.0)
    # dobras que escorrem pela saia, mais fundas embaixo
    pleats = np.sin(U * np.pi * 2 * 9 + 2.2 * perlin2(U * 6, V * 3, (6, None), 2)) * 0.5 + 0.5
    col = col * (1 - 0.16 * pleats * (1 - smoothstep(0.55, 0.95, y)))[..., None]

    # Sombra pintada: debaixo dos braços, nos lados e na cintura
    sides = np.maximum(band(U, 0.25, 0.07, 0.06), band(U, 0.75, 0.07, 0.06))
    col = mix(col, KIMONO_SHADE, sides * smoothstep(0.86, 1.05, y) * (1 - smoothstep(1.30, 1.36, y)) * 0.75)
    col = mix(col, KIMONO_SHADE, smoothstep(0.30, 0.5, du) * 0.35)   # as costas, por baixo do cabelo

    # Cordão da cintura, com a sombra embaixo
    cord = band(y, 1.035, 0.016, 0.004)
    twist = 0.85 + 0.25 * (np.mod(U * 40 + y * 60, 1.0) > 0.5)
    col = mix(col, shade(CORD, twist), cord)
    col = col * (1 - 0.32 * band(y, 1.012, 0.008, 0.008))[..., None]
    col = col * (1 - 0.14 * band(y, 1.058, 0.006, 0.006))[..., None]

    # Gola cruzada ao contrário (hidari-mae): o lado DIREITO dele passa por cima, como nos mortos
    over = lerp(0.580, 0.452, (y - 1.03) / 0.37)     # a borda de cima, do pescoço à cintura
    under = lerp(0.480, 0.548, (y - 1.24) / 0.16)    # a borda de baixo
    upper = smoothstep(1.050, 1.058, y)
    opening = (U > over) & (U < under) & (y > 1.26)
    chest = shade(SKIN, 0.70 + 0.08 * fbm2(U * 12, V * 30, 3, (12, None), 6))
    chest = mix(chest, SKIN_DARK, np.clip(band(U, 0.5, 0.012, 0.02) * 0.5 + (1 - smoothstep(1.26, 1.39, y)) * 0.7, 0, 1))
    col = np.where(opening[..., None], chest, col)
    collar = shade(KIMONO, 1.04 + 0.05 * perlin2(U * 40, V * 80, (40, None), 7))
    col = mix(col, collar, band(U, under + 0.016, 0.016, 0.003) * upper * (y > 1.26) * (U > over))
    col = mix(col, collar, band(U, over - 0.018, 0.018, 0.003) * upper)
    col = mix(col, KIMONO_SHADE * 0.75, band(U, over - 0.039, 0.004, 0.003) * upper)
    col = mix(col, KIMONO_SHADE * 0.6, band(U, over + 0.003, 0.004, 0.003) * upper * (~opening))
    # Abaixo do cordão, a borda da aba da frente desce quase reta
    edge = lerp(0.590, 0.570, (1.02 - y) / 1.0)
    col = mix(col, KIMONO_SHADE * 0.8, band(U, edge, 0.005, 0.004) * (1 - smoothstep(1.01, 1.02, y)) * 0.7)

    # Encardido e a água que sobe da barra: mancha escura de contorno irregular, com a linha da maré
    col = mix(col, GRIME, smoothstep(0.0, 0.55, fbm2(U * 8, V * 14, 4, (8, None), 9)) * 0.42)
    col = mix(col, KIMONO_SHADE, smoothstep(-0.1, 0.5, fbm2(U * 4, V * 5, 3, (4, None), 10)) * 0.40)
    level = 0.50 + 0.26 * fbm2(U * 6, V * 0, 3, (6, None), 11) + 0.05 * perlin2(U * 24, V * 0, (24, None), 12)
    wet = 1 - smoothstep(level - 0.05, level + 0.03, y)
    col = mix(col, shade(WET, 0.85 + 0.25 * pleats), wet * 0.78)
    col = col * (1 - 0.22 * band(y, level, 0.012, 0.014))[..., None]
    col = col * (1 - 0.35 * (1 - smoothstep(0.0, 0.22, y)))[..., None]

    # A barra rasgada: farrapos compridos e rasgos que sobem
    tatter = np.abs(np.sin(U * np.pi * 8 + 2.4 * perlin2(U * 5, V * 0, (5, None), 13)))
    tear = 0.012 + 0.21 * tatter ** 1.6 * (0.55 + 0.45 * np.abs(np.sin(U * np.pi * 3 + 0.7)))
    rip = band(np.mod(U * 5 + 0.3 + 0.03 * np.sin(y * 40), 1.0), 0.5, 0.035 * (1 - smoothstep(0.10, 0.34, y)), 0.004)
    alpha = (y > tear) & (rip < 0.5)
    return col, alpha.astype(float)


def paint_head(U, V):
    y = y_at(HEAD, V)
    du = np.abs(U - 0.5)
    col = shade(SKIN, 0.98 + 0.07 * fbm2(U * 12, V * 12, 3, (12, None), 21))
    col = mix(col, SKIN_DARK, smoothstep(0.10, 0.22, du) * 0.45)                    # o rosto afunda para os lados
    cheek = np.exp(-(((du - 0.105) / 0.040) ** 2) - (((y - 1.468) / 0.024) ** 2))
    col = mix(col, SKIN_DARK, smoothstep(0.075, 0.15, du) * (1 - smoothstep(1.455, 1.485, y)) * 0.5)   # a linha do maxilar
    col = mix(col, SKIN_DARK, cheek * 0.55)                                         # bochechas encovadas
    col = col * (1 - 0.55 * (1 - smoothstep(1.415, 1.441, y)))[..., None]           # debaixo do queixo
    col = col * (1 + 0.08 * np.exp(-((du / 0.020) ** 2) - (((y - 1.492) / 0.022) ** 2)))[..., None]  # nariz
    col = mix(col, SKIN_DARK, band(du, 0.026, 0.006, 0.008) * band(y, 1.486, 0.014, 0.008) * 0.45)
    col = mix(col, SOCKET, np.exp(-((du / 0.020) ** 2) - (((y - 1.4715) / 0.0035) ** 2)) * 0.7)  # sob o nariz

    # Olhos fundos: a órbita toda escura, o olho quase preto, com um resto de brilho baço
    socket = np.exp(-(((du - 0.060) / 0.046) ** 2) - (((y - (EYE_Y + 0.001)) / 0.023) ** 2))
    col = mix(col, SOCKET, np.clip(socket * 1.25, 0, 1) * 0.94)
    eu = (du - 0.060) / 0.031
    ey = (y - EYE_Y) / 0.0085 + 0.35 * eu      # o canto de fora cai: olhar triste
    e = eu ** 2 + ey ** 2
    col = mix(col, srgb('#050606'), 1 - smoothstep(0.75, 1.0, e))
    dull = ((du - 0.058) / 0.0075) ** 2 + ((y - EYE_Y) / 0.0040) ** 2
    col = mix(col, srgb('#7f8a86'), (1 - smoothstep(0.5, 1.0, dull)) * 0.12)
    brow_y = 1.533 - 0.10 * (du - 0.03)
    brow = band(y, brow_y, 0.0028, 0.002) * smoothstep(0.022, 0.032, du) * (1 - smoothstep(0.090, 0.105, du))
    col = mix(col, srgb('#1a1c1c'), brow * 0.7)

    # Boca entreaberta, lábios arroxeados
    mo = (du / 0.036) ** 2 + ((y - 1.4560 + 0.10 * du) / 0.0058) ** 2
    col = mix(col, LIPS, (1 - smoothstep(1.0, 2.2, mo)) * 0.75)
    col = mix(col, srgb('#0d0a0b'), 1 - smoothstep(0.55, 0.9, mo))
    col = mix(col, SKIN_DARK, band(y, 1.4455, 0.003, 0.003) * (1 - smoothstep(0.015, 0.03, du)) * 0.4)

    # O couro cabeludo: tudo o que não é rosto nem pescoço
    scalp = np.maximum(smoothstep(0.195, 0.225, du) * smoothstep(1.43, 1.45, y), smoothstep(1.558, 1.570, y))
    hair = shade(HAIR, 0.9 + 0.5 * perlin2(U * 60, V * 4, (60, None), 23))
    return mix(col, hair, scalp)


def paint_hair(U, V):
    """Cabelo molhado: v = 0 no alto da cabeça, v = 1 nas pontas. Devolve (cor, alfa)."""
    y = y_at(HAIR_RINGS, V)
    du = np.abs(U - 0.5)
    strands = perlin2(U * 56, V * 2.5, (56, None), 31)
    clumps = perlin2(U * 14, V * 1.5, (14, None), 33)
    col = shade(HAIR, 0.85 + 0.9 * np.clip(strands, 0, 1) + 0.5 * clumps)
    sheen = band(y, 1.585, 0.030, 0.03) + 0.6 * band(y, 1.30, 0.05, 0.05)       # brilho de molhado
    col = mix(col, HAIR_SHEEN, np.clip(sheen * (0.35 + 0.65 * np.clip(strands + 0.3, 0, 1)), 0, 1) * 0.55)

    # A janela do rosto: aberta abaixo da faixa da testa, estreitando para baixo do queixo
    half = lerp(0.135, 0.060, smoothstep(1.47, 1.37, y)) + 0.012 * perlin2(U * 0 + 3.3, V * 9, seed=35)
    window = (du < half) & (y < 1.578)
    # mechas soltas sobre o rosto, do lado esquerdo dele, e uma fina do outro
    lock_a = (band(U, 0.575 + 0.012 * np.sin(y * 31), 0.022, 0.002) > 0.5) & (y > 1.455 + 0.05 * np.abs(U - 0.575) / 0.022)
    lock_b = (band(U, 0.425 - 0.010 * np.sin(y * 27), 0.009, 0.002) > 0.5) & (y > 1.49)
    lock_c = (band(U, 0.535 + 0.006 * np.sin(y * 40), 0.006, 0.002) > 0.5) & (y > 1.50)
    window = window & ~(lock_a | lock_b | lock_c)

    # As pontas: mechas de comprimentos diferentes, mais curtas na frente
    length = 0.80 + 0.20 * np.abs(np.sin(U * np.pi * 9 + 2.0 * perlin2(U * 7, V * 0, (7, None), 37)))
    length = length * (0.84 + 0.16 * smoothstep(0.12, 0.30, du))
    gaps = (perlin2(U * 40, V * 1.2, (40, None), 39) > 0.25) & (V > 0.62 * length)   # mechas se separam nas pontas
    alpha = (V < length) & ~window & ~gaps
    return col, alpha.astype(float)


def paint_sleeve(U, V):
    y = y_at(SLEEVE, V)
    col = cloth(U, V, KIMONO, seed=41, folds=0.9, period=4)
    folds = np.sin(U * np.pi * 2 * 5 + 2.0 * perlin2(U * 4, V * 3, (4, None), 42)) * 0.5 + 0.5
    col = col * (1 - 0.14 * folds * smoothstep(0.15, 0.6, V))[..., None]
    col = mix(col, KIMONO_SHADE, band(U, 0.0, 0.10, 0.08) + band(U, 1.0, 0.10, 0.08))   # a bolsa da manga, atrás
    col = mix(col, GRIME, smoothstep(0.1, 0.6, fbm2(U * 4, V * 10, 3, (4, None), 43)) * 0.28)
    level = 1.02 + 0.10 * fbm2(U * 4, V * 0, 3, (4, None), 44)
    col = mix(col, WET, (1 - smoothstep(level - 0.04, level + 0.03, y)) * 0.6)
    col = col * (1 - 0.18 * band(y, level, 0.010, 0.012))[..., None]
    col = col * (1 - 0.25 * smoothstep(0.90, 1.0, V))[..., None]
    tear = 0.94 + 0.06 * np.abs(np.sin(U * np.pi * 6 + 2.0 * perlin2(U * 4, V * 0, (4, None), 45)))
    return col, (V < tear).astype(float)


def paint_skin(U, V):
    col = shade(SKIN, 0.92 + 0.10 * fbm2(U * 4, V * 6, 3, (4, None), 51))
    return mix(col, SKIN_DARK, 0.25 + 0.25 * (1 - V))   # dentro da manga é mais escuro


def paint_hand(U, V):
    col = shade(SKIN, 0.94 + 0.09 * fbm2(U * 6, V * 6, 3, (6, None), 53))
    fingers = np.zeros_like(U)
    for u_line in (0.125, 0.25, 0.375, 0.625, 0.75, 0.875):
        fingers = np.maximum(fingers, band(U, u_line, 0.012, 0.010))
    col = mix(col, SKIN_DARK, fingers * smoothstep(0.50, 0.60, V) * 0.85)
    col = mix(col, SKIN_DARK, (1 - smoothstep(0.0, 0.25, V)) * 0.35)
    return mix(col, srgb('#5d6470'), smoothstep(0.90, 0.97, V) * 0.5)   # pontas dos dedos arroxeadas


def paint_wood(U, V):
    grain = perlin2(U * 6, V * 40, (6, None), 61)
    col = shade(WOOD, 0.85 + 0.25 * grain + 0.08 * perlin2(U * 24, V * 24, (24, None), 62))
    col = mix(col, WOOD_DARK, smoothstep(0.25, 0.7, fbm2(U * 4, V * 5, 3, (4, None), 63)) * 0.6)   # madeira molhada
    return mix(col, WOOD_DARK, smoothstep(0.62, 0.70, V) * 0.8)     # por dentro do copo


def paint_tenkan(U, V):
    col = shade(TENKAN, 0.95 + 0.08 * perlin2(U * 16, V * 4, (16, None), 71))
    col = col * (0.80 + 0.20 * smoothstep(0.0, 0.3, np.minimum(V, 1 - V) * 2))[..., None]
    return mix(col, GRIME, smoothstep(0.2, 0.7, fbm2(U * 6, V * 2, 2, (6, None), 72)) * 0.25)


def paint_texture(path):
    canvas = Canvas(TEX, fill='#adb5b6', alpha=True)
    canvas.paint(RECT['body'], paint_body)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['hair'], paint_hair)
    canvas.paint(RECT['sleeve'], paint_sleeve)
    canvas.paint(RECT['skin'], paint_skin)
    canvas.paint(RECT['hand'], paint_hand)
    canvas.paint(RECT['wood'], paint_wood)
    canvas.paint(RECT['tenkan'], paint_tenkan)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('funayurei', path)


# ---------- malha ----------
def add_tenkan_triangle(body):
    """O triângulo do tenkan: duas faces com um vinco no meio, de pé sobre a faixa da testa."""
    zs, zc = HZ + 0.083, HZ + 0.106
    left, mid, right = (-0.052, 1.586, zs), (0.0, 1.584, zc), (0.052, 1.586, zs)
    apex = (0.0, 1.668, HZ + 0.070)
    first = len(body.verts)
    # normais para a frente e um pouco para cima, para a luz tratar o pano como parte da testa
    nl, nm, nr = (-0.35, 0.25, 0.9), (0, 0.25, 0.97), (0.35, 0.25, 0.9)
    body.add_face([left, mid, apex], [(0.0, 0.1), (0.5, 0.1), (0.5, 0.9)], RECT['tenkan'], normals=[nl, nm, nm])
    body.add_face([mid, right, apex], [(0.5, 0.1), (1.0, 0.1), (0.5, 0.9)], RECT['tenkan'], normals=[nm, nr, nm])
    for i in range(first, len(body.verts)):
        body.weights[i] = {'head': 1}


def build_mesh():
    body = MeshBuilder()
    body.loft(BODY, RECT['body'], segments=18)
    body.loft(HEAD, RECT['head'], segments=16, cap_end=True)
    body.loft(HAIR_RINGS, RECT['hair'], segments=16, cap_start=True)
    body.loft(TENKAN_BAND, RECT['tenkan'], segments=16)
    add_tenkan_triangle(body)

    limbs = MeshBuilder()
    limbs.loft(SLEEVE, RECT['sleeve'], segments=10, cap_start=True)
    limbs.loft(FOREARM, RECT['skin'], segments=6)
    limbs.loft(HAND, RECT['hand'], segments=8, cap_end=True)
    limbs.loft(THUMB, RECT['hand'], segments=5, cap_end=True)
    body.both_sides(limbs)

    # A concha, só na mão direita e só no osso `weapon`
    body.loft(LADLE_HANDLE, RECT['wood'], segments=5, cap_start=True, cap_end=True)
    body.loft(LADLE_CUP, RECT['wood'], segments=10, cap_start=True, cap_end=True)
    return body


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'funayurei.png'))
    character.finish(
        'funayurei', build_mesh, BONES, image, tris=(1500, 2500), tex=TEX, cutout=True,
        required=character.BIPED + ('weapon',), face=(0, 1.51, HZ),
        measures={'eyes': EYE_Y, 'ladleLength': 0.61},
    )


main()
