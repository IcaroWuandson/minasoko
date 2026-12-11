"""
Pedrinhas: grupos de pedras pequenas, mais baixas que um degrau, que a Nagi pisa por cima sem
parar. Não têm colisão: só quebram o chão liso dos campos, das trilhas e das margens.

São três variações (a, b, c), com a mesma textura.

Rodar:  blender -b -P tools/blender/build-rock-pebbles.py
Gera:   assets-src/rock-pebbles.blend, assets-src/textures/rock-pebbles.png,
        docs/previews/rock-pebbles.png, frontend/public/assets/models/rock-pebbles.glb,
        frontend/src/data/rock-pebbles.json

Espaço do jogo: x = direita, y = cima, z = frente. Metros. A pedra assenta na origem.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from lib import export, rock  # noqa: E402
from lib.rock import Rock  # noqa: E402

BUDGET = 60
HEIGHT = (0.08, 0.4)


def group(seed, stones):
    """`stones`: (x, z, largura, altura) de cada pedrinha."""
    r = Rock(seed=seed, wraps=1)
    for x, z, w, h in stones:
        r.blob((w, h, w * 0.8), center=(x, 0, z), level=0, sink=0.35, cuts=2, rough=0.1, lumps=1)
    return r


def main():
    export.reset_scene()
    image = rock.paint('rock-pebbles', os.path.join(ROOT, 'assets-src', 'textures', 'rock-pebbles.png'), size=64,
                       dark='#5d5b54', light='#9a978b', moss_amount=0.25, damp_to=0.3, seed=21)
    variants = {
        'a': group(5, [(0, 0, 0.26, 0.2), (0.42, 0.18, 0.16, 0.12), (-0.2, 0.4, 0.12, 0.09)]),
        'b': group(9, [(-0.3, 0, 0.2, 0.14), (0.25, -0.15, 0.22, 0.17), (0.1, 0.38, 0.13, 0.1)]),
        'c': group(14, [(0, 0, 0.18, 0.13), (0.55, 0.3, 0.14, 0.1), (-0.5, -0.2, 0.15, 0.11)]),
    }
    rock.finish('pebbles', variants, image, BUDGET, HEIGHT, solid=False, spacing=1.7, frame=6.0)


main()
