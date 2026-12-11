"""
Acabamento comum das árvores: todo `build-tree-<espécie>.py` termina em `finish`, para que as
espécies saiam com o mesmo contrato e a mesma prévia.

Contrato de uma árvore (o jogo depende dele, ver frontend/src/world/forest.ts):
  - um arquivo `tree-<espécie>.glb` com três objetos, `<espécie>_a`, `<espécie>_b` e `<espécie>_c`;
  - um material só, `tree-<espécie>`, com a textura (atlas pequeno) dentro do .glb e a folhagem
    recortada pelo alfa, visível dos dois lados;
  - a base do tronco na origem, enterrada uns 10 cm (o chão do jogo é irregular); y = cima;
  - o tronco sobe perto do eixo vertical nos primeiros metros: o colisor é um cilindro na origem;
  - nada de osso nem atributo extra: o vento do jogo usa só a posição (altura e distância do eixo).
"""
import fcntl
import math
import os
import tempfile

import bpy
from mathutils import Vector

from . import export, preview
from .architecture import _scale_figure
from .mesh import to_bl

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

BUDGET = 600  # triângulos por variação


def bark_rect(rect, length, repeat):
    """Retângulo de UV que repete a casca (faixa `rect` do atlas, que repete em v) a cada `repeat` metros."""
    return (rect[0], 0.0, rect[2], length / repeat)


def puffy(center, radius, lift=1.0, out=0.55):
    """
    Normal "de volume" para folhagem em placas: puxada para cima (`lift`) e para fora do centro da
    copa (`out`). Devolve uma função ponto -> normal, para o `normals=` de add_face e add_fan.
    """
    c = Vector(center)

    def normal(p):
        return Vector((0, lift, 0)) + (Vector(p) - c) * (out / radius)

    return normal


def measure(mb):
    """Medidas de uma variação: altura, raio da copa, raio da base e quanto ela desce abaixo do chão."""
    ys = [v.y for v in mb.verts]
    base = [math.hypot(v.x, v.z) for v in mb.verts if v.y < 0.3]
    return dict(
        height=max(ys),
        below=-min(ys),
        crown=max(math.hypot(v.x, v.z) for v in mb.verts),
        base=max(base) if base else float('inf'),
    )


def finish(species, variants, image, spacing=7.0, budget=BUDGET, angles=(0, 120)):
    """
    Fecha uma espécie. `variants`: dict nome ('a', 'b', 'c') -> MeshBuilder; `image`: o atlas
    (bpy.types.Image já salvo em assets-src/textures/tree-<espécie>.png).
    Gera:  assets-src/tree-<espécie>.blend · frontend/public/assets/models/tree-<espécie>.glb ·
           docs/previews/tree-<espécie>.png (as três variações lado a lado, vistas de dois ângulos,
           com um boneco de 1,60 m para escala).
    """
    name = f'tree-{species}'
    tag = name.upper().replace('-', '_')
    bpy.context.preferences.filepaths.save_version = 0  # sem .blend1
    material = preview.make_material(name, image, cutout=True)

    objects, sizes = [], {}
    for i, (key, mb) in enumerate(variants.items()):
        obj = mb.to_object(f'{species}_{key}', material)
        obj.location.x = (i - (len(variants) - 1) / 2) * spacing  # lado a lado só no .blend
        objects.append(obj)
        sizes[key] = measure(mb)

    tall = max(s['height'] for s in sizes.values()) * 1.06 + 0.7
    wide = spacing * len(variants) + 1.0
    preview.setup_scene(height=tall)
    figure = _scale_figure(preview.flat_material('scale-figure', (0.1, 0.75, 0.9)))
    figure.location = to_bl((-spacing / 2, 0, 6.0))  # na frente das copas, entre a primeira e a segunda
    bpy.context.scene.camera.location.y = -60

    export.save_blend(os.path.join(ROOT, 'assets-src', f'{name}.blend'))
    size = export.export_glb(os.path.join(ROOT, 'frontend', 'public', 'assets', 'models', f'{name}.glb'), objects)

    px = 1000 / wide
    res = (1000, int(tall * px))
    png = os.path.join(ROOT, 'docs', 'previews', f'{name}.png')
    os.makedirs(os.path.dirname(png), exist_ok=True)
    # Um render de cada vez na máquina, mesmo com vários Blenders rodando em paralelo
    with open(os.path.join(tempfile.gettempdir(), 'minasoko-blender-render.lock'), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        preview.render_views(png, objects, angles=angles, center=tall / 2 - 0.35, height=max(wide, tall), res=res)

    for key, mb in variants.items():
        s = sizes[key]
        print(f'{tag} variacao={key} triangulos={mb.triangles} altura={s["height"]:.2f} raio_da_copa={s["crown"]:.2f} '
              f'raio_da_base={s["base"]:.2f} enterrado={s["below"]:.2f} m')
        if mb.triangles > budget:
            print(f'{tag} AVISO variacao={key} passou do orcamento: {mb.triangles} > {budget} triangulos')
        if not 0.03 <= s['below'] <= 0.3:
            print(f'{tag} AVISO variacao={key} a base deve descer de 3 a 30 cm abaixo do chao (desce {s["below"]:.2f} m)')
        if s['base'] > 0.9:
            print(f'{tag} AVISO variacao={key} a base nao esta na origem (geometria a {s["base"]:.2f} m do eixo junto ao chao)')
    w, h = image.size
    print(f'{tag}_OK variacoes={len(variants)} glb={size / 1024:.0f} KB textura={w}x{h}px previa=docs/previews/{name}.png')
