"""
Pedras de campo: do joelho à cintura da Nagi, soltas pelos pastos, pela mata e pelas encostas.
Granito cinza com um pouco de musgo. Bloqueiam a passagem (são mais altas que um degrau).

São três variações (a, b, c), com a mesma textura.

Rodar:  blender -b -P tools/blender/build-rock-field.py
Gera:   assets-src/rock-field.blend, assets-src/textures/rock-field.png,
        docs/previews/rock-field.png, frontend/public/assets/models/rock-field.glb,
        frontend/src/data/rock-field.json

Espaço do jogo: x = direita, y = cima, z = frente. Metros. A pedra assenta na origem.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from lib import export, rock  # noqa: E402
from lib.rock import Rock  # noqa: E402

BUDGET = 120
HEIGHT = (0.45, 1.2)


def build_a():
    """Redonda, meio enterrada."""
    return Rock(seed=12, wraps=1).blob((0.62, 0.5, 0.55), sink=0.28, cuts=5)


def build_b():
    """Alta e lascada."""
    return Rock(seed=27, wraps=1).blob((0.55, 0.72, 0.5), sink=0.2, cuts=7, rough=0.12)


def build_c():
    """Baixa e comprida, com uma pedra menor ao lado."""
    r = Rock(seed=35, wraps=1)
    r.blob((0.85, 0.42, 0.55), sink=0.3, cuts=5)
    r.blob((0.3, 0.24, 0.28), center=(0.75, 0, 0.5), level=0, sink=0.3, cuts=2, rough=0.1)
    return r


def main():
    export.reset_scene()
    image = rock.paint('rock-field', os.path.join(ROOT, 'assets-src', 'textures', 'rock-field.png'), moss_amount=0.5, seed=11)
    rock.finish('field', {'a': build_a(), 'b': build_b(), 'c': build_c()}, image, BUDGET, HEIGHT)


main()
