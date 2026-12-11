"""
Kit dos pássaros: todo `build-bird-<espécie>.py` descreve a ave num dicionário de medidas, pinta a
textura e termina em `finish`, para que as espécies saiam com o mesmo esqueleto e o mesmo contrato.

Contrato de um pássaro (o jogo depende dele, ver frontend/src/wildlife/):
  - um arquivo `bird-<espécie>.glb` com a malha `<espécie>` presa ao esqueleto `<espécie>-rig`;
  - um material só, `bird-<espécie>`, com a textura (64 a 128 px) dentro do .glb e as penas das
    asas e da cauda recortadas pelo alfa, visíveis dos dois lados;
  - pose de descanso: em pé na origem (pés em y = 0), corpo na horizontal, olhando para +z, asas
    abertas para os lados e pernas esticadas para baixo;
  - onze ossos, alinhados com o mundo (rotação de descanso = identidade), os mesmos em toda espécie:
        root > body > neck > head
                    > tail
                    > wing_L > wingtip_L      (L = +x, R = -x)
                    > wing_R > wingtip_R
                    > leg_L, leg_R
  - nenhuma animação no arquivo: o jogo move os ossos em código;
  - `frontend/src/data/bird-<espécie>-skeleton.json` leva os ossos e as medidas (envergadura,
    comprimento, altura e comprimento da perna).

Medidas (dicionário `spec`), tudo em metros, no espaço do jogo (x = direita, y = cima, z = frente):
  body     anéis do corpo, da cauda para o peito: (z, y, meia-largura, meia-altura)
  neck     anéis do pescoço e da cabeça, do peito para a nuca/testa: (z, y, meia-largura, raio)
  head     índice do primeiro anel de `neck` que já é cabeça
  beak     dict(length, radius, drop): cone a partir do último anel de `neck`; `drop` baixa a ponta
  wing     dict(shoulder=(x, y, z), wrist, tip, chord_root, chord_wrist, chord_tip, sweep):
           `wrist` e `tip` são distâncias em x a partir do ombro; as cordas são a largura (em z) da
           placa em cada ponto; `sweep` recua a ponta em z. A forma da asa vem do alfa da textura.
  tail     dict(base=(y, z), length, width_base, width_tip, lift)
  legs     dict(hip=(x, y, z), radius, foot): a perna desce do quadril até o chão
"""
import fcntl
import math
import os
import tempfile

import bpy
import numpy as np
from mathutils import Quaternion, Vector

from . import export, preview, rig
from .mesh import MeshBuilder, ring, to_bl
from .textures import mix, smoothstep, srgb

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

BUDGET = 300
BONES = ('root', 'body', 'neck', 'head', 'tail', 'wing_L', 'wingtip_L', 'wing_R', 'wingtip_R', 'leg_L', 'leg_R')

# Atlas, igual em toda espécie (u0, v0, u1, v1)
RECT = {
    'wing': (0.0, 0.0, 0.62, 0.5),    # u: do ombro (0) à ponta (1); v: da borda de trás (0) à da frente (1)
    'tail': (0.62, 0.0, 1.0, 0.5),    # u: de um lado ao outro; v: da ponta (0) à base (1)
    'body': (0.0, 0.5, 0.5, 1.0),     # u: em volta (0,5 = costas; 0 e 1 = barriga); v: da cauda (0) ao peito (1)
    'head': (0.5, 0.5, 0.82, 1.0),    # u: em volta (0,5 = nuca e alto da cabeça); v: do peito (0) à testa (1)
    'beak': (0.82, 0.75, 1.0, 1.0),   # v: da base (0) à ponta (1)
    'leg': (0.82, 0.5, 1.0, 0.75),    # v: do quadril (0) ao pé (1)
}


# ---------- textura: formas recortadas ----------
def wing_alpha(U, V, taper=0.55, point=0.5, scallops=9, fingers=0, finger_from=0.72, round_tip=0.08):
    """
    Alfa da asa aberta vista de cima.
      taper        quanto a corda encolhe do ombro à ponta (0 = retangular, 1 = some)
      point        onde fica a ponta na corda (0 = na borda de trás, 1 = na borda da frente)
      scallops     ondas na borda de trás (as pontas das penas)
      fingers      penas da ponta separadas como dedos (rapinas, corvos); 0 = ponta inteira
      finger_from  a partir de que fração da envergadura os dedos se separam
    """
    chord = 1 - taper * U ** 1.6
    lead = point + (1 - point) * chord - round_tip * smoothstep(0.75, 1.0, U)
    trail = point * (1 - chord) + 0.035 * np.abs(np.sin(U * math.pi * scallops)) * (1 - U * 0.5) + 0.02
    inside = (V < lead) & (V > trail) & (U < 0.985)
    if fingers:
        # Fendas entre as penas da ponta, abrindo em leque
        slot = np.abs(np.sin((V - trail) / np.maximum(lead - trail, 1e-4) * math.pi * fingers))
        gap = (U > finger_from) & (slot < 0.5 * smoothstep(finger_from, 1.0, U))
        inside &= ~gap
    return inside.astype(float)


def tail_alpha(U, V, fan=0.35, feathers=6, notch=0.0, round_tip=0.5):
    """
    Alfa da cauda: estreita na base (v = 1) e aberta na ponta (v = 0).
      fan        quanto ela abre da base à ponta (0 = reta)
      notch      entalhe no meio da ponta (cauda de milhafre); negativo = ponta em cunha
      round_tip  arredonda os cantos da ponta
    """
    half = 0.5 * (1 - fan * V)
    side = np.abs(U - 0.5)
    end = 0.04 + 0.03 * np.abs(np.sin(U * math.pi * feathers)) + notch * (1 - side * 2) * 0.5 + round_tip * 0.3 * (side * 2) ** 3
    return ((side < half) & (V > end)).astype(float)


def feather_rows(U, V, rows=4, per_row=10, depth=0.28, seed=0):
    """
    Sombra de penas em fileiras sobrepostas (para multiplicar a cor): cada pena é mais clara na
    ponta e escura onde a de cima a cobre. Fileiras ao longo de v, penas ao longo de u.
    """
    rng = np.random.default_rng(seed)
    shade = np.ones(U.shape)
    row = np.floor(V * rows)
    t = V * rows - row
    offset = rng.uniform(0, 1, size=rows + 1)[np.clip(row.astype(int), 0, rows)]
    f = np.abs(np.sin((U * per_row + offset) * math.pi))
    shade *= 1 - depth * (1 - t) * (0.5 + 0.5 * f)
    shade *= 1 - depth * 0.6 * (1 - smoothstep(0.0, 0.25, f))
    return shade[..., None]


def eye(U, V, at=(0.27, 0.74), size=0.05):
    """Máscaras do olho e do anel em volta dele, para a faixa da cabeça: um olho de cada lado."""
    d = np.minimum(np.hypot((U - at[0]) * 1.0, V - at[1]), np.hypot((U - (1 - at[0])) * 1.0, V - at[1]))
    return (d < size).astype(float), (d < size * 1.7).astype(float)


# ---------- malha e esqueleto ----------
def bones_of(spec):
    """(nome, pai, posição absoluta) de cada osso, na ordem de BONES."""
    body = spec['body']
    mid = body[len(body) // 2]
    neck = spec['neck']
    sx, sy, sz = spec['wing']['shoulder']
    hx, hy, hz = spec['legs']['hip']
    ty, tz = spec['tail']['base']
    return [
        ('root', None, (0, 0, 0)),
        ('body', 'root', (0, mid[1], mid[0])),
        ('neck', 'body', (0, neck[0][1], neck[0][0])),
        ('head', 'neck', (0, neck[spec['head']][1], neck[spec['head']][0])),
        ('tail', 'body', (0, ty, tz)),
        ('wing_L', 'body', (sx, sy, sz)),
        ('wingtip_L', 'wing_L', (sx + spec['wing']['wrist'], sy, sz)),
        ('wing_R', 'body', (-sx, sy, sz)),
        ('wingtip_R', 'wing_R', (-sx - spec['wing']['wrist'], sy, sz)),
        ('leg_L', 'body', (hx, hy, hz)),
        ('leg_R', 'body', (-hx, hy, hz)),
    ]


def build_mesh(spec, segments=6):
    mb = MeshBuilder()

    # Corpo: da cauda para o peito
    mb.loft(
        [ring((0, y, z), rx, ry, w={'body': 1}, u_axis=(1, 0, 0), f_axis=(0, 1, 0)) for z, y, rx, ry in spec['body']],
        RECT['body'], segments=segments, cap_start=True, cap_end=True,
    )

    # Pescoço e cabeça: os anéis ficam de través ao caminho, com as costas em u = 0,5
    neck = spec['neck']
    rings = []
    for i, (z, y, rx, r) in enumerate(neck):
        a = neck[max(i - 1, 0)]
        b = neck[min(i + 1, len(neck) - 1)]
        d = Vector((0, b[1] - a[1], b[0] - a[0])).normalized()
        bone = 'head' if i >= spec['head'] else 'neck'
        weights = {bone: 1} if i > 0 else {'body': 0.5, 'neck': 0.5}
        rings.append(ring((0, y, z), rx, r, w=weights, u_axis=(1, 0, 0), f_axis=(0, d.z, -d.y)))
    mb.loft(rings, RECT['head'], segments=segments, cap_end=True)

    # Bico: cone a partir do último anel
    beak = spec['beak']
    a, b = neck[-2], neck[-1]
    d = Vector((0, b[1] - a[1], b[0] - a[0])).normalized()
    forward = Vector((0, -0.15, 1)).normalized() if abs(d.z) < 0.5 else d
    base = Vector((0, b[1] - neck[-1][3] * 0.25, b[0])) + forward * neck[-1][3] * 0.5
    tip = base + forward * beak['length'] + Vector((0, -beak.get('drop', 0), 0))
    across = Vector((0, forward.z, -forward.y))
    mb.loft(
        [ring(base, beak['radius'], w={'head': 1}, f_axis=across), ring(tip, beak['radius'] * 0.12, w={'head': 1}, f_axis=across)],
        RECT['beak'], segments=4, cap_end=True,
    )

    # Cauda: uma placa, recortada pelo alfa
    tail = spec['tail']
    ty, tz = tail['base']
    wb, wt = tail['width_base'] / 2, tail['width_tip'] / 2
    end_y, end_z = ty + tail.get('lift', 0), tz - tail['length']
    mb.add_face(
        [(-wb, ty, tz), (wb, ty, tz), (wt, end_y, end_z), (-wt, end_y, end_z)],
        [(0.5 - 0.5 * wb / max(wb, wt), 1), (0.5 + 0.5 * wb / max(wb, wt), 1), (0.5 + 0.5 * wt / max(wb, wt), 0), (0.5 - 0.5 * wt / max(wb, wt), 0)],
        RECT['tail'], smooth=True, normals=[(0, 1, 0)] * 4,
    )
    for i in range(len(mb.verts) - 4, len(mb.verts)):
        mb.weights[i] = {'tail': 1}

    side = MeshBuilder()

    # Asa esquerda (+x): duas placas, do ombro ao punho e do punho à ponta
    wing = spec['wing']
    sx, sy, sz = wing['shoulder']
    span = wing['tip']
    widest = max(wing['chord_root'], wing['chord_wrist'], wing['chord_tip'])

    def edge(x, chord, sweep=0.0):
        """Borda da frente e de trás da placa a `x` do ombro, com as coordenadas de textura."""
        front = sz + wing['chord_root'] * 0.38 - sweep
        back = front - chord
        v_front = 1.0
        v_back = 1.0 - chord / widest
        return (sx + x, sy, front), (sx + x, sy, back), (x / span, v_front), (x / span, v_back)

    a_f, a_b, ua_f, ua_b = edge(0, wing['chord_root'])
    b_f, b_b, ub_f, ub_b = edge(wing['wrist'], wing['chord_wrist'], wing.get('sweep', 0) * wing['wrist'] / span)
    c_f, c_b, uc_f, uc_b = edge(span, wing['chord_tip'], wing.get('sweep', 0))
    up = [(0, 1, 0)] * 4
    for pts, uvs, bone in (
        # ordem dos pontos com a face para cima, como a normal
        ([a_f, b_f, b_b, a_b], [ua_f, ub_f, ub_b, ua_b], 'wing_L'),
        ([b_f, c_f, c_b, b_b], [ub_f, uc_f, uc_b, ub_b], 'wingtip_L'),
    ):
        side.add_face(pts, uvs, RECT['wing'], smooth=True, normals=up)
        for i in range(len(side.verts) - 4, len(side.verts)):
            side.weights[i] = {bone: 1}

    # Perna esquerda: do quadril ao chão, e o pé
    legs = spec['legs']
    hx, hy, hz = legs['hip']
    r = legs['radius']
    side.loft(
        [ring((hx, hy, hz), r * 1.7, w={'leg_L': 1}, u_axis=(1, 0, 0), f_axis=(0, 0, 1)),
         ring((hx, hy * 0.45, hz), r, w={'leg_L': 1}, u_axis=(1, 0, 0), f_axis=(0, 0, 1)),
         ring((hx, 0.004, hz), r, w={'leg_L': 1}, u_axis=(1, 0, 0), f_axis=(0, 0, 1))],
        RECT['leg'], segments=3,
    )
    foot = legs['foot']
    side.add_face(
        [(hx - foot * 0.5, 0.006, hz - foot * 0.35), (hx + foot * 0.5, 0.006, hz - foot * 0.35), (hx + foot * 0.6, 0.006, hz + foot), (hx - foot * 0.6, 0.006, hz + foot)],
        [(0.1, 0.7), (0.9, 0.7), (0.9, 1), (0.1, 1)], RECT['leg'], smooth=True, normals=up,
    )
    for i in range(len(side.verts) - 4, len(side.verts)):
        side.weights[i] = {'leg_L': 1}

    mb.both_sides(side)
    return mb


def measures(spec):
    wing = spec['wing']
    neck = spec['neck']
    tail = spec['tail']
    return dict(
        span=round(2 * (wing['shoulder'][0] + wing['tip']), 3),
        length=round(neck[-1][0] + spec['beak']['length'] - (tail['base'][1] - tail['length']), 3),
        height=round(max(y + r for _, y, _, r in neck), 3),
        legLength=round(spec['legs']['hip'][1], 3),
    )


# ---------- pose pousada, só para a prévia ----------
# Rotações em graus, nos eixos do jogo; o lado direito é o espelho (y e z trocam de sinal).
# O jogo tem a sua própria pose (frontend/src/wildlife/bird-pose.ts); esta é só para conferir o modelo.
def perched_pose(pitch=25.0, fold=80.0, droop=22.0, tuck=0.4):
    return {
        'body': (-pitch, 0, 0),
        'neck': (pitch * 0.5, 0, 0),
        'head': (pitch * 0.5, 0, 0),
        'tail': (pitch * 0.4, 0, 0),
        'leg_L': (pitch, 0, 0),
        'wing_L': ('fold', fold, droop),
        'wingtip_L': ('tip', -6, tuck),  # a ponta encolhe: asa fechada tem metade do comprimento
    }


def _apply_pose(arm, pose):
    def world_quat(rot):
        if rot[0] == 'tip':
            q = Quaternion((0, 1, 0), math.radians(rot[1]))
        elif rot[0] == 'fold':
            # dobra para trás (em torno de y) e depois deixa a borda da frente cair (em torno do comprimento)
            q = Quaternion((0, 1, 0), math.radians(rot[1])) @ Quaternion((1, 0, 0), math.radians(rot[2]))
        else:
            q = Quaternion((0, 0, 1), math.radians(rot[2])) @ Quaternion((0, 1, 0), math.radians(rot[1])) @ Quaternion((1, 0, 0), math.radians(rot[0]))
        # eixos do jogo -> eixos do Blender
        return Quaternion((q.w, q.x, -q.z, q.y))

    def mirrored(q):
        return Quaternion((q.w, q.x, -q.y, -q.z))

    full = {}
    for name, rot in pose.items():
        q = world_quat(rot)
        full[name] = q
        if name.endswith('_L'):
            full[name[:-2] + '_R'] = mirrored(q)
    for name, q in full.items():
        bone = arm.pose.bones[name]
        rest = arm.data.bones[name].matrix_local.to_quaternion()
        bone.rotation_mode = 'QUATERNION'
        bone.rotation_quaternion = rest.inverted() @ q @ rest
    for name, rot in pose.items():
        if rot[0] != 'tip':
            continue
        for bone_name in (name, name[:-2] + '_R'):
            # encolhe ao longo do x do mundo: acha qual eixo do osso é esse
            rest = arm.data.bones[bone_name].matrix_local.to_3x3()
            axis = max(range(3), key=lambda i: abs(rest.col[i].x))
            scale = [1.0, 1.0, 1.0]
            scale[axis] = rot[2]
            arm.pose.bones[bone_name].scale = scale


def finish(species, spec, image, budget=BUDGET, pose=None):
    """
    Fecha uma espécie. `spec`: as medidas (ver o topo do arquivo); `image`: a textura já salva em
    assets-src/textures/bird-<espécie>.png; `pose`: a pose pousada da prévia (padrão: perched_pose()).
    Gera:  assets-src/bird-<espécie>.blend · frontend/public/assets/models/bird-<espécie>.glb ·
           frontend/src/data/bird-<espécie>-skeleton.json · docs/previews/bird-<espécie>.png
           (em cima: asas abertas, de cima, de frente e de lado; embaixo: pousado, de três ângulos.
           O cubo azul tem 10 cm de lado.)
    """
    name = f'bird-{species}'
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

    # Prévia: uma segunda ave, pousada, ao lado (não vai para o .glb nem para o .blend)
    gap = size['span'] * 0.5 + max(size['length'], 0.3)
    twin_mesh = build_mesh(spec).to_object(f'{species}-pousado', material)
    twin_arm = rig.build_armature(f'{species}-pousado-rig', bones)
    rig.bind(twin_mesh, twin_arm)
    twin_arm.location.x = gap * 3
    _apply_pose(twin_arm, pose or perched_pose())

    frame = max(size['span'], size['length'], size['height']) * 1.25
    preview.setup_scene(height=frame)
    cube = bpy.data.objects.new('cubo-10cm', bpy.data.meshes.new('cubo-10cm'))
    h = 0.05
    cube.data.from_pydata(
        [(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0), (-h, -h, 2 * h), (h, -h, 2 * h), (h, h, 2 * h), (-h, h, 2 * h)], [],
        [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
    )
    cube.data.materials.append(preview.flat_material('cubo-10cm', (0.1, 0.75, 0.9)))
    bpy.context.scene.collection.objects.link(cube)
    mid = size['height'] * 0.5
    front = (size['length'] * 0.2)
    png = os.path.join(ROOT, 'docs', 'previews', f'{name}.png')
    os.makedirs(os.path.dirname(png), exist_ok=True)
    tiles = []
    for x, shots, hidden in (
        (0.0, ((0, 88), (155, 14), (90, 6)), [twin_mesh]),
        (gap * 3, ((150, 16), (90, 6), (25, 30)), [mesh_obj]),
    ):
        # a ave pousada é bem menor que a de asas abertas: enquadra mais de perto
        size_here = frame if x == 0 else max(size['length'], size['height'] * 1.6, 0.2) * 1.7
        for az, el in shots:
            tiles.append(dict(az=az, el=el, center=(x, -front, mid), size=size_here, hide=hidden))
    # O cubo acompanha cada ave: renderiza as duas fileiras em separado
    with open(os.path.join(tempfile.gettempdir(), 'minasoko-blender-render.lock'), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory() as tmp:
            rows = []
            for i, x in enumerate((0.0, gap * 3)):
                cube.location = (x - tiles[i * 3]['size'] * 0.4 - 0.06, -front, 0)  # ao lado, sem cobrir ave pequena
                part = os.path.join(tmp, f'row-{i}.png')
                preview.render_grid(part, tiles[i * 3:i * 3 + 3], cols=3, res=(420, 360))
                img = bpy.data.images.load(part)
                w, hgt = img.size
                px = np.empty(w * hgt * 4, dtype=np.float32)
                img.pixels.foreach_get(px)
                rows.append(px.reshape(hgt, w, 4))
                bpy.data.images.remove(img)
            sheet = np.concatenate(rows[::-1], axis=0)  # a linha 0 da imagem do Blender é a de baixo
            hgt, w, _ = sheet.shape
            out = bpy.data.images.new('preview-bird', w, hgt, alpha=False)
            out.pixels.foreach_set(sheet.ravel())
            out.filepath_raw = png
            out.file_format = 'PNG'
            out.save()
            bpy.data.images.remove(out)

    print(f'{tag} triangulos={mb.triangles} envergadura={size["span"]:.2f} comprimento={size["length"]:.2f} '
          f'altura={size["height"]:.2f} perna={size["legLength"]:.2f} m')
    if mb.triangles > budget:
        print(f'{tag} AVISO passou do orcamento: {mb.triangles} > {budget} triangulos')
    if mb.triangles < 100:
        print(f'{tag} AVISO menos de 100 triangulos: {mb.triangles}')
    w, hgt = image.size
    if max(w, hgt) > 128:
        print(f'{tag} AVISO textura maior que 128 px: {w}x{hgt}')
    print(f'{tag}_OK glb={glb / 1024:.0f} KB textura={w}x{hgt}px previa=docs/previews/{name}.png')
