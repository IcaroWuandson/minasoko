"""
Kit das pedras: todo `build-rock-<tipo>.py` monta as variações com `Rock` e termina em `finish`,
para que os tipos saiam com o mesmo contrato e a mesma prévia.

Contrato de uma pedra (o jogo depende dele, ver frontend/src/world/rocks.ts):
  - um arquivo `rock-<tipo>.glb` com três objetos, `<tipo>_a`, `<tipo>_b` e `<tipo>_c`;
  - um material só, `rock-<tipo>`, com a textura (pequena) dentro do .glb;
  - a pedra assenta na origem, com uma parte enterrada (o chão do jogo é irregular); y = cima;
  - a colisão não vai no .glb: `frontend/src/data/rock-<tipo>.json` leva, por variação, a altura, o
    raio e os pontos de cada bloco da pedra. O jogo faz um sólido convexo de cada bloco.

Uma pedra é feita de um ou mais blocos: uma esfera de poucos lados, amassada com ruído, cortada
por planos (as faces lascadas) e achatada. Nas laterais a textura dá a volta na pedra (u) e sobe com
a altura (v): por isso o musgo fica em cima e a umidade embaixo, pintados na própria textura. As
faces viradas para cima usam a faixa de cima da textura, projetada de cima.
"""
import fcntl
import math
import os
import tempfile

import bpy
import numpy as np
from mathutils import Vector

from . import export, preview
from .architecture import _scale_figure
from .mesh import MeshBuilder, to_bl
from .textures import Canvas, fbm2, mix, smoothstep, srgb

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

SHARP = math.radians(38)  # duas faces com mais que isto entre si formam uma quina viva
SIDE_V = 0.66  # a textura até aqui é a lateral da pedra (v = altura); daí para cima, o topo visto de cima
TOP_V = 0.69


def icosphere(level=1):
    """Esfera de raio 1 feita de triângulos iguais: 20 no nível 0, 80 no nível 1."""
    t = (1 + math.sqrt(5)) / 2
    verts = [Vector(v).normalized() for v in (
        (-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
        (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1),
    )]
    faces = [
        (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
        (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5),
        (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
    ]
    for _ in range(level):
        middle = {}

        def mid(a, b):
            key = (min(a, b), max(a, b))
            if key not in middle:
                verts.append(((verts[a] + verts[b]) / 2).normalized())
                middle[key] = len(verts) - 1
            return middle[key]

        split = []
        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            split += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = split
    return verts, faces


class Rock:
    """Uma variação de pedra: a malha e os blocos da colisão."""

    def __init__(self, seed, wraps=2):
        self.rng = np.random.default_rng(seed)
        self.wraps = wraps  # quantas vezes a textura dá a volta na pedra
        self.blobs = []     # (pontos, faces) de cada bloco, no espaço do jogo

    def blob(self, size, center=(0, 0, 0), level=1, rough=0.16, lumps=3, cuts=5, sink=0.22, flat_top=None, turn=None):
        """
        Um bloco.
          size      meio-tamanho (x, y, z) antes dos cortes, em metros
          center    onde o bloco assenta: (x, altura da base acima do chão, z)
          rough     quanto cada vértice sai do lugar (fração do raio)
          lumps     calombos largos
          cuts      planos que lascam a pedra
          sink      fração da altura que fica abaixo de `center.y` (enterrada)
          flat_top  corta o topo reto nesta fração da altura (0 a 1): uma laje onde dá para subir
          turn      giro em torno do eixo vertical (rad); sem isto, sorteado
        """
        rng = self.rng
        dirs, faces = icosphere(level)
        lobes = [(_random_dir(rng), rng.uniform(-0.22, 0.3)) for _ in range(lumps)]
        planes = []
        for _ in range(cuts):
            n = _random_dir(rng)
            n.y = abs(n.y) * 0.8 - 0.15  # mais cortes de lado e de cima que por baixo
            planes.append((n.normalized(), rng.uniform(0.68, 0.9)))
        points = []
        for d in dirs:
            r = 1 + rng.uniform(-rough, rough) + sum(a * max(0.0, d.dot(n)) ** 2 for n, a in lobes)
            p = d * r
            for n, dist in planes:
                over = p.dot(n) - dist
                if over > 0:
                    p = p - n * over
            points.append(p)
        if flat_top is not None:
            top = -1 + 2 * flat_top
            points = [Vector((p.x, min(p.y, top), p.z)) for p in points]
        angle = rng.uniform(0, 2 * math.pi) if turn is None else turn
        co, si = math.cos(angle), math.sin(angle)
        low = min(p.y for p in points)
        high = max(p.y for p in points)
        placed = []
        for p in points:
            x, z = p.x * size[0], p.z * size[2]
            y = (p.y - low) / (high - low) * 2 * size[1] * (1 - sink) - 2 * size[1] * sink * (1 - (p.y - low) / (high - low))
            placed.append(Vector((center[0] + x * co - z * si, center[1] + y, center[2] + x * si + z * co)))
        self.blobs.append((placed, faces))
        return self

    @property
    def triangles(self):
        return sum(len(f) for _, f in self.blobs)

    def measure(self):
        pts = [p for points, _ in self.blobs for p in points]
        return dict(
            height=max(p.y for p in pts),
            below=-min(p.y for p in pts),
            radius=max(math.hypot(p.x, p.z) for p in pts),
        )

    def hulls(self):
        """Pontos de cada bloco, em (x, y, z, ...), arredondados: a colisão do jogo."""
        return [[round(c, 3) for p in points for c in p] for points, _ in self.blobs]

    def to_mesh(self):
        """
        Malha com quinas vivas onde as faces se dobram e luz suave no resto. Cada face leva os seus
        próprios vértices, com a normal média das vizinhas que estão quase no mesmo plano.
        """
        mb = MeshBuilder()
        size = self.measure()
        low, high = -size['below'], size['height']
        every = [p for points, _ in self.blobs for p in points]
        span = max(max(p.z for p in every) - min(p.z for p in every), 1e-6)
        back = min(p.z for p in every)
        for points, faces in self.blobs:
            normals = []
            for a, b, c in faces:
                n = (points[b] - points[a]).cross(points[c] - points[a])
                normals.append(n)  # o comprimento é o dobro da área: serve de peso
            around = {}
            for fi, f in enumerate(faces):
                for v in f:
                    around.setdefault(v, []).append(fi)
            middle = sum(points, Vector()) / len(points)
            for fi, f in enumerate(faces):
                if normals[fi].length < 1e-9:
                    continue  # face esmagada por um corte
                flip = normals[fi].dot(sum((points[v] for v in f), Vector()) / 3 - middle) < 0
                order = tuple(reversed(f)) if flip else f
                unit = normals[fi].normalized()
                ns = []
                for v in order:
                    total = Vector()
                    for other in around[v]:
                        if normals[other].length > 1e-9 and unit.angle(normals[other]) < SHARP:
                            total += normals[other]
                    ns.append(-total if flip else total)
                pts = [points[v] for v in order]
                if (-unit if flip else unit).y > 0.72:
                    # visto de cima: a faixa do topo cobre a pedra inteira de trás para a frente
                    k = (1 - TOP_V) / span
                    uvs = [(p.x * k, TOP_V + 0.02 + (1 - TOP_V - 0.04) * (p.z - back) / span) for p in pts]
                else:
                    uvs = self._uvs(pts, low, high)
                mb.add_face(pts, uvs, smooth=True, normals=ns)
        return mb

    def _uvs(self, pts, low, high):
        """u dá a volta na pedra (sem emenda dentro da face); v sobe com a altura."""
        center = sum(pts, Vector()) / len(pts)
        ref = math.atan2(center.z, center.x)
        uvs = []
        for p in pts:
            a = math.atan2(p.z, p.x) if math.hypot(p.x, p.z) > 0.02 else ref
            a = ref + math.atan2(math.sin(a - ref), math.cos(a - ref))
            v = (p.y - low) / max(high - low, 1e-6)
            uvs.append((a / (2 * math.pi) * self.wraps, (0.04 + 0.92 * v) * SIDE_V))
        return uvs


def _random_dir(rng):
    v = Vector(rng.normal(size=3))
    return v.normalized()


def paint(name, path, size=128, dark='#55554f', light='#8c8a80', vein='#2e2f33', lichen='#a8a898', moss='#55603a',
          moss_amount=0.7, moss_from=0.55, damp='#3c3a33', damp_to=0.24, seed=0):
    """
    Textura de pedra, que repete em u. Faixa de baixo (lateral, v = altura): úmida e escura junto ao
    chão, pedra com veios, rachaduras e líquen, musgo chegando ao topo. Faixa de cima: o topo da
    pedra visto de cima, tomado pelo musgo.
    """
    canvas = Canvas(size)
    stone, moss_c = (srgb(dark), srgb(light)), srgb(moss)

    def base(tile):
        col = mix(stone[0], stone[1], smoothstep(-0.45, 0.45, tile(3, 3, 4, 1)))
        # camadas inclinadas, mais claras
        col = mix(col, stone[1] * 1.08, smoothstep(0.2, 0.55, tile(2, 7, 3, 5)) * 0.3)
        # poucas rachaduras, finas e compridas
        crack = np.abs(tile(2, 3, 2, 9))
        col = mix(col, srgb(vein), (1 - smoothstep(0.0, 0.022, crack)) * 0.55)
        # manchas de líquen
        return mix(col, srgb(lichen), smoothstep(0.4, 0.6, tile(8, 8, 2, 13)) * 0.45)

    def grain(shape, s):
        return (np.random.default_rng(seed + s).random(shape) - 0.5)[..., None] * 0.045

    def side(U, V):
        def tile(fx, fy, octaves, s):
            return fbm2(U * fx, V * fy, octaves, (fx, None), seed + s)

        col = base(tile)
        wobble = tile(6, 3, 3, 17)
        col = mix(col, srgb(damp), (1 - smoothstep(damp_to * 0.3, damp_to, V + wobble * 0.08)) * 0.8)
        patchy = smoothstep(-0.3, 0.25, tile(6, 5, 3, 21))
        col = mix(col, moss_c, smoothstep(moss_from, moss_from + 0.25, V + wobble * 0.25) * patchy * moss_amount)
        col = col * (0.8 + 0.26 * V)[..., None]  # mais luz em cima, sombra junto ao chão
        return col + grain(U.shape, 3)

    def top(U, V):
        def tile(fx, fy, octaves, s):
            return fbm2(U * fx, V * fy, octaves, (fx, None), seed + 40 + s)

        col = base(tile) * 1.06
        patchy = smoothstep(-0.35, 0.15, tile(5, 2, 3, 21))
        col = mix(col, moss_c, patchy * min(1.0, moss_amount * 1.25))
        col = mix(col, moss_c * 1.3, smoothstep(0.2, 0.6, tile(12, 5, 2, 25)) * patchy * moss_amount * 0.6)
        return col + grain(U.shape, 4)

    canvas.paint((0, 0, 1, SIDE_V + 0.015), side)
    canvas.paint((0, SIDE_V + 0.015, 1, 1), top)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image(name, path)


def finish(kind, variants, image, budget, height, solid=True, spacing=None, frame=None):
    """
    Fecha um tipo de pedra. `variants`: dict nome ('a', 'b', 'c') -> Rock; `image`: a textura já
    salva em assets-src/textures/rock-<tipo>.png; `height`: faixa de altura esperada (m);
    `solid`: se a pedra bloqueia a Nagi (os blocos vão para o .json); `frame`: metros enquadrados
    na prévia.
    Gera:  assets-src/rock-<tipo>.blend · frontend/public/assets/models/rock-<tipo>.glb ·
           frontend/src/data/rock-<tipo>.json · docs/previews/rock-<tipo>.png (as variações lado a
           lado, de dois ângulos, com um boneco de 1,60 m para escala).
    """
    name = f'rock-{kind}'
    tag = name.upper().replace('-', '_')
    bpy.context.preferences.filepaths.save_version = 0  # sem .blend1
    material = preview.make_material(name, image)

    sizes = {key: rock.measure() for key, rock in variants.items()}
    widest = max(s['radius'] for s in sizes.values())
    spacing = spacing or widest * 2 + 0.6
    objects, meshes = [], {}
    for i, (key, rock) in enumerate(variants.items()):
        meshes[key] = rock.to_mesh()
        obj = meshes[key].to_object(f'{kind}_{key}', material)
        obj.location.x = (i - (len(variants) - 1) / 2) * spacing  # lado a lado só no .blend
        objects.append(obj)

    export.save_blend(os.path.join(ROOT, 'assets-src', f'{name}.blend'))
    size = export.export_glb(os.path.join(ROOT, 'frontend', 'public', 'assets', 'models', f'{name}.glb'), objects)
    export.write_json(
        os.path.join(ROOT, 'frontend', 'src', 'data', f'{name}.json'),
        {key: dict(height=round(sizes[key]['height'], 3), radius=round(sizes[key]['radius'], 3),
                   hulls=rock.hulls() if solid else []) for key, rock in variants.items()},
    )

    tall = max(s['height'] for s in sizes.values())
    wide = frame or spacing * len(variants) + 1.4
    preview.setup_scene(height=tall)
    figure = _scale_figure(preview.flat_material('scale-figure', (0.1, 0.75, 0.9)))
    figure.location = to_bl((-spacing * len(variants) / 2 - 0.15, 0, 0))
    ground = bpy.data.objects.new('preview-ground', bpy.data.meshes.new('preview-ground'))
    ground.data.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
    ground.data.materials.append(preview.flat_material('preview-ground', (0.2, 0.26, 0.13)))
    bpy.context.scene.collection.objects.link(ground)
    res = (1100, int(1100 * min(0.75, max(0.3, (tall + 0.6) / wide + 0.12))))
    png = os.path.join(ROOT, 'docs', 'previews', f'{name}.png')
    os.makedirs(os.path.dirname(png), exist_ok=True)
    look = (-0.3, 0, min(tall, 1.7) * 0.42)
    # Um render de cada vez na máquina, mesmo com vários Blenders rodando em paralelo
    with open(os.path.join(tempfile.gettempdir(), 'minasoko-blender-render.lock'), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        preview.render_grid(png, [dict(az=18, el=14, center=look, size=wide), dict(az=205, el=32, center=look, size=wide)], cols=1, res=res)

    lo, hi = height
    for key, rock in variants.items():
        s = sizes[key]
        triangles = meshes[key].triangles
        print(f'{tag} variacao={key} triangulos={triangles} altura={s["height"]:.2f} raio={s["radius"]:.2f} '
              f'enterrado={s["below"]:.2f} m blocos={len(rock.blobs)}')
        if triangles > budget:
            print(f'{tag} AVISO variacao={key} passou do orcamento: {triangles} > {budget} triangulos')
        if not lo <= s['height'] <= hi:
            print(f'{tag} AVISO variacao={key} altura fora da faixa do tipo ({lo} a {hi} m): {s["height"]:.2f} m')
        if s['below'] < 0.03:
            print(f'{tag} AVISO variacao={key} a pedra precisa de uma parte enterrada (desce {s["below"]:.2f} m)')
    w, h = image.size
    print(f'{tag}_OK variacoes={len(variants)} glb={size / 1024:.0f} KB textura={w}x{h}px previa=docs/previews/{name}.png')
