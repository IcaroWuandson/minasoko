"""
Soldado Kurozumi: ashigaru (soldado de infantaria) do daimyo Kurozumi, o inimigo humano comum, que
guarda portões e postos. Visual retrô realista (era PS2): homem adulto de 1,68 m (1,71 m com o
chapéu), corpo firme. Chapéu de guerra cônico e baixo (jingasa) de laca preta com o brasão do clã
em branco na frente (um círculo com um traço), couraça de placas (okegawa-dō) de laca preta com
cordões vermelho-escuros, saiote de placas (kusazuri), mangas e calça cinza-azuladas, protetores
de antebraço (kote) e de canela (suneate), sandálias de palha. Rosto à mostra, sério, com a sombra
do chapéu sobre os olhos.

A lança (yari) de 2,3 m fica na mão direita, na vertical, com a base no chão. Toda a malha dela
é presa só ao osso `weapon` (filho de `hand_R`, no ponto da empunhadura): o jogo inclina a lança
girando esse osso.

Rodar:  blender -b -P tools/blender/build-kurozumi-soldier.py
Gera:   assets-src/kurozumi-soldier.blend, assets-src/textures/kurozumi-soldier.png,
        docs/previews/kurozumi-soldier.png, frontend/public/assets/models/kurozumi-soldier.glb,
        frontend/src/data/kurozumi-soldier-skeleton.json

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

NAME = 'kurozumi-soldier'
TEX = 256

AX = 0.192  # centro do braço esquerdo (ombros largos, afastados pela couraça)
LX = 0.092  # centro da perna esquerda
HZ = 0.010  # a cabeça fica um pouco à frente do pescoço

# A lança: na vertical, logo à frente e por fora do braço direito (lado -x), livre da aba do chapéu
FIST_DX, FIST_DZ = 0.040, 0.045          # quanto o punho direito sai do eixo do braço para abraçar a haste
SPEAR_X = -(AX + FIST_DX + 0.008)
SPEAR_Z = FIST_DZ + 0.012
SPEAR_LEN = 2.30
GRIP_Y = 0.800                           # altura da empunhadura (meio do punho)

# ---------- esqueleto (posições absolutas) ----------
BONES = character.mirror_bones([
    ('hips', None, (0, 0.945, 0)),
    ('spine', 'hips', (0, 1.03, 0)),
    ('chest', 'spine', (0, 1.18, 0)),
    ('neck', 'chest', (0, 1.44, 0)),
    ('head', 'neck', (0, 1.50, 0)),
    ('upperArm_L', 'chest', (AX, 1.39, 0)),
    ('forearm_L', 'upperArm_L', (AX, 1.115, 0)),
    ('hand_L', 'forearm_L', (AX, 0.87, 0)),
    ('thigh_L', 'hips', (LX, 0.905, 0)),
    ('shin_L', 'thigh_L', (LX, 0.485, 0)),
    ('foot_L', 'shin_L', (LX, 0.075, 0)),
]) + [
    ('weapon', 'hand_R', (SPEAR_X, GRIP_Y, SPEAR_Z)),  # a lança inteira segue só este osso
]

# ---------- atlas (u0, v0, u1, v1) ----------
RECT = {
    'torso': (0.0, 0.5, 0.5, 1.0),
    'head': (0.5, 0.5, 1.0, 1.0),
    'leg': (0.0, 0.0, 0.15625, 0.5),
    'arm': (0.15625, 0.0, 0.3125, 0.5),
    'hat': (0.3125, 0.0, 0.8125, 0.5),
    'spear': (0.8125, 0.0, 0.875, 0.5),
    'hand': (0.875, 0.25, 1.0, 0.5),
    'foot': (0.875, 0.0, 1.0, 0.25),
}

# ---------- cores ----------
LACQUER = srgb('#1b1b20')
LACQUER_LIGHT = srgb('#4a4c56')
CORD = srgb('#7a2a24')
CORD_DARK = srgb('#48160f')
CLOTH = srgb('#3d4856')
CLOTH_DARK = srgb('#222933')
KOTE = srgb('#23252b')
IRON = srgb('#4b4d54')
SASH = srgb('#8d8774')
SKIN = srgb('#c9996f')
SKIN_DARK = srgb('#7c5238')
HAIR = srgb('#16120f')
STRAW = srgb('#a38c58')
WOOD = srgb('#6e4c2e')
STEEL = srgb('#9a9da3')
CREST = srgb('#ddd8c8')


def lerp(a, b, t):
    return a + (b - a) * t


def shade(color, amount):
    return color[None, None, :] * amount[..., None]


def y_at(rings, V):
    return np.interp(V, ring_vs(rings), [r['c'].y for r in rings])


def cloth(U, V, base, seed=0, folds=1.0, period=8):
    """Tecido: trama fina, manchas largas e vincos pintados (Perlin fBm, sem emenda em u)."""
    grain = perlin2(U * 48, V * 96, (48, None), seed)
    drape = fbm2(U * period / 2, V * 2.2, 3, (period // 2, None), seed + 3)
    blot = fbm2(U * period, V * 9, 3, (period, None), seed + 5)
    return shade(base, 0.96 + 0.30 * drape * folds + 0.07 * blot + 0.04 * grain)


def wrinkles(U, y, y0, width, freq=260.0, seed=0, strength=0.22):
    """Vincos horizontais pintados numa articulação (cotovelo, joelho). Devolve um fator."""
    wobble = 2.5 * perlin2(U * 5, y * 30, (5, None), seed)
    lines = (0.5 + 0.5 * np.sin((y - y0) * freq + wobble)) ** 3
    return 1 - strength * lines * band(y, y0, width, width)


def lacquer(U, V, seed):
    """Laca preta: quase lisa, com um brilho largo pintado (a luz do jogo não tem especular)."""
    amount = 1.0 + 0.22 * fbm2(U * 8, V * 6, 3, (8, None), seed) + 0.06 * perlin2(U * 64, V * 64, (64, None), seed + 1)
    return shade(LACQUER, amount)


def wrapped_distance(U, u_line):
    return np.abs(np.mod(U - u_line + 0.5, 1.0) - 0.5)


# ---------- anéis de cada parte ----------
def skirt(amount):
    """O saiote acompanha um pouco as coxas, para não ser atravessado ao andar."""
    def weights(p):
        side = max(0.0, min(1.0, (abs(p.x) - 0.02) / 0.08)) * amount
        return {'hips': 1 - side, ('thigh_L' if p.x > 0 else 'thigh_R'): side}
    return weights


DO_BOTTOM = 0.990   # borda de baixo da couraça
DO_TOP = 1.370      # borda de cima da couraça
SKIRT_TOP = 0.930   # onde começam as placas do saiote (acima disso, os cordões que o penduram)
SKIRT_HEM = 0.735

TORSO = [
    ring((0, SKIRT_HEM, 0.004), 0.206, 0.156, skirt(0.9), rz_back=0.154),
    ring((0, 0.860, 0.004), 0.190, 0.136, skirt(0.5), rz_back=0.136),
    ring((0, 0.975, 0.002), 0.158, 0.114, {'hips': 1}, rz_back=0.116),
    ring((0, DO_BOTTOM, 0.002), 0.166, 0.128, {'hips': 1}, rz_back=0.122),
    ring((0, 1.060, 0.002), 0.160, 0.126, {'hips': 0.4, 'spine': 0.6}, rz_back=0.116),
    ring((0, 1.160, 0.004), 0.163, 0.134, {'spine': 0.5, 'chest': 0.5}, rz_back=0.118),
    ring((0, 1.270, 0.006), 0.170, 0.138, {'chest': 1}, rz_back=0.122),
    ring((0, 1.360, 0.004), 0.168, 0.122, {'chest': 1}, rz_back=0.116),
    ring((0, 1.410, 0.000), 0.160, 0.090, {'chest': 1}, rz_back=0.096),
    ring((0, 1.430, 0.000), 0.104, 0.070, {'chest': 1}, rz_back=0.076),
    ring((0, 1.444, 0.000), 0.058, 0.060, {'chest': 0.5, 'neck': 0.5}, rz_back=0.062),
]

LEG = [
    ring((LX, 0.945, 0), 0.076, 0.080, {'thigh_L': 1}),
    ring((LX, 0.840, 0), 0.084, 0.097, {'thigh_L': 1}),
    ring((LX, 0.690, 0.002), 0.077, 0.087, {'thigh_L': 1}),
    ring((LX, 0.555, 0.004), 0.067, 0.075, {'thigh_L': 0.75, 'shin_L': 0.25}),
    ring((LX, 0.485, 0.006), 0.061, 0.072, {'thigh_L': 0.5, 'shin_L': 0.5}, rz_back=0.066),
    ring((LX, 0.420, 0.004), 0.063, 0.068, {'thigh_L': 0.2, 'shin_L': 0.8}),
    ring((LX, 0.388, 0.002), 0.067, 0.072, {'shin_L': 1}),                       # boca do suneate
    ring((LX, 0.350, 0.000), 0.060, 0.062, {'shin_L': 1}, rz_back=0.066),
    ring((LX, 0.240, -0.004), 0.056, 0.054, {'shin_L': 1}, rz_back=0.068),
    ring((LX, 0.125, 0.000), 0.042, 0.044, {'shin_L': 1}),
    ring((LX, 0.075, 0.002), 0.037, 0.043, {'shin_L': 0.5, 'foot_L': 0.5}),
]
SUNEATE_TOP = 0.392
SUNEATE_BOTTOM = 0.118

UP = (0, 1, 0)
FOOT = [
    ring((LX, 0.034, -0.058), 0.027, 0.031, {'foot_L': 1}, f_axis=UP),
    ring((LX, 0.047, -0.020), 0.039, 0.047, {'foot_L': 1}, f_axis=UP),
    ring((LX, 0.038, 0.048), 0.044, 0.038, {'foot_L': 1}, f_axis=UP),
    ring((LX, 0.027, 0.114), 0.047, 0.027, {'foot_L': 1}, f_axis=UP),
    ring((LX, 0.018, 0.162), 0.036, 0.018, {'foot_L': 1}, f_axis=UP),
]

KOTE_TOP = 1.045
ARM = [
    ring((AX - 0.032, 1.416, 0), 0.012, 0.016, {'chest': 0.6, 'upperArm_L': 0.4}),
    ring((AX - 0.020, 1.408, 0), 0.030, 0.038, {'chest': 0.5, 'upperArm_L': 0.5}),
    ring((AX - 0.008, 1.390, 0), 0.045, 0.052, {'chest': 0.3, 'upperArm_L': 0.7}),
    ring((AX - 0.001, 1.355, 0), 0.052, 0.058, {'chest': 0.1, 'upperArm_L': 0.9}),
    ring((AX, 1.300, 0), 0.050, 0.056, {'upperArm_L': 1}),
    ring((AX, 1.215, 0), 0.045, 0.050, {'upperArm_L': 1}),
    ring((AX, 1.142, 0), 0.041, 0.045, {'upperArm_L': 0.7, 'forearm_L': 0.3}),
    ring((AX, 1.115, 0), 0.040, 0.043, {'upperArm_L': 0.5, 'forearm_L': 0.5}),
    ring((AX, 1.085, 0), 0.041, 0.045, {'upperArm_L': 0.2, 'forearm_L': 0.8}),
    ring((AX, 1.035, 0), 0.043, 0.045, {'forearm_L': 1}),
    ring((AX, 0.930, 0), 0.034, 0.036, {'forearm_L': 1}),
    ring((AX, 0.870, 0), 0.028, 0.031, {'forearm_L': 0.5, 'hand_L': 0.5}),
]


def fist_rings(dx, dz):
    """Mão fechada (lado esquerdo). `dx`, `dz`: quanto o punho sai do eixo do braço, para fora e para a frente."""
    w = {'hand_L': 1}
    return [
        ring((AX, 0.872, 0.000), 0.025, 0.030, w),
        ring((AX + dx * 0.55, 0.842, dz * 0.55), 0.026, 0.040, w),
        ring((AX + dx, 0.812, dz), 0.030, 0.046, w),
        ring((AX + dx, 0.776, dz), 0.029, 0.044, w),
        ring((AX + dx, 0.756, dz), 0.017, 0.030, w),
    ]


HAND_FREE = fist_rings(0.0, 0.010)          # a esquerda, solta
HAND_GRIP = fist_rings(FIST_DX, FIST_DZ)    # a direita (espelhada), em volta da haste


def nose(a):
    return 1 + 0.15 * math.exp(-(a / 0.30) ** 2)


HEAD = [
    ring((0, 1.415, 0.000), 0.055, 0.058, {'neck': 1}),
    ring((0, 1.450, HZ * 0.5), 0.052, 0.072, {'neck': 0.5, 'head': 0.5}, rz_back=0.064),
    ring((0, 1.472, HZ), 0.062, 0.088, {'head': 1}, rz_back=0.080),
    ring((0, 1.508, HZ), 0.076, 0.093, {'head': 1}, rz_back=0.092, mod=nose),
    ring((0, 1.548, HZ), 0.080, 0.094, {'head': 1}, rz_back=0.100),
    ring((0, 1.588, HZ), 0.081, 0.097, {'head': 1}, rz_back=0.103),
    ring((0, 1.628, HZ), 0.077, 0.090, {'head': 1}, rz_back=0.096),
    ring((0, 1.658, HZ), 0.058, 0.066, {'head': 1}, rz_back=0.072),
    ring((0, 1.678, HZ), 0.026, 0.030, {'head': 1}),
]
EYE_Y = 1.552

# Jingasa, do bico para a aba e, por baixo, de volta até a cabeça (assim a 1ª face decide bem as normais)
HAT_R = 0.208
HAT = [
    ring((0, 1.716, HZ), 0.012, 0.012, {'head': 1}),
    ring((0, 1.694, HZ), 0.062, 0.062, {'head': 1}),
    ring((0, 1.658, HZ), 0.136, 0.136, {'head': 1}),
    ring((0, 1.612, HZ), HAT_R, HAT_R, {'head': 1}),
    ring((0, 1.603, HZ), HAT_R - 0.002, HAT_R - 0.002, {'head': 1}),
    ring((0, 1.632, HZ), 0.082, 0.082, {'head': 1}),
]
HAT_TOP_RINGS = 4  # os quatro primeiros anéis são o lado de cima

# Yari: conto de ferro no chão, haste de madeira, trecho laqueado, colar e ponta curta
SPEAR_BLADE = 2.095
SPEAR = [
    ring((SPEAR_X, y, SPEAR_Z), rx, rz, {'weapon': 1}) for y, rx, rz in (
        (0.000, 0.009, 0.009),
        (0.012, 0.016, 0.016),
        (0.075, 0.016, 0.016),
        (0.080, 0.0135, 0.0135),
        (2.020, 0.013, 0.013),
        (2.026, 0.018, 0.018),
        (2.086, 0.016, 0.016),
        (SPEAR_BLADE, 0.021, 0.008),
        (2.225, 0.016, 0.006),
        (SPEAR_LEN, 0.002, 0.002),
    )
]


# ---------- pintura ----------
def paint_torso(U, V):
    y = y_at(TORSO, V)
    du = np.abs(U - 0.5)

    # --- couraça: placas horizontais rebitadas, cada uma com a borda de cima mais clara
    plate_h = (DO_TOP - DO_BOTTOM) / 6
    f = np.mod((y - DO_BOTTOM) / plate_h, 1.0)
    do = lacquer(U, V, 1)
    do = do * (1 + 0.95 * band(f, 0.80, 0.10, 0.09))[..., None]
    do = do * (1 - 0.62 * (1 - smoothstep(0.0, 0.12, f)))[..., None]
    rivets = band(f, 0.42, 0.11, 0.05) * band(np.mod(U * 22, 1.0), 0.5, 0.10, 0.06)
    do = mix(do, LACQUER_LIGHT, rivets * 0.5)
    # brilho largo pintado, de cima a baixo, e o lado de trás mais apagado
    do = do * (1 + 0.55 * band(U, 0.41, 0.035, 0.05) + 0.25 * band(U, 0.60, 0.02, 0.04))[..., None]
    do = do * (1 - 0.22 * smoothstep(0.30, 0.48, du))[..., None]
    # sombra debaixo dos braços
    underarm = np.maximum(band(U, 0.25, 0.05, 0.05), band(U, 0.75, 0.05, 0.05))
    do = do * (1 - 0.35 * underarm * smoothstep(1.10, 1.24, y))[..., None]
    # cordões vermelho-escuros: debrum em cima e embaixo, e uma fileira de laços no peito
    cord = shade(CORD, 0.85 + 0.3 * np.mod(U * 64 + V * 40, 1.0))
    do = mix(do, cord, band(y, DO_TOP - 0.008, 0.007, 0.003))
    do = mix(do, cord, band(y, DO_BOTTOM + 0.007, 0.006, 0.003))
    laces = band(y, 1.300, 0.012, 0.004) * (np.mod(U * 32, 1.0) < 0.5) * (1 - smoothstep(0.13, 0.16, du))
    do = mix(do, cord, laces)

    # faixa de pano claro amarrada na cintura, com o nó na frente
    sash = shade(SASH, 0.88 + 0.22 * fbm2(U * 16, V * 30, 3, (16, None), 5))
    sash = sash * (1 - 0.25 * band(y, 1.048, 0.003, 0.003))[..., None]
    sash_mask = band(y, 1.048, 0.021, 0.003)
    knot = np.exp(-((du / 0.030) ** 2) - (((y - 1.030) / 0.030) ** 2))
    sash_mask = np.maximum(sash_mask, smoothstep(0.45, 0.6, knot))
    do = do * (1 - 0.35 * band(y, 1.022, 0.006, 0.006) * (1 - sash_mask))[..., None]
    do = mix(do, sash, sash_mask)

    # --- acima da couraça: o pano da roupa e as alças laqueadas sobre os ombros
    top = cloth(U, V, CLOTH, seed=7, folds=0.5)
    straps = np.minimum(np.minimum(wrapped_distance(U, 0.385), wrapped_distance(U, 0.615)),
                        np.minimum(wrapped_distance(U, 0.115), wrapped_distance(U, 0.885)))
    top = mix(top, lacquer(U, V, 9) * 1.3, 1 - smoothstep(0.030, 0.040, straps))
    top = mix(top, cord, band(straps, 0.036, 0.006, 0.003))
    top = top * (1 - 0.35 * smoothstep(1.425, 1.444, y))[..., None]   # sombra junto ao pescoço

    # --- saiote: cordões que penduram, depois sete painéis de quatro lâminas
    g = np.mod(U * 7, 1.0)                       # painel centrado na frente
    gap = 1 - band(g, 0.5, 0.42, 0.025)
    dark = shade(CLOTH_DARK, 0.55 + 0.1 * perlin2(U * 40, V * 40, (40, None), 11))
    hang = np.where((np.mod(U * 42, 1.0) < 0.45)[..., None], cord * 0.9, dark)
    lame_h = (SKIRT_TOP - SKIRT_HEM) / 4
    f2 = np.mod((SKIRT_TOP - y) / lame_h, 1.0)
    lame = lacquer(U, V, 13)
    lame = lame * (1 + 1.2 * band(f2, 0.30, 0.10, 0.10))[..., None]
    lame = lame * (1 - 0.65 * smoothstep(0.86, 1.0, f2))[..., None]
    lame = lame * (1 + 0.45 * band(U, 0.42, 0.03, 0.05))[..., None]
    stitch = (f2 < 0.20) * band(np.mod(g * 3 + 0.5, 1.0), 0.5, 0.20, 0.06)
    lame = mix(lame, cord, stitch)
    lame = mix(lame, cord, 1 - smoothstep(SKIRT_HEM + 0.008, SKIRT_HEM + 0.012, y))  # barra
    kusazuri = np.where((y > SKIRT_TOP)[..., None], hang, mix(lame, dark, gap))
    kusazuri = kusazuri * (1 - 0.30 * smoothstep(0.955, 0.985, y))[..., None]       # sombra da couraça

    col = np.where((y > DO_TOP)[..., None], top, do)
    col = np.where((y < DO_BOTTOM)[..., None], kusazuri, col)
    return col


def paint_head(U, V):
    y = y_at(HEAD, V)
    du = np.abs(U - 0.5)
    side = np.sign(U - 0.5)

    skin = shade(SKIN, 0.97 + 0.07 * fbm2(U * 12, V * 12, 3, (12, None), 21))
    # volume: lados do rosto, têmporas e debaixo do queixo mais escuros
    skin = mix(skin, SKIN_DARK, smoothstep(0.13, 0.27, du) * 0.40)
    skin = mix(skin, SKIN_DARK, (1 - smoothstep(1.440, 1.462, y)) * 0.55)
    # maçãs do rosto
    skin = skin * (1 + 0.07 * np.exp(-(((du - 0.10) / 0.04) ** 2) - (((y - 1.527) / 0.014) ** 2)))[..., None]
    # barba por fazer
    stubble = (1 - smoothstep(0.10, 0.20, du)) * (1 - smoothstep(1.490, 1.508, y)) * smoothstep(1.445, 1.458, y)
    skin = mix(skin, srgb('#5d5148'), stubble * 0.28)

    # nariz: dorso claro, lados e base na sombra, narinas
    bridge = np.exp(-((du / 0.012) ** 2)) * smoothstep(1.508, 1.520, y) * (1 - smoothstep(1.555, 1.570, y))
    skin = skin * (1 + 0.12 * bridge)[..., None]
    skin = mix(skin, SKIN_DARK, band(du, 0.030, 0.008, 0.010) * band(y, 1.524, 0.016, 0.010) * 0.45)
    skin = mix(skin, SKIN_DARK, band(y, 1.5065, 0.0035, 0.003) * (1 - smoothstep(0.028, 0.040, du)) * 0.75)
    nostril = np.exp(-(((du - 0.020) / 0.009) ** 2) - (((y - 1.509) / 0.003) ** 2))
    skin = mix(skin, srgb('#2a1710'), smoothstep(0.4, 0.8, nostril) * 0.9)

    # boca fechada, cantos para baixo
    mouth_y = 1.4885 - 0.07 * du
    mouth = band(y, mouth_y, 0.0024, 0.0016) * (1 - smoothstep(0.048, 0.058, du))
    skin = mix(skin, srgb('#8a5a48'), band(y, 1.4825, 0.0040, 0.003) * (1 - smoothstep(0.030, 0.044, du)) * 0.55)
    skin = mix(skin, srgb('#3b1f17'), mouth * 0.92)
    skin = mix(skin, SKIN_DARK, band(y, 1.4745, 0.003, 0.003) * (1 - smoothstep(0.018, 0.034, du)) * 0.45)

    # olhos estreitos e sobrancelhas grossas, baixas no meio
    for s in (-1, 1):
        cu = 0.5 + s * 0.064
        eu = (U - cu) / 0.0270
        ey = (y - EYE_Y) / 0.0064
        ey = ey - 0.18 * eu * s
        e = eu ** 2 + ey ** 2
        socket = np.exp(-((eu / 1.5) ** 2) - (((y - EYE_Y - 0.004) / 0.013) ** 2))
        skin = mix(skin, SKIN_DARK, socket * 0.45)
        white = shade(srgb('#c9c1b3'), 1 - 0.35 * np.clip(e, 0, 1))
        skin = mix(skin, white, 1 - smoothstep(0.85, 1.0, e))
        iris = ((U - cu) / 0.0115) ** 2 + ((y - EYE_Y) / 0.0060) ** 2
        skin = mix(skin, srgb('#2c1a10'), (1 - smoothstep(0.7, 1.0, iris)) * (e < 1.0))
        skin = mix(skin, srgb('#080504'), (1 - smoothstep(0.2, 0.4, iris)) * (e < 1.0))
        lid = (1 - smoothstep(1.0, 1.9, e)) * smoothstep(0.6, 1.0, e) * (ey > -0.25)
        skin = mix(skin, srgb('#1a100c'), lid)
        brow_y = EYE_Y + 0.0150 + 0.075 * (du - 0.03)
        brow = band(y, brow_y, 0.0046, 0.0018) * smoothstep(0.014, 0.024, du) * (1 - smoothstep(0.100, 0.116, du))
        skin = mix(skin, srgb('#17100c'), brow * (side == s))
    # ruga entre as sobrancelhas
    skin = mix(skin, SKIN_DARK, band(du, 0.008, 0.003, 0.003) * band(y, EYE_Y + 0.016, 0.006, 0.004) * 0.5)

    # orelhas
    ear = np.exp(-(((du - 0.262) / 0.024) ** 2) - (((y - 1.535) / 0.026) ** 2))
    skin = mix(skin, shade(SKIN, np.ones_like(U) * 0.92), smoothstep(0.35, 0.6, ear))
    skin = mix(skin, SKIN_DARK, smoothstep(0.80, 0.95, ear) * 0.7)

    # sombra do chapéu: a testa e os olhos ficam no escuro
    skin = skin * (1 - 0.42 * smoothstep(EYE_Y - 0.016, EYE_Y + 0.026, y))[..., None]

    # cabelo preto: nuca, lados (acima das orelhas) e o topo
    strands = perlin2(U * 80, V * 10, (80, None), 23)
    hair = shade(HAIR, 0.9 + 0.5 * strands)
    nape = 1.478 + 0.03 * smoothstep(0.36, 0.30, du)
    hair_mask = smoothstep(0.285, 0.305, du) * smoothstep(nape, nape + 0.012, y)
    hair_mask = np.maximum(hair_mask, smoothstep(0.205, 0.225, du) * smoothstep(1.562, 1.572, y))   # costeletas
    hair_mask = np.maximum(hair_mask, smoothstep(1.600, 1.612, y))
    col = mix(skin, hair, hair_mask)

    # cordão do chapéu: desce pelas faces e passa debaixo do queixo
    cord_du = 0.225 * np.sqrt(np.clip((y - 1.456) / 0.15, 0, 1))
    tie = band(du, cord_du, 0.0085, 0.004) * (y > 1.458) * (y < 1.615)
    tie = np.maximum(tie, band(y, 1.4585, 0.0035, 0.002) * (1 - smoothstep(0.045, 0.06, du)))
    col = mix(col, shade(SASH, 0.95 + 0.2 * np.mod(U * 40 + y * 300, 1.0)), tie)
    return col


def hat_profile():
    """Para cada anel do chapéu: v, raio e distância sobre a superfície desde o bico."""
    vs = ring_vs(HAT)
    radii = [r['rx'] for r in HAT]
    slope = [0.0]
    for a, b in zip(HAT, HAT[1:]):
        slope.append(slope[-1] + math.hypot(b['rx'] - a['rx'], b['c'].y - a['c'].y))
    return vs, radii, slope


def paint_hat(U, V):
    vs, radii, slope = hat_profile()
    r = np.interp(V, vs, radii)
    s = np.interp(V, vs, slope)
    v_edge = vs[HAT_TOP_RINGS - 1]
    s_edge = slope[HAT_TOP_RINGS - 1]

    # lado de cima: laca preta, com frisos em volta e um brilho pintado
    top = lacquer(U, V, 31)
    top = top * (1 + 0.9 * band(U, 0.40, 0.03, 0.05) + 0.4 * band(U, 0.64, 0.015, 0.03))[..., None]
    top = top * (1 - 0.25 * band(np.mod(s / 0.05, 1.0), 0.0, 0.06, 0.05))[..., None]
    top = mix(top, LACQUER_LIGHT, band(s, s_edge - 0.006, 0.006, 0.003) * 0.9)          # friso da aba
    top = mix(top, shade(IRON, np.ones_like(U) * 1.2), 1 - smoothstep(0.012, 0.020, s))   # botão do bico

    # brasão do clã: um círculo com um traço (em metros sobre o cone, para sair redondo)
    s_c = np.interp(0.125, radii[:HAT_TOP_RINGS], slope[:HAT_TOP_RINGS])
    x = (U - 0.5) * 2 * math.pi * r
    d = np.hypot(x, s - s_c)
    crest = band(d, 0.050, 0.0085, 0.003)
    crest = np.maximum(crest, band(s, s_c, 0.0095, 0.003) * (np.abs(x) < 0.030))
    top = mix(top, shade(CREST, 0.95 + 0.06 * perlin2(U * 60, V * 60, (60, None), 33)), crest)

    # por baixo: laca vermelho-escura, na sombra
    under = shade(CORD_DARK, 0.9 + 0.3 * fbm2(U * 8, V * 8, 3, (8, None), 35))
    under = under * (1 - 0.5 * smoothstep(v_edge, 1.0, V))[..., None]
    return np.where((V > (v_edge + vs[HAT_TOP_RINGS]) / 2)[..., None], under, top)


def splints(U, V, count, seed):
    """Talas de ferro laqueado costuradas num pano escuro (kote e suneate)."""
    base = shade(KOTE, 0.85 + 0.25 * perlin2(U * 40, V * 80, (40, None), seed))
    g = np.mod(U * count, 1.0)
    bar = band(g, 0.5, 0.30, 0.06)
    metal = lacquer(U, V, seed + 1) * 1.25
    metal = metal * (1 + 1.1 * band(g, 0.36, 0.06, 0.06))[..., None]
    return mix(base, metal, bar)


def paint_leg(U, V):
    y = y_at(LEG, V)
    pants = cloth(U, V, CLOTH, seed=41, period=4)
    pants = pants * wrinkles(U, y, 0.49, 0.05, 230, seed=43)[..., None]
    pants = pants * wrinkles(U, y, 0.84, 0.04, 180, seed=44, strength=0.14)[..., None]
    pants = pants * (1 - 0.45 * smoothstep(0.76, 0.90, y))[..., None]          # sombra do saiote
    pants = pants * (1 - 0.30 * band(y, SUNEATE_TOP + 0.016, 0.014, 0.02))[..., None]

    guard = splints(U, V, 5, 45)
    tie = shade(CORD, 0.85 + 0.3 * np.mod(U * 20 + y * 120, 1.0))
    guard = mix(guard, tie, np.maximum(band(y, 0.355, 0.009, 0.003), band(y, 0.150, 0.009, 0.003)))
    guard = mix(guard, LACQUER_LIGHT, band(y, SUNEATE_TOP - 0.006, 0.004, 0.002) * 0.8)

    ankle = shade(SKIN, 0.82 + 0.08 * fbm2(U * 6, V * 20, 2, (6, None), 47))
    ankle = ankle * (1 - 0.35 * smoothstep(SUNEATE_BOTTOM - 0.02, SUNEATE_BOTTOM, y))[..., None]
    col = np.where((y > SUNEATE_TOP)[..., None], pants, guard)
    return np.where((y < SUNEATE_BOTTOM)[..., None], ankle, col)


def paint_arm(U, V):
    y = y_at(ARM, V)
    sleeve = cloth(U, V, CLOTH, seed=51, period=4)
    sleeve = sleeve * wrinkles(U, y, 1.12, 0.045, 260, seed=53)[..., None]
    sleeve = sleeve * wrinkles(U, y, 1.33, 0.03, 220, seed=54, strength=0.14)[..., None]
    sleeve = sleeve * (1 - 0.28 * band(y, KOTE_TOP + 0.014, 0.012, 0.02))[..., None]

    guard = splints(U, V, 4, 55)
    tie = shade(CORD, 0.85 + 0.3 * np.mod(U * 20 + y * 120, 1.0))
    guard = mix(guard, tie, np.maximum(band(y, KOTE_TOP - 0.018, 0.008, 0.003), band(y, 0.895, 0.007, 0.003)))
    return np.where((y > KOTE_TOP)[..., None], sleeve, guard)


def paint_hand(U, V):
    """Punho: as costas da mão levam a ponta do kote; os dedos dobrados são riscos na horizontal."""
    skin = shade(SKIN, 0.92 + 0.10 * fbm2(U * 6, V * 6, 3, (6, None), 61))
    skin = mix(skin, SKIN_DARK, smoothstep(0.80, 1.0, V) * 0.45)
    fingers = np.maximum.reduce([band(V, v, 0.022, 0.016) for v in (0.50, 0.66, 0.82)])
    skin = mix(skin, SKIN_DARK, fingers * smoothstep(0.36, 0.46, U) * 0.75)
    guard = shade(KOTE, 0.9 + 0.3 * fbm2(U * 8, V * 8, 3, (8, None), 63))
    col = mix(skin, guard, 1 - smoothstep(0.24, 0.29, V))
    return col * (1 - 0.3 * band(V, 0.30, 0.02, 0.02))[..., None]


def paint_foot(U, V):
    """Pé descalço na sandália de palha (waraji): sola, tiras e os riscos dos dedos."""
    top = np.abs(U - 0.5)   # 0 = peito do pé, 0,5 = sola
    skin = shade(SKIN, 0.86 + 0.10 * fbm2(U * 6, V * 6, 3, (6, None), 71))
    toes = np.maximum.reduce([band(top, t, 0.012, 0.010) for t in (0.05, 0.15, 0.25)])
    skin = mix(skin, SKIN_DARK, toes * smoothstep(0.80, 0.86, V) * 0.8)
    sole = shade(STRAW, 0.78 + 0.12 * np.sin(V * 110) + 0.1 * perlin2(U * 30, V * 30, (30, None), 72))
    col = mix(skin, sole, smoothstep(0.33, 0.37, top))
    rope = shade(STRAW, 0.62 + 0.18 * np.sin((U + V) * 150))
    upper = 1 - smoothstep(0.36, 0.38, top)
    thong = band(top, 0.10 * (0.86 - V) / 0.4, 0.030, 0.012) * smoothstep(0.44, 0.48, V) * (1 - smoothstep(0.82, 0.86, V))
    straps = np.maximum(band(V, 0.44, 0.045, 0.012), band(V, 0.13, 0.045, 0.012))
    return mix(col, rope, np.maximum(straps, thong) * upper)


def paint_spear(U, V):
    y = y_at(SPEAR, V)
    grain = perlin2(U * 8, y * 60, (8, None), 81)
    wood = shade(WOOD, 0.92 + 0.22 * grain + 0.10 * perlin2(U * 4, y * 9, (4, None), 82))
    iron = shade(IRON, 0.9 + 0.25 * grain)
    col = np.where((y < 0.078)[..., None], iron, wood)
    # trecho laqueado debaixo da ponta, amarrado com cordão vermelho
    sleeve = shade(LACQUER, 1.2 + 0.3 * grain)
    col = np.where((y > 1.84)[..., None], sleeve, col)
    cord = shade(CORD, 0.85 + 0.3 * np.mod(y * 160, 1.0))
    col = mix(col, cord, np.maximum(band(y, 1.85, 0.014, 0.003), band(y, 2.00, 0.014, 0.003)))
    col = np.where((y > 2.022)[..., None], iron * 1.15, col)
    # ponta: aço claro, com a nervura no meio das duas faces
    ridge = np.maximum(band(U, 0.5, 0.05, 0.08), wrapped_distance(U, 0.0) < 0.06)
    blade = shade(STEEL, 0.82 + 0.30 * ridge + 0.06 * grain)
    col = np.where((y > SPEAR_BLADE - 0.004)[..., None], blade, col)
    # brilho pintado ao longo da haste
    return col * (1 + 0.18 * band(U, 0.40, 0.06, 0.08))[..., None]


def paint_texture(path):
    canvas = Canvas(TEX, fill='#23252b')
    canvas.paint(RECT['torso'], paint_torso)
    canvas.paint(RECT['head'], paint_head)
    canvas.paint(RECT['leg'], paint_leg)
    canvas.paint(RECT['arm'], paint_arm)
    canvas.paint(RECT['hat'], paint_hat)
    canvas.paint(RECT['spear'], paint_spear)
    canvas.paint(RECT['hand'], paint_hand)
    canvas.paint(RECT['foot'], paint_foot)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image(NAME, path)


# ---------- malha ----------
def build_mesh():
    body = MeshBuilder()
    body.loft(TORSO, RECT['torso'], segments=16)
    body.loft(HEAD, RECT['head'], segments=16, cap_end=True)
    body.loft(HAT, RECT['hat'], segments=16, cap_start=True)
    body.loft(SPEAR, RECT['spear'], segments=6, cap_start=True, cap_end=True)   # só o osso `weapon`

    limbs = MeshBuilder()
    limbs.loft(LEG, RECT['leg'], segments=10)
    limbs.loft(FOOT, RECT['foot'], segments=8, cap_start=True, cap_end=True)
    limbs.loft(ARM, RECT['arm'], segments=10, cap_start=True)
    body.both_sides(limbs)

    # As mãos são diferentes: a esquerda solta, a direita fechada em volta da haste
    left = MeshBuilder()
    left.loft(HAND_FREE, RECT['hand'], segments=8, cap_end=True)
    body.merge(left)
    right = MeshBuilder()
    right.loft(HAND_GRIP, RECT['hand'], segments=8, cap_end=True)
    body.merge(right.mirrored())
    return body


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', f'{NAME}.png'))
    character.finish(
        NAME, build_mesh, BONES, image, tris=(1500, 2500), tex=TEX,
        required=character.BIPED + ('weapon',), face=(0, 1.56, 0.1),
        measures={
            'body': 1.68, 'hatTop': HAT[0]['c'].y, 'eyes': EYE_Y,
            'spearLength': SPEAR_LEN, 'grip': GRIP_Y,
        },
    )


main()
