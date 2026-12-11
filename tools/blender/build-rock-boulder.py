"""
Rochedos: as pedras grandes das colinas e da mata, de granito cinza com musgo no topo. Bloqueiam a
Nagi; a variação `a` tem o topo em laje.

São três variações (a, b, c), com a mesma textura.

Rodar:  blender -b -P tools/blender/build-rock-boulder.py
Gera:   assets-src/rock-boulder.blend, assets-src/textures/rock-boulder.png,
        docs/previews/rock-boulder.png, frontend/public/assets/models/rock-boulder.glb,
        frontend/src/data/rock-boulder.json

Espaço do jogo: x = direita, y = cima, z = frente. Metros. A pedra assenta na origem.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from lib import export, rock  # noqa: E402
from lib.rock import Rock  # noqa: E402

BUDGET = 200
HEIGHT = (1.7, 3.2)


def build_a():
    """Laje alta: um bloco de topo reto com outro menor encostado, que serve de degrau visual."""
    r = Rock(seed=41)
    r.blob((1.55, 1.25, 1.3), flat_top=0.8, sink=0.12, cuts=6, rough=0.1)
    r.blob((0.8, 0.55, 0.7), center=(1.45, 0, 0.55), sink=0.25, cuts=4)
    return r


def build_b():
    """Rochedo pontudo, inclinado, com dois blocos menores no pé."""
    r = Rock(seed=58)
    r.blob((1.25, 1.75, 1.1), sink=0.13, cuts=7, rough=0.14)
    r.blob((0.85, 0.7, 0.8), center=(-1.2, 0, 0.5), sink=0.25, cuts=4)
    return r


def build_c():
    """Rochedo baixo e largo, meio enterrado."""
    r = Rock(seed=73)
    r.blob((1.9, 1.15, 1.45), sink=0.2, cuts=6, rough=0.12)
    r.blob((1.0, 0.75, 0.9), center=(0.9, 0, -1.25), sink=0.28, cuts=5)
    return r


def main():
    export.reset_scene()
    image = rock.paint('rock-boulder', os.path.join(ROOT, 'assets-src', 'textures', 'rock-boulder.png'), seed=4)
    rock.finish('boulder', {'a': build_a(), 'b': build_b(), 'c': build_c()}, image, BUDGET, HEIGHT)


main()
