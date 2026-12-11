"""
Kit dos personagens (Mogu, inimigos, NPCs): cada `build-<nome>.py` monta a malha com anéis, como a
Nagi (tools/blender/build-nagi.py), pinta a textura e termina em `finish`, para que todos saiam com
o mesmo contrato e a mesma prévia.

Contrato de um personagem (o jogo depende dele, ver frontend/src/characters/):
  - um arquivo `<nome>.glb` com a malha `<nome>` presa ao esqueleto `<nome>-rig`;
  - um material só, `<nome>`, com a textura dentro do .glb (256 px; 512 só para quem fica perto da
    câmera o jogo todo). Com `cutout=True`, o alfa da textura recorta placas (cabelo, franja, pano
    rasgado), visíveis dos dois lados;
  - pose de descanso: em pé na origem (pés em y = 0), olhando para +z, braços caídos ao lado do corpo;
  - ossos alinhados com o mundo (rotação de descanso = identidade). Quem anda em duas pernas tem os
    dezessete de BIPED, com os mesmos nomes e as mesmas convenções da Nagi:
        hips > spine > chest > neck > head
                             > upperArm_L > forearm_L > hand_L      (L = +x, o lado esquerdo dele)
                             > upperArm_R > forearm_R > hand_R
             > thigh_L > shin_L > foot_L
             > thigh_R > shin_R > foot_R
    Quem não tem pernas (corpo de serpente) usa os onze de UPPER e os seus próprios ossos a mais.
    Ossos a mais são livres (prato do Mogu, arma, cauda), desde que constem na lista;
  - nenhuma animação no arquivo: o jogo move os ossos em código;
  - `frontend/src/data/<nome>-skeleton.json` leva os ossos e as medidas.

Convenções de rotação (graus em torno de x, nos eixos do jogo; x = direita do mundo, y = cima,
z = frente dele): coxa e braço: negativo = para a frente; canela: positivo = dobra o joelho;
antebraço: negativo = dobra o cotovelo; coluna, pescoço e cabeça: positivo = curva para a frente.
"""
import fcntl
import os
import tempfile

import bpy

from . import export, preview, rig

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

UPPER = (
    'hips', 'spine', 'chest', 'neck', 'head',
    'upperArm_L', 'forearm_L', 'hand_L', 'upperArm_R', 'forearm_R', 'hand_R',
)
LEGS = ('thigh_L', 'shin_L', 'foot_L', 'thigh_R', 'shin_R', 'foot_R')
BIPED = UPPER + LEGS


def mirror_bones(bones):
    """Recebe os ossos do meio e do lado esquerdo (_L) e devolve a lista com os do lado direito (_R) logo depois de cada cadeia."""
    out = []
    for name, parent, pos in bones:
        out.append((name, parent, pos))
    for name, parent, pos in bones:
        if not name.endswith('_L'):
            continue
        other_parent = parent[:-2] + '_R' if parent and parent.endswith('_L') else parent
        out.append((name[:-2] + '_R', other_parent, (-pos[0], pos[1], pos[2])))
    return out


def walk_pose():
    """Pose de passada para a prévia (o jogo tem as suas próprias, em código)."""
    return {
        'thigh_L': (-30, 0, 0), 'shin_L': (14, 0, 0), 'thigh_R': (22, 0, 0), 'shin_R': (34, 0, 0),
        'upperArm_L': (26, 0, 4), 'forearm_L': (-18, 0, 0), 'upperArm_R': (-26, 0, -4), 'forearm_R': (-30, 0, 0),
        'spine': (4, 0, 0), 'head': (0, 22, 0),
    }


def _cube(side, material):
    cube = bpy.data.objects.new('cubo', bpy.data.meshes.new('cubo'))
    h = side / 2
    cube.data.from_pydata(
        [(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0), (-h, -h, side), (h, -h, side), (h, h, side), (-h, h, side)], [],
        [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
    )
    cube.data.materials.append(material)
    bpy.context.scene.collection.objects.link(cube)
    return cube


def finish(name, build_mesh, bones, image, *, tris=(1500, 2500), tex=256, cutout=False, pose=None,
           required=BIPED, measures=None, face=None, face_size=None, torso=None, pose_top=False):
    """
    Fecha um personagem.
      build_mesh  função sem argumentos que devolve o MeshBuilder (é chamada duas vezes: modelo e prévia)
      bones       lista (nome, pai, posição absoluta), o pai sempre antes do filho
      image       a textura já salva em assets-src/textures/<nome>.png
      tris        orçamento de triângulos (mínimo, máximo)
      tex         maior lado permitido da textura (px)
      pose        pose da prévia: {osso: (x, y, z)} em graus (padrão: walk_pose())
      required    ossos obrigatórios (BIPED, ou UPPER para quem não tem pernas)
      measures    medidas a mais para o .json (a altura entra sozinha)
      face        (x, y, z) do meio do rosto, para o close (padrão: o osso `head`, um pouco acima)
      face_size   metros enquadrados no close do rosto (padrão: pela altura da cabeça)
      torso       (x, y, z, tamanho): troca as vistas de frente e de costas por closes desse ponto
                  (para quem é comprido demais para o corpo inteiro mostrar alguma coisa)
      pose_top    a segunda vista da pose é de cima (para ver ondulação no chão)
    Gera:  assets-src/<nome>.blend · frontend/public/assets/models/<nome>.glb ·
           frontend/src/data/<nome>-skeleton.json · docs/previews/<nome>.png
           (em cima: descanso, de três quartos, de frente, de lado e de costas; embaixo: na pose,
           de dois ângulos, e o rosto de perto, de frente e de três quartos. O cubo azul tem 25 cm.)
    """
    tag = name.upper().replace('-', '_')
    bpy.context.preferences.filepaths.save_version = 0  # sem .blend1
    material = preview.make_material(name, image, cutout=cutout)
    names = [b[0] for b in bones]
    missing = [b for b in required if b not in names]

    mb = build_mesh()
    mesh_obj = mb.to_object(name, material)
    arm_obj = rig.build_armature(f'{name}-rig', bones)
    rig.bind(mesh_obj, arm_obj)

    top = max(v.y for v in mb.verts)
    low = min(v.y for v in mb.verts)
    wide = max(abs(v.x) for v in mb.verts)
    deep = max(abs(v.z) for v in mb.verts)
    back = min(v.z for v in mb.verts)
    front = max(v.z for v in mb.verts)
    # A cabeça acaba pouco acima do osso: quem carrega lança ou chapéu alto não estica o close
    crown = min(top, next(b[2] for b in bones if b[0] == 'head')[1] + 0.34)
    size = {'height': round(top, 3), **(measures or {})}
    export.write_json(
        os.path.join(ROOT, 'frontend', 'src', 'data', f'{name}-skeleton.json'),
        {'generatedBy': f'tools/blender/build-{name}.py', 'measures': size, 'bones': rig.local_positions(bones)},
    )
    export.save_blend(os.path.join(ROOT, 'assets-src', f'{name}.blend'))
    glb = export.export_glb(os.path.join(ROOT, 'frontend', 'public', 'assets', 'models', f'{name}.glb'), [arm_obj, mesh_obj])

    # Prévia: um segundo boneco, na pose, ao lado (não vai para o .glb nem para o .blend)
    frame = max(top, 2 * (wide + 0.42), front - back) * 1.16
    gap = frame * 3
    twin_mesh = build_mesh().to_object(f'{name}-pose', material)
    twin_arm = rig.build_armature(f'{name}-pose-rig', bones)
    rig.bind(twin_mesh, twin_arm)
    twin_arm.location.x = gap
    rig.pose(twin_arm, pose or walk_pose())

    preview.setup_scene(height=frame)
    blue = preview.flat_material('cubo-25cm', (0.1, 0.75, 0.9))
    cubes = []
    for x in (0.0, gap):
        cube = _cube(0.25, blue)
        cube.location = (x - wide - 0.2, deep + 0.05, 0)  # atrás e à direita dele
        cubes.append(cube)
    rest_only = [twin_mesh, cubes[1]]
    twin_only = [mesh_obj, cubes[0]]
    middle = -(front + back) / 2  # o z do jogo é o -y do Blender
    mid = (0.0, middle, top * 0.5)
    twin = (gap, middle, top * 0.5)
    head = next(b[2] for b in bones if b[0] == 'head')
    fx, fy, fz = face or (0.0, head[1] + (crown - head[1]) * 0.45, head[2])
    close = (fx, -fz, fy)
    close_size = face_size or max((crown - head[1]) * 2.6, 0.3)
    tiles = [
        dict(az=-35, el=8, center=mid, size=frame, hide=rest_only),
        dict(az=0, el=4, center=mid, size=frame, hide=rest_only),
        dict(az=90, el=4, center=mid, size=frame, hide=rest_only),
        dict(az=180, el=4, center=mid, size=frame, hide=rest_only),
        dict(az=90, el=4, center=twin, size=frame, hide=twin_only),
        dict(az=140, el=14, center=twin, size=frame, hide=twin_only),
        dict(az=0, el=2, center=close, size=close_size, hide=rest_only),
        dict(az=45, el=10, center=close, size=close_size, hide=rest_only),
    ]
    if torso:
        tx, ty, tz, tsize = torso
        tiles[1] = dict(az=0, el=4, center=(tx, -tz, ty), size=tsize, hide=rest_only)
        tiles[3] = dict(az=180, el=4, center=(tx, -tz, ty), size=tsize, hide=rest_only)
    if pose_top:
        tiles[5] = dict(az=90, el=72, center=twin, size=frame, hide=twin_only)
    png = os.path.join(ROOT, 'docs', 'previews', f'{name}.png')
    os.makedirs(os.path.dirname(png), exist_ok=True)
    # Um render por vez: vários scripts podem estar rodando juntos
    with open(os.path.join(tempfile.gettempdir(), 'minasoko-blender-render.lock'), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        preview.render_grid(png, tiles, cols=4, res=(400, 440))

    print(f'{tag} triangulos={mb.triangles} vertices={len(mb.verts)} altura={top:.2f} largura={2 * wide:.2f} m ossos={len(bones)}')
    if missing:
        print(f'{tag} AVISO faltam ossos obrigatorios: {", ".join(missing)}')
    if not tris[0] <= mb.triangles <= tris[1]:
        print(f'{tag} AVISO fora do orcamento: {mb.triangles} triangulos (de {tris[0]} a {tris[1]})')
    if abs(low) > 0.012:
        print(f'{tag} AVISO o modelo nao encosta no chao: ponto mais baixo em y = {low:.3f}')
    w, hgt = image.size
    if max(w, hgt) > tex:
        print(f'{tag} AVISO textura maior que {tex} px: {w}x{hgt}')
    print(f'{tag}_OK glb={glb / 1024:.0f} KB textura={w}x{hgt}px previa=docs/previews/{name}.png')
