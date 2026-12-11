"""
Grama: tufos baixos, que cobrem o chão onde ele é de grama, e capim alto, que nasce em manchas nos
campos abertos. Placas em cruz recortadas pelo alfa da textura, com a normal para cima: a luz bate
nelas como bate no chão, e a base (na cor da textura do terreno) emenda com ele.

Cinco peças no mesmo .glb: `tuft_a`, `tuft_b`, `tuft_c` (tufos) e `tall_a`, `tall_b` (capim alto).

Rodar:  blender -b -P tools/blender/build-grass.py
Gera:   assets-src/grass.blend, assets-src/textures/grass.png, docs/previews/grass.png,
        frontend/public/assets/models/grass.glb

Espaço do jogo: x = direita, y = cima, z = frente. Metros. Cada peça nasce na origem.
"""
import fcntl
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from lib import export, preview  # noqa: E402
from lib.architecture import _scale_figure  # noqa: E402
from lib.mesh import MeshBuilder, to_bl  # noqa: E402
from lib.textures import Canvas, mix, srgb  # noqa: E402

TEX = 128
BUDGET = {'tuft': 12, 'tall': 24}

# Atlas: em cima, o tufo (largo e baixo); embaixo, dois capins altos
RECT_TUFT = (0.0, 0.5, 1.0, 1.0)
RECT_TALL_A = (0.0, 0.0, 0.5, 0.5)
RECT_TALL_B = (0.5, 0.0, 1.0, 0.5)

# As cores da textura de grama do terreno (build-terrain-textures.py), do pé à ponta
ROOT_GREEN = srgb('#3f5029')
MID_GREEN = srgb('#536634')
TIP_GREEN = srgb('#788c42')
DRY = srgb('#989456')
SEED = srgb('#b9a86a')

# largura, altura, placas, quanto o topo abre para fora, retângulo
PIECES = {
    'tuft_a': dict(width=0.62, height=0.34, cards=3, flare=0.06, rect=RECT_TUFT),
    'tuft_b': dict(width=0.8, height=0.27, cards=2, flare=0.1, rect=RECT_TUFT),
    'tuft_c': dict(width=0.48, height=0.43, cards=3, flare=0.04, rect=RECT_TUFT),
    'tall_a': dict(width=0.85, height=1.12, cards=3, flare=0.16, rect=RECT_TALL_A),
    'tall_b': dict(width=0.7, height=0.86, cards=3, flare=0.12, rect=RECT_TALL_B),
}


# ---------- textura ----------
def blades(U, V, rng, count, height, lean, width, dry=0.0, seeds=False):
    """Lâminas saindo da base, cada uma curvada para um lado. Devolve (cor, alfa)."""
    rgb = np.empty(U.shape + (3,))
    rgb[:] = MID_GREEN  # a cor de fora do recorte também é de grama: a borda não escurece de longe
    alpha = np.zeros(U.shape)
    order = sorted(range(count), key=lambda _: rng.random())
    for i in order:
        x0 = 0.06 + 0.88 * (i + rng.uniform(0.1, 0.9)) / count
        h = height * rng.uniform(0.55, 1.0)
        tip = x0 + rng.uniform(-lean, lean)
        w = width * rng.uniform(0.7, 1.2)
        t = np.clip(V / h, 0, 1)
        center = x0 + (tip - x0) * t ** 1.6
        mask = (V < h) & (np.abs(U - center) < w * (1 - t) ** 0.6 + 0.004)
        tone = rng.uniform(0.82, 1.14)
        col = mix(mix(ROOT_GREEN, MID_GREEN, np.clip(t * 2.2, 0, 1)), TIP_GREEN, np.clip(t * 1.6 - 0.6, 0, 1)) * tone
        if dry and rng.random() < dry:
            col = mix(col, DRY, np.clip(t * 1.5 - 0.3, 0, 1) * 0.7)
        if seeds and rng.random() < 0.45:
            # espiga na ponta
            head = ((V - h * 0.9) / (h * 0.1)) ** 2 + ((U - center) / (w * 1.1 + 0.012)) ** 2 < 1
            mask = mask | head
            col = np.where(head[..., None], SEED * (0.9 + 0.1 * tone), col)
        rgb[mask] = col[mask]
        alpha[mask] = 1
    alpha[V < 0.03] = 1  # o pé fechado, sem buraco junto ao chão
    rgb[V < 0.03] = ROOT_GREEN
    return rgb, alpha


def paint_texture(path):
    canvas = Canvas(TEX, fill='#536634', alpha=True)
    canvas.paint(RECT_TUFT, lambda U, V: blades(U, V, np.random.default_rng(7), 34, 0.95, 0.07, 0.016, dry=0.15))
    canvas.paint(RECT_TALL_A, lambda U, V: blades(U, V, np.random.default_rng(19), 15, 0.97, 0.16, 0.03, dry=0.3, seeds=True))
    canvas.paint(RECT_TALL_B, lambda U, V: blades(U, V, np.random.default_rng(23), 13, 0.97, 0.2, 0.034, dry=0.4))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('grass', path)


# ---------- malha ----------
def build(width, height, cards, flare, rect):
    mb = MeshBuilder()
    up = [(0, 1, 0)] * 4
    for k in range(cards):
        a = k * math.pi / cards + 0.3
        ax, az = math.cos(a) * width / 2, math.sin(a) * width / 2
        # o topo abre um pouco para o lado da placa: o tufo não fica uma cruz perfeita vista de cima
        ox, oz = -math.sin(a) * flare * (1 if k % 2 else -1), math.cos(a) * flare * (1 if k % 2 else -1)
        mb.add_face(
            [(-ax, -0.04, -az), (ax, -0.04, az), (ax * 1.1 + ox, height, az * 1.1 + oz), (-ax * 1.1 + ox, height, -az * 1.1 + oz)],
            [(0, 0), (1, 0), (1, 1), (0, 1)],
            rect,
            smooth=True,
            normals=up,
        )
    return mb


def main():
    export.reset_scene()
    bpy.context.preferences.filepaths.save_version = 0  # sem .blend1
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'grass.png'))
    material = preview.make_material('grass', image, cutout=True)

    spacing = 1.3
    objects, meshes = [], {}
    for i, (name, params) in enumerate(PIECES.items()):
        meshes[name] = build(**params)
        obj = meshes[name].to_object(name, material)
        obj.location.x = (i - (len(PIECES) - 1) / 2) * spacing  # lado a lado só no .blend
        objects.append(obj)

    export.save_blend(os.path.join(ROOT, 'assets-src', 'grass.blend'))
    size = export.export_glb(os.path.join(ROOT, 'frontend', 'public', 'assets', 'models', 'grass.glb'), objects)

    preview.setup_scene(height=1.7)
    figure = _scale_figure(preview.flat_material('scale-figure', (0.1, 0.75, 0.9)))
    figure.location = to_bl((-spacing * len(PIECES) / 2 - 0.3, 0, 0))
    ground = bpy.data.objects.new('preview-ground', bpy.data.meshes.new('preview-ground'))
    ground.data.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
    ground.data.materials.append(preview.flat_material('preview-ground', (0.1, 0.14, 0.055)))
    bpy.context.scene.collection.objects.link(ground)
    png = os.path.join(ROOT, 'docs', 'previews', 'grass.png')
    wide = spacing * len(PIECES) + 1.6
    with open(os.path.join(tempfile.gettempdir(), 'minasoko-blender-render.lock'), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        preview.render_grid(
            png,
            [dict(az=12, el=8, center=(-0.3, 0, 0.7), size=wide), dict(az=40, el=38, center=(-0.3, 0, 0.5), size=wide)],
            cols=1,
            res=(1100, 420),
        )

    for name, mb in meshes.items():
        budget = BUDGET[name.split('_')[0]]
        print(f'GRASS peca={name} triangulos={mb.triangles} altura={PIECES[name]["height"]:.2f} largura={PIECES[name]["width"]:.2f} m')
        if mb.triangles > budget:
            print(f'GRASS AVISO peca={name} passou do orcamento: {mb.triangles} > {budget} triangulos')
    print(f'GRASS_OK pecas={len(PIECES)} glb={size / 1024:.0f} KB textura={TEX}x{TEX}px previa=docs/previews/grass.png')


main()
