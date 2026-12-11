"""
Bambu (madake/moso): touceira de colmos verdes, retos embaixo e arqueados no terço de cima, com a
ponta pendendo. Colmo limpo até a metade (é por ali que a Nagi corre dentro do bambuzal) e, daí
para cima, ramos de folhas estreitas e pendentes em placas recortadas pelo alfa da textura.

Cada modelo é UMA touceira; o jogo planta muitas, a ~2,3 m uma da outra, e o conjunto é que faz o
bambuzal fechado. Por isso cada touceira é leve. São três variações (a, b, c), com a mesma textura.

Rodar:  blender -b -P tools/blender/build-tree-bamboo.py
Gera:   assets-src/tree-bamboo.blend, assets-src/textures/tree-bamboo.png,
        docs/previews/tree-bamboo.png, frontend/public/assets/models/tree-bamboo.glb

Espaço do jogo: x = direita, y = cima, z = frente. Metros. O centro da touceira fica na origem.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import export, tree  # noqa: E402
from lib.mesh import MeshBuilder, ring  # noqa: E402
from lib.textures import Canvas, band, fbm2, mix, smoothstep, srgb  # noqa: E402

TEX = 256
BUDGET = 450        # triângulos por touceira (são muitas no bambuzal)
CULM_REPEAT = 1.2   # metros de colmo por repetição da textura: três nós, um a cada ~40 cm
BURIED = 0.12       # quanto a base desce abaixo do chão
COLLIDER = 0.45     # raio do cilindro de colisão do jogo (forest.ts)
UP = Vector((0, 1, 0))

# Atlas: três faixas em pé que dão a volta no colmo (verde, velho amarelado, bainha seca) e, à
# direita, dois ramos de folhas. As faixas opacas ficam juntas: o alfa das folhas não vaza no colmo.
RECT_CULM = (0.0, 0.0, 0.15625, 1.0)
RECT_OLD = (0.15625, 0.0, 0.3125, 1.0)
RECT_SHEATH = (0.3125, 0.0, 0.4375, 1.0)
RECT_SPRAY = (0.4375, 0.5, 1.0, 1.0)   # ramo aberto, preso no meio da borda esquerda
RECT_DROOP = (0.4375, 0.0, 1.0, 0.5)   # ramo pendente, preso no alto da borda esquerda
CARD_ASPECT = 144 / 128                # comprimento / largura das placas, igual ao do retângulo
DROOP_ANCHOR = 0.9                     # altura (v) em que o ramo pendente se prende
# Folha, em fração da largura da placa. A maior placa tem ~1,06 m de largura: a folha fica com no
# máximo ~17 cm x 2,5 cm no modelo (folha de bambu é pequena e estreita)
LEAF_LENGTH = (0.10, 0.165)
LEAF_WIDTH = (0.018, 0.0235)
TUFT_STEP = 0.055                      # distância entre tufos ao longo de um raminho

LEAF_DARK = srgb('#427034')
LEAF_MID = srgb('#62903a')
LEAF_LIGHT = srgb('#9fbc54')
TWIG = srgb('#8c9a4c')

# Por colmo: (altura do alto do arco, raio na base, quanto arqueia em graus, velho e amarelado?)
VARIANTS = {
    # touceira cheia
    'a': dict(seed=7, sweep=0.0, card=1.0, nodes=4, shoots=2,
              culms=[(9.8, 0.060, 104, False), (8.9, 0.056, 96, False), (8.0, 0.052, 110, False),
                     (7.0, 0.048, 92, True), (5.9, 0.045, 100, False)]),
    # arqueada para um lado
    'b': dict(seed=19, sweep=0.65, card=1.0, nodes=5, shoots=1,
              culms=[(8.3, 0.056, 122, False), (7.5, 0.052, 112, True), (6.5, 0.048, 126, False),
                     (5.5, 0.045, 104, False)]),
    # jovem: poucos colmos, finos
    'c': dict(seed=31, sweep=0.25, card=0.88, nodes=4, shoots=1,
              culms=[(6.3, 0.042, 100, False), (5.6, 0.038, 110, False), (4.9, 0.034, 92, False)]),
}


# ---------- textura ----------
def culm_painter(dark, base, light, node_ring, node_line, seed):
    """Casca do colmo: lisa, com veios compridos e três nós por repetição (anel claro, linha escura embaixo)."""
    nodes = (0.16, 0.5, 0.85)

    def paint(U, V):
        def tile(fx, fy, octaves, s):
            return fbm2(U * fx, V * fy, octaves, (fx, fy), seed + s)

        col = mix(dark, base, smoothstep(-0.55, 0.25, tile(2, 3, 3, 0)))
        col = mix(col, light, smoothstep(0.05, 0.55, tile(6, 2, 2, 5)) * 0.5)  # veios claros, compridos
        for vn in nodes:
            m = ((V - vn + 0.5) % 1.0 - 0.5) * CULM_REPEAT  # metros acima (+) ou abaixo (-) do nó
            # entrenó: mais claro logo acima do nó, com o pó esbranquiçado logo abaixo
            col = mix(col, light, np.exp(-np.abs(m) / 0.06) * (m > 0) * 0.55)
            col = mix(col, node_ring, np.exp(-np.abs(m) / 0.035) * (m < 0) * 0.4)
            col = mix(col, node_ring, band(m, 0.007, 0.008, 0.003))
            col = mix(col, node_line, band(m, -0.009, 0.007, 0.003))
        return col

    return paint


def paint_sheath(U, V):
    """Bainha seca / broto: escamas pontudas sobrepostas, cor de palha manchada. O alto é recortado em pontas."""
    rng = np.random.default_rng(404)
    rgb = np.empty(U.shape + (3,))
    rgb[:] = srgb('#5d4631')
    alpha = (V < 0.74).astype(float)
    streak = fbm2(U * 8, V * 3, 2, (8, 3), 9)
    spots = fbm2(U * 4, V * 14, 3, (4, 14), 21)
    rows, step, tall = 6, 0.125, 0.36
    for k in range(rows - 1, -1, -1):  # de cima para baixo: a escama de baixo abraça a de cima
        for j in range(2):
            uc = (j + 0.5 * (k % 2)) / 2 + rng.uniform(-0.04, 0.04)
            t = (V - (k * step - 0.02)) / tall
            fu = (U - uc + 0.5) % 1.0 - 0.5
            half = 0.33 * (1 - np.clip(t, 0, 1) ** 1.7)
            inside = (t >= 0) & (t <= 1) & (np.abs(fu) < half)
            col = mix(srgb('#8a6c48'), srgb('#c9b382'), smoothstep(0.1, 1.0, t))
            col = mix(col, srgb('#a58a5e'), smoothstep(-0.2, 0.4, streak) * 0.5)
            col = mix(col, srgb('#4a3424'), smoothstep(0.22, 0.45, spots) * 0.75)  # manchas da bainha
            col = mix(col, srgb('#3e2d20'), smoothstep(half - 0.07, half, np.abs(fu)) * 0.8)  # borda
            rgb[inside] = col[inside]
            alpha[inside] = 1
    return rgb, alpha


def draw_leaf(rgb, alpha, X, Y, base, angle, length, width, color, bend):
    """Uma folha lanceolata: larga perto da base, ponta fina, levemente curva, com a nervura clara."""
    c, s = math.cos(angle), math.sin(angle)
    dx, dy = X - base[0], Y - base[1]
    t = (dx * c + dy * s) / length
    n = (dy * c - dx * s) - bend * length * t * t
    half = 0.5 * width * np.sin(np.pi * np.clip(t, 0, 1) ** 0.7)
    inside = (t > 0.0) & (t < 1.0) & (np.abs(n) < half)
    shade = 0.8 + 0.32 * t + 0.14 * (np.abs(n) < 0.16 * width)
    rgb[inside] = (color * shade[..., None])[inside]
    alpha[inside] = 1


def draw_twig(rgb, alpha, X, Y, a, b, half=0.0065):
    ax, ay = a
    bx, by = b
    lx, ly = bx - ax, by - ay
    t = np.clip(((X - ax) * lx + (Y - ay) * ly) / (lx * lx + ly * ly), 0, 1)
    inside = np.hypot(X - ax - lx * t, Y - ay - ly * t) < half
    rgb[inside] = TWIG
    alpha[inside] = 1


def spray_painter(seed, stem, twigs):
    """
    Ramo de bambu: um raminho principal (`stem`, lista de pontos), raminhos finos saindo dele
    (`twigs(rng)` -> lista de (x, y, ângulo, comprimento, queda)) e, ao longo de cada raminho, tufos
    de 3 a 5 folhinhas estreitas. x vai de 0 a CARD_ASPECT e y de 0 a 1.
    A folha é pequena de propósito (ver LEAF_LENGTH): folha grande vira planta tropical. Cada
    raminho é uma pena cheia perto do eixo, com vãos entre uma pena e outra: de longe a placa é uma
    massa fina e arejada, e o miolo de cada pena sobrevive ao mipmap.
    """
    def paint(U, V):
        rng = np.random.default_rng(seed)
        X, Y = U * CARD_ASPECT, V
        rgb = np.empty(U.shape + (3,))
        rgb[:] = LEAF_MID  # mesmo onde é transparente, a cor é de folha: a borda não escurece de longe
        alpha = np.zeros(U.shape)
        for p0, p1 in zip(stem, stem[1:]):
            draw_twig(rgb, alpha, X, Y, p0, p1, 0.007)
        subs = twigs(rng)
        for rank, i in enumerate(rng.permutation(len(subs))):
            x, y, angle, length, droop = subs[i]
            behind = rank < 0.4 * len(subs)  # os raminhos de trás são mais escuros
            dx, dy = math.cos(angle), math.sin(angle)
            draw_twig(rgb, alpha, X, Y, (x, y), (x + dx * length, y + dy * length), 0.004)
            tufts = max(2, round(length / TUFT_STEP))
            for k in range(1, tufts + 1):  # da base para a ponta: a ponta, clara, fica por cima
                t = k / tufts
                last = k == tufts
                tone = mix(LEAF_DARK, LEAF_MID, smoothstep(0.0, 0.5, t))
                tone = mix(tone, LEAF_LIGHT, smoothstep(0.4, 1.0, t) * (0.45 if behind else 0.95))
                tone = tone * (0.86 if behind else 1.0)
                side = 1 if k % 2 else -1
                aim = angle + droop + (0.0 if last else side * rng.uniform(0.4, 0.75))
                leaves = int(rng.integers(4, 6)) if last else int(rng.integers(3, 6))
                fan = 1.5 if last else 1.0
                for j in range(leaves):
                    a = aim + (j / (leaves - 1) - 0.5) * fan + rng.uniform(-0.1, 0.1)
                    size = rng.uniform(*LEAF_LENGTH)
                    base = (x + dx * length * t, y + dy * length * t)
                    tip = (base[0] + size * math.cos(a), base[1] + size * math.sin(a))
                    if not (0.012 < tip[0] < CARD_ASPECT - 0.012 and 0.012 < tip[1] < 0.988):
                        continue  # folha que sairia da placa ficaria cortada reta
                    draw_leaf(rgb, alpha, X, Y, base, a, size, rng.uniform(*LEAF_WIDTH),
                              tone * rng.uniform(0.88, 1.12), rng.uniform(-0.2, 0.2))
        return rgb, alpha

    return paint


OPEN_STEM = [(0.0, 0.5), (0.25, 0.515), (0.5, 0.49), (0.74, 0.505)]


def open_twigs(rng):
    """Ramo aberto: raminhos alternados dos dois lados, compridos no meio, e um na ponta."""
    subs = []
    pairs = 7
    for i in range(pairs):
        f = (i + rng.uniform(0.25, 0.75)) / pairs
        x = 0.02 + 0.7 * f
        y = float(np.interp(x, [p[0] for p in OPEN_STEM], [p[1] for p in OPEN_STEM]))
        for sign in (1, -1):
            if rng.random() < 0.12:
                continue  # falha de vez em quando: o cacho não é simétrico
            angle = sign * math.radians(64 - 34 * f + rng.uniform(-9, 9))
            length = (0.17 + 0.24 * math.sin(math.pi * f ** 0.8)) * rng.uniform(0.7, 1.1)
            length = min(length, 0.37 / abs(math.sin(angle)))
            subs.append((x + rng.uniform(-0.02, 0.02), y, angle, length, sign * 0.2))  # a folha cai para fora
    subs.append((OPEN_STEM[-1][0], OPEN_STEM[-1][1], rng.uniform(-0.15, 0.15), 0.2, 0.0))
    return subs


def droop_stem(x):
    f = x / CARD_ASPECT
    return DROOP_ANCHOR - 0.02 * f - 0.12 * f * f


DROOP_STEM = [(x, droop_stem(x)) for x in np.linspace(0.0, 0.92 * CARD_ASPECT, 8)]


def droop_twigs(rng):
    """Ramo pendente: o raminho corre pelo alto e dele caem pencas de alturas diferentes."""
    subs = []
    count = 10
    for i in range(count):
        f = (i + rng.uniform(0.2, 0.8)) / count
        x = (0.02 + 0.88 * f) * CARD_ASPECT
        y = droop_stem(x)
        angle = math.radians(-86 + 32 * f + rng.uniform(-10, 10))  # mais para fora perto da ponta
        length = rng.uniform(0.26, 0.62) * (0.55 + 0.45 * float(smoothstep(0.0, 0.25, f)))
        length = min(length, (y - 0.16) / abs(math.sin(angle)))
        subs.append((x, y, angle, length, (-math.pi / 2 - angle) * 0.5))  # a folha pende
        if i % 3 == 1:
            # tufo curto por cima do raminho: o alto da placa não fica uma linha reta
            subs.append((x, y, math.radians(rng.uniform(15, 40)), 0.07, 0.0))
    return subs


def paint_texture(path):
    canvas = Canvas(TEX, fill='#62903a', alpha=True)
    canvas.paint(RECT_CULM, culm_painter(srgb('#4f7a2e'), srgb('#6f9a38'), srgb('#93b548'),
                                         srgb('#c3d08c'), srgb('#2a4420'), 3))
    canvas.paint(RECT_OLD, culm_painter(srgb('#7f7a38'), srgb('#a79c4a'), srgb('#c7b866'),
                                        srgb('#ddd3a0'), srgb('#4d3f22'), 40))
    canvas.paint(RECT_SHEATH, paint_sheath)
    canvas.paint(RECT_SPRAY, spray_painter(101, OPEN_STEM, open_twigs))
    canvas.paint(RECT_DROOP, spray_painter(202, DROOP_STEM, droop_twigs))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('tree-bamboo', path)


# ---------- malha ----------
class Culm:
    """
    Linha de centro de um colmo: sobe reto, um pouco aberto para fora (`lean` graus) e, a partir de
    `start` (fração do comprimento), arqueia até a ponta pender (`arch` graus a mais).
    """

    def __init__(self, base, out, height, radius, arch, start, lean):
        self.base, self.out, self.radius, self.start = Vector(base), Vector(out), radius, start
        self.side = Vector((-out.z, 0, out.x))
        n = 240
        self.tilt = [math.radians(lean) + math.radians(arch) * max(0.0, (s - start) / (1 - start)) ** 1.6
                     for s in (i / n for i in range(n + 1))]
        x = y = 0.0
        pts = [(0.0, 0.0)]
        for i in range(n):
            th = (self.tilt[i] + self.tilt[i + 1]) / 2
            x += math.sin(th) / n
            y += math.cos(th) / n
            pts.append((x, y))
        self.length = (height + BURIED) / max(p[1] for p in pts)  # a altura pedida é a do alto do arco
        self.pts = [(px * self.length, py * self.length - BURIED) for px, py in pts]

    def _at(self, values, s):
        f = min(max(s, 0.0), 1.0) * (len(values) - 1)
        i = min(int(f), len(values) - 2)
        return values[i], values[i + 1], f - i

    def point(self, s):
        a, b, k = self._at(self.pts, s)
        return self.base + self.out * (a[0] + (b[0] - a[0]) * k) + UP * (a[1] + (b[1] - a[1]) * k)

    def tangent(self, s):
        a, b, k = self._at(self.tilt, s)
        th = a + (b - a) * k
        return self.out * math.sin(th) + UP * math.cos(th)

    def normal(self, s):
        """Perpendicular ao colmo, no plano em que ele arqueia, para o lado de dentro da curva."""
        a, b, k = self._at(self.tilt, s)
        th = a + (b - a) * k
        return self.out * math.cos(th) - UP * math.sin(th)

    def thickness(self, s):
        return self.radius * (1 - 0.93 * s ** 1.15) + 0.004

    def ring(self, s, scale=1.0):
        return ring(self.point(s), self.thickness(s) * scale, u_axis=self.side, f_axis=self.normal(s))

    def at_height(self, y):
        """Fração do comprimento em que o colmo passa pela altura y (na subida)."""
        for i, p in enumerate(self.pts):
            if p[1] >= y:
                return i / (len(self.pts) - 1)
        return 1.0

    def leaves_collider_at(self):
        """Altura em que o colmo sai do cilindro de colisão do jogo."""
        for i, _ in enumerate(self.pts):
            s = i / (len(self.pts) - 1)
            p = self.point(s)
            if math.hypot(p.x, p.z) + self.thickness(s) > COLLIDER:
                return p.y
        return float('inf')


def add_culm(mb, culm, old, arch_rings, rng):
    # Anéis: um trecho reto até onde arqueia e, no arco, trechos cada vez mais curtos (o mesmo giro em cada um).
    # O trecho reto é o que a Nagi vê de perto: cinco lados (com quatro, o anel do nó vira um "V" visto
    # de baixo). No arco o colmo tem menos de 3 cm de raio e fica no meio das folhas: bastam três
    arch = [culm.start + (1 - culm.start) * (k / arch_rings) ** (1 / 1.6) for k in range(arch_rings + 1)]
    rect = RECT_OLD if old else RECT_CULM
    shift = rng.uniform(0, 1)  # os nós não ficam na mesma altura em todos os colmos
    for ss, sides in (([0.0, culm.start], 5), (arch, 3)):
        v0, v1 = (shift + s * culm.length / CULM_REPEAT for s in (ss[0], ss[-1]))
        mb.loft([culm.ring(s) for s in ss], (rect[0], v0, rect[2], v1), segments=sides)


def add_sheath(mb, culm, height):
    """Bainha seca abraçando o pé do colmo: sem ela o colmo parece um cano fincado no chão."""
    s1 = culm.at_height(height)
    mb.loft([culm.ring(0.0, 1.55), culm.ring(s1, 1.18)], (RECT_SHEATH[0], 0.4, RECT_SHEATH[2], 1.0), segments=5)


def add_shoot(mb, base, height, radius, lean):
    """Broto (takenoko): um cone de bainhas, um pouco torto."""
    b = Vector(base)
    rings = [ring(b - UP * BURIED, radius), ring(b + UP * height + lean, radius * 0.06)]
    mb.loft(rings, (RECT_SHEATH[0], 0.0, RECT_SHEATH[2], 0.72), segments=4)


def add_card(mb, origin, along, across, length, width, rect, v0, v1, normal):
    """
    Placa de folhagem a partir de `origin`: `along` é a direção do ramo (u da textura) e `across` a
    da largura (v, de `v0` na borda presa ao ramo até `v1`).
    """
    o = Vector(origin)
    quad = [o, o + along * length, o + along * length + across * width, o + across * width]
    uvs = [(0, v0), (1, v0), (1, v1), (0, v1)]
    normals = [normal(p) for p in quad]
    # A frente da placa é o lado da normal de volume (para cima e para fora): no Blender o verso
    # recebe a luz invertida, e a prévia ficaria malhada de placas escuras
    if (quad[1] - quad[0]).cross(quad[3] - quad[0]).dot(sum(normals, Vector())) < 0:
        quad, uvs, normals = quad[::-1], uvs[::-1], normals[::-1]
    mb.add_face(quad, uvs, rect, smooth=True, normals=normals)


def branch_frame(along):
    """Eixos de um ramo: para o lado (horizontal) e para cima, perpendiculares à direção dele."""
    side = UP.cross(along).normalized()
    lift = along.cross(side).normalized()
    return side, lift if lift.y > 0 else -lift


def add_tent(mb, origin, along, length, half, slope, normal):
    """Ramo aberto: duas águas caindo dos lados do raminho. Enche a vista de cima, de baixo e de lado."""
    side, lift = branch_frame(along)
    for sign, v1 in ((1, 1.0), (-1, 0.0)):
        across = side * (sign * math.cos(slope)) - lift * math.sin(slope)
        add_card(mb, origin, along, across, length, half, RECT_SPRAY, 0.5, v1, normal)


def add_curtain(mb, origin, along, length, width, roll, normal):
    """Ramo pendente: uma placa em pé, com as folhas caindo do raminho. Enche a vista de lado."""
    side, lift = branch_frame(along)
    across = lift * math.cos(roll) + side * math.sin(roll)
    add_card(mb, Vector(origin) + across * (width * (1 - DROOP_ANCHOR)), along, -across, length, width,
             RECT_DROOP, 1.0, 0.0, normal)


def add_foliage(mb, culm, from_y, nodes, size, normal, rng):
    """
    Folhagem de um colmo, da altura `from_y` para cima.
    No trecho em pé: em cada nó, um ramo aberto para um lado e um pendente para o outro, curtos e
    caídos (o colmo aparece entre eles), girando de nó em nó.
    No arco: o penacho, ramos abertos seguindo o colmo até depois da ponta, com uma franja pendurada
    embaixo e um ramo para cada lado. É ele que desenha a touceira em leque.
    """
    s0 = culm.at_height(from_y)
    s1 = culm.start + (1 - culm.start) * 0.3  # daqui em diante o colmo já começou a deitar
    az = rng.uniform(0, 2 * math.pi)
    for i in range(nodes):
        az += math.radians(137.5) + rng.uniform(-0.4, 0.4)
        for kind in range(2):
            f = (i + 0.45 * kind + rng.uniform(0.15, 0.45)) / nodes
            a = az + kind * (math.pi + rng.uniform(-0.7, 0.7))
            flat = Vector((math.cos(a), 0, math.sin(a)))
            length = size * (0.85 + 0.2 * f) * rng.uniform(0.9, 1.1)
            drop = math.radians(rng.uniform(22, 40))
            along = flat * math.cos(drop) - UP * math.sin(drop)
            origin = culm.point(s0 + (s1 - s0) * f)
            if kind == 0:
                add_tent(mb, origin, along, length, length * 0.46, math.radians(rng.uniform(28, 42)), normal)
            else:
                add_curtain(mb, origin, along, length, length / CARD_ASPECT, math.radians(rng.uniform(-25, 25)), normal)
    stations = [culm.point(s1 + (1 - s1) * f) for f in (0.0, 0.4, 0.72)] + [culm.point(1.0) + culm.tangent(1.0) * 0.3]
    turn = int(rng.choice((-1, 1)))
    for k, (p0, p1) in enumerate(zip(stations, stations[1:])):
        along = (p1 - p0).normalized()
        length = (p1 - p0).length * 1.15  # um pouco de sobra: os trechos se sobrepõem
        add_tent(mb, p0, along, length, size * 0.42, math.radians(rng.uniform(26, 42)), normal)
        add_curtain(mb, p0, along, length, length / CARD_ASPECT * rng.uniform(0.82, 0.95), math.radians(rng.uniform(-22, 22)), normal)
        if k < 2:
            # um ramo para cada lado do arco: visto de cima e de baixo o penacho não é uma tira só
            flat = (culm.out * 0.5 + culm.side * (turn * (1 if k == 0 else -1))).normalized()
            drop = math.radians(rng.uniform(18, 32))
            reach = size * rng.uniform(0.95, 1.15)
            add_tent(mb, p0.lerp(p1, 0.5), flat * math.cos(drop) - UP * math.sin(drop), reach, reach * 0.44,
                     math.radians(rng.uniform(22, 34)), normal)


def build_bamboo(seed, sweep, card, nodes, shoots, culms):
    rng = np.random.default_rng(seed)
    mb = MeshBuilder()
    tallest = max(c[0] for c in culms)
    normal = tree.puffy((0, tallest * 0.7, 0), 2.4)
    sweep_az = rng.uniform(0, 2 * math.pi)
    az = rng.uniform(0, 2 * math.pi)
    azimuths, exits = [], []
    for i, (height, radius, arch, old) in enumerate(culms):
        az += 2 * math.pi / len(culms) + rng.uniform(-0.35, 0.35)
        azimuths.append(az)
        # nasce em volta do centro e arqueia para o próprio lado: a touceira abre em leque.
        # `sweep` puxa todos os arcos para um lado só (touceira tombada)
        base = Vector((math.cos(az), 0, math.sin(az))) * rng.uniform(0.12, 0.2)
        out_az = math.atan2(
            (1 - sweep) * math.sin(az) + sweep * math.sin(sweep_az),
            (1 - sweep) * math.cos(az) + sweep * math.cos(sweep_az),
        )
        out = Vector((math.cos(out_az), 0, math.sin(out_az)))
        # colmo baixo começa a arquear mais tarde: todos ficam no cilindro de colisão até ~4 m
        start = max(0.68, min(0.8, 4.3 / (height * 1.13)))
        culm = Culm(base, out, height, radius, arch, start, lean=rng.uniform(1.8, 3.0))
        add_culm(mb, culm, old, 4, rng)
        if i % 2 == 1:
            add_sheath(mb, culm, rng.uniform(0.35, 0.55))
        add_foliage(mb, culm, max(0.52 * height, 0.47 * tallest), nodes - (i > 1), card, normal, rng)
        exits.append(culm.leaves_collider_at())
    for k in range(shoots):
        a = (azimuths[2 * k] + azimuths[2 * k + 1]) / 2  # no vão entre dois colmos
        add_shoot(mb, Vector((math.cos(a), 0, math.sin(a))) * rng.uniform(0.28, 0.35), rng.uniform(0.3, 0.55),
                  rng.uniform(0.055, 0.07), Vector((rng.uniform(-0.06, 0.06), 0, rng.uniform(-0.06, 0.06))))
    return mb, min(exits)


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'tree-bamboo.png'))
    built = {name: build_bamboo(**params) for name, params in VARIANTS.items()}
    tree.finish('bamboo', {name: mb for name, (mb, _) in built.items()}, image, spacing=6.0, budget=BUDGET)
    for name, (_, exit_y) in built.items():
        print(f'TREE_BAMBOO variacao={name} colmos={len(VARIANTS[name]["culms"])} dentro_do_colisor_ate={exit_y:.2f} m')
        if exit_y < 3.8:
            print(f'TREE_BAMBOO AVISO variacao={name} um colmo sai do cilindro de colisao a {exit_y:.2f} m (minimo 3,8 m)')


main()
