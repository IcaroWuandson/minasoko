"""Salvar o .blend, exportar o .glb e escrever dados para o jogo."""
import json
import os

import bpy


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def save_blend(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=path)


def export_glb(path, objects, images=True):
    """`images=False`: o .glb leva só os nomes dos materiais; o jogo aplica texturas compartilhadas."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_animations=False,
        export_skins=True,
        export_image_format='AUTO' if images else 'NONE',
    )
    return os.path.getsize(path)


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)
        f.write('\n')
