"""
Pedras da margem: escuras e molhadas, da costa e da beira do lago. Quase sem musgo, com a base
manchada pela água. Bloqueiam a passagem.

São três variações (a, b, c), com a mesma textura.

Rodar:  blender -b -P tools/blender/build-rock-shore.py
Gera:   assets-src/rock-shore.blend, assets-src/textures/rock-shore.png,
        docs/previews/rock-shore.png, frontend/public/assets/models/rock-shore.glb,
        frontend/src/data/rock-shore.json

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
HEIGHT = (0.4, 1.4)


def build_a():
    """Larga e achatada, boa de ficar meio dentro d'água."""
    return Rock(seed=61, wraps=1).blob((0.95, 0.42, 0.75), sink=0.3, cuts=4, rough=0.1)


def build_b():
    """Alta, arredondada pelo mar."""
    return Rock(seed=64, wraps=1).blob((0.7, 0.85, 0.65), sink=0.2, cuts=3, rough=0.1)


def build_c():
    """Duas pedras encostadas."""
    r = Rock(seed=69, wraps=1)
    r.blob((0.7, 0.55, 0.6), sink=0.28, cuts=4, rough=0.1)
    r.blob((0.42, 0.3, 0.38), center=(-0.72, 0, 0.35), level=0, sink=0.3, cuts=2, rough=0.08)
    return r


def main():
    export.reset_scene()
    image = rock.paint('rock-shore', os.path.join(ROOT, 'assets-src', 'textures', 'rock-shore.png'),
                       dark='#44474a', light='#74777a', vein='#232428', lichen='#8d9088', moss='#3f4a34',
                       moss_amount=0.2, damp='#2a2d31', damp_to=0.45, seed=31)
    rock.finish('shore', {'a': build_a(), 'b': build_b(), 'c': build_c()}, image, BUDGET, HEIGHT)


main()
