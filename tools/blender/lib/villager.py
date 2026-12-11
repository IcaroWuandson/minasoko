"""
Aldeões: gente comum da vila, sem arma nem armadura. Os dois modelos (homem e mulher) saem do mesmo
corpo, descrito aqui em medidas de referência (um adulto de 1,68 m) e depois encolhido por `scale`;
cada `build-villager-*.py` só diz as proporções, a roupa e as cores.

A roupa é a de quem trabalha: kosode de algodão tingido de índigo ou de casca de árvore, com a gola
cruzada (o lado esquerdo dele por cima), mangas até o cotovelo e faixa na cintura. O homem usa o
kosode curto sobre calça justa (momohiki) e uma faixa de pano na testa (hachimaki); a mulher, o
kosode arregaçado até o joelho, avental (maekake), cordão prendendo as mangas (tasuki), perneiras
de pano (kyahan) e lenço cobrindo o cabelo (tenugui). Os dois calçam sandálias de palha (waraji).

As mãos ficam fechadas e vazias: vassoura, enxada e fardo são postos nelas pelo jogo
(frontend/src/villagers/villager-props.ts), na altura `grip` do .json.

Espaço do jogo: x = direita do mundo (lado ESQUERDO dele), y = cima, z = frente dele. Metros.
"""
import math
import os

import numpy as np

from . import character, export
from .mesh import MeshBuilder, ring, ring_vs
from .textures import Canvas, band, fbm2, mix, perlin2, smoothstep, srgb

ROOT = character.ROOT
TEX = 256

# ---------- medidas de referência (antes de `scale`) ----------
AX = 0.186   # centro do braço esquerdo
LX = 0.090   # centro da perna esquerda
HZ = 0.010   # a cabeça fica um pouco à frente do pescoço
EYE_Y = 1.552
BODY = 1.68
SLEEVE_END = 1.146   # boca da manga, logo acima do cotovelo
OBI_TOP = {False: 1.052, True: 1.105}
OBI_BOTTOM = 0.995
HEM = {False: 0.800, True: 0.470}
KYAHAN_TOP = 0.400
ANKLE = 0.118
GRIP = 0.070   # o meio do punho fica isto abaixo do osso da mão

# ---------- atlas (u0, v0, u1, v1) ----------
RECT = {
    'torso': (0.0, 0.5, 0.5, 1.0),
    'head': (0.5, 0.5, 1.0, 1.0),
    'leg': (0.0, 0.0, 0.1875, 0.5),
    'arm': (0.1875, 0.0, 0.375, 0.5),
    'hand': (0.375, 0.25, 0.5, 0.5),
    'foot': (0.375, 0.0, 0.5, 0.25),
    'bun': (0.5, 0.25, 0.625, 0.5),
}


def shade(color, amount):
    return color[None, None, :] * amount[..., None]


def flat(color, like):
    return shade(color, np.ones_like(like))


def cloth(U, V, base, seed=0, folds=1.0, period=8):
    """Tecido: trama fina, manchas largas e vincos pintados (Perlin fBm, sem emenda em u)."""
    grain = perlin2(U * 48, V * 96, (48, None), seed)
    drape = fbm2(U * period / 2, V * 2.2, 3, (period // 2, None), seed + 3)
    blot = fbm2(U * period, V * 9, 3, (period, None), seed + 5)
    return shade(base, 0.96 + 0.30 * drape * folds + 0.08 * blot + 0.05 * grain)


def wrinkles(U, y, y0, width, freq=260.0, seed=0, strength=0.22):
    """Vincos horizontais pintados numa articulação (cotovelo, joelho). Devolve um fator."""
    wobble = 2.5 * perlin2(U * 5, y * 30, (5, None), seed)
    lines = (0.5 + 0.5 * np.sin((y - y0) * freq + wobble)) ** 3
    return 1 - strength * lines * band(y, y0, width, width)


def wrapped(U, u_line):
    """Distância em u até uma linha, dando a volta pela costura."""
    return np.abs(np.mod(U - u_line + 0.5, 1.0) - 0.5)


def nose(a):
    return 1 + 0.15 * math.exp(-(a / 0.30) ** 2)


class Villager:
    """
    name       nome do modelo (`villager-man`)
    scale      altura em relação ao corpo de referência (1,68 m)
    shoulders  largura dos ombros (1 = referência)
    hips       largura do quadril e da barra da roupa
    limbs      grossura de braços e pernas
    woman      kosode até o joelho, avental, lenço; senão, kosode curto, calça e faixa na testa
    colors     dict de cores sRGB já convertidas com `srgb`
    seed       muda as manchas e os vincos pintados
    """

    def __init__(self, name, *, scale, shoulders, hips, limbs, woman, colors, seed=0):
        self.name = name
        self.k = scale
        self.sh = shoulders
        self.hp = hips
        self.lm = limbs
        self.woman = woman
        self.c = colors
        self.seed = seed
        self.ax = AX * shoulders
        self._rings()

    # ---------- anéis ----------
    def ring(self, c, rx, rz=None, w=None, rz_back=None, **kw):
        k = self.k
        return ring(
            (c[0] * k, c[1] * k, c[2] * k), rx * k, None if rz is None else rz * k, w,
            rz_back=None if rz_back is None else rz_back * k, **kw,
        )

    def skirt(self, amount):
        """A barra da roupa acompanha as coxas, para não ser atravessada ao andar."""
        k = self.k

        def weights(p):
            side = max(0.0, min(1.0, (abs(p.x) / k - 0.02) / 0.08)) * amount
            return {'hips': 1 - side, ('thigh_L' if p.x > 0 else 'thigh_R'): side}
        return weights

    def bones(self):
        k, ax = self.k, self.ax
        base = [
            ('hips', None, (0, 0.945, 0)),
            ('spine', 'hips', (0, 1.03, 0)),
            ('chest', 'spine', (0, 1.18, 0)),
            ('neck', 'chest', (0, 1.44, 0)),
            ('head', 'neck', (0, 1.50, 0)),
            ('upperArm_L', 'chest', (ax, 1.39, 0)),
            ('forearm_L', 'upperArm_L', (ax, 1.115, 0)),
            ('hand_L', 'forearm_L', (ax, 0.87, 0)),
            ('thigh_L', 'hips', (LX, 0.905, 0)),
            ('shin_L', 'thigh_L', (LX, 0.485, 0)),
            ('foot_L', 'shin_L', (LX, 0.075, 0)),
        ]
        return character.mirror_bones([(n, p, (x * k, y * k, z * k)) for n, p, (x, y, z) in base])

    def _rings(self):
        r, sh, hp, lm, ax = self.ring, self.sh, self.hp, self.lm, self.ax
        long = self.woman
        torso = []
        if long:
            torso += [
                r((0, 0.470, 0.004), 0.190 * hp, 0.150, self.skirt(1.0), rz_back=0.150),
                r((0, 0.640, 0.004), 0.187 * hp, 0.146, self.skirt(1.0), rz_back=0.146),
            ]
        torso += [
            r((0, 0.800, 0.004), 0.184 * hp, 0.136, self.skirt(1.0 if long else 0.9), rz_back=0.138),
            r((0, 0.880, 0.004), 0.178 * hp, 0.128, self.skirt(0.7 if long else 0.5), rz_back=0.130),
            r((0, 0.965, 0.002), 0.160 * hp, 0.116, {'hips': 1}, rz_back=0.118),
            r((0, 1.020, 0.002), 0.151, 0.113, {'hips': 1}, rz_back=0.112),
            r((0, 1.070, 0.002), 0.150, 0.114, {'hips': 0.4, 'spine': 0.6}, rz_back=0.112),
            r((0, 1.160, 0.004), 0.156 * sh, 0.124, {'spine': 0.5, 'chest': 0.5}, rz_back=0.116),
            r((0, 1.270, 0.006), 0.164 * sh, 0.130, {'chest': 1}, rz_back=0.120),
            r((0, 1.360, 0.004), 0.162 * sh, 0.116, {'chest': 1}, rz_back=0.114),
            r((0, 1.410, 0.000), 0.150 * sh, 0.088, {'chest': 1}, rz_back=0.094),
            r((0, 1.430, 0.000), 0.100, 0.068, {'chest': 1}, rz_back=0.074),
            r((0, 1.444, 0.000), 0.056, 0.058, {'chest': 0.5, 'neck': 0.5}, rz_back=0.060),
        ]
        self.TORSO = torso

        self.LEG = [
            r((LX, 0.945, 0), 0.060 * lm, 0.068 * lm, {'thigh_L': 1}),                 # some dentro do kosode
            r((LX, 0.840, 0), 0.082 * lm, 0.094 * lm, {'thigh_L': 1}),
            r((LX, 0.690, 0.002), 0.074 * lm, 0.084 * lm, {'thigh_L': 1}),
            r((LX, 0.555, 0.004), 0.064 * lm, 0.072 * lm, {'thigh_L': 0.75, 'shin_L': 0.25}),
            r((LX, 0.485, 0.006), 0.058 * lm, 0.068 * lm, {'thigh_L': 0.5, 'shin_L': 0.5}, rz_back=0.064 * lm),
            r((LX, 0.420, 0.004), 0.058 * lm, 0.064 * lm, {'thigh_L': 0.2, 'shin_L': 0.8}),
            r((LX, 0.340, 0.000), 0.056 * lm, 0.058 * lm, {'shin_L': 1}, rz_back=0.066 * lm),
            r((LX, 0.240, -0.004), 0.050 * lm, 0.050 * lm, {'shin_L': 1}, rz_back=0.062 * lm),
            r((LX, 0.125, 0.000), 0.039 * lm, 0.041 * lm, {'shin_L': 1}),
            r((LX, 0.075, 0.002), 0.035, 0.041, {'shin_L': 0.5, 'foot_L': 0.5}),
        ]

        up = (0, 1, 0)
        self.FOOT = [
            r((LX, 0.034, -0.058), 0.027, 0.031, {'foot_L': 1}, f_axis=up),
            r((LX, 0.047, -0.020), 0.039, 0.047, {'foot_L': 1}, f_axis=up),
            r((LX, 0.038, 0.048), 0.044, 0.038, {'foot_L': 1}, f_axis=up),
            r((LX, 0.027, 0.114), 0.047, 0.027, {'foot_L': 1}, f_axis=up),
            r((LX, 0.018, 0.162), 0.036, 0.018, {'foot_L': 1}, f_axis=up),
        ]

        self.ARM = [
            r((ax - 0.032, 1.416, 0), 0.012, 0.016, {'chest': 0.6, 'upperArm_L': 0.4}),
            r((ax - 0.020, 1.408, 0), 0.030, 0.038, {'chest': 0.5, 'upperArm_L': 0.5}),
            r((ax - 0.008, 1.390, 0), 0.045, 0.052, {'chest': 0.3, 'upperArm_L': 0.7}),
            r((ax - 0.001, 1.355, 0), 0.052, 0.058, {'chest': 0.1, 'upperArm_L': 0.9}),
            r((ax, 1.300, 0), 0.052, 0.060, {'upperArm_L': 1}),
            r((ax, 1.215, 0), 0.051, 0.061, {'upperArm_L': 1}),
            r((ax, 1.152, 0), 0.053, 0.065, {'upperArm_L': 1}),                       # boca da manga
            r((ax, SLEEVE_END - 0.004, 0), 0.037 * lm, 0.041 * lm, {'upperArm_L': 0.7, 'forearm_L': 0.3}),
            r((ax, 1.115, 0), 0.036 * lm, 0.039 * lm, {'upperArm_L': 0.5, 'forearm_L': 0.5}),
            r((ax, 1.085, 0), 0.037 * lm, 0.041 * lm, {'upperArm_L': 0.2, 'forearm_L': 0.8}),
            r((ax, 1.035, 0), 0.038 * lm, 0.041 * lm, {'forearm_L': 1}),
            r((ax, 0.930, 0), 0.031 * lm, 0.034 * lm, {'forearm_L': 1}),
            r((ax, 0.870, 0), 0.026, 0.029, {'forearm_L': 0.5, 'hand_L': 0.5}),
        ]

        w = {'hand_L': 1}
        self.HAND = [
            r((ax, 0.872, 0.000), 0.024, 0.029, w),
            r((ax, 0.842, 0.006), 0.025, 0.038, w),
            r((ax, 0.812, 0.010), 0.028, 0.043, w),
            r((ax, 0.776, 0.010), 0.027, 0.041, w),
            r((ax, 0.756, 0.010), 0.016, 0.028, w),
        ]

        self.HEAD = [
            r((0, 1.415, 0.000), 0.055, 0.058, {'neck': 1}),
            r((0, 1.450, HZ * 0.5), 0.052, 0.072, {'neck': 0.5, 'head': 0.5}, rz_back=0.064),
            r((0, 1.472, HZ), 0.062, 0.088, {'head': 1}, rz_back=0.080),
            r((0, 1.508, HZ), 0.076, 0.093, {'head': 1}, rz_back=0.092, mod=nose),
            r((0, 1.548, HZ), 0.080, 0.094, {'head': 1}, rz_back=0.100),
            r((0, 1.588, HZ), 0.082, 0.097, {'head': 1}, rz_back=0.104),
            r((0, 1.628, HZ), 0.078, 0.091, {'head': 1}, rz_back=0.098),
            r((0, 1.658, HZ), 0.059, 0.067, {'head': 1}, rz_back=0.074),
            r((0, 1.680, HZ), 0.026, 0.030, {'head': 1}),
        ]

        # Homem: o cabelo preso num nó, atrás e em cima. Mulher: o nó do lenço, na nuca.
        if long:
            self.BUN = [
                r((0, 1.520, -0.082), 0.020, 0.014, {'head': 1}),
                r((0, 1.500, -0.100), 0.040, 0.024, {'head': 1}),
                r((0, 1.462, -0.104), 0.030, 0.014, {'head': 1}),
                r((0, 1.440, -0.100), 0.010, 0.006, {'head': 1}),
            ]
        else:
            self.BUN = [
                r((0, 1.652, -0.030), 0.022, 0.024, {'head': 1}),
                r((0, 1.682, -0.040), 0.031, 0.034, {'head': 1}),
                r((0, 1.708, -0.044), 0.027, 0.030, {'head': 1}),
                r((0, 1.722, -0.044), 0.010, 0.012, {'head': 1}),
            ]

    def y_at(self, rings, V):
        """Altura de referência (sem `scale`) de cada ponto de uma parte."""
        return np.interp(V, ring_vs(rings), [r['c'].y / self.k for r in rings])

    # ---------- pintura ----------
    def paint_torso(self, U, V):
        c, s, long = self.c, self.seed, self.woman
        y = self.y_at(self.TORSO, V)
        du = np.abs(U - 0.5)
        obi_top = OBI_TOP[long]

        col = cloth(U, V, c['kosode'], seed=s + 1, folds=0.8)
        # listras finas do tecido, quase apagadas
        col = col * (1 - 0.07 * band(np.mod(U * 40, 1.0), 0.5, 0.16, 0.10))[..., None]
        # sombra debaixo dos braços e o lado de trás um pouco mais apagado
        underarm = np.maximum(band(U, 0.25, 0.05, 0.05), band(U, 0.75, 0.05, 0.05))
        col = col * (1 - 0.30 * underarm * smoothstep(1.10, 1.24, y))[..., None]
        col = col * (1 - 0.12 * smoothstep(0.30, 0.48, du))[..., None]
        # remendo de outro pano, costurado à mão
        px, py = (U - 0.665) / 0.050, (y - 0.90) / 0.045
        patch = (np.abs(px) < 1) & (np.abs(py) < 1)
        stitch = patch & ((np.abs(px) > 0.82) | (np.abs(py) > 0.82)) & (np.mod((px + py) * 6, 1.0) < 0.5)
        col = np.where(patch[..., None], cloth(U, V, c['patch'], seed=s + 2), col)
        col = np.where(stitch[..., None], flat(c['thread'], U), col)

        # gola cruzada: o lado esquerdo dele (u > 0,5) passa por cima e desce até a faixa
        open_w = 0.078 * smoothstep(1.285, 1.432, y)
        skin = shade(c['skin'], 0.90 + 0.06 * fbm2(U * 8, V * 8, 3, (8, None), s + 3))
        skin = mix(skin, c['skin_dark'], (1 - smoothstep(1.30, 1.40, y)) * 0.35 + smoothstep(1.425, 1.444, y) * 0.35)
        col = np.where(((du < open_w) & (y > 1.285))[..., None], skin, col)
        collar = cloth(U, V, c['collar'], seed=s + 4, folds=0.3)
        edge = band(du, open_w + 0.011, 0.012, 0.003) * (y > 1.285)
        lap_u = 0.5 - 0.085 * (1.285 - y) / (1.285 - obi_top)
        lap = band(U, lap_u - 0.011, 0.012, 0.003) * (y <= 1.290) * (y > obi_top - 0.01)
        col = col * (1 - 0.22 * band(U, lap_u - 0.034, 0.012, 0.010) * (y <= 1.290) * (y > obi_top))[..., None]
        col = mix(col, collar, np.maximum(edge, lap))
        # a gola dá a volta por trás do pescoço
        col = mix(col, collar, smoothstep(1.424, 1.430, y) * (du >= open_w))

        if long:
            # cordão das mangas (tasuki): cruza nas costas e passa por cima dos ombros
            cord = flat(c['cord'], U)
            back = np.mod(U + 0.5, 1.0) - 0.5          # 0 = meio das costas
            t = (y - 1.26) * 0.62
            cross = np.minimum(np.abs(back - t), np.abs(back + t)) < 0.0085
            cross = cross & (y > 1.10) & (y < 1.43) & (np.abs(back) < 0.20)
            loop = band(du, 0.172 - 0.10 * smoothstep(1.30, 1.43, y), 0.0085, 0.003) * (y > 1.22) * (y < 1.43)
            col = mix(col, cord, np.maximum(cross, loop))

        # faixa da cintura, com o nó (homem: na frente; mulher: atrás, largo)
        obi = cloth(U, V, c['obi'], seed=s + 5, folds=0.3, period=16)
        obi = obi * (1 - 0.20 * band(np.mod((y - OBI_BOTTOM) / 0.022, 1.0), 0.5, 0.08, 0.08))[..., None]
        obi_mask = (y > OBI_BOTTOM) & (y < obi_top)
        if long:
            knot = (wrapped(U, 0.0) < 0.075) & (y > OBI_BOTTOM - 0.035) & (y < obi_top + 0.030)
        else:
            knot = np.exp(-((du / 0.030) ** 2) - (((y - 1.000) / 0.032) ** 2)) > 0.5
        col = col * (1 - 0.30 * band(y, OBI_BOTTOM - 0.012, 0.012, 0.010))[..., None]
        col = np.where((obi_mask | knot)[..., None], obi, col)

        if long:
            # avental na frente, amarrado por cima da faixa
            apron = cloth(U, V, c['apron'], seed=s + 6, folds=0.6)
            apron = apron * (1 - 0.25 * band(du, 0.128, 0.010, 0.008))[..., None]
            a_mask = (du < 0.135) & (y < OBI_BOTTOM + 0.012) & (y > HEM[True] + 0.085)
            col = np.where(a_mask[..., None], apron, col)
            col = np.where(((y > OBI_BOTTOM - 0.004) & (y < OBI_BOTTOM + 0.014))[..., None], flat(c['cord'], U), col)

        # barra: bainha dobrada e o escuro de dentro
        hem = HEM[long]
        col = col * (1 - 0.30 * band(y, hem + 0.022, 0.004, 0.003))[..., None]
        col = col * (1 - 0.35 * (1 - smoothstep(hem, hem + 0.012, y)))[..., None]
        return col

    def paint_head(self, U, V):
        c, s, long = self.c, self.seed, self.woman
        y = self.y_at(self.HEAD, V)
        du = np.abs(U - 0.5)
        side = np.sign(U - 0.5)
        dark = c['skin_dark']

        skin = shade(c['skin'], 0.97 + 0.07 * fbm2(U * 12, V * 12, 3, (12, None), s + 21))
        # volume: lados do rosto, têmporas e debaixo do queixo mais escuros
        skin = mix(skin, dark, smoothstep(0.13, 0.27, du) * 0.36)
        skin = mix(skin, dark, (1 - smoothstep(1.440, 1.462, y)) * 0.55)
        skin = skin * (1 + 0.08 * np.exp(-(((du - 0.10) / 0.04) ** 2) - (((y - 1.527) / 0.014) ** 2)))[..., None]
        if long:
            # faces coradas de quem trabalha ao sol
            blush = np.exp(-(((du - 0.105) / 0.035) ** 2) - (((y - 1.522) / 0.014) ** 2))
            skin = mix(skin, c['lip'], blush * 0.22)
        else:
            stubble = (1 - smoothstep(0.10, 0.20, du)) * (1 - smoothstep(1.490, 1.508, y)) * smoothstep(1.445, 1.458, y)
            skin = mix(skin, srgb('#5d5148'), stubble * 0.30)

        # nariz: dorso claro, lados e base na sombra, narinas
        bridge = np.exp(-((du / 0.012) ** 2)) * smoothstep(1.508, 1.520, y) * (1 - smoothstep(1.555, 1.570, y))
        skin = skin * (1 + 0.12 * bridge)[..., None]
        skin = mix(skin, dark, band(du, 0.030, 0.008, 0.010) * band(y, 1.524, 0.016, 0.010) * 0.42)
        skin = mix(skin, dark, band(y, 1.5065, 0.0035, 0.003) * (1 - smoothstep(0.028, 0.040, du)) * 0.70)
        nostril = np.exp(-(((du - 0.020) / 0.009) ** 2) - (((y - 1.509) / 0.003) ** 2))
        skin = mix(skin, srgb('#2a1710'), smoothstep(0.4, 0.8, nostril) * 0.85)

        # boca: fechada, calma (os cantos sobem um pouco)
        mouth_y = 1.4880 + 0.03 * du
        mouth = band(y, mouth_y, 0.0024, 0.0016) * (1 - smoothstep(0.046, 0.056, du))
        skin = mix(skin, c['lip'], band(y, 1.4835, 0.0050, 0.003) * (1 - smoothstep(0.030, 0.044, du)) * (0.75 if long else 0.5))
        skin = mix(skin, srgb('#3b1f17'), mouth * 0.9)
        skin = mix(skin, dark, band(y, 1.4745, 0.003, 0.003) * (1 - smoothstep(0.018, 0.034, du)) * 0.40)

        # olhos e sobrancelhas
        eye_h = 0.0074 if long else 0.0066
        brow_h = 0.0030 if long else 0.0044
        for sgn in (-1, 1):
            cu = 0.5 + sgn * 0.064
            eu = (U - cu) / 0.0270
            ey = (y - EYE_Y) / eye_h
            ey = ey - 0.14 * eu * sgn
            e = eu ** 2 + ey ** 2
            socket = np.exp(-((eu / 1.5) ** 2) - (((y - EYE_Y - 0.004) / 0.013) ** 2))
            skin = mix(skin, dark, socket * 0.36)
            white = shade(srgb('#d2cabb'), 1 - 0.35 * np.clip(e, 0, 1))
            skin = mix(skin, white, 1 - smoothstep(0.85, 1.0, e))
            iris = ((U - cu) / 0.0118) ** 2 + ((y - EYE_Y) / 0.0064) ** 2
            skin = mix(skin, srgb('#2c1a10'), (1 - smoothstep(0.7, 1.0, iris)) * (e < 1.0))
            skin = mix(skin, srgb('#080504'), (1 - smoothstep(0.2, 0.4, iris)) * (e < 1.0))
            lid = (1 - smoothstep(1.0, 1.9, e)) * smoothstep(0.6, 1.0, e) * (ey > -0.25)
            skin = mix(skin, srgb('#1a100c'), lid)
            brow_y = EYE_Y + 0.0165 - 0.05 * (du - 0.06) ** 2 * 10
            brow = band(y, brow_y, brow_h, 0.0018) * smoothstep(0.016, 0.026, du) * (1 - smoothstep(0.098, 0.114, du))
            skin = mix(skin, srgb('#17100c'), brow * (side == sgn))

        # orelhas
        ear = np.exp(-(((du - 0.262) / 0.024) ** 2) - (((y - 1.535) / 0.026) ** 2))
        skin = mix(skin, flat(c['skin'] * 0.92, U), smoothstep(0.35, 0.6, ear))
        skin = mix(skin, dark, smoothstep(0.80, 0.95, ear) * 0.7)

        # cabelo preto: nuca, lados (acima das orelhas) e o topo, com a linha da testa mais alta no meio
        strands = perlin2(U * 80, V * 10, (80, None), s + 23)
        hair = shade(c['hair'], 0.9 + 0.5 * strands)
        nape = 1.478 + 0.03 * smoothstep(0.36, 0.30, du)
        hairline = 1.624 - 0.030 * smoothstep(0.08, 0.22, du)
        hair_mask = smoothstep(0.285, 0.305, du) * smoothstep(nape, nape + 0.012, y)
        hair_mask = np.maximum(hair_mask, smoothstep(0.205, 0.225, du) * smoothstep(1.562, 1.572, y))
        hair_mask = np.maximum(hair_mask, smoothstep(hairline - 0.006, hairline + 0.004, y))
        col = mix(skin, hair, hair_mask)

        wrap = cloth(U, V, c['headcloth'], seed=s + 25, folds=0.5, period=16)
        if long:
            # lenço: cobre o topo, as orelhas e a nuca; pintas miúdas e uma mecha de cabelo na testa
            dots = band(np.mod(U * 18, 1.0), 0.5, 0.22, 0.08) * band(np.mod(y * 70, 1.0), 0.5, 0.22, 0.08)
            wrap = mix(wrap, c['headcloth_mark'], dots * 0.8)
            front = 1.606 - 0.050 * smoothstep(0.10, 0.24, du)
            mask = np.maximum(smoothstep(front - 0.004, front + 0.004, y),
                              smoothstep(0.232, 0.246, du) * smoothstep(1.470, 1.482, y))
            wrap = wrap * (1 - 0.30 * band(y, front + 0.006, 0.005, 0.004) * (du < 0.24))[..., None]
            col = mix(col, wrap, mask)
        else:
            # faixa de pano torcido na testa, em volta da cabeça toda
            twist = 0.86 + 0.22 * np.mod(U * 36 + y * 150, 1.0)
            wrap = wrap * twist[..., None]
            col = col * (1 - 0.30 * band(y, 1.594, 0.005, 0.004))[..., None]
            col = mix(col, wrap, band(y, 1.612, 0.0125, 0.003))
        return col

    def paint_leg(self, U, V):
        c, s = self.c, self.seed
        y = self.y_at(self.LEG, V)
        ankle = shade(c['skin'], 0.86 + 0.08 * fbm2(U * 6, V * 20, 2, (6, None), s + 47))
        ankle = mix(ankle, c['skin_dark'], smoothstep(0.30, 0.50, np.abs(U - 0.5)) * 0.3)
        if self.woman:
            # debaixo do kosode: a pele da perna, e a perneira de pano amarrada em cima e embaixo
            leg = ankle * (1 - 0.50 * smoothstep(0.42, 0.62, y))[..., None]
            kyahan = cloth(U, V, c['legs'], seed=s + 41, folds=0.5, period=4)
            tie = flat(c['cord'], U)
            kyahan = mix(kyahan, tie, np.maximum(band(y, KYAHAN_TOP - 0.022, 0.007, 0.003), band(y, ANKLE + 0.024, 0.007, 0.003)))
            col = np.where((y > KYAHAN_TOP)[..., None], leg, kyahan)
        else:
            col = cloth(U, V, c['legs'], seed=s + 41, period=4)
            col = col * wrinkles(U, y, 0.49, 0.05, 230, seed=s + 43)[..., None]
            col = col * wrinkles(U, y, 0.84, 0.04, 180, seed=s + 44, strength=0.14)[..., None]
            col = col * (1 - 0.40 * smoothstep(0.74, 0.86, y))[..., None]          # sombra do kosode
            col = col * (1 - 0.30 * band(y, ANKLE + 0.008, 0.006, 0.004))[..., None]  # barra amarrada
        return np.where((y < ANKLE)[..., None], ankle, col)

    def paint_arm(self, U, V):
        c, s = self.c, self.seed
        y = self.y_at(self.ARM, V)
        sleeve = cloth(U, V, c['kosode'], seed=s + 51, period=4)
        sleeve = sleeve * wrinkles(U, y, 1.33, 0.03, 220, seed=s + 54, strength=0.14)[..., None]
        sleeve = sleeve * (1 - 0.28 * band(y, SLEEVE_END + 0.012, 0.004, 0.003))[..., None]   # bainha
        if self.woman:
            sleeve = mix(sleeve, flat(c['cord'], U), band(y, 1.385, 0.008, 0.003) * 0.9)
        skin = shade(c['skin'], 0.90 + 0.08 * fbm2(U * 6, V * 20, 2, (6, None), s + 55))
        skin = mix(skin, c['skin_dark'], smoothstep(0.28, 0.50, np.abs(U - 0.5)) * 0.35)
        skin = skin * (1 - 0.40 * smoothstep(SLEEVE_END - 0.045, SLEEVE_END, y))[..., None]   # sombra da manga
        return np.where((y > SLEEVE_END - 0.002)[..., None], sleeve, skin)

    def paint_hand(self, U, V):
        """Punho: os dedos dobrados são riscos na horizontal."""
        c, s = self.c, self.seed
        skin = shade(c['skin'], 0.92 + 0.10 * fbm2(U * 6, V * 6, 3, (6, None), s + 61))
        skin = mix(skin, c['skin_dark'], smoothstep(0.80, 1.0, V) * 0.45)
        fingers = np.maximum.reduce([band(V, v, 0.022, 0.016) for v in (0.50, 0.66, 0.82)])
        return mix(skin, c['skin_dark'], fingers * smoothstep(0.36, 0.46, U) * 0.75)

    def paint_foot(self, U, V):
        """Pé descalço na sandália de palha (waraji): sola, tiras e os riscos dos dedos."""
        c, s = self.c, self.seed
        top = np.abs(U - 0.5)   # 0 = peito do pé, 0,5 = sola
        skin = shade(c['skin'], 0.86 + 0.10 * fbm2(U * 6, V * 6, 3, (6, None), s + 71))
        toes = np.maximum.reduce([band(top, t, 0.012, 0.010) for t in (0.05, 0.15, 0.25)])
        skin = mix(skin, c['skin_dark'], toes * smoothstep(0.80, 0.86, V) * 0.8)
        sole = shade(c['straw'], 0.78 + 0.12 * np.sin(V * 110) + 0.1 * perlin2(U * 30, V * 30, (30, None), s + 72))
        col = mix(skin, sole, smoothstep(0.33, 0.37, top))
        rope = shade(c['straw'], 0.62 + 0.18 * np.sin((U + V) * 150))
        upper = 1 - smoothstep(0.36, 0.38, top)
        thong = band(top, 0.10 * (0.86 - V) / 0.4, 0.030, 0.012) * smoothstep(0.44, 0.48, V) * (1 - smoothstep(0.82, 0.86, V))
        straps = np.maximum(band(V, 0.44, 0.045, 0.012), band(V, 0.13, 0.045, 0.012))
        return mix(col, rope, np.maximum(straps, thong) * upper)

    def paint_bun(self, U, V):
        c, s = self.c, self.seed
        if self.woman:
            wrap = cloth(U, V, c['headcloth'], seed=s + 81, folds=0.9, period=4)
            return wrap * (1 - 0.35 * band(V, 0.30, 0.06, 0.05))[..., None]
        strands = perlin2(U * 24, V * 6, (24, None), s + 82)
        hair = shade(c['hair'], 0.9 + 0.5 * strands)
        return mix(hair, c['headcloth'], band(V, 0.16, 0.07, 0.03))   # o cordão que prende o nó

    def paint_texture(self):
        path = os.path.join(ROOT, 'assets-src', 'textures', f'{self.name}.png')
        canvas = Canvas(TEX, fill='#3a332b')
        canvas.paint(RECT['torso'], self.paint_torso)
        canvas.paint(RECT['head'], self.paint_head)
        canvas.paint(RECT['leg'], self.paint_leg)
        canvas.paint(RECT['arm'], self.paint_arm)
        canvas.paint(RECT['hand'], self.paint_hand)
        canvas.paint(RECT['foot'], self.paint_foot)
        canvas.paint(RECT['bun'], self.paint_bun)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return canvas.to_image(self.name, path)

    # ---------- malha ----------
    def build_mesh(self):
        body = MeshBuilder()
        body.loft(self.TORSO, RECT['torso'], segments=16)
        body.loft(self.HEAD, RECT['head'], segments=16, cap_end=True)
        body.loft(self.BUN, RECT['bun'], segments=6, cap_start=True, cap_end=True)

        limbs = MeshBuilder()
        limbs.loft(self.LEG, RECT['leg'], segments=10)
        limbs.loft(self.FOOT, RECT['foot'], segments=8, cap_start=True, cap_end=True)
        limbs.loft(self.ARM, RECT['arm'], segments=10, cap_start=True)
        limbs.loft(self.HAND, RECT['hand'], segments=8, cap_end=True)
        body.both_sides(limbs)
        return body

    def finish(self):
        k = self.k
        export.reset_scene()
        image = self.paint_texture()
        character.finish(
            self.name, self.build_mesh, self.bones(), image, tris=(1500, 2500), tex=TEX,
            face=(0, 1.56 * k, 0.1 * k),
            measures={
                'body': round(BODY * k, 3), 'eyes': round(EYE_Y * k, 3),
                'grip': round(GRIP * k, 3), 'shoulder': round(self.ax * k, 3),
            },
        )
