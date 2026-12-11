"""
Kit dos animais de quatro patas: todo `build-animal-<espécie>.py` descreve o bicho num dicionário
de medidas, pinta a textura e termina em `finish`, para que as espécies saiam com o mesmo esqueleto
e o mesmo contrato.

Contrato de um animal (o jogo depende dele, ver frontend/src/wildlife/):
  - um arquivo `animal-<espécie>.glb` com a malha `<espécie>` presa ao esqueleto `<espécie>-rig`;
  - um material só, `animal-<espécie>`, com a textura (128 px) dentro do .glb; orelhas e placas
    (galhada, crista de pelo) recortadas pelo alfa, visíveis dos dois lados;
  - pose de descanso: parado na origem, de pé nas quatro patas (cascos em y = 0), olhando para +z;
  - catorze ossos, alinhados com o mundo (rotação de descanso = identidade), os mesmos em toda espécie:
        root > hips > chest > neck > head
                    > tail
                    > hindleg_L > hindfoot_L        (L = +x, R = -x)
                    > hindleg_R > hindfoot_R
             chest > foreleg_L > forefoot_L
                   > foreleg_R > forefoot_R
    `hindleg` gira no quadril e `hindfoot` no jarrete; `foreleg` no ombro e `forefoot` no "joelho"
    da frente (o carpo);
  - nenhuma animação no arquivo: o jogo move os ossos em código;
  - `frontend/src/data/animal-<espécie>-skeleton.json` leva os ossos e as medidas.

Medidas (dicionário `spec`), tudo em metros, no espaço do jogo (x = direita, y = cima, z = frente):
  body     anéis do tronco, da garupa para o peito: (z, y, meia-largura, meia-altura)
  neck     anéis do pescoço e da cabeça, do peito até o focinho: (z, y, meia-largura, raio)
  head     índice do primeiro anel de `neck` que já é cabeça
  tail     anéis da cauda, da base à ponta: (z, y, meia-largura, raio)
  fore     dict(rings=[(x, y, z, raio em x, raio em z), ...], joint=i): a pata da frente ESQUERDA,
           do ombro ao casco (o último anel fica em y = 0); `joint` é o anel do carpo
  hind     igual, para a pata de trás esquerda; `joint` é o anel do jarrete
  ears     dict(at=(x, y, z), length, width, out, back, face): orelha esquerda, uma placa.
           `out` abre para o lado e `back` deita para trás (graus); `face` = 0 mostra a orelha de
           frente, 90 mostra de lado
  plates   opcional: placas recortadas a mais (galhada, crista). Cada uma é um
           dict(points=[4 pontos], bone='head', rect='extra', uvs=[4 pares], mirror=True)
  segments opcional: lados de cada tubo, dict(body=8, neck=6, leg=5, tail=5)
"""
import fcntl
import math
import os
import tempfile

import bpy
import numpy as np
from mathutils import Vector

from . import export, preview, rig
from .mesh import MeshBuilder, ring
from .textures import fbm2, smoothstep

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

BUDGET = 1200
BONES = (
    'root', 'hips', 'chest', 'neck', 'head', 'tail',
    'foreleg_L', 'forefoot_L', 'foreleg_R', 'forefoot_R',
    'hindleg_L', 'hindfoot_L', 'hindleg_R', 'hindfoot_R',
)

# Atlas, igual em toda espécie (u0, v0, u1, v1)
RECT = {
    'body': (0.0, 0.5, 0.625, 1.0),    # u: em volta (0,5 = lombo; 0 e 1 = barriga); v: da garupa (0) ao peito (1)
    'head': (0.625, 0.5, 1.0, 1.0),    # u: em volta (0,5 = nuca e testa; 0 e 1 = garganta); v: do peito (0) ao focinho (1)
    'fore': (0.0, 0.0, 0.25, 0.5),     # u: em volta (0,5 = frente da pata); v: do ombro (0) ao casco (1)
    'hind': (0.25, 0.0, 0.5, 0.5),     # idem, pata de trás
    'tail': (0.5, 0.0, 0.75, 0.5),     # u: em volta (0,5 = de cima); v: da base (0) à ponta (1)
    'ear': (0.75, 0.25, 1.0, 0.5),     # recortada: v da base (0) à ponta (1)
    'extra': (0.75, 0.0, 1.0, 0.25),   # recortada: galhada, crista, o que a espécie quiser
}


# ---------- textura ----------
def belly(U):
    """0 no lombo (u = 0,5) e 1 na barriga (u = 0 e 1): para clarear por baixo."""
    return np.abs(U - 0.5) * 2


def fur(U, V, seed=0, strands=26, depth=0.16):
    """Sombra de pelo (para multiplicar a cor): fios finos ao longo de v, com manchas largas por cima."""
    fine = fbm2(U * strands, V * 5, 3, seed=seed)
    broad = fbm2(U * 4, V * 4, 3, seed=seed + 31)
    return (1 + depth * fine + depth * 0.7 * broad)[..., None]


def path_v(rings):
    """Coordenada v (0 a 1) de cada anel de `body`, `neck` ou `tail`: para achar onde pintar olho e focinho."""
    d = [0.0]
    for a, b in zip(rings, rings[1:]):
        d.append(d[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return [x / d[-1] for x in d]


def leg_v(rings):
    """Coordenada v (0 a 1) de cada anel de uma pata."""
    d = [0.0]
    for a, b in zip(rings, rings[1:]):
        d.append(d[-1] + math.dist(a[:3], b[:3]))
    return [x / d[-1] for x in d]


def eyes(U, V, v, u=0.18, size=0.035):
    """
    Máscaras do olho e da borda em volta dele, na faixa da cabeça: um de cada lado, a `u` do alto da
    cabeça e na altura `v` (usar path_v para achar o v do crânio).
    """
    d = np.minimum(np.hypot((U - 0.5 + u) * 0.75, V - v), np.hypot((U - 0.5 - u) * 0.75, V - v))
    return (d < size).astype(float), (d < size * 1.6).astype(float)


def ear_alpha(U, V, point=0.6):
    """Alfa da orelha: folha larga embaixo do meio e pontuda em cima. `point`: 0 = redonda, 1 = bem pontuda."""
    half = 0.5 * np.sin(np.pi * np.clip(0.18 + V * 0.82, 0, 1) ** (1 - 0.45 * point)) ** (0.6 + 0.5 * point)
    return (np.abs(U - 0.5) < half * 0.96).astype(float)


# ---------- malha e esqueleto ----------
def bones_of(spec):
    """(nome, pai, posição absoluta) de cada osso, na ordem de BONES."""
    neck, tail = spec['neck'], spec['tail']
    f0 = spec['fore']['rings'][0]
    fj = spec['fore']['rings'][spec['fore']['joint']]
    h0 = spec['hind']['rings'][0]
    hj = spec['hind']['rings'][spec['hind']['joint']]
    return [
        ('root', None, (0, 0, 0)),
        ('hips', 'root', (0, h0[1], h0[2])),
        ('chest', 'hips', (0, f0[1], f0[2])),
        ('neck', 'chest', (0, neck[0][1], neck[0][0])),
        ('head', 'neck', (0, neck[spec['head']][1], neck[spec['head']][0])),
        ('tail', 'hips', (0, tail[0][1], tail[0][0])),
        ('foreleg_L', 'chest', (f0[0], f0[1], f0[2])),
        ('forefoot_L', 'foreleg_L', (fj[0], fj[1], fj[2])),
        ('foreleg_R', 'chest', (-f0[0], f0[1], f0[2])),
        ('forefoot_R', 'foreleg_R', (-fj[0], fj[1], fj[2])),
        ('hindleg_L', 'hips', (h0[0], h0[1], h0[2])),
        ('hindfoot_L', 'hindleg_L', (hj[0], hj[1], hj[2])),
        ('hindleg_R', 'hips', (-h0[0], h0[1], h0[2])),
        ('hindfoot_R', 'hindleg_R', (-hj[0], hj[1], hj[2])),
    ]


def _across(rings, i, flip=False):
    """Eixo "de cima" de um anel atravessado no caminho (z, y) dos anéis."""
    a = rings[max(i - 1, 0)]
    b = rings[min(i + 1, len(rings) - 1)]
    d = Vector((0, b[1] - a[1], b[0] - a[0])).normalized()
    return (0, -d.z, d.y) if flip else (0, d.z, -d.y)


def build_mesh(spec):
    seg = dict(body=8, neck=6, leg=5, tail=5)
    seg.update(spec.get('segments', {}))
    mb = MeshBuilder()

    # Tronco: da garupa para o peito; a pele passa do quadril para o peito ao longo do lombo
    hip_z = spec['hind']['rings'][0][2]
    chest_z = spec['fore']['rings'][0][2]

    def spine(z):
        t = float(smoothstep(hip_z, chest_z, z))
        return {'hips': 1 - t, 'chest': t}

    mb.loft(
        [ring((0, y, z), hw, hh, w=spine(z), u_axis=(1, 0, 0), f_axis=(0, 1, 0)) for z, y, hw, hh in spec['body']],
        RECT['body'], segments=seg['body'], cap_start=True, cap_end=True,
    )

    # Pescoço e cabeça: os anéis ficam de través ao caminho, com a nuca em u = 0,5
    neck = spec['neck']
    rings = []
    for i, (z, y, hw, r) in enumerate(neck):
        bone = 'head' if i >= spec['head'] else 'neck'
        weights = {bone: 1} if i > 0 else {'chest': 0.5, 'neck': 0.5}
        rings.append(ring((0, y, z), hw, r, w=weights, u_axis=(1, 0, 0), f_axis=_across(neck, i)))
    mb.loft(rings, RECT['head'], segments=seg['neck'], cap_end=True)

    # Cauda: da base à ponta, com o lado de cima em u = 0,5
    tail = spec['tail']
    rings = []
    for i, (z, y, hw, r) in enumerate(tail):
        weights = {'tail': 1} if i > 0 else {'hips': 0.5, 'tail': 0.5}
        rings.append(ring((0, y, z), hw, r, w=weights, u_axis=(1, 0, 0), f_axis=_across(tail, i, flip=True)))
    mb.loft(rings, RECT['tail'], segments=seg['tail'], cap_end=True)

    side = MeshBuilder()

    # Patas esquerdas: do ombro (ou quadril) ao casco
    for part, upper, lower in (('fore', 'foreleg_L', 'forefoot_L'), ('hind', 'hindleg_L', 'hindfoot_L')):
        joint = spec[part]['joint']
        rings = []
        for i, (x, y, z, rx, rz) in enumerate(spec[part]['rings']):
            weights = {upper: 1} if i < joint else ({upper: 0.5, lower: 0.5} if i == joint else {lower: 1})
            rings.append(ring((x, y, z), rx, rz, w=weights, u_axis=(1, 0, 0), f_axis=(0, 0, 1)))
        side.loft(rings, RECT[part], segments=seg['leg'], cap_end=True)

    # Orelha esquerda: uma placa
    ears = spec.get('ears')
    if ears:
        out, back, face = (math.radians(ears.get(k, v)) for k, v in (('out', 35), ('back', 10), ('face', 45)))
        base = Vector(ears['at'])
        along = Vector((math.sin(out), math.cos(out) * math.cos(back), -math.cos(out) * math.sin(back)))
        wide = Vector((math.cos(face), 0, -math.sin(face)))
        wide = (wide - along * wide.dot(along)).normalized()
        hw = ears['width'] / 2
        tip = base + along * ears['length']
        normal = wide.cross(along)
        if normal.x + normal.z < 0:
            normal = -normal
        side.add_face(
            [base - wide * hw, base + wide * hw, tip + wide * hw, tip - wide * hw],
            [(0, 0), (1, 0), (1, 1), (0, 1)], RECT['ear'], smooth=True, normals=[normal] * 4,
        )
        for i in range(len(side.verts) - 4, len(side.verts)):
            side.weights[i] = {'head': 1}

    # Placas a mais (galhada, crista de pelo)
    for plate in spec.get('plates', ()):
        target = side if plate.get('mirror', True) else mb
        pts = [Vector(p) for p in plate['points']]
        normal = (pts[1] - pts[0]).cross(pts[3] - pts[0]).normalized()
        target.add_face(
            pts, plate.get('uvs', [(0, 0), (1, 0), (1, 1), (0, 1)]), RECT[plate.get('rect', 'extra')],
            smooth=True, normals=[plate.get('normal', normal)] * 4,
        )
        bone = plate.get('bone', 'head')
        for i in range(len(target.verts) - 4, len(target.verts)):
            target.weights[i] = dict(bone) if isinstance(bone, dict) else {bone: 1}

    mb.both_sides(side)
    return mb


def measures(spec):
    body, neck = spec['body'], spec['neck']
    f0 = spec['fore']['rings'][0]
    fj = spec['fore']['rings'][spec['fore']['joint']]
    h0 = spec['hind']['rings'][0]
    hj = spec['hind']['rings'][spec['hind']['joint']]
    return dict(
        length=round(neck[-1][0] - body[0][0], 3),
        shoulder=round(max(y + hh for _, y, _, hh in body[len(body) // 2:]), 3),
        height=round(max(y + r for _, y, _, r in neck), 3),
        width=round(2 * max(max(hw for _, _, hw, _ in body), f0[0] + f0[3], h0[0] + h0[3]), 3),
        foreUpper=round(f0[1] - fj[1], 3),
        foreLower=round(fj[1], 3),
        hindUpper=round(h0[1] - hj[1], 3),
        hindLower=round(hj[1], 3),
    )


# ---------- pose de passada, só para a prévia ----------
# Graus em torno de x, nos eixos do jogo: positivo leva a pata para trás.
# O jogo tem a sua própria pose (frontend/src/wildlife/animal-pose.ts); esta é só para conferir a pele.
def stride_pose():
    return {
        'foreleg_L': (-26, 0, 0), 'forefoot_L': (8, 0, 0),
        'foreleg_R': (16, 0, 0), 'forefoot_R': (46, 0, 0),
        'hindleg_L': (24, 0, 0), 'hindfoot_L': (-8, 0, 0),
        'hindleg_R': (-12, 0, 0), 'hindfoot_R': (-34, 0, 0),
        'neck': (14, 0, 0), 'head': (-6, 14, 0), 'tail': (-22, 0, 0), 'chest': (-3, 0, 0),
    }


def _cube(name, side, material):
    cube = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    h = side / 2
    cube.data.from_pydata(
        [(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0), (-h, -h, side), (h, -h, side), (h, h, side), (-h, h, side)], [],
        [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
    )
    cube.data.materials.append(material)
    bpy.context.scene.collection.objects.link(cube)
    return cube


def finish(species, spec, image, budget=BUDGET, pose=None):
    """
    Fecha uma espécie. `spec`: as medidas (ver o topo do arquivo); `image`: a textura já salva em
    assets-src/textures/animal-<espécie>.png; `pose`: a pose da prévia (padrão: stride_pose()).
    Gera:  assets-src/animal-<espécie>.blend · frontend/public/assets/models/animal-<espécie>.glb ·
           frontend/src/data/animal-<espécie>-skeleton.json · docs/previews/animal-<espécie>.png
           (em cima: parado, de lado, de três quartos, de frente e de cima; embaixo: em passada, de
           lado, por trás e pelo outro lado, e a cabeça de perto. O cubo azul tem 25 cm de lado.)
    """
    name = f'animal-{species}'
    tag = name.upper().replace('-', '_')
    bpy.context.preferences.filepaths.save_version = 0  # sem .blend1
    material = preview.make_material(name, image, cutout=True)
    bones = bones_of(spec)
    size = measures(spec)

    mb = build_mesh(spec)
    mesh_obj = mb.to_object(species, material)
    arm_obj = rig.build_armature(f'{species}-rig', bones)
    rig.bind(mesh_obj, arm_obj)

    export.write_json(
        os.path.join(ROOT, 'frontend', 'src', 'data', f'{name}-skeleton.json'),
        {'generatedBy': f'tools/blender/build-{name}.py', 'measures': size, 'bones': rig.local_positions(bones)},
    )
    export.save_blend(os.path.join(ROOT, 'assets-src', f'{name}.blend'))
    glb = export.export_glb(os.path.join(ROOT, 'frontend', 'public', 'assets', 'models', f'{name}.glb'), [arm_obj, mesh_obj])

    # Prévia: um segundo bicho, em passada, ao lado (não vai para o .glb nem para o .blend)
    top = max(v.y for v in mb.verts)  # com orelhas e galhada
    back = min(v.z for v in mb.verts)  # com a cauda
    front = max(v.z for v in mb.verts)
    cube_gap = 0.06
    frame = max(front - back + cube_gap + 0.25, top) * 1.16
    gap = frame * 3
    twin_mesh = build_mesh(spec).to_object(f'{species}-passada', material)
    twin_arm = rig.build_armature(f'{species}-passada-rig', bones)
    rig.bind(twin_mesh, twin_arm)
    twin_arm.location.x = gap
    rig.pose(twin_arm, pose or stride_pose())

    preview.setup_scene(height=frame)
    blue = preview.flat_material('cubo-25cm', (0.1, 0.75, 0.9))
    mid_z = (back - cube_gap - 0.25 + front) / 2
    cubes = []
    for x in (0.0, gap):
        cube = _cube('cubo-25cm', 0.25, blue)
        # atrás da cauda e para o lado direito dele: não tapa o bicho em nenhuma vista
        cube.location = (x - size['width'] * 0.5 - 0.14, -(back - cube_gap - 0.125), 0)
        cubes.append(cube)
    rest_only = [twin_mesh, cubes[1]]
    twin_only = [mesh_obj, cubes[0]]
    mid = (0.0, -mid_z, top * 0.5)
    twin = (gap, -mid_z, top * 0.5)
    head = spec['neck'][spec['head']]
    tiles = [
        dict(az=90, el=4, center=mid, size=frame, hide=rest_only),
        dict(az=40, el=14, center=mid, size=frame, hide=rest_only),
        dict(az=0, el=6, center=mid, size=frame, hide=rest_only),
        dict(az=0, el=88, center=mid, size=frame, hide=rest_only),
        dict(az=90, el=4, center=twin, size=frame, hide=twin_only),
        dict(az=145, el=16, center=twin, size=frame, hide=twin_only),
        dict(az=-90, el=4, center=twin, size=frame, hide=twin_only),
        dict(az=55, el=8, center=(0.0, -(head[0] + spec['neck'][-1][0]) / 2, head[1]), size=max(size['length'], top) * 0.5, hide=rest_only),
    ]
    png = os.path.join(ROOT, 'docs', 'previews', f'{name}.png')
    os.makedirs(os.path.dirname(png), exist_ok=True)
    # Um render por vez: vários scripts podem estar rodando juntos
    with open(os.path.join(tempfile.gettempdir(), 'minasoko-blender-render.lock'), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        preview.render_grid(png, tiles, cols=4, res=(420, 360))

    print(f'{tag} triangulos={mb.triangles} comprimento={size["length"]:.2f} ombro={size["shoulder"]:.2f} '
          f'altura={size["height"]:.2f} largura={size["width"]:.2f} m')
    print(f'{tag} v dos aneis: body={[round(v, 2) for v in path_v(spec["body"])]} '
          f'neck={[round(v, 2) for v in path_v(spec["neck"])]} tail={[round(v, 2) for v in path_v(spec["tail"])]} '
          f'fore={[round(v, 2) for v in leg_v(spec["fore"]["rings"])]} hind={[round(v, 2) for v in leg_v(spec["hind"]["rings"])]}')
    if mb.triangles > budget:
        print(f'{tag} AVISO passou do orcamento: {mb.triangles} > {budget} triangulos')
    if mb.triangles < 300:
        print(f'{tag} AVISO menos de 300 triangulos: {mb.triangles}')
    for part in ('fore', 'hind'):
        if abs(spec[part]['rings'][-1][1]) > 1e-6:
            print(f'{tag} AVISO o casco de "{part}" nao esta em y = 0')
    w, hgt = image.size
    if max(w, hgt) > 128:
        print(f'{tag} AVISO textura maior que 128 px: {w}x{hgt}')
    print(f'{tag}_OK glb={glb / 1024:.0f} KB textura={w}x{hgt}px previa=docs/previews/{name}.png')
