"""
Aldeão: lavrador de Minasoko, gente comum que fica entre as casas cuidando do dia a dia. Visual
retrô realista (era PS2): homem adulto de 1,65 m, magro e queimado de sol. Kosode curto de algodão
índigo desbotado, com a gola cruzada, um remendo na barra e mangas até o cotovelo; faixa de cânhamo
na cintura com o nó na frente; calça justa (momohiki) cinza-azulada amarrada no tornozelo; sandálias
de palha. Faixa de pano torcido na testa (hachimaki) e o cabelo preso num nó atrás. Barba por fazer.

As mãos são punhos vazios: a ferramenta (vassoura, enxada, fardo) é posta pelo jogo.

Rodar:  blender -b -P tools/blender/build-villager-man.py
Gera:   assets-src/villager-man.blend, assets-src/textures/villager-man.png,
        docs/previews/villager-man.png, frontend/public/assets/models/villager-man.glb,
        frontend/src/data/villager-man-skeleton.json
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.textures import srgb  # noqa: E402
from lib.villager import Villager  # noqa: E402

Villager(
    'villager-man', scale=0.982, shoulders=1.0, hips=1.0, limbs=1.0, woman=False, seed=100,
    colors={
        'kosode': srgb('#4b5c6e'),
        'patch': srgb('#6f7a80'),
        'thread': srgb('#c9c2ad'),
        'collar': srgb('#2b3644'),
        'obi': srgb('#7b6a4c'),
        'legs': srgb('#3b424c'),
        'headcloth': srgb('#cbc4ae'),
        'skin': srgb('#bf8f66'),
        'skin_dark': srgb('#74492f'),
        'lip': srgb('#8a5a48'),
        'hair': srgb('#16120f'),
        'straw': srgb('#a38c58'),
    },
).finish()
