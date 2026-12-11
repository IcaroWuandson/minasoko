"""
Pinheiro-negro (kuromatsu), o pinheiro do litoral japonês: tronco torto e inclinado, casca escura
em placas, galhos quase horizontais com "almofadas" de agulhas em camadas. Visual retrô realista:
tronco com poucos lados e folhagem em placas recortadas pelo alfa da textura.

São três variações (a, b, c), com a mesma textura, para o bosque não parecer carimbado.

Rodar:  blender -b -P tools/blender/build-tree-pine.py
Gera:   assets-src/tree-pine.blend, assets-src/textures/tree-pine.png, docs/previews/tree-pine.png,
        frontend/public/assets/models/tree-pine.glb

Espaço do jogo: x = direita, y = cima, z = frente. Metros. A base do tronco fica na origem.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import export, tree  # noqa: E402
from lib.mesh import MeshBuilder, ring  # noqa: E402
from lib.textures import Canvas, fbm2, mix, smoothstep, srgb  # noqa: E402

TEX = 256
BARK_REPEAT = 2.0  # metros de tronco por repetição da casca

# Atlas: metade esquerda = casca (repete na vertical); direita = agulhas vistas de cima e de lado
RECT_BARK = (0.0, 0.0, 0.5, 1.0)
RECT_PAD = (0.5, 0.5, 1.0, 1.0)
RECT_SIDE = (0.5, 0.0, 1.0, 0.5)

NEEDLE_DARK = srgb('#1d3522')
NEEDLE_MID = srgb('#2f4f2c')
NEEDLE_LIGHT = srgb('#5a7a40')
TWIG = srgb('#3a2c22')

# altura, inclinação, curva, abertura dos galhos, raio da base, número de galhos
VARIANTS = {
    'a': dict(seed=11, height=8.2, lean=1.5, bend=0.8, spread=2.8, radius=0.27, branches=8, sweep=0.0),
    'b': dict(seed=23, height=6.2, lean=2.1, bend=1.0, spread=3.1, radius=0.25, branches=7, sweep=0.25),
    'c': dict(seed=37, height=4.8, lean=2.5, bend=0.75, spread=2.6, radius=0.21, branches=6, sweep=0.7),
}


# ---------- textura ----------
def paint_bark(U, V):
    def tile(fx, fy, octaves, seed):
        """fBm que repete nas bordas; fx e fy (inteiros) são quantas vezes o ruído cabe em cada eixo."""
        return fbm2(U * fx, V * fy, octaves, (fx, fy), seed)

    plates = tile(4, 4, 4, 3)
    col = mix(srgb('#332c27'), srgb('#5b5048'), smoothstep(-0.45, 0.45, plates))
    # placas claras e descascadas
    col = mix(col, srgb('#776c60'), smoothstep(0.25, 0.6, tile(6, 3, 3, 7)) * 0.6)
    # sulcos fundos, compridos na vertical, com fundo avermelhado
    furrow = np.abs(tile(7, 2, 3, 11))
    col = mix(col, srgb('#4a2c20'), (1 - smoothstep(0.03, 0.12, furrow)) * 0.6)
    col = mix(col, srgb('#120e0c'), 1 - smoothstep(0.0, 0.05, furrow))
    # rachaduras curtas atravessadas, que fecham as placas
    cross = np.abs(tile(3, 11, 2, 17))
    col = mix(col, srgb('#1a1512'), (1 - smoothstep(0.0, 0.035, cross)) * 0.7)
    grain = (np.random.default_rng(5).random(U.shape) - 0.5)[..., None] * 0.04
    return col + grain


def bursts(U, V, centers, radius, rng, fan=None):
    """
    Tufos de agulhas: cada tufo é um leque de riscos saindo de um ponto. Devolve (cor, alfa).
    `fan`: se dado, as agulhas só apontam para cima (seno do ângulo maior que `fan`).
    """
    rgb = np.empty(U.shape + (3,))
    rgb[:] = NEEDLE_MID  # mesmo onde é transparente, a cor é de agulha: a borda não escurece de longe
    alpha = np.zeros(U.shape)
    for cx, cy in centers:
        r = radius * rng.uniform(0.75, 1.25)
        dx, dy = U - cx, V - cy
        d = np.hypot(dx, dy) / r
        phi = np.arctan2(dy, dx)
        needles = int(rng.integers(11, 17))
        spoke = np.abs(np.sin(phi * needles / 2 + rng.uniform(0, 6.28)))
        mask = (d < 1) & ((d < 0.3) | (spoke > 0.42 + 0.5 * d))
        if fan is not None:
            mask &= (np.sin(phi) > fan) | (d < 0.3)
        tone = rng.uniform(0.78, 1.15)
        col = mix(NEEDLE_DARK, NEEDLE_LIGHT, smoothstep(0.15, 1.0, d)) * tone
        rgb[mask] = col[mask]
        alpha[mask] = 1
    return rgb, alpha


def paint_pad(U, V):
    """Almofada de agulhas vista de cima: tufos espalhados num disco de borda irregular."""
    rng = np.random.default_rng(101)
    centers = []
    while len(centers) < 120:
        a = rng.uniform(0, 2 * math.pi)
        edge = 0.41 + 0.04 * math.sin(a * 3 + 1.0) + 0.025 * math.sin(a * 7 + 2.0)
        r = edge * math.sqrt(rng.uniform(0, 1))
        centers.append((0.5 + r * math.cos(a), 0.5 + r * math.sin(a)))
    rgb, alpha = bursts(U, V, centers, 0.08, rng)
    # raminhos por baixo dos tufos, visíveis nos vãos
    dx, dy = U - 0.5, V - 0.5
    rad = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    twig = np.zeros(U.shape, dtype=bool)
    for k in range(7):
        a = k * 2 * math.pi / 7 + 0.3
        diff = np.abs(np.arctan2(np.sin(ang - a), np.cos(ang - a)))
        twig |= (rad * np.sin(np.minimum(diff, math.pi / 2)) < 0.012) & (diff < 1.0) & (rad < 0.3)
    under = twig & (alpha < 0.5)
    rgb[under] = TWIG
    alpha[under] = 1
    return rgb, alpha


def paint_side(U, V):
    """Almofada vista de lado: um monte de tufos apontando para cima, sobre o galho."""
    rng = np.random.default_rng(202)
    centers = []
    while len(centers) < 64:
        x = rng.uniform(0.08, 0.92)
        top = 0.28 + 0.5 * math.sqrt(max(0.0, 1 - ((x - 0.5) / 0.46) ** 2))
        y = rng.uniform(0.2, top)
        centers.append((x, y))
    centers.sort(key=lambda c: -c[1])  # os de baixo por cima: a base fica mais cheia
    rgb, alpha = bursts(U, V, centers, 0.1, rng, fan=-0.25)
    # o galho passando por baixo
    branch = (np.abs(V - (0.2 + 0.03 * np.sin(U * 9))) < 0.016) & (U > 0.1) & (U < 0.9)
    under = branch & (alpha < 0.5)
    rgb[under] = TWIG
    alpha[under] = 1
    return rgb, alpha


def paint_texture(path):
    canvas = Canvas(TEX, fill='#2f4f2c', alpha=True)
    canvas.paint(RECT_BARK, paint_bark)
    canvas.paint(RECT_PAD, paint_pad)
    canvas.paint(RECT_SIDE, paint_side)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('tree-pine', path)


# ---------- malha ----------
def bark_rect(length):
    """Retângulo de UV que repete a casca a cada BARK_REPEAT metros."""
    return (RECT_BARK[0], 0.0, RECT_BARK[2], length / BARK_REPEAT)


def add_pad(mb, center, radius, rng):
    """Almofada de agulhas: uma cúpula rasa vista de cima e duas placas em cruz vistas de lado."""
    c = Vector(center)
    n = 6
    turn = rng.uniform(0, 2 * math.pi)
    rim, uv_rim = [], []
    for i in range(n):
        a = turn + i * 2 * math.pi / n
        r = radius * rng.uniform(0.85, 1.12)
        rim.append(c + Vector((math.cos(a) * r, -0.08 * radius, math.sin(a) * r)))
        uv_rim.append((0.5 + 0.5 * math.cos(a - turn), 0.5 + 0.5 * math.sin(a - turn)))
    # Normais puxadas para cima e para fora: a luz trata a almofada como um volume arredondado,
    # e as placas de lado não ficam chapadas
    def puffy(p):
        return Vector((0, 1, 0)) + (Vector(p) - c) * (0.55 / radius)

    top = c + Vector((0, 0.3 * radius, 0))
    mb.add_fan(top, rim, (0.5, 0.5), uv_rim, RECT_PAD, normals=[(0, 1, 0)] + [puffy(p) for p in rim])
    height = 0.85 * radius
    bottom = c.y - 0.3 * height
    for k in range(2):
        a = turn + 0.5 + k * math.pi / 2
        side = Vector((math.cos(a), 0, math.sin(a))) * radius * 0.98
        card = [
            (c.x - side.x, bottom, c.z - side.z),
            (c.x + side.x, bottom, c.z + side.z),
            (c.x + side.x, bottom + height, c.z + side.z),
            (c.x - side.x, bottom + height, c.z - side.z),
        ]
        mb.add_face(card, [(0, 0), (1, 0), (1, 1), (0, 1)], RECT_SIDE, smooth=True, normals=[puffy(p) for p in card])


def build_pine(seed, height, lean, bend, spread, radius, branches, sweep):
    rng = np.random.default_rng(seed)
    mb = MeshBuilder()
    lean_az = rng.uniform(0, 2 * math.pi)
    wiggle = rng.uniform(1.1, 1.7)
    phase = rng.uniform(0, 2 * math.pi)
    lean_dir = Vector((math.cos(lean_az), 0, math.sin(lean_az)))
    side_dir = Vector((-math.sin(lean_az), 0, math.cos(lean_az)))

    def trunk(t):
        along = lean * t ** 1.3 + bend * math.sin(t * math.pi * wiggle + phase) * t
        across = bend * 0.6 * math.sin(t * math.pi * 2.1 + phase * 1.7) * t
        return lean_dir * along + side_dir * across + Vector((0, height * t, 0))

    def trunk_radius(t):
        return radius * (1 - t) ** 0.75 + 0.035

    # Tronco: mais largo na raiz, afinando até a copa
    ts = [0.0, 0.04, 0.16, 0.3, 0.45, 0.6, 0.74, 0.87, 1.0]
    rings = [ring(trunk(t) - Vector((0, 0.12 if t == 0 else 0, 0)), trunk_radius(t) * (1.5 if t == 0 else 1)) for t in ts]
    mb.loft(rings, bark_rect(height), segments=6, cap_end=True)

    # Galhos: os de baixo mais compridos; saem girando em volta do tronco (ângulo áureo)
    az = rng.uniform(0, 2 * math.pi)
    for i in range(branches):
        t = 0.42 + 0.5 * i / (branches - 1) + rng.uniform(-0.02, 0.02)
        az += math.radians(137.5) + rng.uniform(-0.4, 0.4)
        # árvore varrida pelo vento: os galhos puxam para o lado da inclinação
        a = math.atan2(
            (1 - sweep) * math.sin(az) + sweep * math.sin(lean_az),
            (1 - sweep) * math.cos(az) + sweep * math.cos(lean_az),
        )
        out = Vector((math.cos(a), 0, math.sin(a)))
        across = Vector((-math.sin(a), 0, math.cos(a)))
        length = spread * (1.15 - 0.75 * t) * rng.uniform(0.8, 1.2)
        p0 = trunk(t)
        p1 = p0 + out * length * 0.5 + Vector((0, length * 0.2, 0))
        p2 = p0 + out * length + Vector((0, length * 0.16, 0))
        r0 = trunk_radius(t) * 0.5 + 0.02
        mb.loft(
            [ring(p, r, u_axis=across, f_axis=(0, 1, 0)) for p, r in ((p0, r0), (p1, r0 * 0.65), (p2, r0 * 0.3))],
            bark_rect(length),
            segments=4,
        )
        pad = min(1.9, max(0.95, 0.72 * length))
        add_pad(mb, p2 + Vector((0, 0.1, 0)), pad, rng)
        if length > 1.5:
            add_pad(mb, p1 + out * 0.1 + Vector((0, 0.35, 0)), pad * 0.75, rng)

    # Copa: almofadas no topo, achatadas, como no pinheiro velho
    top = trunk(1.0)
    add_pad(mb, top + Vector((0, 0.15, 0)), 1.5, rng)
    a = rng.uniform(0, 2 * math.pi)
    for k in range(3):
        a += 2 * math.pi / 3 + rng.uniform(-0.4, 0.4)
        add_pad(mb, trunk(0.9) + Vector((math.cos(a) * 1.0, 0.15, math.sin(a) * 1.0)), 1.1, rng)
    return mb


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'tree-pine.png'))
    tree.finish('pine', {name: build_pine(**params) for name, params in VARIANTS.items()}, image, spacing=7.0)


main()
