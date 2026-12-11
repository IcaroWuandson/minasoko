"""Cena de prévia (câmera, luzes, fundo cinza) e render de várias vistas lado a lado."""
import math
import os
import tempfile

import bpy
import numpy as np


def make_material(name, image, cutout=False):
    """
    Material no espírito da época: só cor difusa vinda da textura, sem brilho.
    `cutout`: o alfa da textura recorta a malha (folhagem), sem meia transparência.
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.interpolation = 'Linear'
    links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    if cutout:
        # Alfa arredondado para 0 ou 1: o exportador de glTF entende como recorte (MASK)
        clip = nodes.new('ShaderNodeMath')
        clip.operation = 'ROUND'
        links.new(tex.outputs['Alpha'], clip.inputs[0])
        links.new(clip.outputs[0], bsdf.inputs['Alpha'])
    bsdf.inputs['Roughness'].default_value = 1.0
    for spec in ('Specular IOR Level', 'Specular'):
        if spec in bsdf.inputs:
            bsdf.inputs[spec].default_value = 0.0
    return mat


def setup_scene(height=1.7, res=(480, 800)):
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'Standard'

    world = bpy.data.worlds.new('preview-world')
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.13, 0.13, 0.14, 1)
    bg.inputs['Strength'].default_value = 1.0
    scene.world = world

    cam_data = bpy.data.cameras.new('preview-camera')
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = height * 1.12
    cam = bpy.data.objects.new('preview-camera', cam_data)
    cam.location = (0, -8, height / 2)
    cam.rotation_euler = (math.radians(90), 0, 0)
    scene.collection.objects.link(cam)
    scene.camera = cam

    for name, energy, rot in (('key', 2.6, (50, 0, -35)), ('fill', 1.0, (65, 0, 60)), ('rim', 1.3, (-60, 0, 20))):
        light = bpy.data.lights.new(f'preview-{name}', 'SUN')
        light.energy = energy
        obj = bpy.data.objects.new(f'preview-{name}', light)
        obj.rotation_euler = tuple(math.radians(a) for a in rot)
        scene.collection.objects.link(obj)


def render_views(path, root, angles=(-35, 0, 90, 180), center=None, height=None, res=None):
    """
    Renderiza `root` girado em cada ângulo (graus, em torno do eixo vertical) e junta lado a lado.
    `root` pode ser uma lista de objetos: cada um gira em torno do próprio eixo.
    `center` (altura do centro), `height` (altura enquadrada) e `res` permitem um close.
    """
    scene = bpy.context.scene
    cam = scene.camera
    saved = (cam.location.z, cam.data.ortho_scale, scene.render.resolution_x, scene.render.resolution_y)
    if center is not None:
        cam.location.z = center
    if height is not None:
        cam.data.ortho_scale = height
    if res is not None:
        scene.render.resolution_x, scene.render.resolution_y = res
    roots = list(root) if isinstance(root, (list, tuple)) else [root]
    tiles = []
    original = [r.rotation_euler.z for r in roots]
    with tempfile.TemporaryDirectory() as tmp:
        for i, angle in enumerate(angles):
            for r, base in zip(roots, original):
                r.rotation_euler.z = base + math.radians(angle)
            scene.render.filepath = os.path.join(tmp, f'view-{i}.png')
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(scene.render.filepath)
            w, h = img.size
            px = np.empty(w * h * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
            tiles.append(px.reshape(h, w, 4))
            bpy.data.images.remove(img)
    for r, base in zip(roots, original):
        r.rotation_euler.z = base
    cam.location.z, cam.data.ortho_scale, scene.render.resolution_x, scene.render.resolution_y = saved

    sheet = np.concatenate(tiles, axis=1)
    h, w, _ = sheet.shape
    out = bpy.data.images.new('preview-sheet', w, h, alpha=False)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = path
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)


def flat_material(name, color):
    """Material de uma cor só (colisão, boneco de escala)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = 1.0
    return mat


def render_grid(path, tiles, cols=3, res=(640, 540)):
    """
    Renderiza vários quadros com a câmera em órbita e junta numa grade.
    Cada quadro é um dict:
      az, el    azimute e elevação da câmera em graus (az 0 = de frente; 90 = pelo lado direito)
      center    ponto olhado, em coordenadas do Blender
      size      tamanho enquadrado (metros no lado maior da imagem)
      hide      objetos escondidos neste quadro
    """
    from mathutils import Vector

    scene = bpy.context.scene
    cam = scene.camera
    scene.render.resolution_x, scene.render.resolution_y = res
    shots = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, tile in enumerate(tiles):
            az, el = math.radians(tile['az']), math.radians(tile['el'])
            center = Vector(tile['center'])
            away = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
            cam.location = center + away * 200
            cam.rotation_euler = (-away).to_track_quat('-Z', 'Y').to_euler()
            cam.data.ortho_scale = tile['size']
            cam.data.clip_end = 1000
            hidden = list(tile.get('hide', ()))
            for obj in hidden:
                obj.hide_render = True
            scene.render.filepath = os.path.join(tmp, f'tile-{i}.png')
            bpy.ops.render.render(write_still=True)
            for obj in hidden:
                obj.hide_render = False
            img = bpy.data.images.load(scene.render.filepath)
            w, h = img.size
            px = np.empty(w * h * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
            shots.append(px.reshape(h, w, 4))
            bpy.data.images.remove(img)

    while len(shots) % cols:
        shots.append(np.full_like(shots[0], 0.13))
    rows = [np.concatenate(shots[i:i + cols], axis=1) for i in range(0, len(shots), cols)]
    sheet = np.concatenate(rows[::-1], axis=0)  # a linha 0 da imagem do Blender é a de baixo
    h, w, _ = sheet.shape
    out = bpy.data.images.new('preview-grid', w, h, alpha=False)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = path
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)
